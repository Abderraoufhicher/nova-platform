"""Physical stock count, adjustments and receipt progress endpoints."""

from decimal import Decimal
from uuid import uuid5, NAMESPACE_URL

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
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
    InventoryLot,
    InventoryLotBalance,
    InventoryMovementTracking,
)

from app.procurement.inventory_operations import get_reserved_quantity


class LotCountInput(BaseModel):
    lot_id: str
    counted_quantity: Decimal = Field(ge=0)


class StockAdjustmentCreate(BaseModel):
    warehouse_id: str
    bin_id: str | None = None
    item_id: str
    counted_quantity: Decimal = Field(ge=0)
    lot_counts: list[LotCountInput] = Field(default_factory=list)
    serial_ids: list[str] = Field(default_factory=list)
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
    if item.tracking_mode == "serial":
        raise HTTPException(409, "Serial-tracked stock counts require serial reconciliation; aggregate-only adjustment is blocked")
    if item.tracking_mode == "lot" and data.serial_ids:
        raise HTTPException(422, "Lot-tracked adjustments cannot contain serial selections")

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
    lot_signature = None
    if item.tracking_mode == "lot":
        if not data.lot_counts or len({row.lot_id for row in data.lot_counts}) != len(data.lot_counts):
            raise HTTPException(422, "Enter one physical count for each lot, without duplicates")
        if any(Decimal(str(row.counted_quantity)) < 0 for row in data.lot_counts):
            raise HTTPException(422, "Lot counted quantities cannot be negative")
        if sum((Decimal(str(row.counted_quantity)) for row in data.lot_counts), Decimal("0")) != counted_quantity:
            raise HTTPException(422, "The sum of lot counts must equal the total physical count")
        lot_signature = ";".join(
            f"{row.lot_id}={Decimal(str(row.counted_quantity)).normalize()}"
            for row in sorted(data.lot_counts, key=lambda row: row.lot_id)
        )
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
        if item.tracking_mode == "lot":
            recorded_signature = next(
                (part.split(": ", 1)[1] for part in (existing_adjustment.notes or "").split(" | ")
                 if part.startswith("Lot count signature: ")),
                None,
            )
            if recorded_signature != lot_signature:
                raise HTTPException(409, detail="This stock-count reference was already used with different lot counts")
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

    if item.tracking_mode == "lot":
        lot_ids = {row.lot_id for row in data.lot_counts}
        existing_lot_rows = list(db.scalars(select(InventoryLotBalance).where(
            InventoryLotBalance.company_id == company_id,
            InventoryLotBalance.warehouse_id == warehouse.id,
            InventoryLotBalance.item_id == item.id,
            InventoryLotBalance.bin_id == bin_record.id,
            InventoryLotBalance.quantity > 0,
        ).with_for_update()).all())
        if any(row.lot_id not in lot_ids for row in existing_lot_rows):
            raise HTTPException(422, "Include every lot currently held at this bin; enter zero for lots with no physical stock")
        current_lot_total = sum((Decimal(str(row.quantity)) for row in existing_lot_rows), Decimal("0"))
        if current_lot_total != system_quantity:
            raise HTTPException(409, "Aggregate stock and lot balances are inconsistent; reconcile the lot register before counting")
        movements = []
        next_movement_id = adjustment_id
        for row in data.lot_counts:
            lot = db.scalar(select(InventoryLot).where(
                InventoryLot.id == row.lot_id,
                InventoryLot.company_id == company_id,
                InventoryLot.item_id == item.id,
            ).with_for_update())
            if lot is None:
                raise HTTPException(404, "One or more lots do not belong to this company and item")
            lot_balance = db.scalar(select(InventoryLotBalance).where(
                InventoryLotBalance.company_id == company_id,
                InventoryLotBalance.warehouse_id == warehouse.id,
                InventoryLotBalance.item_id == item.id,
                InventoryLotBalance.bin_id == bin_record.id,
                InventoryLotBalance.lot_id == lot.id,
            ).with_for_update())
            current_lot_quantity = Decimal(str(lot_balance.quantity)) if lot_balance else Decimal("0")
            reservation_ids = select(InventoryMovement.id).where(
                InventoryMovement.company_id == company_id,
                InventoryMovement.warehouse_id == warehouse.id,
                InventoryMovement.bin_id == bin_record.id,
                InventoryMovement.item_id == item.id,
                InventoryMovement.movement_type == "stock_reservation",
            )
            reserved_lot = db.scalar(select(func.coalesce(func.sum(InventoryMovementTracking.quantity), 0)).join(
                InventoryMovement, InventoryMovement.id == InventoryMovementTracking.movement_id
            ).where(
                InventoryMovementTracking.company_id == company_id,
                InventoryMovementTracking.lot_id == lot.id,
                InventoryMovement.warehouse_id == warehouse.id,
                InventoryMovement.bin_id == bin_record.id,
                InventoryMovement.movement_type == "stock_reservation",
            ))
            released_lot = db.scalar(select(func.coalesce(func.sum(InventoryMovementTracking.quantity), 0)).join(
                InventoryMovement, InventoryMovement.id == InventoryMovementTracking.movement_id
            ).where(
                InventoryMovementTracking.company_id == company_id,
                InventoryMovementTracking.lot_id == lot.id,
                InventoryMovement.movement_type == "stock_reservation_release",
                InventoryMovement.reference_id.in_(reservation_ids),
            ))
            reserved_for_lot = Decimal(str(reserved_lot or 0)) - Decimal(str(released_lot or 0))
            new_lot_quantity = Decimal(str(row.counted_quantity))
            if new_lot_quantity < reserved_for_lot:
                raise HTTPException(409, f"Physical count for lot '{lot.lot_number}' cannot be lower than its active reservation")
            lot_difference = new_lot_quantity - current_lot_quantity
            if lot_balance is None and new_lot_quantity > 0:
                lot_balance = InventoryLotBalance(
                    company_id=company_id, warehouse_id=warehouse.id, item_id=item.id,
                    bin_id=bin_record.id, lot_id=lot.id, quantity=Decimal("0"),
                )
                db.add(lot_balance)
                db.flush()
            if lot_balance is not None:
                lot_balance.quantity = new_lot_quantity
            if lot_difference == 0:
                continue
            movement_type = "adjustment_in" if lot_difference > 0 else "adjustment_out"
            movement = InventoryMovement(
                id=next_movement_id,
                company_id=company_id,
                warehouse_id=warehouse.id,
                item_id=item.id,
                bin_id=bin_record.id,
                movement_type=movement_type,
                quantity=abs(lot_difference),
                reference_type="inventory_count",
                reference_id=adjustment_id,
                notes=(
                    f"Stock count adjustment | Counted quantity: {counted_quantity}"
                    + f" | Lot count signature: {lot_signature}"
                    + f" | Lot: {lot.lot_number} | Reason: {data.reason.strip()}"
                    + (f" | Reference: {reference}" if reference else "")
                ),
                created_by=user.id,
            )
            db.add(movement)
            db.flush()
            db.add(InventoryMovementTracking(
                company_id=company_id,
                movement_id=movement.id,
                lot_id=lot.id,
                quantity=abs(lot_difference),
            ))
            movements.append(movement)
            next_movement_id = make_id()
        if balance is None and counted_quantity > 0:
            balance = InventoryBalance(
                company_id=company_id, warehouse_id=warehouse.id, item_id=item.id,
                bin_id=bin_record.id, quantity=Decimal("0"),
            )
            db.add(balance)
        if balance is not None:
            balance.quantity = counted_quantity
        if not movements:
            return {
                "message": "Lot physical counts match system balances",
                "adjusted": False,
                "warehouse_id": warehouse.id,
                "item_id": item.id,
                "system_quantity": str(system_quantity),
                "counted_quantity": str(counted_quantity),
                "difference": "0",
            }
        try:
            db.commit()
            if balance is not None:
                db.refresh(balance)
        except Exception:
            db.rollback()
            raise HTTPException(409, "Lot stock adjustment could not be saved")
        return {
            "message": "Lot stock count adjustment posted successfully",
            "adjusted": True,
            "adjustment_id": adjustment_id,
            "movement_id": movements[0].id,
            "movement_ids": [movement.id for movement in movements],
            "warehouse_id": warehouse.id,
            "warehouse_name": warehouse.name,
            "item_id": item.id,
            "item_name": item.name,
            "unit": item.unit,
            "system_quantity_before": str(system_quantity),
            "counted_quantity": str(counted_quantity),
            "difference": str(counted_quantity - system_quantity),
            "balance_after": str(balance.quantity if balance else 0),
            "reason": data.reason,
            "created_by": user.id,
            "idempotent_replay": False,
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
