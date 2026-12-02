
"""Stock issue and inter-warehouse transfer APIs for NOVA ERP."""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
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
from app.procurement.inventory_models import (
    InventoryItem,
    InventoryBalance,
    InventoryMovement,
)


class StockIssueCreate(BaseModel):
    warehouse_id: str
    item_id: str
    quantity: Decimal = Field(gt=0)
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = None


class StockTransferCreate(BaseModel):
    source_warehouse_id: str
    destination_warehouse_id: str
    item_id: str
    quantity: Decimal = Field(gt=0)
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = None


@router.post(
    "/companies/{company_id}/inventory/issues",
    status_code=201,
)
def issue_inventory_stock(
    company_id: str,
    data: StockIssueCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)

    warehouse = get_warehouse(
        db, company_id, data.warehouse_id, lock=True
    )

    item = db.scalar(
        select(InventoryItem).where(
            InventoryItem.id == data.item_id,
            InventoryItem.company_id == company_id,
            InventoryItem.is_active.is_(True),
        )
    )

    if item is None:
        raise HTTPException(404, "Inventory item not found or inactive")

    balance = db.scalar(
        select(InventoryBalance)
        .where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse.id,
            InventoryBalance.item_id == item.id,
        )
        .with_for_update()
    )

    available = (
        Decimal(str(balance.quantity))
        if balance is not None
        else Decimal("0")
    )

    quantity = Decimal(str(data.quantity))

    if quantity > available:
        raise HTTPException(
            409,
            f"Insufficient stock. Available: {available} {item.unit}",
        )

    if balance is None:
        raise HTTPException(409, "No stock balance exists for this item")

    balance.quantity = available - quantity

    reference_id = make_id()

    movement = InventoryMovement(
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        movement_type="issue",
        quantity=quantity,
        reference_type="stock_issue",
        reference_id=reference_id,
        notes=data.notes or data.reference,
        created_by=user.id,
    )

    db.add(movement)

    try:
        db.commit()
        db.refresh(movement)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Stock issue could not be posted")

    return {
        "message": "Stock issue posted successfully",
        "movement_id": movement.id,
        "reference_id": reference_id,
        "warehouse_id": warehouse.id,
        "warehouse_name": warehouse.name,
        "item_id": item.id,
        "item_name": item.name,
        "quantity": str(quantity),
        "unit": item.unit,
        "balance_after": str(balance.quantity),
    }


@router.post(
    "/companies/{company_id}/inventory/transfers",
    status_code=201,
)
def transfer_inventory_stock(
    company_id: str,
    data: StockTransferCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)

    if data.source_warehouse_id == data.destination_warehouse_id:
        raise HTTPException(
            422,
            "Source and destination warehouses must be different",
        )

    # Lock both warehouses in a stable order.
    warehouse_ids = sorted([
        data.source_warehouse_id,
        data.destination_warehouse_id,
    ])

    locked_warehouses = {}

    for warehouse_id in warehouse_ids:
        locked_warehouses[warehouse_id] = get_warehouse(
            db,
            company_id,
            warehouse_id,
            lock=True,
        )

    source = locked_warehouses[data.source_warehouse_id]
    destination = locked_warehouses[data.destination_warehouse_id]

    item = db.scalar(
        select(InventoryItem).where(
            InventoryItem.id == data.item_id,
            InventoryItem.company_id == company_id,
            InventoryItem.is_active.is_(True),
        )
    )

    if item is None:
        raise HTTPException(404, "Inventory item not found or inactive")

    balances = {}

    # Lock existing balances in a stable order.
    for warehouse_id in sorted([source.id, destination.id]):
        balances[warehouse_id] = db.scalar(
            select(InventoryBalance)
            .where(
                InventoryBalance.company_id == company_id,
                InventoryBalance.warehouse_id == warehouse_id,
                InventoryBalance.item_id == item.id,
            )
            .with_for_update()
        )

    source_balance = balances[source.id]
    destination_balance = balances[destination.id]

    if source_balance is None:
        raise HTTPException(
            409,
            "No stock balance exists in the source warehouse",
        )

    source_quantity = Decimal(str(source_balance.quantity))
    quantity = Decimal(str(data.quantity))

    if quantity > source_quantity:
        raise HTTPException(
            409,
            f"Insufficient stock in source warehouse. "
            f"Available: {source_quantity} {item.unit}",
        )

    if destination_balance is None:
        destination_balance = InventoryBalance(
            company_id=company_id,
            warehouse_id=destination.id,
            item_id=item.id,
            quantity=Decimal("0"),
        )
        db.add(destination_balance)
        db.flush()

    source_balance.quantity = source_quantity - quantity

    destination_balance.quantity = (
        Decimal(str(destination_balance.quantity)) + quantity
    )

    transfer_id = make_id()
    movement_notes = data.notes or data.reference

    # One linked outgoing movement.
    outgoing = InventoryMovement(
        company_id=company_id,
        warehouse_id=source.id,
        item_id=item.id,
        movement_type="transfer_out",
        quantity=quantity,
        reference_type="stock_transfer",
        reference_id=transfer_id,
        notes=movement_notes,
        created_by=user.id,
    )

    # One linked incoming movement.
    incoming = InventoryMovement(
        company_id=company_id,
        warehouse_id=destination.id,
        item_id=item.id,
        movement_type="transfer_in",
        quantity=quantity,
        reference_type="stock_transfer",
        reference_id=transfer_id,
        notes=movement_notes,
        created_by=user.id,
    )

    db.add_all([outgoing, incoming])

    try:
        db.commit()
        db.refresh(outgoing)
        db.refresh(incoming)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "Stock transfer could not be posted",
        )

    return {
        "message": "Stock transfer posted successfully",
        "transfer_id": transfer_id,
        "item_id": item.id,
        "item_name": item.name,
        "quantity": str(quantity),
        "unit": item.unit,
        "source_warehouse_id": source.id,
        "source_warehouse_name": source.name,
        "source_balance_after": str(source_balance.quantity),
        "destination_warehouse_id": destination.id,
        "destination_warehouse_name": destination.name,
        "destination_balance_after": str(destination_balance.quantity),
        "outgoing_movement_id": outgoing.id,
        "incoming_movement_id": incoming.id,
    }
