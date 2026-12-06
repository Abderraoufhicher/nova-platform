"""Moving weighted-average inventory costing services for NOVA."""
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from hashlib import sha256
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.procurement.models import Company
from app.procurement.inventory_models import (
    InventoryValuationBalance, InventoryCostTransaction, InventoryMovement, InventoryBalance,
)
from app.procurement.general_ledger_models import (
    FiscalPeriod, LedgerAccount, JournalEntry, JournalLine,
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


def _ensure_gl_account(db: Session, company_id: str, key: str):
    specs = {
        "inventory": ("1200", "Inventory", "asset", "debit"),
        "cogs": ("5000", "Cost of goods sold", "expense", "debit"),
        "accruals": ("2200", "Goods received not invoiced", "liability", "credit"),
        "equity": ("3000", "Opening inventory clearing", "equity", "credit"),
        "other_income": ("4100", "Inventory count gains", "revenue", "credit"),
        "operating_expenses": ("6000", "Inventory count losses", "expense", "debit"),
    }
    code, name, account_type, normal = specs[key]
    account = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.system_key == key,
    ).with_for_update())
    if account is not None:
        if not account.is_active:
            raise HTTPException(409, f"The {key} general-ledger account is inactive")
        return account
    # Serialize first-time system-account creation across different warehouses.
    db.scalar(select(Company).where(Company.id == company_id).with_for_update())
    account = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.system_key == key,
    ).with_for_update())
    if account is not None:
        if not account.is_active:
            raise HTTPException(409, f"The {key} general-ledger account is inactive")
        return account
    base_code = code
    suffix = 0
    while db.scalar(select(LedgerAccount.id).where(
        LedgerAccount.company_id == company_id, LedgerAccount.code == code,
    )) is not None:
        suffix += 1
        code = f"SYS-{base_code}-{key[:8].upper()}" if suffix == 1 else f"SYS-{base_code}-{key[:5].upper()}-{suffix}"
    account = LedgerAccount(
        company_id=company_id, code=code, name=name,
        account_type=account_type, normal_balance=normal, system_key=key,
    )
    db.add(account)
    db.flush()
    return account


def _create_inventory_draft_journal(db: Session, tx: InventoryCostTransaction,
                                    movement: InventoryMovement, user_id: int,
                                    period_override: FiscalPeriod | None = None):
    # Warehouse-to-warehouse transfers only move the valuation pool; they do not
    # change the company's total inventory asset or profit.
    account_pairs = {
        "receipt": ("inventory", "accruals"),
        "issue": ("cogs", "inventory"),
        "stock_return": ("inventory", "cogs"),
        "opening_balance": ("inventory", "equity"),
        "valuation_seed": ("inventory", "equity"),
        "adjustment_in": ("inventory", "other_income"),
        "adjustment_out": ("operating_expenses", "inventory"),
    }
    pair = account_pairs.get(tx.movement_type)
    if pair is None:
        tx.accounting_status = "not_required"
        return
    amount = Decimal(str(tx.total_cost)).quantize(Q4, rounding=ROUND_HALF_UP)
    if amount <= 0:
        tx.accounting_status = "zero_value"
        return
    entry_date = (movement.created_at.date() if movement.created_at else date.today())
    if period_override is not None:
        period = db.scalar(select(FiscalPeriod).where(
            FiscalPeriod.company_id == tx.company_id,
            FiscalPeriod.id == period_override.id,
            FiscalPeriod.status == "open",
            FiscalPeriod.start_date <= entry_date,
            FiscalPeriod.end_date >= entry_date,
        ).with_for_update())
        if period is None:
            raise HTTPException(409, "The selected open fiscal period does not contain this inventory movement date")
    else:
        period = db.scalar(select(FiscalPeriod).where(
            FiscalPeriod.company_id == tx.company_id,
            FiscalPeriod.status == "open",
            FiscalPeriod.start_date <= entry_date,
            FiscalPeriod.end_date >= entry_date,
        ).order_by(FiscalPeriod.start_date.desc()).with_for_update())
    if period is None:
        tx.accounting_status = "pending_period"
        return
    existing = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == tx.company_id,
        JournalEntry.idempotency_key == f"inventory_cost:{movement.id}",
    ))
    if existing is not None:
        tx.journal_entry_id = existing.id
        tx.accounting_status = "draft_created" if existing.status == "draft" else "posted"
        return
    debit_account = _ensure_gl_account(db, tx.company_id, pair[0])
    credit_account = _ensure_gl_account(db, tx.company_id, pair[1])
    entry_id = str(uuid4())
    request_hash = sha256(
        f"inventory-cost:{movement.id}:{amount}:{pair[0]}:{pair[1]}".encode()
    ).hexdigest()
    entry = JournalEntry(
        id=entry_id, company_id=tx.company_id, period_id=period.id,
        entry_number=f"JE-{entry_date:%Y%m%d}-{entry_id[:8].upper()}",
        entry_date=entry_date,
        description=f"Inventory {tx.movement_type} costing · {movement.id}",
        currency=tx.currency, base_currency=tx.currency, exchange_rate=Decimal("1"),
        status="draft", reference_type="inventory_cost", reference_id=movement.id,
        idempotency_key=f"inventory_cost:{movement.id}", request_hash=request_hash,
        created_by=user_id,
    )
    db.add(entry)
    db.flush()
    db.add_all([
        JournalLine(
            company_id=tx.company_id, entry_id=entry.id, account_id=debit_account.id,
            description=f"Inventory {tx.movement_type}", debit=amount, credit=Decimal("0"),
            base_debit=amount, base_credit=Decimal("0"),
        ),
        JournalLine(
            company_id=tx.company_id, entry_id=entry.id, account_id=credit_account.id,
            description=f"Inventory {tx.movement_type}", debit=Decimal("0"), credit=amount,
            base_debit=Decimal("0"), base_credit=amount,
        ),
    ])
    tx.journal_entry_id = entry.id
    tx.accounting_status = "draft_created"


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
    _create_inventory_draft_journal(db, tx, movement, user_id)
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
    existing_pool = db.scalar(select(InventoryValuationBalance).where(
        InventoryValuationBalance.company_id == company_id,
        InventoryValuationBalance.warehouse_id == warehouse_id,
        InventoryValuationBalance.item_id == item_id,
    ).with_for_update())
    if existing_pool is None and movement_type != "valuation_seed":
        physical_on_hand = Decimal(str(db.scalar(select(
            func.coalesce(func.sum(InventoryBalance.quantity), 0)
        ).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse_id,
            InventoryBalance.item_id == item_id,
        )) or 0))
        unvalued_before = physical_on_hand - qty
        if unvalued_before > 0:
            raise HTTPException(
                409,
                "This warehouse contains legacy stock without a cost basis. Initialize its existing valuation before receiving or adding more stock.",
            )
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
    existing_destination_pool = db.scalar(select(InventoryValuationBalance).where(
        InventoryValuationBalance.company_id == company_id,
        InventoryValuationBalance.warehouse_id == destination_warehouse_id,
        InventoryValuationBalance.item_id == item_id,
    ).with_for_update())
    if existing_destination_pool is None:
        destination_physical = Decimal(str(db.scalar(select(
            func.coalesce(func.sum(InventoryBalance.quantity), 0)
        ).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == destination_warehouse_id,
            InventoryBalance.item_id == item_id,
        )) or 0))
        if destination_physical - Decimal(str(quantity)) > 0:
            raise HTTPException(
                409,
                "The destination warehouse contains legacy stock without a cost basis. Initialize its valuation before transferring more stock into it.",
            )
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
    prior_returns = db.execute(select(
        func.coalesce(func.sum(InventoryCostTransaction.quantity), 0),
        func.coalesce(func.sum(InventoryCostTransaction.total_cost), 0),
    ).where(
        InventoryCostTransaction.company_id == company_id,
        InventoryCostTransaction.reference_movement_id == issue_movement_id,
        InventoryCostTransaction.movement_type == "stock_return",
    )).one()
    already_returned = Decimal(str(prior_returns[0] or 0))
    already_returned_value = Decimal(str(prior_returns[1] or 0))
    if already_returned + qty > Decimal(str(original.quantity)):
        raise HTTPException(409, "Returned quantity exceeds the originally issued quantity")
    remaining_after = Decimal(str(original.quantity)) - already_returned - qty
    remaining_original_value = max(Decimal("0"), Decimal(str(original.total_cost)) - already_returned_value)
    amount = remaining_original_value if remaining_after == 0 else min(
        remaining_original_value,
        _money(qty * Decimal(str(original.unit_cost))),
    )
    unit = _rate(amount / qty)
    currency = _company_currency(db, company_id)
    existing_pool = db.scalar(select(InventoryValuationBalance).where(
        InventoryValuationBalance.company_id == company_id,
        InventoryValuationBalance.warehouse_id == warehouse_id,
        InventoryValuationBalance.item_id == item_id,
    ).with_for_update())
    if existing_pool is None:
        physical_on_hand = Decimal(str(db.scalar(select(
            func.coalesce(func.sum(InventoryBalance.quantity), 0)
        ).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse_id,
            InventoryBalance.item_id == item_id,
        )) or 0))
        if physical_on_hand - qty > 0:
            raise HTTPException(
                409,
                "This warehouse contains legacy stock without a cost basis. Initialize its valuation before recording a stock return.",
            )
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
    pool = db.scalar(select(InventoryValuationBalance).where(
        InventoryValuationBalance.company_id == company_id,
        InventoryValuationBalance.warehouse_id == warehouse_id,
        InventoryValuationBalance.item_id == item_id,
    ).with_for_update())
    unit = Decimal(str(supplied_unit_cost)) if supplied_unit_cost is not None else (
        Decimal(str(pool.average_unit_cost)) if pool is not None else Decimal("0")
    )
    if unit < 0:
        raise HTTPException(422, "Adjustment unit cost cannot be negative")
    if pool is None and supplied_unit_cost is None:
        raise HTTPException(422, "A unit cost is required when adding stock without an existing valuation")
    return receive_cost(
        db, company_id=company_id, warehouse_id=warehouse_id, item_id=item_id,
        movement=movement, quantity=quantity, unit_price=unit,
        purchase_currency=currency, exchange_rate=None, user_id=user_id,
        movement_type=movement.movement_type,
    )
