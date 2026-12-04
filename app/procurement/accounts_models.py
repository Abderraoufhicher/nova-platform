"""Company-scoped accounts invoices with durable database file storage."""

from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, LargeBinary, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class AccountsInvoice(Base):
    __tablename__ = "accounts_invoices"
    __table_args__ = (UniqueConstraint("company_id", "supplier_id", "invoice_number", name="uq_accounts_invoice_company_supplier_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), nullable=False, index=True)
    purchase_order_id: Mapped[str | None] = mapped_column(ForeignKey("procurement_purchase_orders.id"), index=True)
    manual_purchase_order_id: Mapped[str | None] = mapped_column(ForeignKey("procurement_manual_purchase_orders.id"), index=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("procurement_suppliers.id"), nullable=False, index=True)
    invoice_number: Mapped[str] = mapped_column(String(100), nullable=False)
    invoice_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    subtotal: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    tax_amount: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False, default=0)
    total_amount: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending_review", index=True)
    match_status: Mapped[str] = mapped_column(String(30), nullable=False, default="not_matched")
    match_notes: Mapped[str | None] = mapped_column(Text)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(nullable=False)
    file_data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class AccountsInstallment(Base):
    __tablename__ = "accounts_installments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    invoice_id: Mapped[str] = mapped_column(ForeignKey("accounts_invoices.id"), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    due_date: Mapped[date] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="planned")
    external_payment_reference: Mapped[str | None] = mapped_column(String(150))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recorded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class ChequeRequest(Base):
    """Company-scoped cheque request routed from procurement approval to accounts execution."""
    __tablename__ = "accounts_cheque_requests"
    __table_args__ = (
        UniqueConstraint("company_id", "request_number", name="uq_cheque_request_company_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id"), nullable=False, index=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("accounts_invoices.id"), nullable=False, index=True)
    installment_id: Mapped[str | None] = mapped_column(ForeignKey("accounts_installments.id"), index=True)
    request_number: Mapped[str] = mapped_column(String(40), nullable=False)
    supplier_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False)
    invoice_number_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    purchase_order_number_snapshot: Mapped[str | None] = mapped_column(String(80))
    amount: Mapped[float] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="pending_procurement_approval", index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(Text)
    executed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cheque_number: Mapped[str | None] = mapped_column(String(100))
    execution_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class ChequeRequestAttachment(Base):
    """A single company-scoped PDF/image attachment for a cheque request."""
    __tablename__ = "accounts_cheque_request_attachments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    cheque_request_id: Mapped[str] = mapped_column(ForeignKey("accounts_cheque_requests.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_size: Mapped[int] = mapped_column(nullable=False)
    file_data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
