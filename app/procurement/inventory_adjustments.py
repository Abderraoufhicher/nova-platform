"""Physical stock count, adjustments and receipt progress endpoints."""

from decimal import Decimal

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

from app.procurement.purchase_orders import (
    PurchaseOrder,
    PurchaseOrderItem,
)

from app.procurement.inventory_models import (
    InventoryItem,
    InventoryBalance,
    InventoryMovement,
    InventoryReceipt,
    InventoryReceiptLine,
)


class StockAdjustmentCreate(BaseModel):
    warehouse_id: str
    item_id: str
    counted_quantity: Decimal = Field(ge=0)
    reason: str = Field(min_length=3, max_length=1000)
    reference: str | None = Field(default=None, max_length=120)


@router.get(
    "/companies/{company_id}/inventory/purchase-orders/{purchase_order_id}/received-quantities"
)
def get_purchase_order_received_quantities(
    company_id: str,
    purchase_order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return received and remaining quantities for every PO line."""

    check_membership(db, company_id, user)

    order = db.scalar(
        select(PurchaseOrder).where(
            PurchaseOrder.id == purchase_order_id,
            PurchaseOrder.company_id == company_id,
        )
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Purchase order not found",
        )

    po_items = list(
        db.scalars(
            select(PurchaseOrderItem).where(
                PurchaseOrderItem.purchase_order_id == order.id
            )
        ).all()
    )

    results = []

    for po_item in po_items:
        received = db.scalar(
            select(
                func.coalesce(
                    func.sum(InventoryReceiptLine.quantity),
                    0,
                )
            )
            .join(
                InventoryReceipt,
                InventoryReceipt.id == InventoryReceiptLine.receipt_id,
            )
            .where(
                InventoryReceipt.company_id == company_id,
                InventoryReceipt.purchase_order_id == order.id,
                InventoryReceipt.status == "posted",
                InventoryReceiptLine.purchase_order_item_id == po_item.id,
            )
        )

        ordered_quantity = Decimal(str(po_item.quantity))
        received_quantity = Decimal(str(received or 0))
        remaining_quantity = max(
            Decimal("0"),
            ordered_quantity - received_quantity,
        )

        results.append({
            "purchase_order_item_id": po_item.id,
            "item_description": po_item.item_description,
            "unit": po_item.unit,
            "ordered_quantity": str(ordered_quantity),
            "received_quantity": str(received_quantity),
            "remaining_quantity": str(remaining_quantity),
            "fully_received": remaining_quantity == 0,
        })

    return {
        "purchase_order_id": order.id,
        "purchase_order_number": order.po_number,
        "lines": results,
    }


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

    balance = db.scalar(
        select(InventoryBalance)
        .where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse.id,
            InventoryBalance.item_id == item.id,
        )
        .with_for_update()
    )

    system_quantity = (
        Decimal(str(balance.quantity))
        if balance is not None
        else Decimal("0")
    )

    counted_quantity = Decimal(str(data.counted_quantity))
    difference = counted_quantity - system_quantity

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
            quantity=Decimal("0"),
        )
        db.add(balance)
        db.flush()

    movement_type = (
        "adjustment_in"
        if difference > 0
        else "adjustment_out"
    )

    adjustment_id = make_id()

    movement_notes = (
        f"Stock count adjustment. Reason: {data.reason.strip()}"
    )

    if data.reference and data.reference.strip():
        movement_notes += f" | Reference: {data.reference.strip()}"

    balance.quantity = counted_quantity

    movement = InventoryMovement(
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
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
    }
