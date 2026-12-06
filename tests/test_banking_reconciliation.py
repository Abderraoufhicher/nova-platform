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
from app.procurement.general_ledger_models import FiscalPeriod, JournalEntry, JournalLine, LedgerAccount
from app.procurement.bank_models import BankAccount, BankStatement, BankStatementLine
from app.procurement import banking


@pytest.fixture
def bank_context(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = Session(engine, expire_on_commit=False)
    user = User(phone="+971500000088", full_name="Bank Test", hashed_password="test-password", role="client")
    company = Company(name="Bank Test Company", country="AE", currency="AED")
    other = Company(name="Other Bank Company", country="AE", currency="AED")
    db.add_all([user, company, other])
    db.flush()
    today = date.today()
    period = FiscalPeriod(company_id=company.id, name="Bank Test Period",
        start_date=today-timedelta(days=20), end_date=today+timedelta(days=20), status="open")
    bank_gl = LedgerAccount(company_id=company.id,code="1011",name="Test Bank",account_type="asset",normal_balance="debit",system_key=None,is_active=True)
    revenue = LedgerAccount(company_id=company.id,code="4010",name="Test Revenue",account_type="revenue",normal_balance="credit",system_key=None,is_active=True)
    db.add_all([period,bank_gl,revenue]);db.flush()
    entry=JournalEntry(company_id=company.id,period_id=period.id,entry_number="JE-BANK-1",
        entry_date=today,description="Customer deposit",currency="AED",base_currency="AED",
        exchange_rate=Decimal("1"),status="posted",reference_type="manual",reference_id=None,
        idempotency_key=None,request_hash="a"*64,created_by=user.id,posted_by=user.id)
    db.add(entry);db.flush()
    db.add_all([
        JournalLine(company_id=company.id,entry_id=entry.id,account_id=bank_gl.id,description="Deposit",debit=100,credit=0,base_debit=100,base_credit=0),
        JournalLine(company_id=company.id,entry_id=entry.id,account_id=revenue.id,description="Revenue",debit=0,credit=100,base_debit=0,base_credit=100),
    ])
    db.commit()
    monkeypatch.setattr(banking,"require_company_access",lambda *args,**kwargs:SimpleNamespace(role="company_admin"))
    yield {"db":db,"user":user,"company":company,"other":other,"period":period,"bank_gl":bank_gl}
    db.close();Base.metadata.drop_all(engine);engine.dispose()


def test_bank_statement_matches_posted_gl_and_reconciles(bank_context):
    c=bank_context; today=date.today()
    account=banking.create_bank_account(c["company"].id,banking.BankAccountCreate(
        account_code="BANK-01",bank_name="Example Bank",display_name="Operating account",
        account_last4="1234",currency="AED",ledger_account_id=c["bank_gl"].id),c["user"],c["db"])
    statement=banking.create_statement(c["company"].id,banking.BankStatementCreate(
        bank_account_id=account["id"],statement_number="ST-001",period_start=today,
        period_end=today,opening_balance=Decimal("0"),closing_balance=Decimal("100"),
        lines=[banking.StatementLineInput(transaction_date=today,description="Deposit",
            external_reference="EXT-1",direction="inflow",amount=Decimal("100"))]),
        c["user"],c["db"])
    line=statement["lines"][0]
    journal_line=c["db"].scalar(select(JournalLine).where(
        JournalLine.company_id==c["company"].id,JournalLine.account_id==c["bank_gl"].id))
    matched=banking.match_statement_line(c["company"].id,statement["id"],line["id"],
        banking.MatchInput(journal_line_id=journal_line.id),c["user"],c["db"])
    assert matched["status"]=="matched"
    done=banking.reconcile_statement(c["company"].id,statement["id"],c["user"],c["db"])
    assert done["status"]=="reconciled"
    assert done["matched_count"]==1


def test_bank_matching_rejects_amount_mismatch_and_cross_company(bank_context):
    c=bank_context;today=date.today()
    account=banking.create_bank_account(c["company"].id,banking.BankAccountCreate(
        account_code="BANK-02",bank_name="Example Bank",display_name="Payroll account",
        currency="AED",ledger_account_id=c["bank_gl"].id),c["user"],c["db"])
    # A ledger account cannot be assigned to a second active bank account.
    assert account["currency"]=="AED"
    statement=banking.create_statement(c["company"].id,banking.BankStatementCreate(
        bank_account_id=account["id"],statement_number="ST-002",period_start=today,
        period_end=today,opening_balance=Decimal("0"),closing_balance=Decimal("90"),
        lines=[banking.StatementLineInput(transaction_date=today,description="Wrong amount",
            direction="inflow",amount=Decimal("90"))]),c["user"],c["db"])
    journal_line=c["db"].scalar(select(JournalLine).where(
        JournalLine.company_id==c["company"].id,JournalLine.account_id==c["bank_gl"].id))
    with pytest.raises(HTTPException) as exc:
        banking.match_statement_line(c["company"].id,statement["id"],statement["lines"][0]["id"],
            banking.MatchInput(journal_line_id=journal_line.id),c["user"],c["db"])
    assert exc.value.status_code==422
    with pytest.raises(HTTPException) as missing:
        banking.get_statement(c["other"].id,statement["id"],c["user"],c["db"])
    assert missing.value.status_code==404


def test_bank_reconciliation_cannot_close_with_unmatched_transactions(bank_context):
    c=bank_context;today=date.today()
    account=BankAccount(company_id=c["company"].id,account_code="BANK-03",bank_name="Bank",
        display_name="Test account",currency="AED",ledger_account_id=c["bank_gl"].id,status="active")
    c["db"].add(account);c["db"].commit();c["db"].refresh(account)
    statement=BankStatement(company_id=c["company"].id,bank_account_id=account.id,
        statement_number="ST-003",period_start=today,period_end=today,opening_balance=0,
        closing_balance=100,status="open")
    c["db"].add(statement);c["db"].flush()
    c["db"].add(BankStatementLine(company_id=c["company"].id,statement_id=statement.id,
        transaction_date=today,description="Unmatched",direction="inflow",amount=100,status="unmatched"))
    c["db"].commit()
    with pytest.raises(HTTPException) as exc:
        banking.reconcile_statement(c["company"].id,statement.id,c["user"],c["db"])
    assert exc.value.status_code==409
