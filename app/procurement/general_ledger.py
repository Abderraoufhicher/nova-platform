"""Company-isolated double-entry general ledger API."""
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.accounts_models import AccountsInvoice, AccountsInstallment
from app.procurement.models import Company
from app.procurement.quotations import require_company_access
from app.procurement.general_ledger_models import (
    FiscalPeriod, JournalEntry, JournalLine, LedgerAccount,
)
from app.security import get_current_user

router = APIRouter(prefix="/procurement/companies/{company_id}/ledger", tags=["General Ledger"])
READ_ROLES = ("company_admin", "accounts_manager", "accounts_clerk")
WRITE_ROLES = ("company_admin", "accounts_manager")
Q4 = Decimal("0.0001")
Q8 = Decimal("0.00000001")

DEFAULT_ACCOUNTS = (
    ("1000", "Cash and cash equivalents", "asset", "debit", "cash"),
    ("1010", "Bank accounts", "asset", "debit", "bank"),
    ("1100", "Trade receivables", "asset", "debit", "accounts_receivable"),
    ("1200", "Inventory", "asset", "debit", "inventory"),
    ("1300", "Prepayments", "asset", "debit", "prepayments"),
    ("1400", "Input VAT recoverable", "asset", "debit", "vat_input"),
    ("2000", "Trade payables", "liability", "credit", "accounts_payable"),
    ("2100", "Tax payable", "liability", "credit", "tax_payable"),
    ("2200", "Accrued expenses", "liability", "credit", "accruals"),
    ("2300", "Payroll payable", "liability", "credit", "payroll_payable"),
    ("2310", "Employee reimbursements payable", "liability", "credit", "employee_reimbursements_payable"),
    ("2320", "Payroll deductions payable", "liability", "credit", "payroll_deductions_payable"),
    ("3000", "Owner equity", "equity", "credit", "equity"),
    ("3100", "Retained earnings", "equity", "credit", "retained_earnings"),
    ("3200", "Opening balance equity", "equity", "credit", "opening_balance_equity"),
    ("4000", "Sales revenue", "revenue", "credit", "sales"),
    ("4100", "Other income", "revenue", "credit", "other_income"),
    ("5000", "Cost of goods sold", "expense", "debit", "cogs"),
    ("5100", "Inventory purchase price variance", "expense", "debit", "purchase_price_variance"),
    ("6000", "Operating expenses", "expense", "debit", "operating_expenses"),
    ("6200", "Salaries and wages", "expense", "debit", "payroll_expense"),
    ("7000", "Foreign exchange gain", "revenue", "credit", "fx_gain"),
    ("7100", "Foreign exchange loss", "expense", "debit", "fx_loss"),
)


def _member(db: Session, company_id: str, user: User, write: bool = False):
    member = require_company_access(db, company_id, user, write=False)
    allowed = WRITE_ROLES if write else READ_ROLES
    if member.role not in allowed:
        raise HTTPException(403, "You do not have permission to access the general ledger")
    return member


def _company(db: Session, company_id: str):
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(404, "Company not found")
    currency = str(getattr(company, "currency", "") or "").upper()
    if len(currency) != 3:
        raise HTTPException(409, "Set a valid three-letter company base currency before using the ledger")
    return company, currency


def _account_out(row: LedgerAccount):
    return {"id": row.id, "code": row.code, "name": row.name,
            "account_type": row.account_type, "normal_balance": row.normal_balance,
            "system_key": row.system_key, "is_active": row.is_active}


def _period_out(row: FiscalPeriod):
    return {"id": row.id, "name": row.name, "start_date": row.start_date,
            "end_date": row.end_date, "status": row.status, "closed_at": row.closed_at}


def _line_out(line: JournalLine, account: LedgerAccount | None = None):
    return {"id": line.id, "account_id": line.account_id,
            "account_code": account.code if account else None,
            "account_name": account.name if account else None,
            "description": line.description, "debit": line.debit, "credit": line.credit,
            "base_debit": line.base_debit, "base_credit": line.base_credit}


def _entry_out(db: Session, row: JournalEntry):
    lines = db.scalars(select(JournalLine).where(
        JournalLine.company_id == row.company_id, JournalLine.entry_id == row.id
    ).order_by(JournalLine.id)).all()
    accounts = {a.id: a for a in db.scalars(select(LedgerAccount).where(
        LedgerAccount.company_id == row.company_id,
        LedgerAccount.id.in_([line.account_id for line in lines] or ["__none__"]),
    )).all()}
    return {
        "id": row.id, "entry_number": row.entry_number, "entry_date": row.entry_date,
        "period_id": row.period_id, "description": row.description, "currency": row.currency,
        "base_currency": row.base_currency, "exchange_rate": row.exchange_rate,
        "status": row.status, "reference_type": row.reference_type,
        "reference_id": row.reference_id, "created_at": row.created_at,
        "posted_at": row.posted_at,
        "lines": [_line_out(line, accounts.get(line.account_id)) for line in lines],
        "total_debit": sum((Decimal(str(x.debit)) for x in lines), Decimal("0")),
        "total_credit": sum((Decimal(str(x.credit)) for x in lines), Decimal("0")),
    }


class AccountCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=2, max_length=160)
    account_type: str
    normal_balance: str
    system_key: str | None = Field(default=None, max_length=40)


class PeriodCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    start_date: date
    end_date: date


class PendingInventoryJournalsPrepare(BaseModel):
    period_id: str = Field(min_length=1, max_length=36)


class JournalLineInput(BaseModel):
    account_id: str
    description: str = Field(min_length=1, max_length=300)
    debit: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=4)
    credit: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=4)


class JournalEntryCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    period_id: str
    entry_date: date
    description: str = Field(min_length=3, max_length=500)
    currency: str = Field(min_length=3, max_length=3)
    exchange_rate: Decimal = Field(default=Decimal("1"), gt=0, max_digits=18, decimal_places=8)
    reference_type: str | None = Field(default=None, max_length=40)
    reference_id: str | None = Field(default=None, max_length=100)
    idempotency_key: str | None = Field(default=None, max_length=120)
    lines: list[JournalLineInput] = Field(min_length=2, max_length=200)

class ReverseEntryInput(BaseModel):
    period_id: str
    entry_date: date
    description: str | None = Field(default=None, max_length=500)


@router.get("/accounts")
def list_accounts(company_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    _company(db, company_id)
    rows = db.scalars(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id
    ).order_by(LedgerAccount.code)).all()
    existing_codes = {row.code for row in rows}
    existing_keys = {row.system_key for row in rows if row.system_key}
    missing = [
        (code, name, kind, normal, key)
        for code, name, kind, normal, key in DEFAULT_ACCOUNTS
        if code not in existing_codes and key not in existing_keys
    ]
    if missing:
        for code, name, kind, normal, key in missing:
            db.add(LedgerAccount(company_id=company_id, code=code, name=name,
                                 account_type=kind, normal_balance=normal, system_key=key))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
        rows = db.scalars(select(LedgerAccount).where(
            LedgerAccount.company_id == company_id
        ).order_by(LedgerAccount.code)).all()
    return [_account_out(row) for row in rows]


@router.post("/accounts", status_code=201)
def create_account(company_id: str, payload: AccountCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    _company(db, company_id)
    kind = payload.account_type.lower().strip()
    normal = payload.normal_balance.lower().strip()
    if kind not in ("asset", "liability", "equity", "revenue", "expense"):
        raise HTTPException(422, "Invalid account type")
    if normal not in ("debit", "credit"):
        raise HTTPException(422, "Invalid normal balance")
    expected = "debit" if kind in ("asset", "expense") else "credit"
    if normal != expected:
        raise HTTPException(422, "Normal balance does not match the account type")
    system_key = payload.system_key.strip().lower() if payload.system_key else None
    allowed_system_keys = {
        "cash", "bank", "accounts_receivable", "inventory", "prepayments",
        "vat_input", "accounts_payable", "tax_payable", "accruals", "equity",
        "retained_earnings", "opening_balance_equity", "sales", "other_income", "cogs",
        "operating_expenses", "purchase_price_variance", "fx_gain", "fx_loss",
        "payroll_payable", "employee_reimbursements_payable", "payroll_deductions_payable", "payroll_expense",
    }
    if system_key and system_key not in allowed_system_keys:
        raise HTTPException(422, "Unsupported system account key")
    if system_key:
        existing_key = db.scalar(select(LedgerAccount).where(
            LedgerAccount.company_id == company_id,
            LedgerAccount.system_key == system_key,
        ))
        if existing_key:
            raise HTTPException(409, "This system account key is already assigned in this company")
    expected_system_type = {
        "cash": "asset", "bank": "asset", "accounts_receivable": "asset",
        "inventory": "asset", "prepayments": "asset", "vat_input": "asset",
        "accounts_payable": "liability", "tax_payable": "liability", "accruals": "liability",
        "payroll_payable": "liability", "employee_reimbursements_payable": "liability", "payroll_deductions_payable": "liability",
        "equity": "equity", "retained_earnings": "equity", "opening_balance_equity": "equity",
        "sales": "revenue", "other_income": "revenue", "fx_gain": "revenue",
        "cogs": "expense", "operating_expenses": "expense",
        "purchase_price_variance": "expense", "fx_loss": "expense", "payroll_expense": "expense",
    }
    if system_key and kind != expected_system_type[system_key]:
        raise HTTPException(422, "This system account key requires a different account type")
    row = LedgerAccount(company_id=company_id, code=payload.code.strip(),
                        name=payload.name.strip(), account_type=kind, normal_balance=normal,
                        system_key=system_key)
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Account code or system mapping already exists in this company")
    return _account_out(row)


@router.get("/periods")
def list_periods(company_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    rows = db.scalars(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id
    ).order_by(FiscalPeriod.start_date.desc())).all()
    return [_period_out(row) for row in rows]


@router.post("/periods", status_code=201)
def create_period(company_id: str, payload: PeriodCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    if payload.end_date < payload.start_date:
        raise HTTPException(422, "Fiscal period end date must not precede its start date")
    company = db.scalar(select(Company).where(Company.id == company_id).with_for_update())
    if company is None:
        raise HTTPException(404, "Company not found")
    overlap = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.start_date <= payload.end_date,
        FiscalPeriod.end_date >= payload.start_date,
    ))
    if overlap:
        raise HTTPException(409, "Fiscal period overlaps an existing period")
    row = FiscalPeriod(company_id=company_id, name=payload.name.strip(),
                       start_date=payload.start_date, end_date=payload.end_date, status="open")
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Fiscal period name already exists")
    return _period_out(row)


@router.post("/periods/{period_id}/close")
def close_period(company_id: str, period_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id, FiscalPeriod.id == period_id
    ).with_for_update())
    if period is None:
        raise HTTPException(404, "Fiscal period not found")
    if period.status == "closed":
        return _period_out(period)
    drafts = db.scalar(select(func.count(JournalEntry.id)).where(
        JournalEntry.company_id == company_id, JournalEntry.period_id == period_id,
        JournalEntry.status == "draft",
    )) or 0
    if drafts:
        raise HTTPException(409, "Post or remove all draft journal entries before closing this period")
    period.status = "closed"
    period.closed_at = datetime.now(timezone.utc)
    period.closed_by = user.id
    db.commit()
    return _period_out(period)


@router.get("/inventory/pending-journals")
def list_pending_inventory_journals(
    company_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _member(db, company_id, user)
    from app.procurement.inventory_models import (
        InventoryCostTransaction, InventoryMovement, InventoryItem, InventoryWarehouse,
    )
    rows = db.execute(select(
        InventoryCostTransaction, InventoryMovement, InventoryItem, InventoryWarehouse
    ).join(
        InventoryMovement, InventoryMovement.id == InventoryCostTransaction.movement_id
    ).join(
        InventoryItem, InventoryItem.id == InventoryCostTransaction.item_id
    ).join(
        InventoryWarehouse, InventoryWarehouse.id == InventoryCostTransaction.warehouse_id
    ).where(
        InventoryCostTransaction.company_id == company_id,
        InventoryMovement.company_id == company_id,
        InventoryItem.company_id == company_id,
        InventoryWarehouse.company_id == company_id,
        InventoryCostTransaction.journal_entry_id.is_(None),
        InventoryCostTransaction.accounting_status == "pending_period",
        InventoryCostTransaction.total_cost > 0,
    ).order_by(InventoryCostTransaction.created_at, InventoryCostTransaction.id).limit(500)).all()
    return [{
        "id": tx.id,
        "movement_id": movement.id,
        "movement_type": tx.movement_type,
        "movement_date": movement.created_at.date() if movement.created_at else None,
        "item_id": item.id,
        "item_name": item.name,
        "sku": item.sku,
        "warehouse_id": warehouse.id,
        "warehouse_name": warehouse.name,
        "quantity": str(tx.quantity),
        "total_cost": str(tx.total_cost),
        "currency": tx.currency,
    } for tx, movement, item, warehouse in rows]


@router.post("/inventory/pending-journals/prepare")
def prepare_pending_inventory_journals(
    company_id: str,
    payload: PendingInventoryJournalsPrepare,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create draft GL journals for previously valued movements awaiting an open period."""
    _member(db, company_id, user, write=True)
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.id == payload.period_id,
    ).with_for_update())
    if period is None or period.status != "open":
        raise HTTPException(409, "Choose an open fiscal period")
    from app.procurement.inventory_models import InventoryCostTransaction, InventoryMovement
    from app.procurement.inventory_costing import _create_inventory_draft_journal

    pending = db.scalars(select(InventoryCostTransaction).where(
        InventoryCostTransaction.company_id == company_id,
        InventoryCostTransaction.journal_entry_id.is_(None),
        InventoryCostTransaction.accounting_status == "pending_period",
        InventoryCostTransaction.total_cost > 0,
    ).order_by(InventoryCostTransaction.created_at, InventoryCostTransaction.id).with_for_update()).all()
    created = []
    outside_period = 0
    for tx in pending:
        movement = db.scalar(select(InventoryMovement).where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.id == tx.movement_id,
        ).with_for_update())
        if movement is None:
            raise HTTPException(409, "A pending inventory cost record has no source movement")
        movement_date = movement.created_at.date() if movement.created_at else date.today()
        if not (period.start_date <= movement_date <= period.end_date):
            outside_period += 1
            continue
        _create_inventory_draft_journal(
            db, tx, movement, user.id, period_override=period
        )
        if tx.journal_entry_id:
            created.append(tx.journal_entry_id)
    db.commit()
    return {
        "created_count": len(created),
        "journal_entry_ids": created,
        "pending_outside_selected_period": outside_period,
        "message": "Pending inventory movements were prepared as draft journals. Review and post each journal separately.",
    }


@router.get("/entries")
def list_entries(company_id: str, status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    stmt = select(JournalEntry).where(JournalEntry.company_id == company_id)
    if status in ("draft", "posted"):
        stmt = stmt.where(JournalEntry.status == status)
    rows = db.scalars(stmt.order_by(JournalEntry.entry_date.desc(), JournalEntry.created_at.desc()).limit(250)).all()
    return [_entry_out(db, row) for row in rows]


@router.post("/entries", status_code=201)
def create_entry(company_id: str, payload: JournalEntryCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    _, base_currency = _company(db, company_id)
    currency = payload.currency.upper()
    if not currency.isalpha():
        raise HTTPException(422, "Currency must be a three-letter ISO code")
    reference_type = (payload.reference_type or "").strip().lower()
    if reference_type in ("supplier_invoice", "supplier_payment", "reversal", "payroll_run", "expense_claim", "opening_balance"):
        raise HTTPException(422, "This journal reference type is reserved for controlled source workflows")
    rate = Decimal(payload.exchange_rate).quantize(Q8, rounding=ROUND_HALF_UP)
    if currency == base_currency and rate != Decimal("1"):
        raise HTTPException(422, "Exchange rate must equal 1 for the company base currency")
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id, FiscalPeriod.id == payload.period_id
    ).with_for_update())
    if period is None:
        raise HTTPException(404, "Fiscal period not found in this company")
    if period.status != "open" or not (period.start_date <= payload.entry_date <= period.end_date):
        raise HTTPException(409, "Journal date must fall inside an open fiscal period")
    account_ids = list(dict.fromkeys(line.account_id for line in payload.lines))
    accounts = db.scalars(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id, LedgerAccount.id.in_(account_ids),
        LedgerAccount.is_active.is_(True),
    )).all()
    account_map = {a.id: a for a in accounts}
    if len(account_map) != len(account_ids):
        raise HTTPException(422, "One or more accounts are inactive or outside this company")
    total_debit = Decimal("0")
    total_credit = Decimal("0")
    normalized = []
    for line in payload.lines:
        debit = Decimal(line.debit).quantize(Q4, rounding=ROUND_HALF_UP)
        credit = Decimal(line.credit).quantize(Q4, rounding=ROUND_HALF_UP)
        if (debit > 0) == (credit > 0):
            raise HTTPException(422, "Each journal line must contain either a debit or a credit, never both")
        total_debit += debit
        total_credit += credit
        normalized.append((line, debit, credit))
    if total_debit <= 0 or total_debit != total_credit:
        raise HTTPException(422, "Journal entry must have equal, non-zero debit and credit totals")
    canonical = payload.model_dump(mode="json")
    request_hash = sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    if payload.idempotency_key:
        existing = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.idempotency_key == payload.idempotency_key,
        ))
        if existing:
            if existing.request_hash != request_hash:
                raise HTTPException(409, "Idempotency key was already used for a different journal entry")
            return _entry_out(db, existing)
    entry_id = str(uuid4())
    row = JournalEntry(
        id=entry_id, company_id=company_id, period_id=period.id,
        entry_number=f"JE-{payload.entry_date:%Y%m%d}-{entry_id[:8].upper()}",
        entry_date=payload.entry_date, description=payload.description,
        currency=currency, base_currency=base_currency, exchange_rate=rate,
        status="draft", reference_type=reference_type or None,
        reference_id=payload.reference_id, idempotency_key=payload.idempotency_key,
        request_hash=request_hash, created_by=user.id,
    )
    db.add(row)
    base_lines = []
    base_debit_total = Decimal("0")
    base_credit_total = Decimal("0")
    for line, debit, credit in normalized:
        base_debit = (debit * rate).quantize(Q4, rounding=ROUND_HALF_UP)
        base_credit = (credit * rate).quantize(Q4, rounding=ROUND_HALF_UP)
        if (debit > 0 and base_debit <= 0) or (credit > 0 and base_credit <= 0):
            raise HTTPException(422, "Journal line is too small to represent in company base currency")
        base_debit_total += base_debit
        base_credit_total += base_credit
        base_lines.append([line, debit, credit, base_debit, base_credit])
    rounding_delta = base_debit_total - base_credit_total
    if rounding_delta:
        if abs(rounding_delta) > Q4 * len(base_lines):
            raise HTTPException(422, "Base-currency rounding difference exceeds the permitted precision")
        if rounding_delta < 0:
            target = next((item for item in reversed(base_lines) if item[1] > 0), None)
            if target is None:
                raise HTTPException(422, "Unable to balance base-currency debit rounding")
            target[3] += abs(rounding_delta)
        else:
            target = next((item for item in reversed(base_lines) if item[2] > 0), None)
            if target is None:
                raise HTTPException(422, "Unable to balance base-currency credit rounding")
            target[4] += abs(rounding_delta)
    for line, debit, credit, base_debit, base_credit in base_lines:
        db.add(JournalLine(
            company_id=company_id, entry_id=entry_id, account_id=line.account_id,
            description=line.description, debit=debit, credit=credit,
            base_debit=base_debit, base_credit=base_credit,
        ))
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Journal entry could not be saved; check the idempotency key and retry")
    return _entry_out(db, row)


@router.post("/entries/{entry_id}/post")
def post_entry(company_id: str, entry_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    row = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id, JournalEntry.id == entry_id
    ).with_for_update())
    if row is None:
        raise HTTPException(404, "Journal entry not found")
    if row.status == "posted":
        return _entry_out(db, row)
    if row.reference_type == "supplier_invoice":
        source_invoice = db.scalar(select(AccountsInvoice).where(
            AccountsInvoice.company_id == company_id,
            AccountsInvoice.id == row.reference_id,
        ).with_for_update())
        if source_invoice is None or source_invoice.status != "approved":
            raise HTTPException(409, "The source supplier invoice is no longer approved")
        from app.procurement.inventory_models import (
            InventoryInvoiceCostSettlement, InventoryCostTransaction,
        )
        settlements = db.scalars(select(InventoryInvoiceCostSettlement).where(
            InventoryInvoiceCostSettlement.company_id == company_id,
            InventoryInvoiceCostSettlement.journal_entry_id == row.id,
            InventoryInvoiceCostSettlement.is_reversed.is_(False),
        ).with_for_update()).all()
        for settlement in settlements:
            if not settlement.receipt_cost_allocations:
                raise HTTPException(409, "This invoice has a legacy GRNI settlement without receipt-level audit details; reconcile it before posting")
            for allocation in settlement.receipt_cost_allocations:
                cost_tx = db.scalar(select(InventoryCostTransaction).where(
                    InventoryCostTransaction.company_id == company_id,
                    InventoryCostTransaction.id == allocation["cost_transaction_id"],
                ))
                if cost_tx is None or not cost_tx.journal_entry_id:
                    raise HTTPException(409, "A received inventory cost journal is missing; do not post this supplier invoice")
                receipt_journal = db.scalar(select(JournalEntry).where(
                    JournalEntry.company_id == company_id,
                    JournalEntry.id == cost_tx.journal_entry_id,
                ))
                if receipt_journal is None or receipt_journal.status != "posted":
                    raise HTTPException(409, "Post the linked inventory receipt journals before posting this supplier invoice")
    elif row.reference_type == "supplier_payment":
        source_installment = db.scalar(select(AccountsInstallment).where(
            AccountsInstallment.id == row.reference_id,
        ).with_for_update())
        if source_installment is None or source_installment.status != "paid":
            raise HTTPException(409, "The source installment is no longer marked as paid")
        source_invoice = db.scalar(select(AccountsInvoice).where(
            AccountsInvoice.company_id == company_id,
            AccountsInvoice.id == source_installment.invoice_id,
        ).with_for_update())
        if source_invoice is None or source_invoice.status != "approved":
            raise HTTPException(409, "The source supplier invoice is no longer approved")
        posted_invoice_journal = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "supplier_invoice",
            JournalEntry.reference_id == source_invoice.id,
            JournalEntry.status == "posted",
        ))
        if posted_invoice_journal is None:
            raise HTTPException(409, "The supplier invoice journal must remain posted before payment posting")
        reversed_invoice = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "reversal",
            JournalEntry.reference_id == posted_invoice_journal.id,
            JournalEntry.status == "posted",
        ))
        if reversed_invoice:
            raise HTTPException(409, "The supplier invoice journal has been reversed")
    elif row.reference_type == "ar_invoice":
        from app.procurement.ar_models import ARInvoice
        source_invoice = db.scalar(select(ARInvoice).where(
            ARInvoice.company_id == company_id, ARInvoice.id == row.reference_id
        ).with_for_update())
        if source_invoice is None or source_invoice.status != "pending_post" or source_invoice.journal_entry_id != row.id:
            raise HTTPException(409, "The source sales invoice is no longer awaiting this journal")
    elif row.reference_type == "ar_payment":
        from app.procurement.ar_models import ARPayment, ARInvoice, ARPaymentAllocation
        source_payment = db.scalar(select(ARPayment).where(
            ARPayment.company_id == company_id, ARPayment.id == row.reference_id
        ).with_for_update())
        if source_payment is None or source_payment.status != "pending_post" or source_payment.journal_entry_id != row.id:
            raise HTTPException(409, "The source customer receipt is no longer awaiting this journal")
        allocations = db.scalars(select(ARPaymentAllocation).where(
            ARPaymentAllocation.company_id == company_id,
            ARPaymentAllocation.payment_id == source_payment.id,
        )).all()
        for allocation in allocations:
            source_invoice = db.scalar(select(ARInvoice).where(
                ARInvoice.company_id == company_id, ARInvoice.id == allocation.invoice_id
            ).with_for_update())
            if source_invoice is None or source_invoice.status != "posted":
                raise HTTPException(409, "A customer receipt can only be posted against posted sales invoices")
    elif row.reference_type == "opening_balance":
        from app.procurement.opening_balance_models import OpeningBalanceBatch
        source = db.scalar(select(OpeningBalanceBatch).where(
            OpeningBalanceBatch.company_id == company_id, OpeningBalanceBatch.id == row.reference_id
        ).with_for_update())
        if source is None or source.status != "pending_post" or source.journal_entry_id != row.id:
            raise HTTPException(409, "The opening balance batch is not approved for this journal")
    elif row.reference_type == "payroll_run":
        from app.procurement.payroll_models import PayrollRun
        source = db.scalar(select(PayrollRun).where(
            PayrollRun.company_id == company_id, PayrollRun.id == row.reference_id
        ).with_for_update())
        if source is None or source.status != "pending_post" or source.journal_entry_id != row.id:
            raise HTTPException(409, "The payroll run is not approved for this journal")
    elif row.reference_type == "expense_claim":
        from app.procurement.payroll_models import ExpenseClaim
        source = db.scalar(select(ExpenseClaim).where(
            ExpenseClaim.company_id == company_id, ExpenseClaim.id == row.reference_id
        ).with_for_update())
        if source is None or source.status != "pending_post" or source.journal_entry_id != row.id:
            raise HTTPException(409, "The expense claim is not approved for this journal")
    elif row.reference_type == "reversal":
        original_for_ar = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.id == row.reference_id,
        ))
        if original_for_ar and original_for_ar.reference_type in ("ar_invoice", "ar_payment"):
            raise HTTPException(409, "Use the Accounts Receivable correction workflow; direct GL reversal would desynchronize the customer subledger")
        original_entry = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.id == row.reference_id,
            JournalEntry.status == "posted",
        ).with_for_update())
        if original_entry is None:
            raise HTTPException(409, "The original journal must remain posted before its reversal can be posted")
        another_reversal = db.scalar(select(JournalEntry.id).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "reversal",
            JournalEntry.reference_id == original_entry.id,
            JournalEntry.status == "posted",
            JournalEntry.id != row.id,
        ))
        if another_reversal:
            raise HTTPException(409, "The original journal already has a posted reversal")
        if original_entry.reference_type == "supplier_invoice":
            payment_entries = db.scalars(select(JournalEntry).where(
                JournalEntry.company_id == company_id,
                JournalEntry.reference_type == "supplier_payment",
                JournalEntry.reference_id.in_(
                    select(AccountsInstallment.id).where(
                        AccountsInstallment.invoice_id == original_entry.reference_id
                    )
                ),
                JournalEntry.status == "posted",
            )).all()
            for payment_entry in payment_entries:
                payment_reversal = db.scalar(select(JournalEntry.id).where(
                    JournalEntry.company_id == company_id,
                    JournalEntry.reference_type == "reversal",
                    JournalEntry.reference_id == payment_entry.id,
                    JournalEntry.status == "posted",
                ))
                if payment_reversal is None:
                    raise HTTPException(409, "Reverse all posted supplier payment journals before reversing the invoice")
            from app.procurement.inventory_models import InventoryInvoiceCostSettlement
            linked_settlements = db.scalars(select(InventoryInvoiceCostSettlement).where(
                InventoryInvoiceCostSettlement.company_id == company_id,
                InventoryInvoiceCostSettlement.journal_entry_id == original_entry.id,
                InventoryInvoiceCostSettlement.is_reversed.is_(False),
            ).with_for_update()).all()
            for settlement in linked_settlements:
                settlement.is_reversed = True
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id, FiscalPeriod.id == row.period_id
    ).with_for_update())
    if period is None or period.status != "open" or not (period.start_date <= row.entry_date <= period.end_date):
        raise HTTPException(409, "The fiscal period is closed or invalid")
    lines = db.scalars(select(JournalLine).where(
        JournalLine.company_id == company_id, JournalLine.entry_id == row.id
    ).with_for_update()).all()
    if len(lines) < 2:
        raise HTTPException(422, "A journal entry requires at least two lines")
    debit = sum((Decimal(str(x.debit)) for x in lines), Decimal("0"))
    credit = sum((Decimal(str(x.credit)) for x in lines), Decimal("0"))
    base_debit = sum((Decimal(str(x.base_debit)) for x in lines), Decimal("0"))
    base_credit = sum((Decimal(str(x.base_credit)) for x in lines), Decimal("0"))
    if debit <= 0 or debit != credit or base_debit != base_credit:
        raise HTTPException(422, "Journal entry is not balanced and cannot be posted")
    active_count = db.scalar(select(func.count(LedgerAccount.id)).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.id.in_([x.account_id for x in lines]),
        LedgerAccount.is_active.is_(True),
    )) or 0
    if active_count != len(set(x.account_id for x in lines)):
        raise HTTPException(409, "A journal account is no longer active")
    row.status = "posted"
    row.posted_by = user.id
    row.posted_at = datetime.now(timezone.utc)
    if row.reference_type == "opening_balance":
        from app.procurement.opening_balance_models import OpeningBalanceBatch
        source = db.scalar(select(OpeningBalanceBatch).where(
            OpeningBalanceBatch.company_id == company_id, OpeningBalanceBatch.id == row.reference_id
        ).with_for_update())
        if source is not None:
            source.status = "posted"
    if row.reference_type == "opening_balance":
        from app.procurement.opening_balance_models import OpeningBalanceBatch
        source = db.scalar(select(OpeningBalanceBatch).where(
            OpeningBalanceBatch.company_id == company_id, OpeningBalanceBatch.id == row.reference_id
        ).with_for_update())
        if source is not None and source.status == "pending_post":
            source.status = "approved"
            source.journal_entry_id = None
    if row.reference_type == "payroll_run":
        from app.procurement.payroll_models import PayrollRun
        source = db.scalar(select(PayrollRun).where(
            PayrollRun.company_id == company_id, PayrollRun.id == row.reference_id
        ).with_for_update())
        if source is not None:
            source.status = "posted"
    elif row.reference_type == "expense_claim":
        from app.procurement.payroll_models import ExpenseClaim
        source = db.scalar(select(ExpenseClaim).where(
            ExpenseClaim.company_id == company_id, ExpenseClaim.id == row.reference_id
        ).with_for_update())
        if source is not None:
            source.status = "posted"
    if row.reference_type == "payroll_run":
        from app.procurement.payroll_models import PayrollRun
        source = db.scalar(select(PayrollRun).where(
            PayrollRun.company_id == company_id, PayrollRun.id == row.reference_id
        ).with_for_update())
        if source is not None and source.status == "pending_post":
            source.status = "approved"
            source.journal_entry_id = None
    elif row.reference_type == "expense_claim":
        from app.procurement.payroll_models import ExpenseClaim
        source = db.scalar(select(ExpenseClaim).where(
            ExpenseClaim.company_id == company_id, ExpenseClaim.id == row.reference_id
        ).with_for_update())
        if source is not None and source.status == "pending_post":
            source.status = "approved"
            source.journal_entry_id = None
    if row.reference_type == "ar_invoice":
        from app.procurement.ar_models import ARInvoice
        source_invoice = db.scalar(select(ARInvoice).where(
            ARInvoice.company_id == company_id, ARInvoice.id == row.reference_id
        ).with_for_update())
        if source_invoice is not None:
            source_invoice.status = "posted"
    elif row.reference_type == "ar_payment":
        from app.procurement.ar_models import ARPayment
        source_payment = db.scalar(select(ARPayment).where(
            ARPayment.company_id == company_id, ARPayment.id == row.reference_id
        ).with_for_update())
        if source_payment is not None:
            source_payment.status = "posted"
    if row.reference_type == "inventory_cost":
        from app.procurement.inventory_models import InventoryCostTransaction
        cost_transaction = db.scalar(select(InventoryCostTransaction).where(
            InventoryCostTransaction.company_id == company_id,
            InventoryCostTransaction.movement_id == row.reference_id,
        ).with_for_update())
        if cost_transaction is not None:
            cost_transaction.accounting_status = "posted"
    db.commit()
    db.refresh(row)
    return _entry_out(db, row)


@router.delete("/entries/{entry_id}", status_code=204)
def delete_draft_entry(company_id: str, entry_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    row = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id, JournalEntry.id == entry_id
    ).with_for_update())
    if row is None:
        raise HTTPException(404, "Journal entry not found")
    if row.status != "draft":
        raise HTTPException(409, "Posted journal entries are immutable; create a reversal instead")
    if row.reference_type == "inventory_cost":
        raise HTTPException(
            409,
            "Inventory valuation journals are linked to the immutable stock-cost ledger. Correct them through an inventory return or stock adjustment.",
        )
    if row.reference_type == "ar_invoice":
        from app.procurement.ar_models import ARInvoice
        source = db.scalar(select(ARInvoice).where(
            ARInvoice.company_id == company_id, ARInvoice.id == row.reference_id
        ).with_for_update())
        if source is not None and source.status == "pending_post":
            source.status = "draft"
            source.journal_entry_id = None
    elif row.reference_type == "ar_payment":
        from app.procurement.ar_models import ARPayment
        source = db.scalar(select(ARPayment).where(
            ARPayment.company_id == company_id, ARPayment.id == row.reference_id
        ).with_for_update())
        if source is not None and source.status == "pending_post":
            source.status = "void"
    if row.reference_type == "supplier_invoice":
        from app.procurement.inventory_models import InventoryInvoiceCostSettlement
        draft_settlements = db.scalars(select(InventoryInvoiceCostSettlement).where(
            InventoryInvoiceCostSettlement.company_id == company_id,
            InventoryInvoiceCostSettlement.journal_entry_id == row.id,
        ).with_for_update()).all()
        # A draft has no posted accounting effect; release its receipt quantities
        # atomically so the same approved invoice can be prepared again.
        for settlement in draft_settlements:
            db.delete(settlement)
    db.query(JournalLine).filter(
        JournalLine.company_id == company_id, JournalLine.entry_id == entry_id
    ).delete(synchronize_session=False)
    db.delete(row)
    db.commit()
    return None


@router.post("/entries/{entry_id}/reverse", status_code=201)
def reverse_entry(company_id: str, entry_id: str, payload: ReverseEntryInput, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    original = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id, JournalEntry.id == entry_id
    ).with_for_update())
    if original is None:
        raise HTTPException(404, "Journal entry not found")
    if original.status != "posted":
        raise HTTPException(409, "Only posted entries can be reversed")
    if original.reference_type in ("ar_invoice", "ar_payment", "payroll_run", "expense_claim", "opening_balance"):
        raise HTTPException(409, "Use the source HR/expense correction workflow; direct GL reversal would desynchronize the subledger")
    if original.reference_type == "year_end_close":
        raise HTTPException(409, "Year-end close journals cannot be reversed directly; use a controlled fiscal-year reopening and correction workflow")
    if original.reference_type in ("ar_invoice", "ar_payment"):
        raise HTTPException(409, "Accounts Receivable corrections and credit notes must use a dedicated subledger workflow; direct reversal is disabled")
    if original.reference_type == "inventory_cost":
        raise HTTPException(
            409,
            "Inventory valuation journals must be corrected through an inventory return or stock adjustment so the physical quantity and cost ledger remain synchronized.",
        )
    if original.reference_type == "supplier_invoice":
        payment_entries = db.scalars(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "supplier_payment",
            JournalEntry.reference_id.in_(
                select(AccountsInstallment.id).where(
                    AccountsInstallment.invoice_id == original.reference_id
                )
            ),
            JournalEntry.status == "posted",
        )).all()
        payment_exists = None
        for payment_entry in payment_entries:
            payment_reversal = db.scalar(select(JournalEntry.id).where(
                JournalEntry.company_id == company_id,
                JournalEntry.reference_type == "reversal",
                JournalEntry.reference_id == payment_entry.id,
                JournalEntry.status == "posted",
            ))
            if payment_reversal is None:
                payment_exists = payment_entry.id
                break
        if payment_exists:
            raise HTTPException(409, "Reverse the supplier payment journals before reversing the invoice journal")
    existing = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "reversal",
        JournalEntry.reference_id == original.id,
    ))
    if existing:
        return _entry_out(db, existing)
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id, FiscalPeriod.id == payload.period_id
    ).with_for_update())
    if period is None or period.status != "open" or not (period.start_date <= payload.entry_date <= period.end_date):
        raise HTTPException(409, "Choose an open fiscal period containing the reversal date")
    original_lines = db.scalars(select(JournalLine).where(
        JournalLine.company_id == company_id, JournalLine.entry_id == original.id
    ).order_by(JournalLine.id)).all()
    reversal_id = str(uuid4())
    description = (payload.description or f"Reversal of {original.entry_number}")[:500]
    request_hash = sha256(f"reversal:{original.id}:{payload.period_id}:{payload.entry_date}".encode()).hexdigest()
    reversal = JournalEntry(
        id=reversal_id, company_id=company_id, period_id=period.id,
        entry_number=f"JE-{payload.entry_date:%Y%m%d}-{reversal_id[:8].upper()}",
        entry_date=payload.entry_date, description=description,
        currency=original.currency, base_currency=original.base_currency,
        exchange_rate=original.exchange_rate, status="draft",
        reference_type="reversal", reference_id=original.id,
        idempotency_key=f"reversal:{original.id}", request_hash=request_hash,
        created_by=user.id,
    )
    db.add(reversal)
    for line in original_lines:
        db.add(JournalLine(
            company_id=company_id, entry_id=reversal_id, account_id=line.account_id,
            description=f"Reversal: {line.description}",
            debit=line.credit, credit=line.debit,
            base_debit=line.base_credit, base_credit=line.base_debit,
        ))
    try:
        db.commit()
        db.refresh(reversal)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "reversal",
            JournalEntry.reference_id == original.id,
        ))
        if existing:
            return _entry_out(db, existing)
        raise HTTPException(409, "Reversal could not be created")
    return _entry_out(db, reversal)


@router.get("/profit-and-loss")
def profit_and_loss(company_id: str, from_date: date, to_date: date, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    if to_date < from_date:
        raise HTTPException(422, "End date must not precede start date")
    rows = db.execute(
        select(LedgerAccount, func.coalesce(func.sum(JournalLine.base_debit), 0),
               func.coalesce(func.sum(JournalLine.base_credit), 0))
        .join(JournalLine, and_(JournalLine.account_id == LedgerAccount.id,
                                JournalLine.company_id == company_id))
        .join(JournalEntry, and_(JournalEntry.id == JournalLine.entry_id,
                                 JournalEntry.company_id == company_id,
                                 JournalEntry.status == "posted"))
        .where(LedgerAccount.company_id == company_id,
               LedgerAccount.account_type.in_(("revenue", "expense")),
               JournalEntry.entry_date >= from_date, JournalEntry.entry_date <= to_date)
        .group_by(LedgerAccount.id).order_by(LedgerAccount.code)
    ).all()
    details = []
    revenue = Decimal("0")
    expenses = Decimal("0")
    for account, debit, credit in rows:
        amount = Decimal(str(credit)) - Decimal(str(debit)) if account.account_type == "revenue" else Decimal(str(debit)) - Decimal(str(credit))
        if account.account_type == "revenue": revenue += amount
        else: expenses += amount
        details.append({"account_id": account.id, "code": account.code, "name": account.name,
                        "account_type": account.account_type, "amount": amount})
    return {"base_currency": _company(db, company_id)[1], "from_date": from_date,
            "to_date": to_date, "revenue": revenue, "expenses": expenses,
            "net_profit": revenue - expenses, "rows": details}


@router.get("/balance-sheet")
def balance_sheet(company_id: str, as_of: date, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    rows = db.execute(
        select(LedgerAccount, func.coalesce(func.sum(JournalLine.base_debit), 0),
               func.coalesce(func.sum(JournalLine.base_credit), 0))
        .join(JournalLine, and_(JournalLine.account_id == LedgerAccount.id,
                                JournalLine.company_id == company_id))
        .join(JournalEntry, and_(JournalEntry.id == JournalLine.entry_id,
                                 JournalEntry.company_id == company_id,
                                 JournalEntry.status == "posted"))
        .where(LedgerAccount.company_id == company_id,
               LedgerAccount.account_type.in_(("asset", "liability", "equity")),
               JournalEntry.entry_date <= as_of)
        .group_by(LedgerAccount.id).order_by(LedgerAccount.code)
    ).all()
    details = []
    totals = {"asset": Decimal("0"), "liability": Decimal("0"), "equity": Decimal("0")}
    for account, debit, credit in rows:
        debit, credit = Decimal(str(debit)), Decimal(str(credit))
        amount = debit - credit if account.account_type == "asset" else credit - debit
        totals[account.account_type] += amount
        details.append({"account_id": account.id, "code": account.code, "name": account.name,
                        "account_type": account.account_type, "balance": amount})
    income_rows = db.execute(
        select(LedgerAccount.account_type,
               func.coalesce(func.sum(JournalLine.base_debit), 0),
               func.coalesce(func.sum(JournalLine.base_credit), 0))
        .join(JournalLine, and_(JournalLine.account_id == LedgerAccount.id,
                                JournalLine.company_id == company_id))
        .join(JournalEntry, and_(JournalEntry.id == JournalLine.entry_id,
                                 JournalEntry.company_id == company_id,
                                 JournalEntry.status == "posted"))
        .where(LedgerAccount.company_id == company_id,
               LedgerAccount.account_type.in_(("revenue", "expense")),
               JournalEntry.entry_date <= as_of)
        .group_by(LedgerAccount.account_type)
    ).all()
    revenue = Decimal("0")
    expenses = Decimal("0")
    for kind, debit, credit in income_rows:
        if kind == "revenue":
            revenue += Decimal(str(credit)) - Decimal(str(debit))
        else:
            expenses += Decimal(str(debit)) - Decimal(str(credit))
    current_earnings = revenue - expenses
    totals["equity"] += current_earnings
    details.append({"account_id": None, "code": None, "name": "Current period earnings",
                    "account_type": "equity", "balance": current_earnings})
    return {"base_currency": _company(db, company_id)[1], "as_of": as_of,
            "assets": totals["asset"], "liabilities": totals["liability"],
            "equity": totals["equity"],
            "liabilities_and_equity": totals["liability"] + totals["equity"],
            "balance_difference": totals["asset"] - totals["liability"] - totals["equity"],
            "rows": details}


@router.get("/trial-balance")
def trial_balance(company_id: str, from_date: date | None = None, to_date: date | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    if from_date and to_date and to_date < from_date:
        raise HTTPException(422, "End date must not precede start date")
    posted_totals = (
        select(
            JournalLine.account_id.label("account_id"),
            func.sum(JournalLine.base_debit).label("debit"),
            func.sum(JournalLine.base_credit).label("credit"),
        )
        .join(JournalEntry, and_(
            JournalEntry.id == JournalLine.entry_id,
            JournalEntry.company_id == company_id,
            JournalEntry.status == "posted",
        ))
        .where(JournalLine.company_id == company_id)
    )
    if from_date:
        posted_totals = posted_totals.where(JournalEntry.entry_date >= from_date)
    if to_date:
        posted_totals = posted_totals.where(JournalEntry.entry_date <= to_date)
    posted_totals = posted_totals.group_by(JournalLine.account_id).subquery()
    stmt = (
        select(
            LedgerAccount,
            func.coalesce(posted_totals.c.debit, 0),
            func.coalesce(posted_totals.c.credit, 0),
        )
        .outerjoin(posted_totals, posted_totals.c.account_id == LedgerAccount.id)
        .where(LedgerAccount.company_id == company_id)
        .order_by(LedgerAccount.code)
    )
    rows = db.execute(stmt).all()
    result = []
    for account, debit, credit in rows:
        debit, credit = Decimal(str(debit)), Decimal(str(credit))
        result.append({"account_id": account.id, "code": account.code, "name": account.name,
                       "account_type": account.account_type, "debit": debit,
                       "credit": credit, "balance": debit - credit})
    return {"base_currency": _company(db, company_id)[1], "rows": result,
            "total_debit": sum((x["debit"] for x in result), Decimal("0")),
            "total_credit": sum((x["credit"] for x in result), Decimal("0"))}


@router.get("/accounts/{account_id}/ledger")
def account_ledger(company_id: str, account_id: str, from_date: date | None = None, to_date: date | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    account = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id, LedgerAccount.id == account_id
    ))
    if account is None:
        raise HTTPException(404, "Ledger account not found")
    stmt = select(JournalLine, JournalEntry).join(
        JournalEntry, and_(JournalEntry.id == JournalLine.entry_id,
                           JournalEntry.company_id == company_id,
                           JournalEntry.status == "posted")
    ).where(JournalLine.company_id == company_id, JournalLine.account_id == account_id)
    if from_date:
        stmt = stmt.where(JournalEntry.entry_date >= from_date)
    if to_date:
        stmt = stmt.where(JournalEntry.entry_date <= to_date)
    rows = db.execute(stmt.order_by(JournalEntry.entry_date, JournalEntry.entry_number)).all()
    running = Decimal("0")
    transactions = []
    for line, entry in rows:
        running += Decimal(str(line.base_debit)) - Decimal(str(line.base_credit))
        transactions.append({"entry_id": entry.id, "entry_number": entry.entry_number,
                             "entry_date": entry.entry_date, "description": entry.description,
                             "line_description": line.description, "debit": line.base_debit,
                             "credit": line.base_credit, "running_balance": running})
    return {"account": _account_out(account), "base_currency": _company(db, company_id)[1],
            "transactions": transactions, "closing_balance": running}


# Controlled financial year setup, year-end close, and tax summary foundations.

class OpeningBalancesInput(BaseModel):
    period_id: str
    entry_date: date
    description: str = Field(default="Opening account balances", min_length=3, max_length=500)
    lines: list[JournalLineInput] = Field(min_length=2, max_length=200)


class YearEndCloseInput(BaseModel):
    start_date: date
    end_date: date
    period_id: str


@router.get("/opening-balances")
def get_opening_balances(company_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    rows = db.scalars(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "opening_balance",
    ).order_by(JournalEntry.entry_date)).all()
    return [_entry_out(db, row) for row in rows]


@router.post("/opening-balances", status_code=201)
def create_opening_balances(company_id: str, payload: OpeningBalancesInput,
                            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Create the single controlled opening trial-balance journal for a company."""
    _member(db, company_id, user, write=True)
    _, base_currency = _company(db, company_id)
    existing = db.scalar(select(JournalEntry.id).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "opening_balance",
    ).with_for_update())
    if existing:
        raise HTTPException(409, "Opening balances have already been initialized for this company")
    later_activity = db.scalar(select(func.count(JournalEntry.id)).where(
        JournalEntry.company_id == company_id,
        JournalEntry.status == "posted",
        JournalEntry.entry_date >= payload.entry_date,
    )) or 0
    if later_activity:
        raise HTTPException(409, "Opening balances must be entered before posting transactions on or after the opening date")
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.id == payload.period_id,
    ).with_for_update())
    if period is None or period.status != "open" or not (period.start_date <= payload.entry_date <= period.end_date):
        raise HTTPException(409, "Choose an open fiscal period containing the opening date")
    account_ids = list(dict.fromkeys(line.account_id for line in payload.lines))
    accounts = db.scalars(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.id.in_(account_ids),
        LedgerAccount.is_active.is_(True),
    ).with_for_update()).all()
    account_map = {a.id: a for a in accounts}
    if len(account_map) != len(account_ids):
        raise HTTPException(422, "Every opening balance account must be active and belong to this company")
    if any(account_map[line.account_id].system_key == "inventory" for line in payload.lines):
        raise HTTPException(422, "Inventory opening values must use the Inventory Opening Balance workflow so stock quantities and valuation stay synchronized")
    journal_payload = JournalEntryCreate(
        period_id=payload.period_id,
        entry_date=payload.entry_date,
        description=payload.description,
        currency=base_currency,
        exchange_rate=Decimal("1"),
        reference_type="opening_balance",
        reference_id=payload.entry_date.isoformat(),
        idempotency_key=f"opening-balance:{company_id}",
        lines=payload.lines,
    )
    return create_entry(company_id, journal_payload, user, db)


@router.post("/year-end/prepare", status_code=201)
def prepare_year_end_close(company_id: str, payload: YearEndCloseInput,
                           user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Prepare, but never auto-post, the P&L closing journal for a fiscal year."""
    _member(db, company_id, user, write=True)
    if payload.end_date < payload.start_date:
        raise HTTPException(422, "Year-end date range is invalid")
    _, base_currency = _company(db, company_id)
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.id == payload.period_id,
    ).with_for_update())
    if period is None or period.status != "open" or not (period.start_date <= payload.end_date <= period.end_date):
        raise HTTPException(409, "Choose an open fiscal period containing the year-end date")
    reference_id = f"{payload.start_date.isoformat()}:{payload.end_date.isoformat()}"
    existing = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "year_end_close",
        JournalEntry.reference_id == reference_id,
    ).with_for_update())
    if existing:
        return _entry_out(db, existing)
    drafts = db.scalar(select(func.count(JournalEntry.id)).where(
        JournalEntry.company_id == company_id,
        JournalEntry.entry_date >= payload.start_date,
        JournalEntry.entry_date <= payload.end_date,
        JournalEntry.status == "draft",
    )) or 0
    if drafts:
        raise HTTPException(409, "Post or remove all draft journals dated in the fiscal year before preparing its close")
    from app.procurement.inventory_models import InventoryCostTransaction, InventoryMovement
    pending_costs = db.scalar(select(func.count(InventoryCostTransaction.id)).join(
        InventoryMovement, and_(
            InventoryMovement.id == InventoryCostTransaction.movement_id,
            InventoryMovement.company_id == company_id,
        )
    ).where(
        InventoryCostTransaction.company_id == company_id,
        InventoryCostTransaction.accounting_status == "pending_period",
        InventoryMovement.created_at >= datetime.combine(payload.start_date, datetime.min.time(), tzinfo=timezone.utc),
        InventoryMovement.created_at < datetime.combine(payload.end_date + __import__("datetime").timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc),
    )) or 0
    if pending_costs:
        raise HTTPException(409, "Prepare and post all pending inventory valuation journals before year-end close")
    totals = db.execute(select(
        LedgerAccount,
        func.coalesce(func.sum(JournalLine.base_debit), 0),
        func.coalesce(func.sum(JournalLine.base_credit), 0),
    ).join(JournalLine, and_(
        JournalLine.company_id == company_id,
        JournalLine.account_id == LedgerAccount.id,
    )).join(JournalEntry, and_(
        JournalEntry.company_id == company_id,
        JournalEntry.id == JournalLine.entry_id,
    )).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.account_type.in_(("revenue", "expense")),
        JournalEntry.company_id == company_id,
        JournalEntry.status == "posted",
        JournalEntry.entry_date >= payload.start_date,
        JournalEntry.entry_date <= payload.end_date,
    ).group_by(LedgerAccount.id).order_by(LedgerAccount.code)).all()
    closing_lines = []
    net_income = Decimal("0")
    for account, debit_value, credit_value in totals:
        debit = Decimal(str(debit_value)).quantize(Q4, rounding=ROUND_HALF_UP)
        credit = Decimal(str(credit_value)).quantize(Q4, rounding=ROUND_HALF_UP)
        net_debit = debit - credit
        if net_debit > 0:
            closing_lines.append((account, Decimal("0"), net_debit))
        elif net_debit < 0:
            closing_lines.append((account, -net_debit, Decimal("0")))
        if account.account_type == "revenue":
            net_income += credit - debit
        else:
            net_income -= debit - credit
    if not closing_lines:
        raise HTTPException(409, "There are no posted revenue or expense balances to close for this date range")
    retained = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.system_key == "retained_earnings",
        LedgerAccount.is_active.is_(True),
    ).with_for_update())
    if retained is None:
        retained = db.scalar(select(LedgerAccount).where(
            LedgerAccount.company_id == company_id,
            LedgerAccount.code == "3100",
        ).with_for_update())
        if retained is not None and (retained.account_type != "equity" or retained.normal_balance != "credit" or not retained.is_active):
            raise HTTPException(409, "Account code 3100 conflicts with the retained earnings mapping")
        if retained is None:
            retained = LedgerAccount(company_id=company_id, code="3100", name="Retained earnings",
                account_type="equity", normal_balance="credit", system_key="retained_earnings", is_active=True)
            db.add(retained)
            db.flush()
        else:
            retained.system_key = "retained_earnings"
    net_income = net_income.quantize(Q4, rounding=ROUND_HALF_UP)
    if net_income > 0:
        closing_lines.append((retained, Decimal("0"), net_income))
    elif net_income < 0:
        closing_lines.append((retained, -net_income, Decimal("0")))
    total_debit = sum((d for _, d, _ in closing_lines), Decimal("0"))
    total_credit = sum((c for _, _, c in closing_lines), Decimal("0"))
    if total_debit <= 0 or total_debit != total_credit:
        raise HTTPException(422, "Year-end closing journal is not balanced; review source account balances")
    entry_id = str(uuid4())
    canonical = {"company_id": company_id, "range": reference_id,
        "lines": [{"account_id": a.id, "debit": str(d), "credit": str(c)} for a, d, c in closing_lines]}
    request_hash = sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    entry = JournalEntry(
        id=entry_id, company_id=company_id, period_id=period.id,
        entry_number=f"YE-{payload.end_date:%Y%m%d}-{entry_id[:8].upper()}",
        entry_date=payload.end_date, description=f"Year-end close {reference_id}",
        currency=base_currency, base_currency=base_currency, exchange_rate=Decimal("1"),
        status="draft", reference_type="year_end_close", reference_id=reference_id,
        idempotency_key=f"year-end-close:{company_id}:{reference_id}",
        request_hash=request_hash, created_by=user.id,
    )
    db.add(entry)
    db.flush()
    for account, debit, credit in closing_lines:
        db.add(JournalLine(company_id=company_id, entry_id=entry.id, account_id=account.id,
            description=f"Year-end close — {account.code} {account.name}"[:300],
            debit=debit, credit=credit, base_debit=debit, base_credit=credit))
    try:
        db.commit()
        db.refresh(entry)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "year_end_close",
            JournalEntry.reference_id == reference_id,
        ))
        if existing:
            return _entry_out(db, existing)
        raise HTTPException(409, "Year-end close journal could not be created")
    return {**_entry_out(db, entry), "net_income": str(net_income),
        "message": "Draft only. Review and post this journal before finalizing the year."}


@router.post("/year-end/finalize")
def finalize_year_end(company_id: str, payload: YearEndCloseInput,
                      user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Close every fiscal period in the supplied year only after its close journal is posted."""
    _member(db, company_id, user, write=True)
    if payload.end_date < payload.start_date:
        raise HTTPException(422, "Year-end date range is invalid")
    reference_id = f"{payload.start_date.isoformat()}:{payload.end_date.isoformat()}"
    close_entry = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "year_end_close",
        JournalEntry.reference_id == reference_id,
    ).with_for_update())
    if close_entry is None or close_entry.status != "posted":
        raise HTTPException(409, "Post the year-end closing journal in the General Ledger before finalizing the year")
    periods = db.scalars(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.start_date >= payload.start_date,
        FiscalPeriod.end_date <= payload.end_date,
    ).order_by(FiscalPeriod.start_date).with_for_update()).all()
    if not periods or periods[0].start_date != payload.start_date or periods[-1].end_date != payload.end_date:
        raise HTTPException(409, "Fiscal periods must fully cover the requested year without partial periods")
    cursor = payload.start_date
    from datetime import timedelta
    for item in periods:
        if item.start_date != cursor:
            raise HTTPException(409, "Fiscal periods contain a gap or overlap; resolve the fiscal calendar before closing")
        cursor = item.end_date + timedelta(days=1)
    if cursor != payload.end_date + timedelta(days=1):
        raise HTTPException(409, "Fiscal periods do not continuously cover the requested year")
    drafts = db.scalar(select(func.count(JournalEntry.id)).where(
        JournalEntry.company_id == company_id,
        JournalEntry.entry_date >= payload.start_date,
        JournalEntry.entry_date <= payload.end_date,
        JournalEntry.status == "draft",
    )) or 0
    if drafts:
        raise HTTPException(409, "All draft journals must be posted or removed before finalizing the year")
    for item in periods:
        if item.status == "open":
            item.status = "closed"
            item.closed_at = datetime.now(timezone.utc)
            item.closed_by = user.id
    db.commit()
    return {"closed_periods": len(periods), "start_date": payload.start_date,
        "end_date": payload.end_date, "year_end_journal_id": close_entry.id,
        "message": "Fiscal periods closed. The year-end closing journal remains part of the posted audit trail."}


@router.get("/tax-summary")
def tax_summary(company_id: str, from_date: date, to_date: date,
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Management summary of posted tax-control accounts; not a statutory tax return."""
    _member(db, company_id, user)
    if to_date < from_date:
        raise HTTPException(422, "End date must not precede start date")
    company, base_currency = _company(db, company_id)
    rows = db.execute(select(
        LedgerAccount.system_key,
        func.coalesce(func.sum(JournalLine.base_debit), 0),
        func.coalesce(func.sum(JournalLine.base_credit), 0),
    ).join(JournalLine, and_(
        JournalLine.company_id == company_id,
        JournalLine.account_id == LedgerAccount.id,
    )).join(JournalEntry, and_(
        JournalEntry.company_id == company_id,
        JournalEntry.id == JournalLine.entry_id,
    )).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.system_key.in_(("tax_payable", "vat_input")),
        JournalEntry.company_id == company_id,
        JournalEntry.status == "posted",
        JournalEntry.entry_date >= from_date,
        JournalEntry.entry_date <= to_date,
    ).group_by(LedgerAccount.system_key)).all()
    totals = {key: (Decimal(str(debit)), Decimal(str(credit))) for key, debit, credit in rows}
    payable_debit, payable_credit = totals.get("tax_payable", (Decimal("0"), Decimal("0")))
    input_debit, input_credit = totals.get("vat_input", (Decimal("0"), Decimal("0")))
    output_tax = (payable_credit - payable_debit).quantize(Q4, rounding=ROUND_HALF_UP)
    recoverable_tax = (input_debit - input_credit).quantize(Q4, rounding=ROUND_HALF_UP)
    return {"country": company.country, "base_currency": base_currency,
        "from_date": from_date, "to_date": to_date,
        "output_tax_payable": str(output_tax), "input_tax_recoverable": str(recoverable_tax),
        "net_tax_position": str(output_tax - recoverable_tax),
        "scope": "Posted general-ledger tax-control accounts only",
        "disclaimer": "Management summary only. Tax codes, jurisdiction-specific rules, filing formats, e-invoicing, and legal compliance are not implemented."}
