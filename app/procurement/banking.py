"""Bank accounts and bank-statement reconciliation against posted GL entries.

The first release supports company-base-currency accounts only. Statement lines are
matched to immutable, posted bank-ledger lines; reconciliation never creates or edits
financial journals.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.models import Company
from app.procurement.quotations import require_company_access
from app.procurement.general_ledger_models import FiscalPeriod, JournalEntry, JournalLine, LedgerAccount
from app.procurement.bank_models import BankAccount, BankStatement, BankStatementLine
from app.security import get_current_user

router = APIRouter(prefix="/procurement/companies/{company_id}/banking", tags=["Banking & Reconciliation"])
READ_ROLES = ("company_admin", "accounts_manager", "accounts_clerk")
WRITE_ROLES = ("company_admin", "accounts_manager")
Q4 = Decimal("0.0001")


def _member(db: Session, company_id: str, user: User, write: bool = False):
    member = require_company_access(db, company_id, user, write=False)
    if member.role not in (WRITE_ROLES if write else READ_ROLES):
        raise HTTPException(403, "You do not have permission to access banking")
    return member


def _base_currency(db: Session, company_id: str):
    company = db.get(Company, company_id)
    if company is None:
        raise HTTPException(404, "Company not found")
    currency = str(getattr(company, "currency", "") or "").upper()
    if len(currency) != 3:
        raise HTTPException(409, "Set a valid company base currency first")
    return currency


class BankAccountCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    account_code: str = Field(min_length=1, max_length=32)
    bank_name: str = Field(min_length=2, max_length=120)
    display_name: str = Field(min_length=2, max_length=120)
    account_last4: str | None = Field(default=None, pattern=r"^\\d{4}$")
    currency: str = Field(min_length=3, max_length=3)
    ledger_account_id: str


class StatementLineInput(BaseModel):
    transaction_date: date
    description: str = Field(min_length=2, max_length=300)
    external_reference: str | None = Field(default=None, max_length=100)
    direction: str
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=4)


class BankStatementCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    bank_account_id: str
    statement_number: str = Field(min_length=1, max_length=80)
    period_start: date
    period_end: date
    opening_balance: Decimal = Field(max_digits=18, decimal_places=4)
    closing_balance: Decimal = Field(max_digits=18, decimal_places=4)
    lines: list[StatementLineInput] = Field(default_factory=list, max_length=2000)


class MatchInput(BaseModel):
    journal_line_id: str


def _account_out(row):
    return {"id":row.id,"account_code":row.account_code,"bank_name":row.bank_name,
            "display_name":row.display_name,"account_last4":row.account_last4,
            "currency":row.currency,"ledger_account_id":row.ledger_account_id,"status":row.status}


def _line_out(row):
    return {"id":row.id,"transaction_date":row.transaction_date,"description":row.description,
            "external_reference":row.external_reference,"direction":row.direction,
            "amount":str(row.amount),"status":row.status,
            "matched_journal_line_id":row.matched_journal_line_id}


def _statement_out(db, row):
    lines = db.scalars(select(BankStatementLine).where(
        BankStatementLine.company_id == row.company_id,
        BankStatementLine.statement_id == row.id,
    ).order_by(BankStatementLine.transaction_date, BankStatementLine.id)).all()
    return {"id":row.id,"bank_account_id":row.bank_account_id,"statement_number":row.statement_number,
            "period_start":row.period_start,"period_end":row.period_end,
            "opening_balance":str(row.opening_balance),"closing_balance":str(row.closing_balance),
            "status":row.status,"reconciled_at":row.reconciled_at,
            "lines":[_line_out(x) for x in lines],
            "matched_count":sum(1 for x in lines if x.status=="matched"),
            "unmatched_count":sum(1 for x in lines if x.status=="unmatched")}


@router.get("/accounts")
def list_bank_accounts(company_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    rows = db.scalars(select(BankAccount).where(
        BankAccount.company_id == company_id
    ).order_by(BankAccount.account_code)).all()
    return [_account_out(x) for x in rows]


@router.post("/accounts", status_code=201)
def create_bank_account(company_id: str, payload: BankAccountCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    base = _base_currency(db, company_id)
    currency = payload.currency.upper()
    if currency != base:
        raise HTTPException(422, "Bank accounts must use the company base currency in this release; foreign-currency bank ledgers are not yet supported")
    ledger = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.id == payload.ledger_account_id,
        LedgerAccount.is_active.is_(True),
    ))
    if ledger is None or ledger.account_type != "asset" or ledger.normal_balance != "debit":
        raise HTTPException(422, "Select an active debit-balance asset account from this company")
    existing = db.scalar(select(BankAccount.id).where(
        BankAccount.company_id == company_id,
        BankAccount.ledger_account_id == payload.ledger_account_id,
        BankAccount.status == "active",
    ))
    if existing:
        raise HTTPException(409, "This general-ledger account is already linked to an active bank account")
    row = BankAccount(company_id=company_id, account_code=payload.account_code.strip(),
        bank_name=payload.bank_name.strip(), display_name=payload.display_name.strip(),
        account_last4=payload.account_last4, currency=currency, ledger_account_id=ledger.id)
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Bank account code already exists in this company")
    return _account_out(row)


@router.get("/statements")
def list_statements(company_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    rows = db.scalars(select(BankStatement).where(
        BankStatement.company_id == company_id
    ).order_by(BankStatement.period_end.desc(), BankStatement.created_at.desc()).limit(200)).all()
    return [_statement_out(db, x) for x in rows]


@router.post("/statements", status_code=201)
def create_statement(company_id: str, payload: BankStatementCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    _base_currency(db, company_id)
    account = db.scalar(select(BankAccount).where(
        BankAccount.company_id == company_id,
        BankAccount.id == payload.bank_account_id,
        BankAccount.status == "active",
    ).with_for_update())
    if account is None:
        raise HTTPException(404, "Active bank account not found in this company")
    if payload.period_end < payload.period_start:
        raise HTTPException(422, "Statement end date must not precede its start date")
    for line in payload.lines:
        if line.direction not in ("inflow", "outflow"):
            raise HTTPException(422, "Each bank statement line direction must be inflow or outflow")
        if not (payload.period_start <= line.transaction_date <= payload.period_end):
            raise HTTPException(422, "Every statement transaction must fall within the statement period")
    row = BankStatement(company_id=company_id, bank_account_id=account.id,
        statement_number=payload.statement_number.strip(), period_start=payload.period_start,
        period_end=payload.period_end, opening_balance=payload.opening_balance.quantize(Q4),
        closing_balance=payload.closing_balance.quantize(Q4), status="open")
    try:
        db.add(row)
        db.flush()
        for item in payload.lines:
            db.add(BankStatementLine(company_id=company_id, statement_id=row.id,
                transaction_date=item.transaction_date, description=item.description.strip(),
                external_reference=item.external_reference.strip() if item.external_reference else None,
                direction=item.direction, amount=item.amount.quantize(Q4), status="unmatched"))
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Statement number or external transaction reference already exists")
    return _statement_out(db, row)


@router.get("/statements/{statement_id}")
def get_statement(company_id: str, statement_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    row = db.scalar(select(BankStatement).where(
        BankStatement.company_id == company_id, BankStatement.id == statement_id
    ))
    if row is None:
        raise HTTPException(404, "Bank statement not found")
    return _statement_out(db, row)


@router.get("/statements/{statement_id}/candidates")
def reconciliation_candidates(company_id: str, statement_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    statement = db.scalar(select(BankStatement).where(
        BankStatement.company_id == company_id, BankStatement.id == statement_id
    ))
    if statement is None:
        raise HTTPException(404, "Bank statement not found")
    account = db.scalar(select(BankAccount).where(
        BankAccount.company_id == company_id, BankAccount.id == statement.bank_account_id
    ))
    rows = db.execute(
        select(JournalLine, JournalEntry).join(JournalEntry,
            (JournalEntry.company_id == JournalLine.company_id) & (JournalEntry.id == JournalLine.entry_id)
        ).where(
            JournalLine.company_id == company_id,
            JournalLine.account_id == account.ledger_account_id,
            JournalEntry.status == "posted",
            JournalEntry.entry_date >= statement.period_start,
            JournalEntry.entry_date <= statement.period_end,
        ).order_by(JournalEntry.entry_date, JournalEntry.entry_number)
    ).all()
    used = set(db.scalars(select(BankStatementLine.matched_journal_line_id).where(
        BankStatementLine.company_id == company_id,
        BankStatementLine.matched_journal_line_id.is_not(None),
    )).all())
    result=[]
    for line, entry in rows:
        if line.id in used:
            continue
        amount = Decimal(str(line.base_debit if Decimal(str(line.base_debit)) > 0 else line.base_credit))
        direction = "inflow" if Decimal(str(line.base_debit)) > 0 else "outflow"
        result.append({"journal_line_id":line.id,"entry_id":entry.id,"entry_number":entry.entry_number,
            "entry_date":entry.entry_date,"description":line.description,
            "direction":direction,"amount":str(amount),"currency":entry.base_currency})
    return result


@router.post("/statements/{statement_id}/lines/{line_id}/match")
def match_statement_line(company_id: str, statement_id: str, line_id: str, payload: MatchInput,
                         user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    statement = db.scalar(select(BankStatement).where(
        BankStatement.company_id == company_id, BankStatement.id == statement_id
    ).with_for_update())
    if statement is None:
        raise HTTPException(404, "Bank statement not found")
    if statement.status != "open":
        raise HTTPException(409, "A reconciled statement is immutable")
    bank_line = db.scalar(select(BankStatementLine).where(
        BankStatementLine.company_id == company_id,
        BankStatementLine.statement_id == statement.id,
        BankStatementLine.id == line_id,
    ).with_for_update())
    if bank_line is None:
        raise HTTPException(404, "Statement transaction not found")
    if bank_line.status == "matched":
        if bank_line.matched_journal_line_id == payload.journal_line_id:
            return _line_out(bank_line)
        raise HTTPException(409, "Statement transaction is already matched")
    account = db.scalar(select(BankAccount).where(
        BankAccount.company_id == company_id, BankAccount.id == statement.bank_account_id
    ))
    pair = db.execute(select(JournalLine, JournalEntry).join(JournalEntry,
        (JournalEntry.company_id == JournalLine.company_id) & (JournalEntry.id == JournalLine.entry_id)
    ).where(
        JournalLine.company_id == company_id,
        JournalLine.id == payload.journal_line_id,
        JournalLine.account_id == account.ledger_account_id,
        JournalEntry.status == "posted",
        JournalEntry.entry_date >= statement.period_start,
        JournalEntry.entry_date <= statement.period_end,
    ).with_for_update()).first()
    if pair is None:
        raise HTTPException(404, "Posted journal line for this bank ledger account and statement period not found")
    journal_line, journal = pair
    existing_match = db.scalar(select(BankStatementLine.id).where(
        BankStatementLine.company_id == company_id,
        BankStatementLine.matched_journal_line_id == journal_line.id,
    ))
    if existing_match:
        raise HTTPException(409, "This posted journal line is already reconciled to another bank transaction")
    debit = Decimal(str(journal_line.base_debit))
    credit = Decimal(str(journal_line.base_credit))
    expected_direction = "inflow" if debit > 0 else "outflow"
    expected_amount = debit if debit > 0 else credit
    if expected_direction != bank_line.direction or expected_amount != Decimal(str(bank_line.amount)):
        raise HTTPException(422, "Bank transaction direction or amount does not exactly match the posted ledger line")
    bank_line.matched_journal_line_id = journal_line.id
    bank_line.status = "matched"
    bank_line.matched_at = datetime.now(timezone.utc)
    bank_line.matched_by = user.id
    db.commit()
    db.refresh(bank_line)
    return _line_out(bank_line)


@router.post("/statements/{statement_id}/reconcile")
def reconcile_statement(company_id: str, statement_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    statement = db.scalar(select(BankStatement).where(
        BankStatement.company_id == company_id, BankStatement.id == statement_id
    ).with_for_update())
    if statement is None:
        raise HTTPException(404, "Bank statement not found")
    if statement.status == "reconciled":
        return _statement_out(db, statement)
    lines = db.scalars(select(BankStatementLine).where(
        BankStatementLine.company_id == company_id,
        BankStatementLine.statement_id == statement.id,
    ).with_for_update()).all()
    unmatched = [x for x in lines if x.status != "matched"]
    if unmatched:
        raise HTTPException(409, f"{len(unmatched)} bank statement transaction(s) remain unmatched")
    calculated = Decimal(str(statement.opening_balance))
    for line in lines:
        amount = Decimal(str(line.amount))
        calculated += amount if line.direction == "inflow" else -amount
    if calculated != Decimal(str(statement.closing_balance)):
        raise HTTPException(409, "Statement opening balance plus transaction lines does not equal its closing balance")
    account = db.scalar(select(BankAccount).where(
        BankAccount.company_id == company_id, BankAccount.id == statement.bank_account_id
    ))
    opening_ledger = db.scalar(select(func.coalesce(func.sum(JournalLine.base_debit - JournalLine.base_credit), 0))
        .select_from(JournalLine).join(JournalEntry,
            (JournalEntry.company_id == JournalLine.company_id) & (JournalEntry.id == JournalLine.entry_id)
        ).where(
            JournalLine.company_id == company_id, JournalLine.account_id == account.ledger_account_id,
            JournalEntry.status == "posted", JournalEntry.entry_date < statement.period_start,
        ))
    closing_ledger = db.scalar(select(func.coalesce(func.sum(JournalLine.base_debit - JournalLine.base_credit), 0))
        .select_from(JournalLine).join(JournalEntry,
            (JournalEntry.company_id == JournalLine.company_id) & (JournalEntry.id == JournalEntry.entry_id)
        ).where(
            JournalLine.company_id == company_id, JournalLine.account_id == account.ledger_account_id,
            JournalEntry.status == "posted", JournalEntry.entry_date <= statement.period_end,
        ))
    if Decimal(str(opening_ledger or 0)).quantize(Q4) != Decimal(str(statement.opening_balance)):
        raise HTTPException(409, "Statement opening balance does not agree with the posted general-ledger opening balance")
    if Decimal(str(closing_ledger or 0)).quantize(Q4) != Decimal(str(statement.closing_balance)):
        raise HTTPException(409, "Statement closing balance does not agree with the posted general-ledger closing balance")
    statement.status = "reconciled"
    statement.reconciled_at = datetime.now(timezone.utc)
    statement.reconciled_by = user.id
    db.commit()
    db.refresh(statement)
    return _statement_out(db, statement)
