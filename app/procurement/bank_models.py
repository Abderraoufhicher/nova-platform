"""Company-isolated bank accounts and statement reconciliation."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint,
    Numeric, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class BankAccount(Base):
    __tablename__ = "bank_accounts"
    __table_args__ = (
        UniqueConstraint("company_id", "id", name="uq_bank_account_company_id"),
        UniqueConstraint("company_id", "account_code", name="uq_bank_account_company_code"),
        ForeignKeyConstraint(["company_id", "ledger_account_id"], ["ledger_accounts.company_id", "ledger_accounts.id"], name="fk_bank_account_company_ledger", ondelete="RESTRICT"),
        CheckConstraint("status IN ('active','inactive')", name="ck_bank_account_status"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    account_code: Mapped[str] = mapped_column(String(32), nullable=False)
    bank_name: Mapped[str] = mapped_column(String(120), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_last4: Mapped[str | None] = mapped_column(String(4))
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    ledger_account_id: Mapped[str] = mapped_column(String(36), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class BankStatement(Base):
    __tablename__ = "bank_statements"
    __table_args__ = (
        UniqueConstraint("company_id", "bank_account_id", "statement_number", name="uq_bank_statement_number"),
        UniqueConstraint("company_id", "id", name="uq_bank_statement_company_id"),
        ForeignKeyConstraint(["company_id", "bank_account_id"], ["bank_accounts.company_id", "bank_accounts.id"], name="fk_bank_statement_company_account", ondelete="RESTRICT"),
        CheckConstraint("period_end >= period_start", name="ck_bank_statement_dates"),
        CheckConstraint("opening_balance >= 0 OR opening_balance < 0", name="ck_bank_statement_opening"),
        CheckConstraint("closing_balance >= 0 OR closing_balance < 0", name="ck_bank_statement_closing"),
        CheckConstraint("status IN ('open','reconciled')", name="ck_bank_statement_status"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    bank_account_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    statement_number: Mapped[str] = mapped_column(String(80), nullable=False)
    period_start: Mapped[datetime] = mapped_column(Date, nullable=False)
    period_end: Mapped[datetime] = mapped_column(Date, nullable=False)
    opening_balance: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    closing_balance: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="open")
    reconciled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reconciled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class BankStatementLine(Base):
    __tablename__ = "bank_statement_lines"
    __table_args__ = (
        ForeignKeyConstraint(["company_id", "statement_id"], ["bank_statements.company_id", "bank_statements.id"], name="fk_bank_line_company_statement", ondelete="CASCADE"),
        ForeignKeyConstraint(["company_id", "matched_journal_line_id"], ["ledger_journal_lines.company_id", "ledger_journal_lines.id"], name="fk_bank_line_company_journal_line", ondelete="RESTRICT"),
        UniqueConstraint("company_id", "statement_id", "external_reference", name="uq_bank_line_external_reference"),
        UniqueConstraint("company_id", "matched_journal_line_id", name="uq_bank_line_journal_match"),
        CheckConstraint("direction IN ('inflow','outflow')", name="ck_bank_line_direction"),
        CheckConstraint("amount > 0", name="ck_bank_line_amount_positive"),
        CheckConstraint("status IN ('unmatched','matched')", name="ck_bank_line_status"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    statement_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    transaction_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    external_reference: Mapped[str | None] = mapped_column(String(100))
    direction: Mapped[str] = mapped_column(String(8), nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    matched_journal_line_id: Mapped[str | None] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="unmatched")
    matched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    matched_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
