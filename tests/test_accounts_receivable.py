from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main  # noqa: F401
from app.db import Base
from app.models import User
from app.procurement.models import Company
from app.procurement.general_ledger_models import FiscalPeriod, JournalEntry, JournalLine
from app.procurement.ar_models import ARCustomer, ARInvoice
from app.procurement import ar, general_ledger


@pytest.fixture
def ar_context(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = Session(engine, expire_on_commit=False)
    user = User(phone="+971500000077", full_name="AR Test", hashed_password="test-password", role="client")
    company = Company(name="AR Test Company", country="AE", currency="AED")
    other_company = Company(name="Other AR Company", country="AE", currency="AED")
    db.add_all([user, company, other_company])
    db.flush()
    today = date.today()
    period = FiscalPeriod(company_id=company.id, name="AR Test Period",
                          start_date=today - timedelta(days=30),
                          end_date=today + timedelta(days=30), status="open")
    db.add(period)
    db.commit()
    monkeypatch.setattr(ar, "require_company_access", lambda *args, **kwargs: SimpleNamespace(role="company_admin"))
    monkeypatch.setattr(general_ledger, "require_company_access", lambda *args, **kwargs: SimpleNamespace(role="company_admin"))
    yield {"db": db, "user": user, "company": company, "other_company": other_company, "period": period}
    db.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_sales_invoice_creates_balanced_draft_then_posts_to_customer_subledger(ar_context):
    ctx = ar_context
    customer = ar.create_customer(
        ctx["company"].id,
        ar.CustomerCreate(customer_code="C-001", name="Customer One"),
        ctx["user"], ctx["db"],
    )
    invoice = ar.create_invoice(
        ctx["company"].id,
        ar.InvoiceCreate(
            customer_id=customer["id"], invoice_number="S-001",
            invoice_date=date.today(), currency="AED", exchange_rate=Decimal("1"),
            lines=[
                ar.InvoiceLineInput(description="Consulting", quantity=Decimal("2"),
                                    unit="hour", unit_price=Decimal("100"),
                                    tax_amount=Decimal("10"))
            ],
        ),
        ctx["user"], ctx["db"],
    )
    assert invoice["total_amount"] == "210.0000"
    issued = ar.issue_invoice(ctx["company"].id, invoice["id"], ctx["user"], ctx["db"])
    assert issued["journal_status"] == "draft"
    source = ctx["db"].get(ARInvoice, invoice["id"])
    assert source.status == "pending_post"

    posted = general_ledger.post_entry(
        ctx["company"].id, issued["journal_entry_id"], ctx["user"], ctx["db"]
    )
    assert posted["status"] == "posted"
    ctx["db"].refresh(source)
    assert source.status == "posted"
    journal = ctx["db"].get(JournalEntry, issued["journal_entry_id"])
    assert journal.reference_type == "ar_invoice"
    journal_lines = ctx["db"].scalars(select(JournalLine).where(JournalLine.entry_id == journal.id)).all()
    assert sum(Decimal(str(x.debit)) for x in journal_lines) == Decimal("210.0000")
    assert sum(Decimal(str(x.credit)) for x in journal_lines) == Decimal("210.0000")
    assert sum(Decimal(str(x.base_debit)) for x in journal_lines) == sum(Decimal(str(x.base_credit)) for x in journal_lines)


def test_customer_and_invoice_are_company_scoped(ar_context):
    ctx = ar_context
    customer = ar.create_customer(
        ctx["company"].id,
        ar.CustomerCreate(customer_code="C-002", name="Scoped Customer"),
        ctx["user"], ctx["db"],
    )
    with pytest.raises(HTTPException) as exc:
        ar.create_invoice(
            ctx["other_company"].id,
            ar.InvoiceCreate(
                customer_id=customer["id"], invoice_number="S-OTHER",
                invoice_date=date.today(), currency="AED",
                lines=[ar.InvoiceLineInput(description="Work", quantity=1, unit="ea", unit_price=5)],
            ),
            ctx["user"], ctx["db"],
        )
    assert exc.value.status_code == 404


def test_customer_receipt_must_fully_allocate_and_match_invoice_currency_rate(ar_context):
    ctx = ar_context
    customer = ar.create_customer(
        ctx["company"].id,
        ar.CustomerCreate(customer_code="C-003", name="Receipt Customer"),
        ctx["user"], ctx["db"],
    )
    with pytest.raises(HTTPException) as exc:
        ar.record_payment(
            ctx["company"].id,
            ar.PaymentCreate(
                payment_reference="RCPT-1", customer_id=customer["id"],
                payment_date=date.today(), currency="AED", amount=Decimal("50"),
                allocations=[ar.PaymentAllocationInput(invoice_id="not-an-invoice", amount=Decimal("40"))],
            ),
            ctx["user"], ctx["db"],
        )
    assert exc.value.status_code == 422
