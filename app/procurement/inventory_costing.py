"""Moving weighted-average inventory costing services for NOVA."""
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.procurement.models import Company
from app.procurement.inventory_models import (
    InventoryValuationBalance, InventoryCostTransaction, InventoryMovement,
)

Q4 = Decimal("0.0001")
Q8 = Decimal("0.00000001")


def _money(value):
    return Decimal(str(value)).quantize(Q4, rounding=ROUND_HALF_UP)


def _rate(value):
    return Decimal(str(value)).quantize(Q8, rounding=ROUND_HALF_UP)


def _company_currency(db: Session, company_id: str) -> str:
    company = db.scalar(select(Company).where(Company.id == company_id))
    if company is None:
        raise HTTPException(404, "Company not found")
    currency = str(company.currency or "").upper()
    if len(currency) != 3 or not currency.isalpha():
        raise HTTPException(409, "Set a valid company base currency before valuing inventory")
    return currency


def _pool(db: Session, company_id: str, warehouse_id: str, item_id: str, currency: str):
    row = db.scalar(select(InventoryValuationBalance).where(
        InventoryValuationBalance.company_id == company_id,
        InventoryValuationBalance.warehouse_id == warehouse_id,
        InventoryValuationBalance.item_id == item_id,
    ).with_for_update())
    if row is None:
        row = InventoryValuationBalance(
            company_id=company_id, warehouse_id=warehouse_id, item_id=item_id,
            currency=currency, quantity=Decimal("0"), total_cost=Decimal("0"),
            average_unit_cost=Decimal("0"),
        )
        db.add(row)
        db.flush()
    elif row.currency != currency:
        raise HTTPException(409, "Inventory valuation currency differs from the company base currency")
    return row


def _existing(db, company_id, movement_id):
    return db.scalar(select(InventoryCostTransaction).where(
        InventoryCostTransaction.company_id == company_id,
        InventoryCostTransaction.movement_id == movement_id,
    ))


def _record(db, *, company_id, warehouse_id, item_id, movement, reference_movement_id,
            movement_type, currency, quantity, unit_cost, total_cost, pool, user_id):
    after_qty = Decimal(str(pool.quantity))
    after_value = Decimal(str(pool.total_cost))
    if movement_type in ("issue", "transfer_out", "adjustment_out"):
        before_qty, before_value = after_qty + quantity, after_value + total_cost
    else:
        before_qty, before_value = after_qty - quantity, after_value - total_cost
    tx = InventoryCostTransaction(
        company_id=company_id, warehouse_id=warehouse_id, item_id=item_id,
        movement_id=movement.id, reference_movement_id=reference_movement_id,
        movement_type=movement_type, currency=currency, quantity=quantity,
        unit_cost=unit_cost, total_cost=total_cost,
        quantity_before=before_qty, quantity_after=after_qty,
        value_before=before_value, value_after=after_value,
        created_by=user_id,
    )
    db.add(tx)
    db.flush()
    return tx


def receive_cost(db: Session, *, company_id: str, warehouse_id: str, item_id: str,
                 movement: InventoryMovement, quantity: Decimal, unit_price: Decimal,
                 purchase_currency: str, exchange_rate: Decimal | None, user_id: int,
                 movement_type: str = "receipt", reference_movement_id: str | None = None):
    currency = _company_currency(db, company_id)
    existing = _existing(db, company_id, movement.id)
    if existing:
        return existing
    purchase_currency = str(purchase_currency or "").upper()
    if len(purchase_currency) != 3 or not purchase_currency.isalpha():
        raise HTTPException(409, "Purchase order currency is invalid")
    if purchase_currency == currency:
        rate = Decimal("1") if exchange_rate is None else _rate(exchange_rate)
        if rate != 1:
            raise HTTPException(422, "Exchange rate must be 1 when purchase currency equals company base currency")
    else:
        if exchange_rate is None or Decimal(str(exchange_rate)) <= 0:
            raise HTTPException(422, f"An exchange rate ({currency} per 1 {purchase_currency}) is required for this receipt")
        rate = _rate(exchange_rate)
    if rate <= 0:
        raise HTTPException(422, "Exchange rate must be greater than zero")
    qty = Decimal(str(quantity))
    base_unit_cost = _rate(Decimal(str(unit_price)) * rate)
    if qty <= 0 or base_unit_cost < 0:
        raise HTTPException(422, "Receipt quantity and unit cost are invalid")
    total = _money(qty * base_unit_cost)
    pool = _pool(db, company_id, warehouse_id, item_id, currency)
    before_qty, before_value = Decimal(str(pool.quantity)), Decimal(str(pool.total_cost))
    pool.quantity = before_qty + qty
    pool.total_cost = _money(before_value + total)
    pool.average_unit_cost = _rate(pool.total_cost / pool.quantity) if pool.quantity else Decimal("0")
    return _record(
        db, company_id=company_id, warehouse_id=warehouse_id, item_id=item_id,
        movement=movement, reference_movement_id=reference_movement_id,
        movement_type=movement_type, currency=currency, quantity=qty,
        unit_cost=base_unit_cost, total_cost=total, pool=pool, user_id=user_id,
    )


def issue_cost(db: Session, *, company_id: str, warehouse_id: str, item_id: str,
               movement: InventoryMovement, quantity: Decimal, user_id: int):
    currency = _company_currency(db, company_id)
    existing = _existing(db, company_id, movement.id)
    if existing:
        return existing
    pool = _pool(db, company_id, warehouse_id, item_id, currency)
    before_qty, before_value = Decimal(str(pool.quantity)), Decimal(str(pool.total_cost))
    qty = Decimal(str(quantity))
    if qty <= 0 or before_qty < qty:
        raise HTTPException(409, "Insufficient valued inventory; receive or initialize stock with a valid cost first")
    avg = _rate(before_value / before_qty) if before_qty else Decimal("0")
    total = before_value if qty == before_qty else min(before_value, _money(qty * avg))
    unit = _rate(total / qty)
    pool.quantity = before_qty - qty
    pool.total_cost = _money(before_value - total)
    if pool.quantity == 0:
        pool.total_cost = Decimal("0")
        pool.average_unit_cost = Decimal("0")
    else:
        pool.average_unit_cost = _rate(pool.total_cost / pool.quantity)
    return _record(
        db, company_id=company_id, warehouse_id=warehouse_id, item_id=item_id,
        movement=movement, reference_movement_id=None, movement_type=movement.movement_type,
        currency=currency, quantity=qty, unit_cost=unit, total_cost=total,
        pool=pool, user_id=user_id,
    )


def transfer_cost(db: Session, *, company_id: str, source_warehouse_id: str,
                  destination_warehouse_id: str, item_id: str, outgoing: InventoryMovement,
                  incoming: InventoryMovement, quantity: Decimal, user_id: int):
    source_tx = issue_cost(
        db, company_id=company_id, warehouse_id=source_warehouse_id, item_id=item_id,
        movement=outgoing, quantity=quantity, user_id=user_id,
    )
    currency = source_tx.currency
    dest_pool = _pool(db, company_id, destination_warehouse_id, item_id, currency)
    dest_before_qty = Decimal(str(dest_pool.quantity))
    dest_before_value = Decimal(str(dest_pool.total_cost))
    amount = Decimal(str(source_tx.total_cost))
    qty = Decimal(str(quantity))
    dest_pool.quantity = dest_before_qty + qty
    dest_pool.total_cost = _money(dest_before_value + amount)
    dest_pool.average_unit_cost = _rate(dest_pool.total_cost / dest_pool.quantity)
    incoming_tx = _record(
        db, company_id=company_id, warehouse_id=destination_warehouse_id, item_id=item_id,
        movement=incoming, reference_movement_id=outgoing.id,
        movement_type="transfer_in", currency=currency, quantity=qty,
        unit_cost=Decimal(str(source_tx.unit_cost)), total_cost=amount,
        pool=dest_pool, user_id=user_id,
    )
    return source_tx, incoming_tx


def return_cost(db: Session, *, company_id: str, warehouse_id: str, item_id: str,
                movement: InventoryMovement, issue_movement_id: str,
                quantity: Decimal, user_id: int):
    existing = _existing(db, company_id, movement.id)
    if existing:
        return existing
    original = _existing(db, company_id, issue_movement_id)
    if original is None or original.movement_type not in ("issue",):
        raise HTTPException(409, "Original issue has no valuation record; return cannot be costed safely")
    qty = Decimal(str(quantity))
    already_returned = db.scalar(select(func.coalesce(func.sum(InventoryCostTransaction.quantity), 0)).where(
        InventoryCostTransaction.company_id == company_id,
        InventoryCostTransaction.reference_movement_id == issue_movement_id,
        InventoryCostTransaction.movement_type == "stock_return",
    ))
    if Decimal(str(already_returned or 0)) + qty > Decimal(str(original.quantity)):
        raise HTTPException(409, "Returned quantity exceeds the originally issued quantity")
    remaining_after = Decimal(str(original.quantity)) - Decimal(str(already_returned or 0)) - qty
    amount = Decimal(str(original.total_cost)) if remaining_after == 0 else _money(qty * Decimal(str(original.unit_cost)))
    unit = _rate(amount / qty)
    currency = _company_currency(db, company_id)
    pool = _pool(db, company_id, warehouse_id, item_id, currency)
    before_qty, before_value = Decimal(str(pool.quantity)), Decimal(str(pool.total_cost))
    pool.quantity = before_qty + qty
    pool.total_cost = _money(before_value + amount)
    pool.average_unit_cost = _rate(pool.total_cost / pool.quantity)
    return _record(
        db, company_id=company_id, warehouse_id=warehouse_id, item_id=item_id,
        movement=movement, reference_movement_id=issue_movement_id,
        movement_type="stock_return", currency=currency, quantity=qty,
        unit_cost=unit, total_cost=amount, pool=pool, user_id=user_id,
    )


def valuation_snapshot(db: Session, company_id: str):
    rows = db.scalars(select(InventoryValuationBalance).where(
        InventoryValuationBalance.company_id == company_id,
    ).order_by(InventoryValuationBalance.warehouse_id, InventoryValuationBalance.item_id)).all()
    return [{
        "warehouse_id": row.warehouse_id, "item_id": row.item_id,
        "currency": row.currency, "quantity": str(row.quantity),
        "total_cost": str(row.total_cost), "average_unit_cost": str(row.average_unit_cost),
    } for row in rows]


def adjustment_in_cost(db: Session, *, company_id: str, warehouse_id: str, item_id: str,
                       movement: InventoryMovement, quantity: Decimal,
                       user_id: int, supplied_unit_cost: Decimal | None = None):
    currency = _company_currency(db, company_id)
    pool = _pool(db, company_id, warehouse_id, item_id, currency)
    unit = Decimal(str(supplied_unit_cost)) if supplied_unit_cost is not None else Decimal(str(pool.average_unit_cost))
    if unit < 0:
        raise HTTPException(422, "Adjustment unit cost cannot be negative")
    if unit == 0 and pool.quantity == 0 and supplied_unit_cost is None:
        raise HTTPException(422, "A unit cost is required when adding stock to an item with no existing valuation")
    return receive_cost(
        db, company_id=company_id, warehouse_id=warehouse_id, item_id=item_id,
        movement=movement, quantity=quantity, unit_price=unit,
        purchase_currency=currency, exchange_rate=None, user_id=user_id,
        movement_type=movement.movement_type,
    )
