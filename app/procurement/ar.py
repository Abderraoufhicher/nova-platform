"""Accounts receivable: company-scoped customer, sales invoice and receipt workflows.

Invoices and receipts create balanced GL drafts; finance must review and post them.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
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
from app.procurement.ar_models import ARCustomer, ARInvoice, ARInvoiceLine, ARPayment, ARPaymentAllocation
from app.security import get_current_user

router = APIRouter(prefix="/procurement/companies/{company_id}/receivables", tags=["Accounts Receivable"])
READ_ROLES = ("company_admin", "accounts_manager", "accounts_clerk")
WRITE_ROLES = ("company_admin", "accounts_manager")
Q4 = Decimal("0.0001")
Q8 = Decimal("0.00000001")


def _member(db, company_id, user, write=False):
    member = require_company_access(db, company_id, user, write=False)
    allowed = WRITE_ROLES if write else READ_ROLES
    if member.role not in allowed:
        raise HTTPException(403, "You do not have permission to access accounts receivable")
    return member


def _base_currency(db, company_id):
    company = db.get(Company, company_id)
    currency = str(getattr(company, "currency", "") or "").upper() if company else ""
    if not company:
        raise HTTPException(404, "Company not found")
    if len(currency) != 3 or not currency.isalpha():
        raise HTTPException(409, "Set the company base currency before using receivables")
    return currency


def _system_account(db, company_id, key):
    defaults = {
        "accounts_receivable": ("1100", "Trade receivables", "asset", "debit"),
        "sales": ("4000", "Sales revenue", "revenue", "credit"),
        "tax_payable": ("2100", "Tax payable", "liability", "credit"),
        "bank": ("1010", "Bank accounts", "asset", "debit"),
    }
    code, name, kind, normal = defaults[key]
    row = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id, LedgerAccount.system_key == key
    ))
    if row:
        if not row.is_active or row.account_type != kind or row.normal_balance != normal:
            raise HTTPException(409, f"The {key} ledger mapping is inactive or invalid")
        return row
    conflict = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id, LedgerAccount.code == code
    ))
    if conflict:
        raise HTTPException(409, f"Assign a valid {key} system mapping in the chart of accounts")
    row = LedgerAccount(company_id=company_id, code=code, name=name,
                        account_type=kind, normal_balance=normal, system_key=key)
    db.add(row)
    db.flush()
    return row


def _period(db, company_id, on_date):
    row = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.status == "open",
        FiscalPeriod.start_date <= on_date,
        FiscalPeriod.end_date >= on_date,
    ).with_for_update())
    if not row:
        raise HTTPException(409, "Create or open a fiscal period covering the transaction date")
    return row


def _journal(db, company_id, user_id, on_date, currency, base_currency, rate,
             description, reference_type, reference_id, lines, idempotency_key):
    period = _period(db, company_id, on_date)
    total_debit = sum((x[1] for x in lines), Decimal("0"))
    total_credit = sum((x[2] for x in lines), Decimal("0"))
    if total_debit <= 0 or total_debit != total_credit:
        raise HTTPException(422, "Generated journal is not balanced")
    request_hash = sha256(json.dumps({
        "date": on_date.isoformat(), "currency": currency, "rate": str(rate),
        "description": description, "reference_type": reference_type,
        "reference_id": reference_id,
        "lines": [[a.id, str(d), str(c)] for a, d, c in lines],
    }, sort_keys=True).encode()).hexdigest()
    existing = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.idempotency_key == idempotency_key,
    ))
    if existing:
        if existing.request_hash != request_hash:
            raise HTTPException(409, "Journal idempotency key conflicts with another request")
        return existing
    entry_id = str(uuid4())
    row = JournalEntry(
        id=entry_id, company_id=company_id, period_id=period.id,
        entry_number=f"JE-{on_date:%Y%m%d}-{entry_id[:8].upper()}",
        entry_date=on_date, description=description, currency=currency,
        base_currency=base_currency, exchange_rate=rate, status="draft",
        reference_type=reference_type, reference_id=reference_id,
        idempotency_key=idempotency_key, request_hash=request_hash,
        created_by=user_id,
    )
    db.add(row)
    normalized = []
    base_debit_total = Decimal("0")
    base_credit_total = Decimal("0")
    for account, debit, credit in lines:
        base_debit = (debit * rate).quantize(Q4, rounding=ROUND_HALF_UP)
        base_credit = (credit * rate).quantize(Q4, rounding=ROUND_HALF_UP)
        base_debit_total += base_debit
        base_credit_total += base_credit
        normalized.append([account, debit, credit, base_debit, base_credit])
    delta = base_debit_total - base_credit_total
    if delta:
        if abs(delta) > Q4 * len(normalized):
            raise HTTPException(422, "Base-currency rounding difference exceeds permitted precision")
        if delta < 0:
            target = next((x for x in reversed(normalized) if x[1] > 0), None)
            if target is None:
                raise HTTPException(422, "Unable to balance base-currency debit rounding")
            target[3] += abs(delta)
        else:
            target = next((x for x in reversed(normalized) if x[2] > 0), None)
            if target is None:
                raise HTTPException(422, "Unable to balance base-currency credit rounding")
            target[4] += abs(delta)
    for account, debit, credit, base_debit, base_credit in normalized:
        db.add(JournalLine(
            company_id=company_id, entry_id=entry_id, account_id=account.id,
            description=description[:300], debit=debit, credit=credit,
            base_debit=base_debit, base_credit=base_credit,
        ))
    db.flush()
    return row


def _invoice_out(db, row):
    lines = db.scalars(select(ARInvoiceLine).where(
        ARInvoiceLine.company_id == row.company_id, ARInvoiceLine.invoice_id == row.id
    ).order_by(ARInvoiceLine.id)).all()
    paid = db.scalar(
        select(func.coalesce(func.sum(ARPaymentAllocation.amount), 0))
        .join(ARPayment, ARPayment.id == ARPaymentAllocation.payment_id)
        .where(ARPaymentAllocation.company_id == row.company_id,
               ARPaymentAllocation.invoice_id == row.id,
               ARPayment.status == "posted")
    ) or 0
    outstanding = max(Decimal("0"), Decimal(str(row.total_amount)) - Decimal(str(paid)))
    return {
        "id": row.id, "customer_id": row.customer_id, "invoice_number": row.invoice_number,
        "invoice_date": row.invoice_date, "due_date": row.due_date, "currency": row.currency,
        "exchange_rate": str(row.exchange_rate), "subtotal": str(row.subtotal),
        "tax_amount": str(row.tax_amount), "total_amount": str(row.total_amount),
        "paid_amount": str(paid), "outstanding_amount": str(outstanding),
        "status": row.status, "journal_entry_id": row.journal_entry_id, "notes": row.notes,
        "lines": [{"id": x.id, "description": x.description, "quantity": str(x.quantity),
                   "unit": x.unit, "unit_price": str(x.unit_price),
                   "tax_amount": str(x.tax_amount), "line_total": str(x.line_total)} for x in lines],
    }


class CustomerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    customer_code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=2, max_length=200)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=50)
    billing_address: str | None = Field(default=None, max_length=4000)
    tax_number: str | None = Field(default=None, max_length=80)
    credit_limit: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=4)
    payment_terms_days: int = Field(default=30, ge=0, le=3650)


class CustomerStatus(BaseModel):
    status: str


class InvoiceLineInput(BaseModel):
    description: str = Field(min_length=1, max_length=2000)
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    unit: str = Field(min_length=1, max_length=30)
    unit_price: Decimal = Field(ge=0, max_digits=18, decimal_places=4)
    tax_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=4)


class InvoiceCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    customer_id: str
    invoice_number: str = Field(min_length=1, max_length=60)
    invoice_date: date
    due_date: date | None = None
    currency: str = Field(min_length=3, max_length=3)
    exchange_rate: Decimal = Field(default=Decimal("1"), gt=0, max_digits=18, decimal_places=8)
    notes: str | None = Field(default=None, max_length=4000)
    lines: list[InvoiceLineInput] = Field(min_length=1, max_length=200)


class PaymentAllocationInput(BaseModel):
    invoice_id: str
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=4)


class PaymentCreate(BaseModel):
    payment_reference: str = Field(min_length=1, max_length=80)
    customer_id: str
    payment_date: date
    currency: str = Field(min_length=3, max_length=3)
    exchange_rate: Decimal = Field(default=Decimal("1"), gt=0, max_digits=18, decimal_places=8)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    allocations: list[PaymentAllocationInput] = Field(min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=4000)


@router.get("/customers")
def list_customers(company_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    rows = db.scalars(select(ARCustomer).where(
        ARCustomer.company_id == company_id
    ).order_by(ARCustomer.name)).all()
    return [{"id": x.id, "customer_code": x.customer_code, "name": x.name,
             "email": x.email, "phone": x.phone, "billing_address": x.billing_address,
             "tax_number": x.tax_number, "credit_limit": str(x.credit_limit),
             "payment_terms_days": x.payment_terms_days, "status": x.status} for x in rows]


@router.post("/customers", status_code=201)
def create_customer(company_id: str, payload: CustomerCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    row = ARCustomer(company_id=company_id, customer_code=payload.customer_code.strip().upper(),
                     name=payload.name.strip(), email=payload.email, phone=payload.phone,
                     billing_address=payload.billing_address, tax_number=payload.tax_number,
                     credit_limit=payload.credit_limit, payment_terms_days=payload.payment_terms_days)
    db.add(row)
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Customer code already exists in this company")
    return {"id": row.id, "customer_code": row.customer_code, "name": row.name, "status": row.status}


@router.patch("/customers/{customer_id}/status")
def set_customer_status(company_id: str, customer_id: str, payload: CustomerStatus,
                        user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    if payload.status not in ("active", "inactive"):
        raise HTTPException(422, "Customer status must be active or inactive")
    row = db.scalar(select(ARCustomer).where(
        ARCustomer.company_id == company_id, ARCustomer.id == customer_id
    ).with_for_update())
    if not row:
        raise HTTPException(404, "Customer not found")
    row.status = payload.status
    db.commit()
    return {"id": row.id, "status": row.status}


@router.get("/invoices")
def list_invoices(company_id: str, status: str | None = None,
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    stmt = select(ARInvoice).where(ARInvoice.company_id == company_id)
    if status in ("draft", "pending_post", "posted", "void"):
        stmt = stmt.where(ARInvoice.status == status)
    rows = db.scalars(stmt.order_by(ARInvoice.invoice_date.desc(), ARInvoice.created_at.desc()).limit(500)).all()
    return [_invoice_out(db, x) for x in rows]


@router.post("/invoices", status_code=201)
def create_invoice(company_id: str, payload: InvoiceCreate,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    base = _base_currency(db, company_id)
    customer = db.scalar(select(ARCustomer).where(
        ARCustomer.company_id == company_id, ARCustomer.id == payload.customer_id
    ).with_for_update())
    if not customer or customer.status != "active":
        raise HTTPException(404, "Active customer not found in this company")
    currency = payload.currency.upper()
    if not currency.isalpha():
        raise HTTPException(422, "Currency must be a three-letter ISO code")
    rate = payload.exchange_rate.quantize(Q8, rounding=ROUND_HALF_UP)
    if currency == base and rate != 1:
        raise HTTPException(422, "Exchange rate must equal 1 for the company base currency")
    if payload.due_date and payload.due_date < payload.invoice_date:
        raise HTTPException(422, "Due date cannot precede invoice date")
    normalized = []
    subtotal = Decimal("0")
    tax = Decimal("0")
    total = Decimal("0")
    for line in payload.lines:
        line_subtotal = (line.quantity * line.unit_price).quantize(Q4, rounding=ROUND_HALF_UP)
        line_total = line_subtotal + line.tax_amount
        subtotal += line_subtotal
        tax += line.tax_amount
        total += line_total
        normalized.append((line, line_total))
    row = ARInvoice(
        company_id=company_id, customer_id=customer.id, invoice_number=payload.invoice_number.strip(),
        invoice_date=payload.invoice_date, due_date=payload.due_date or payload.invoice_date + timedelta(days=customer.payment_terms_days),
        currency=currency, exchange_rate=rate, subtotal=subtotal, tax_amount=tax,
        total_amount=total, status="draft", notes=payload.notes, created_by=user.id,
    )
    db.add(row)
    db.flush()
    for line, line_total in normalized:
        db.add(ARInvoiceLine(company_id=company_id, invoice_id=row.id,
            description=line.description.strip(), quantity=line.quantity, unit=line.unit.strip(),
            unit_price=line.unit_price, tax_amount=line.tax_amount, line_total=line_total))
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Invoice number already exists in this company")
    return _invoice_out(db, row)


@router.post("/invoices/{invoice_id}/issue")
def issue_invoice(company_id: str, invoice_id: str,
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    row = db.scalar(select(ARInvoice).where(
        ARInvoice.company_id == company_id, ARInvoice.id == invoice_id
    ).with_for_update())
    if not row:
        raise HTTPException(404, "Invoice not found")
    if row.status == "pending_post":
        return _invoice_out(db, row)
    if row.status != "draft":
        raise HTTPException(409, "Only draft invoices can be issued")
    base = _base_currency(db, company_id)
    rate = Decimal(str(row.exchange_rate))
    ar = _system_account(db, company_id, "accounts_receivable")
    sales = _system_account(db, company_id, "sales")
    tax_account = _system_account(db, company_id, "tax_payable") if Decimal(str(row.tax_amount)) > 0 else None
    lines = [(ar, Decimal(str(row.total_amount)), Decimal("0")),
             (sales, Decimal("0"), Decimal(str(row.subtotal)))]
    if tax_account:
        lines.append((tax_account, Decimal("0"), Decimal(str(row.tax_amount))))
    journal = _journal(db, company_id, user.id, row.invoice_date, row.currency, base, rate,
        f"Sales invoice {row.invoice_number}", "ar_invoice", row.id,
        lines, f"ar-invoice:{row.id}")
    row.journal_entry_id = journal.id
    row.status = "pending_post"
    db.commit()
    db.refresh(row)
    return {"invoice": _invoice_out(db, row), "journal_entry_id": journal.id,
            "journal_status": journal.status, "message": "Invoice journal is a draft. Review and post it in General Ledger."}


@router.get("/payments")
def list_payments(company_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    rows = db.scalars(select(ARPayment).where(
        ARPayment.company_id == company_id
    ).order_by(ARPayment.payment_date.desc(), ARPayment.created_at.desc()).limit(500)).all()
    return [{"id": x.id, "customer_id": x.customer_id, "payment_reference": x.payment_reference,
             "payment_date": x.payment_date, "currency": x.currency, "amount": str(x.amount),
             "status": x.status, "journal_entry_id": x.journal_entry_id} for x in rows]


@router.post("/payments", status_code=201)
def record_payment(company_id: str, payload: PaymentCreate,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user, write=True)
    base = _base_currency(db, company_id)
    customer = db.scalar(select(ARCustomer).where(
        ARCustomer.company_id == company_id, ARCustomer.id == payload.customer_id
    ).with_for_update())
    if not customer:
        raise HTTPException(404, "Customer not found")
    currency = payload.currency.upper()
    if not currency.isalpha():
        raise HTTPException(422, "Currency must be a three-letter ISO code")
    rate = payload.exchange_rate.quantize(Q8, rounding=ROUND_HALF_UP)
    if currency == base and rate != 1:
        raise HTTPException(422, "Exchange rate must equal 1 for the company base currency")
    if len({x.invoice_id for x in payload.allocations}) != len(payload.allocations):
        raise HTTPException(422, "Each invoice can appear only once in a receipt allocation")
    allocated = sum((x.amount for x in payload.allocations), Decimal("0"))
    if allocated != payload.amount:
        raise HTTPException(422, "Allocate the full receipt amount to posted invoices; unapplied receipts are not supported yet")
    row = ARPayment(company_id=company_id, customer_id=customer.id,
        payment_reference=payload.payment_reference.strip(), payment_date=payload.payment_date,
        currency=currency, exchange_rate=rate, amount=payload.amount,
        status="pending_post", notes=payload.notes, created_by=user.id)
    db.add(row)
    db.flush()
    for allocation in payload.allocations:
        invoice = db.scalar(select(ARInvoice).where(
            ARInvoice.company_id == company_id, ARInvoice.id == allocation.invoice_id
        ).with_for_update())
        if not invoice or invoice.customer_id != customer.id or invoice.status != "posted":
            raise HTTPException(409, "Allocations require a posted invoice belonging to this customer")
        if invoice.currency != currency:
            raise HTTPException(422, "Payment and allocated invoices must use the same currency")
        if Decimal(str(invoice.exchange_rate)) != rate:
            raise HTTPException(422, "Payment exchange rate must match the invoice rate until realized FX allocation is implemented")
        already = db.scalar(select(func.coalesce(func.sum(ARPaymentAllocation.amount), 0))
            .join(ARPayment, ARPayment.id == ARPaymentAllocation.payment_id)
            .where(ARPaymentAllocation.company_id == company_id,
                   ARPaymentAllocation.invoice_id == invoice.id,
                   ARPayment.status.in_(("pending_post", "posted")))) or 0
        if Decimal(str(already)) + allocation.amount > Decimal(str(invoice.total_amount)):
            raise HTTPException(409, "Payment allocation exceeds the invoice's remaining amount")
        db.add(ARPaymentAllocation(company_id=company_id, payment_id=row.id,
                                  invoice_id=invoice.id, amount=allocation.amount))
    bank = _system_account(db, company_id, "bank")
    ar = _system_account(db, company_id, "accounts_receivable")
    journal = _journal(db, company_id, user.id, row.payment_date, currency, base, rate,
        f"Customer receipt {row.payment_reference}", "ar_payment", row.id,
        [(bank, payload.amount, Decimal("0")), (ar, Decimal("0"), payload.amount)],
        f"ar-payment:{row.id}")
    row.journal_entry_id = journal.id
    try:
        db.commit()
        db.refresh(row)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Payment reference already exists or payment could not be saved")
    return {"id": row.id, "payment_reference": row.payment_reference, "amount": str(row.amount),
            "currency": row.currency, "status": row.status, "journal_entry_id": journal.id,
            "message": "Receipt and allocations are pending GL review and posting."}


@router.get("/aging")
def receivables_aging(company_id: str, as_of: date | None = None,
                      user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _member(db, company_id, user)
    cutoff = as_of or date.today()
    invoices = db.scalars(select(ARInvoice).where(
        ARInvoice.company_id == company_id, ARInvoice.status == "posted",
        ARInvoice.invoice_date <= cutoff,
    ).order_by(ARInvoice.due_date, ARInvoice.invoice_number)).all()
    buckets = {}
    details = []
    for invoice in invoices:
        paid = db.scalar(select(func.coalesce(func.sum(ARPaymentAllocation.amount), 0))
            .join(ARPayment, ARPayment.id == ARPaymentAllocation.payment_id)
            .where(ARPaymentAllocation.company_id == company_id,
                   ARPaymentAllocation.invoice_id == invoice.id, ARPayment.status == "posted")) or 0
        outstanding = max(Decimal("0"), Decimal(str(invoice.total_amount)) - Decimal(str(paid)))
        if outstanding == 0:
            continue
        days = max(0, (cutoff - invoice.due_date).days)
        bucket = "current" if invoice.due_date >= cutoff else "1_30" if days <= 30 else "31_60" if days <= 60 else "61_90" if days <= 90 else "over_90"
        key = (invoice.currency, bucket)
        buckets[key] = buckets.get(key, Decimal("0")) + outstanding
        customer = db.get(ARCustomer, invoice.customer_id)
        details.append({"invoice_id": invoice.id, "invoice_number": invoice.invoice_number,
            "customer_id": invoice.customer_id, "customer_name": customer.name if customer else None,
            "currency": invoice.currency, "due_date": invoice.due_date,
            "days_overdue": days, "bucket": bucket, "outstanding": str(outstanding)})
    return {"as_of": cutoff, "totals": [{"currency": c, "bucket": b, "amount": str(v)}
        for (c, b), v in sorted(buckets.items())], "invoices": details}


@router.get("/customers/{customer_id}/statement")
def customer_statement(company_id: str, customer_id: str, from_date: date | None = None,
                       to_date: date | None = None, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    _member(db, company_id, user)
    customer = db.scalar(select(ARCustomer).where(
        ARCustomer.company_id == company_id, ARCustomer.id == customer_id))
    if not customer:
        raise HTTPException(404, "Customer not found")
    if from_date and to_date and to_date < from_date:
        raise HTTPException(422, "End date cannot precede start date")
    invoices = db.scalars(select(ARInvoice).where(
        ARInvoice.company_id == company_id, ARInvoice.customer_id == customer_id,
        ARInvoice.status == "posted",
        ARInvoice.invoice_date >= (from_date or date.min),
        ARInvoice.invoice_date <= (to_date or date.max),
    ).order_by(ARInvoice.invoice_date, ARInvoice.invoice_number)).all()
    payments = db.scalars(select(ARPayment).where(
        ARPayment.company_id == company_id, ARPayment.customer_id == customer_id,
        ARPayment.status == "posted",
        ARPayment.payment_date >= (from_date or date.min),
        ARPayment.payment_date <= (to_date or date.max),
    ).order_by(ARPayment.payment_date, ARPayment.payment_reference)).all()
    payment_rows = []
    for payment in payments:
        allocations = db.scalars(select(ARPaymentAllocation).where(
            ARPaymentAllocation.company_id == company_id,
            ARPaymentAllocation.payment_id == payment.id,
        )).all()
        payment_rows.append({
            "id": payment.id, "payment_reference": payment.payment_reference,
            "payment_date": payment.payment_date, "currency": payment.currency,
            "amount": str(payment.amount),
            "allocations": [{"invoice_id": x.invoice_id, "amount": str(x.amount)} for x in allocations],
        })
    return {"customer": {"id": customer.id, "code": customer.customer_code, "name": customer.name},
        "invoices": [_invoice_out(db, x) for x in invoices], "payments": payment_rows}
