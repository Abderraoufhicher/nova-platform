"""Physical stock count, adjustments and receipt progress endpoints."""

from decimal import Decimal
from uuid import uuid5, NAMESPACE_URL

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.security import get_current_user

from app.procurement.inventory import (
    router,
    check_membership,
    get_warehouse,
    make_id,
    WRITE_ROLES,
)
from app.procurement.inventory_bins import get_default_bin, get_inventory_bin

from app.procurement.inventory_models import (
    InventoryItem,
    InventoryBalance,
    InventoryMovement,
)

from app.procurement.inventory_operations import get_reserved_quantity


class StockAdjustmentCreate(BaseModel):
    warehouse_id: str
    bin_id: str | None = None
    item_id: str
    counted_quantity: Decimal = Field(ge=0)
    reason: str = Field(min_length=3, max_length=1000)
    reference: str | None = Field(default=None, max_length=120)


@router.post(
    "/companies/{company_id}/inventory/adjustments",
    status_code=201,
)
def create_stock_adjustment(
    company_id: str,
    data: StockAdjustmentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)

    warehouse = get_warehouse(
        db,
        company_id,
        data.warehouse_id,
        lock=True,
    )

    bin_record = (
        get_inventory_bin(db, company_id, warehouse.id, data.bin_id, lock=True)
        if data.bin_id else get_default_bin(db, company_id, warehouse.id, lock=True)
    )
    item = db.scalar(
        select(InventoryItem).where(
            InventoryItem.id == data.item_id,
            InventoryItem.company_id == company_id,
            InventoryItem.is_active.is_(True),
        )
    )

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Inventory item not found or inactive",
        )
    if item.tracking_mode != "none":
        raise HTTPException(409, "Tracked stock counts require lot-level or serial-level counts; aggregate-only adjustment is blocked")

    balance = db.scalar(
        select(InventoryBalance)
        .where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse.id,
            InventoryBalance.item_id == item.id,
            InventoryBalance.bin_id == bin_record.id,
        )
        .with_for_update()
    )

    system_quantity = (
        Decimal(str(balance.quantity))
        if balance is not None
        else Decimal("0")
    )

    counted_quantity = Decimal(str(data.counted_quantity))
    reserved_quantity = get_reserved_quantity(
        db, company_id, warehouse.id, item.id, bin_record.id
    )
    if counted_quantity < reserved_quantity:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Physical count cannot be lower than reserved stock. "
                f"Reserved: {reserved_quantity} {item.unit}"
            ),
        )
    difference = counted_quantity - system_quantity
    reference = data.reference.strip() if data.reference and data.reference.strip() else None
    adjustment_id = (
        str(uuid5(
            NAMESPACE_URL,
            f"nova-stock-adjustment:{company_id}:{warehouse.id}:{item.id}:{reference.casefold()}",
        ))
        if reference else make_id()
    )
    existing_adjustment = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == adjustment_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type.in_(("adjustment_in", "adjustment_out")),
        InventoryMovement.reference_type == "inventory_count",
    )) if reference else None
    if existing_adjustment is not None:
        recorded_count = None
        for part in (existing_adjustment.notes or "").split(" | "):
            if part.startswith("Counted quantity: "):
                try:
                    recorded_count = Decimal(part.split(": ", 1)[1])
                except Exception:
                    recorded_count = None
                break
        if recorded_count != counted_quantity or (data.bin_id is not None and existing_adjustment.bin_id != data.bin_id):
            raise HTTPException(
                status_code=409,
                detail="This stock-count reference was already used with a different counted quantity or bin",
            )
        current_balance = db.scalar(select(InventoryBalance).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse.id,
            InventoryBalance.item_id == item.id,
            InventoryBalance.bin_id == existing_adjustment.bin_id,
        ))
        return {
            "message": "Stock count adjustment was already recorded",
            "adjusted": True,
            "adjustment_id": adjustment_id,
            "movement_id": existing_adjustment.id,
            "movement_type": existing_adjustment.movement_type,
            "warehouse_id": warehouse.id,
            "warehouse_name": warehouse.name,
            "item_id": item.id,
            "item_name": item.name,
            "unit": item.unit,
            "counted_quantity": str(recorded_count),
            "balance_after": str(current_balance.quantity if current_balance else 0),
            "idempotent_replay": True,
        }

    if difference == 0:
        return {
            "message": "Physical count matches system balance",
            "adjusted": False,
            "warehouse_id": warehouse.id,
            "item_id": item.id,
            "system_quantity": str(system_quantity),
            "counted_quantity": str(counted_quantity),
            "difference": "0",
        }

    if balance is None:
        balance = InventoryBalance(
            company_id=company_id,
            warehouse_id=warehouse.id,
            item_id=item.id,
            bin_id=bin_record.id,
            quantity=Decimal("0"),
        )
        db.add(balance)
        db.flush()

    movement_type = (
        "adjustment_in"
        if difference > 0
        else "adjustment_out"
    )

    movement_notes = (
        f"Stock count adjustment | Counted quantity: {counted_quantity}"
        + f" | Reason: {data.reason.strip()}"
    )

    if reference:
        movement_notes += f" | Reference: {reference}"

    balance.quantity = counted_quantity

    movement = InventoryMovement(
        id=adjustment_id,
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        bin_id=bin_record.id,
        movement_type=movement_type,
        quantity=abs(difference),
        reference_type="inventory_count",
        reference_id=adjustment_id,
        notes=movement_notes,
        created_by=user.id,
    )

    db.add(movement)

    try:
        db.commit()
        db.refresh(balance)
        db.refresh(movement)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Stock adjustment could not be saved",
        )

    return {
        "message": "Stock adjustment posted successfully",
        "adjusted": True,
        "adjustment_id": adjustment_id,
        "movement_id": movement.id,
        "movement_type": movement_type,
        "warehouse_id": warehouse.id,
        "warehouse_name": warehouse.name,
        "item_id": item.id,
        "item_name": item.name,
        "unit": item.unit,
        "system_quantity_before": str(system_quantity),
        "counted_quantity": str(counted_quantity),
        "difference": str(difference),
        "balance_after": str(balance.quantity),
        "reason": data.reason,
        "created_by": user.id,
        "idempotent_replay": False,
    }
