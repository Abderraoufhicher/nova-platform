"""Accounts invoice workflow integrated with NOVA company memberships and POs."""

from datetime import date, datetime, timezone
import json
from hashlib import sha256
from decimal import Decimal
from io import BytesIO
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from app.procurement.inventory_models import (
    InventoryReceipt, InventoryReceiptLine,
    ManualInventoryReceipt, ManualInventoryReceiptLine,
    InventoryCostTransaction, InventoryMovement, InventoryInvoiceCostSettlement,
)
from app.procurement.purchase_orders import PurchaseOrderItem
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.accounts_models import (
    AccountsInvoice, AccountsInvoiceLine, AccountsInstallment,
    ChequeRequest, ChequeRequestAttachment,
)
from app.procurement.general_ledger_models import (
    FiscalPeriod, JournalEntry, JournalLine, LedgerAccount,
)
from app.procurement.models import Company
from app.procurement.manual_purchase_orders import ManualPurchaseOrder, ManualPurchaseOrderItem
from app.procurement.models import ProcurementSupplier
from app.procurement.purchase_orders import PurchaseOrder
from app.procurement.quotations import require_company_access
from app.security import get_current_user

router = APIRouter(prefix="/procurement/companies/{company_id}/accounts", tags=["Accounts"])
MAX_FILE_SIZE = 10 * 1024 * 1024
CLERK_ROLES = ("company_admin", "accounts_manager", "accounts_clerk")
MANAGER_ROLES = ("company_admin", "accounts_manager")


def _member(db: Session, company_id: str, user: User, roles=CLERK_ROLES):
    member = require_company_access(db, company_id, user, write=False)
    if member.role not in roles:
        raise HTTPException(403, "You do not have permission to access accounts")
    return member


def _po(db: Session, company_id: str, po_id: str, po_type: str):
    if po_type == "manual":
        po = db.scalar(select(ManualPurchaseOrder).where(
            ManualPurchaseOrder.id == po_id,
            ManualPurchaseOrder.company_id == company_id,
        ).with_for_update())
    elif po_type == "award":
        po = db.scalar(select(PurchaseOrder).where(
            PurchaseOrder.id == po_id,
            PurchaseOrder.company_id == company_id,
        ).with_for_update())
    else:
        raise HTTPException(422, "Purchase order type must be manual or award")
    if po is None:
        raise HTTPException(404, "Purchase order not found in this company")
    if po.status != "issued":
        raise HTTPException(409, "Only issued purchase orders can be linked to supplier invoices")
    return po


def _out(row: AccountsInvoice):
    return {
        "id": row.id, "company_id": row.company_id,
        "purchase_order_id": row.purchase_order_id,
        "manual_purchase_order_id": row.manual_purchase_order_id,
        "supplier_id": row.supplier_id, "invoice_number": row.invoice_number,
        "invoice_date": row.invoice_date, "currency": row.currency,
        "subtotal": row.subtotal, "tax_amount": row.tax_amount,
        "total_amount": row.total_amount, "status": row.status,
        "match_status": row.match_status, "match_notes": row.match_notes,
        "original_filename": row.original_filename, "content_type": row.content_type,
        "file_size": row.file_size, "uploaded_by": row.uploaded_by,
        "reviewed_by": row.reviewed_by, "reviewed_at": row.reviewed_at,
        "review_note": row.review_note, "created_at": row.created_at,
    }


def _refresh_invoice_line_match(
    db: Session,
    row: AccountsInvoice,
    po,
    invoice_lines: list[AccountsInvoiceLine],
) -> None:
    tolerance = Decimal("0.01")
    subtotal = sum((Decimal(str(line.line_subtotal)) for line in invoice_lines), Decimal("0"))
    tax = sum((Decimal(str(line.tax_amount)) for line in invoice_lines), Decimal("0"))
    total = sum((Decimal(str(line.line_total)) for line in invoice_lines), Decimal("0"))
    if (
        abs(subtotal - Decimal(str(row.subtotal))) > tolerance
        or abs(tax - Decimal(str(row.tax_amount))) > tolerance
        or abs(total - Decimal(str(row.total_amount))) > tolerance
    ):
        row.match_status = "exception"
        row.match_notes = "Invoice line subtotal, tax or total does not reconcile with the invoice header"
        return

    awaiting = []
    for line in invoice_lines:
        expected_subtotal = Decimal(str(line.quantity)) * Decimal(str(line.unit_price))
        if abs(expected_subtotal - Decimal(str(line.line_subtotal))) > tolerance:
            row.match_status = "exception"
            row.match_notes = f"Invoice line calculation is inconsistent for {line.description}"
            return
        if abs(
            Decimal(str(line.line_subtotal)) + Decimal(str(line.tax_amount))
            - Decimal(str(line.line_total))
        ) > tolerance:
            row.match_status = "exception"
            row.match_notes = f"Invoice line total is inconsistent for {line.description}"
            return

        if row.purchase_order_id:
            if not line.purchase_order_item_id or line.manual_purchase_order_item_id:
                row.match_status = "exception"
                row.match_notes = "Invoice line references the wrong purchase order type"
                return
            po_line = db.scalar(select(PurchaseOrderItem).where(
                PurchaseOrderItem.id == line.purchase_order_item_id,
                PurchaseOrderItem.purchase_order_id == row.purchase_order_id,
            ))
            if po_line is None:
                row.match_status = "exception"
                row.match_notes = "Invoice line references a PO line outside the linked purchase order"
                return
            billed_qty = db.scalar(
                select(func.coalesce(func.sum(AccountsInvoiceLine.quantity), 0))
                .join(AccountsInvoice, AccountsInvoice.id == AccountsInvoiceLine.invoice_id)
                .where(
                    AccountsInvoiceLine.company_id == row.company_id,
                    AccountsInvoiceLine.purchase_order_item_id == po_line.id,
                    AccountsInvoice.status != "rejected",
                    AccountsInvoice.purchase_order_id == row.purchase_order_id,
                )
            )
            received_qty = db.scalar(
                select(func.coalesce(func.sum(InventoryReceiptLine.quantity), 0))
                .join(InventoryReceipt, InventoryReceipt.id == InventoryReceiptLine.receipt_id)
                .where(
                    InventoryReceipt.company_id == row.company_id,
                    InventoryReceipt.purchase_order_id == row.purchase_order_id,
                    InventoryReceipt.status == "posted",
                    InventoryReceiptLine.purchase_order_item_id == po_line.id,
                )
            )
        else:
            if not line.manual_purchase_order_item_id or line.purchase_order_item_id:
                row.match_status = "exception"
                row.match_notes = "Invoice line references the wrong purchase order type"
                return
            po_line = db.scalar(select(ManualPurchaseOrderItem).where(
                ManualPurchaseOrderItem.id == line.manual_purchase_order_item_id,
                ManualPurchaseOrderItem.purchase_order_id == row.manual_purchase_order_id,
                ManualPurchaseOrderItem.company_id == row.company_id,
            ))
            if po_line is None:
                row.match_status = "exception"
                row.match_notes = "Invoice line references a manual PO line outside the linked purchase order"
                return
            billed_qty = db.scalar(
                select(func.coalesce(func.sum(AccountsInvoiceLine.quantity), 0))
                .join(AccountsInvoice, AccountsInvoice.id == AccountsInvoiceLine.invoice_id)
                .where(
                    AccountsInvoiceLine.company_id == row.company_id,
                    AccountsInvoiceLine.manual_purchase_order_item_id == po_line.id,
                    AccountsInvoice.status != "rejected",
                    AccountsInvoice.manual_purchase_order_id == row.manual_purchase_order_id,
                )
            )
            received_qty = db.scalar(
                select(func.coalesce(func.sum(ManualInventoryReceiptLine.quantity), 0))
                .join(
                    ManualInventoryReceipt,
                    ManualInventoryReceipt.id == ManualInventoryReceiptLine.receipt_id,
                )
                .where(
                    ManualInventoryReceipt.company_id == row.company_id,
                    ManualInventoryReceipt.purchase_order_id == row.manual_purchase_order_id,
                    ManualInventoryReceipt.status == "posted",
                    ManualInventoryReceiptLine.purchase_order_item_id == po_line.id,
                )
            )

        if line.unit.strip().casefold() != po_line.unit.strip().casefold():
            row.match_status = "exception"
            row.match_notes = f"Invoice unit differs from PO unit for {line.description}"
            return
        po_subtotal = Decimal(str(getattr(po, "subtotal", 0) or 0))
        po_discount = Decimal(str(getattr(po, "discount_amount", 0) or 0))
        net_po_subtotal = po_subtotal - po_discount
        if po_subtotal <= 0 or net_po_subtotal <= 0:
            row.match_status = "exception"
            row.match_notes = "Purchase order has an invalid taxable subtotal or discount"
            return
        discount_factor = net_po_subtotal / po_subtotal
        expected_unit_price = Decimal(str(po_line.unit_price)) * discount_factor
        if abs(Decimal(str(line.unit_price)) - expected_unit_price) > tolerance:
            row.match_status = "exception"
            row.match_notes = (
                f"Invoice net unit price differs from the discounted PO price for {line.description}"
            )
            return
        expected_tax = (
            Decimal(str(row.subtotal))
            * Decimal(str(getattr(po, "tax_amount", 0) or 0))
            / net_po_subtotal
        )
        if abs(expected_tax - Decimal(str(row.tax_amount))) > Decimal("0.02"):
            row.match_status = "exception"
            row.match_notes = (
                f"Invoice tax variance exceeds 0.02 against the PO tax rate "
                f"(expected {expected_tax.quantize(Decimal('0.0001'))}, "
                f"received {row.tax_amount})"
            )
            return
        billed_qty = Decimal(str(billed_qty or 0))
        received_qty = Decimal(str(received_qty or 0))
        ordered_qty = Decimal(str(po_line.quantity))
        if billed_qty > ordered_qty:
            row.match_status = "exception"
            row.match_notes = f"Cumulative invoiced quantity exceeds ordered quantity for {line.description}"
            return
        if billed_qty > received_qty:
            awaiting.append(
                f"{line.description}: invoiced {billed_qty} {po_line.unit}, received {received_qty} {po_line.unit}"
            )

    if awaiting:
        row.match_status = "awaiting_receipt"
        row.match_notes = "Waiting for sufficient posted receipts: " + "; ".join(awaiting[:5])
    else:
        row.match_status = "matched"
        row.match_notes = (
            f"Three-way match passed for {len(invoice_lines)} invoice lines: "
            "PO quantity and unit price, posted receipt quantities, invoice subtotal and tax"
        )


def _refresh_match(db: Session, row: AccountsInvoice) -> None:
    """Reconcile supplier, PO, cumulative billing and (for award POs) posted GRNs."""
    if row.purchase_order_id:
        po = db.scalar(select(PurchaseOrder).where(
            PurchaseOrder.id == row.purchase_order_id,
            PurchaseOrder.company_id == row.company_id,
        ))
    elif row.manual_purchase_order_id:
        po = db.scalar(select(ManualPurchaseOrder).where(
            ManualPurchaseOrder.id == row.manual_purchase_order_id,
            ManualPurchaseOrder.company_id == row.company_id,
        ))
    else:
        row.match_status = "exception"
        row.match_notes = "Invoice is not linked to a purchase order"
        return

    if po is None or po.supplier_id != row.supplier_id:
        row.match_status = "exception"
        row.match_notes = "Purchase order or supplier relationship is invalid"
        return
    if po.currency != row.currency:
        row.match_status = "exception"
        row.match_notes = "Invoice currency differs from purchase order currency"
        return
    if Decimal(str(row.subtotal)) + Decimal(str(row.tax_amount)) != Decimal(str(row.total_amount)):
        row.match_status = "exception"
        row.match_notes = "Invoice subtotal plus tax does not equal invoice total"
        return

    po_filter = (
        AccountsInvoice.purchase_order_id == row.purchase_order_id
        if row.purchase_order_id
        else AccountsInvoice.manual_purchase_order_id == row.manual_purchase_order_id
    )
    billed_total = db.scalar(select(func.coalesce(func.sum(AccountsInvoice.total_amount), 0)).where(
        AccountsInvoice.company_id == row.company_id,
        po_filter,
        AccountsInvoice.status != "rejected",
    ))
    if Decimal(str(billed_total or 0)) > Decimal(str(po.total_amount)):
        row.match_status = "exception"
        row.match_notes = "Cumulative supplier invoices exceed the purchase order total"
        return

    invoice_lines = db.scalars(select(AccountsInvoiceLine).where(
        AccountsInvoiceLine.company_id == row.company_id,
        AccountsInvoiceLine.invoice_id == row.id,
    )).all()
    if invoice_lines:
        _refresh_invoice_line_match(db, row, po, invoice_lines)
        return

    # Without invoice line details we cannot prove line-level quantities,
    # units, unit prices, or three-way PO/GRN matching. Keep this as an
    # explicit manager-review exception rather than silently marking it matched.
    row.match_status = "po_only"
    row.match_notes = (
        "Supplier, purchase order, currency and cumulative invoice total were checked, "
        "but invoice line details are missing. Line-level quantity, unit-price and "
        "goods-receipt matching could not be established. A manager review note is "
        "required before approval."
    )


class InvoiceReview(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class InvoiceLineInput(BaseModel):
    purchase_order_item_id: str | None = Field(default=None, max_length=36)
    manual_purchase_order_item_id: str | None = Field(default=None, max_length=36)
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    unit: str = Field(min_length=1, max_length=30)
    unit_price: Decimal = Field(ge=0, max_digits=18, decimal_places=4)
    tax_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=4)


class InvoiceLinesCreate(BaseModel):
    lines: list[InvoiceLineInput] = Field(min_length=1, max_length=200)

class InvoiceLedgerAllocation(BaseModel):
    invoice_line_id: str | None = Field(default=None, max_length=36)
    account_id: str = Field(min_length=1, max_length=36)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=4)


class InvoiceLedgerPosting(BaseModel):
    period_id: str = Field(min_length=1, max_length=36)
    payable_account_id: str = Field(min_length=1, max_length=36)
    tax_account_id: str | None = Field(default=None, max_length=36)
    exchange_rate: Decimal = Field(default=Decimal("1"), gt=0, max_digits=18, decimal_places=8)
    allocations: list[InvoiceLedgerAllocation] = Field(min_length=1, max_length=200)


class InstallmentLedgerPosting(BaseModel):
    period_id: str = Field(min_length=1, max_length=36)
    payable_account_id: str = Field(min_length=1, max_length=36)
    cash_account_id: str = Field(min_length=1, max_length=36)
    exchange_rate: Decimal = Field(default=Decimal("1"), gt=0, max_digits=18, decimal_places=8)



def _inventory_receipt_cost_for_po_line(
    db: Session, company_id: str, po_line_id: str, manual: bool,
):
    if manual:
        line_model, receipt_model, movement_link = (
            ManualInventoryReceiptLine, ManualInventoryReceipt, InventoryMovement.source_receipt_line_id
        )
    else:
        line_model, receipt_model, movement_link = (
            InventoryReceiptLine, InventoryReceipt, InventoryMovement.receipt_line_id
        )
    receipt_lines = select(line_model.id).join(
        receipt_model, receipt_model.id == line_model.receipt_id
    ).where(
        receipt_model.company_id == company_id,
        receipt_model.status == "posted",
        line_model.purchase_order_item_id == po_line_id,
    )
    received_quantity = Decimal(str(db.scalar(select(
        func.coalesce(func.sum(line_model.quantity), 0)
    ).join(receipt_model, receipt_model.id == line_model.receipt_id).where(
        receipt_model.company_id == company_id,
        receipt_model.status == "posted",
        line_model.purchase_order_item_id == po_line_id,
    )) or 0))
    if received_quantity <= 0:
        return None
    rows = db.execute(select(InventoryCostTransaction, InventoryMovement).join(
        InventoryMovement, InventoryMovement.id == InventoryCostTransaction.movement_id
    ).where(
        InventoryCostTransaction.company_id == company_id,
        InventoryCostTransaction.movement_type == "receipt",
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "receipt",
        movement_link.in_(receipt_lines),
    ).order_by(InventoryCostTransaction.created_at, InventoryCostTransaction.id)).all()
    cost_quantity = sum((Decimal(str(tx.quantity)) for tx, _ in rows), Decimal("0"))
    if cost_quantity != received_quantity:
        raise HTTPException(
            409,
            "A posted goods receipt has no complete inventory cost record. Reconcile or initialize the legacy receipt valuation before preparing this supplier invoice.",
        )
    for tx, _movement in rows:
        if Decimal(str(tx.total_cost)) <= 0:
            continue
        if not tx.journal_entry_id:
            raise HTTPException(
                409,
                "A received inventory cost is waiting for its fiscal-period journal. Prepare the pending inventory journal before posting this supplier invoice.",
            )
        receipt_journal = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.id == tx.journal_entry_id,
        ))
        if receipt_journal is None:
            raise HTTPException(409, "A receipt valuation journal is missing; GRNI cannot be cleared safely")
        reversed_journal = db.scalar(select(JournalEntry.id).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "reversal",
            JournalEntry.reference_id == receipt_journal.id,
            JournalEntry.status == "posted",
        ))
        if reversed_journal:
            raise HTTPException(409, "A receipt valuation journal was reversed; reconcile inventory accounting before clearing GRNI")
    item_ids = {tx.item_id for tx, _ in rows}
    if len(item_ids) != 1:
        raise HTTPException(409, "One purchase-order line maps to inconsistent inventory items")
    return {
        "quantity": received_quantity,
        "item_id": next(iter(item_ids)),
        "transactions": [{
            "id": tx.id,
            "quantity": Decimal(str(tx.quantity)),
            "total_cost": Decimal(str(tx.total_cost)),
        } for tx, _ in rows],
    }


def _ensure_inventory_account(db: Session, company_id: str, system_key: str):
    specs = {
        "accruals": ("2200", "Goods received not invoiced", "liability", "credit"),
        "purchase_price_variance": ("5100", "Inventory purchase price variance", "expense", "debit"),
    }
    code, name, account_type, normal = specs[system_key]
    row = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.system_key == system_key,
    ).with_for_update())
    if row:
        if not row.is_active:
            raise HTTPException(409, f"The {system_key} account is inactive")
        return row
    company = db.scalar(select(Company).where(Company.id == company_id).with_for_update())
    row = db.scalar(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.system_key == system_key,
    ).with_for_update())
    if row:
        if not row.is_active:
            raise HTTPException(409, f"The {system_key} account is inactive")
        return row
    base_code = code
    suffix = 0
    while db.scalar(select(LedgerAccount.id).where(
        LedgerAccount.company_id == company_id, LedgerAccount.code == code,
    )) is not None:
        suffix += 1
        code = f"SYS-{base_code}-{system_key[:8].upper()}" if suffix == 1 else f"SYS-{base_code}-{suffix}"
    row = LedgerAccount(
        company_id=company_id, code=code, name=name,
        account_type=account_type, normal_balance=normal, system_key=system_key,
    )
    db.add(row)
    db.flush()
    return row


def _invoice_line_out(row: AccountsInvoiceLine):
    return {
        "id": row.id,
        "invoice_id": row.invoice_id,
        "purchase_order_item_id": row.purchase_order_item_id,
        "manual_purchase_order_item_id": row.manual_purchase_order_item_id,
        "description": row.description,
        "quantity": str(row.quantity),
        "unit": row.unit,
        "unit_price": str(row.unit_price),
        "line_subtotal": str(row.line_subtotal),
        "tax_amount": str(row.tax_amount),
        "line_total": str(row.line_total),
    }


class InstallmentCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    due_date: date


class InstallmentSchedule(BaseModel):
    installments: list[InstallmentCreate] = Field(min_length=1, max_length=60)


class PaymentRecord(BaseModel):
    external_payment_reference: str = Field(min_length=1, max_length=150)


@router.get("")
def list_invoices(company_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _member(db, company_id, user)
    rows = db.scalars(select(AccountsInvoice).where(
        AccountsInvoice.company_id == company_id
    ).order_by(AccountsInvoice.created_at.desc())).all()
    changed = False
    for row in rows:
        if row.status == "pending_review":
            previous = (row.match_status, row.match_notes)
            _refresh_match(db, row)
            changed = changed or previous != (row.match_status, row.match_notes)
    if changed:
        db.commit()
    return [_out(row) for row in rows]


@router.post("", status_code=201)
async def upload_invoice(
    company_id: str,
    invoice_number: str = Form(min_length=1, max_length=100),
    supplier_id: str = Form(min_length=1, max_length=36),
    currency: str = Form(min_length=3, max_length=3),
    subtotal: Decimal = Form(gt=0),
    tax_amount: Decimal = Form(ge=0),
    total_amount: Decimal = Form(gt=0),
    purchase_order_id: str = Form(min_length=1, max_length=36),
    purchase_order_type: str = Form(pattern="^(manual|award)$"),
    invoice_date: datetime | None = Form(default=None),
    lines_json: str | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _member(db, company_id, user)
    name = (file.filename or "invoice").replace("\\", "/").split("/")[-1].replace(chr(34), "").replace("\r", "").replace("\n", "")[:255]
    content_type = (file.content_type or "").lower()
    if content_type not in ("application/pdf", "image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "Upload a PDF, JPG, PNG or WEBP invoice")
    payload = await file.read(MAX_FILE_SIZE + 1)
    if not payload or len(payload) > MAX_FILE_SIZE:
        raise HTTPException(413, "Invoice file must be between 1 byte and 10 MB")
    valid = (
        content_type == "application/pdf" and payload.startswith(b"%PDF-")
        or content_type == "image/jpeg" and payload.startswith(b"\xff\xd8\xff")
        or content_type == "image/png" and payload.startswith(b"\x89PNG\r\n\x1a\n")
        or content_type == "image/webp" and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP"
    )
    if not valid:
        raise HTTPException(415, "File content does not match its declared format")

    supplier = db.scalar(select(ProcurementSupplier).where(
        ProcurementSupplier.id == supplier_id,
        ProcurementSupplier.company_id == company_id,
    ))
    if supplier is None:
        raise HTTPException(404, "Supplier not found in this company")
    po = _po(db, company_id, purchase_order_id, purchase_order_type)
    if po.supplier_id != supplier_id:
        raise HTTPException(422, "Invoice supplier does not match the purchase order supplier")
    currency = currency.strip().upper()
    if po.currency != currency:
        match_status, match_notes = "exception", "Invoice currency differs from purchase order currency"
    elif Decimal(str(total_amount)) > Decimal(str(po.total_amount)):
        match_status, match_notes = "exception", "Invoice total exceeds purchase order total"
    else:
        match_status, match_notes = "matched", "Supplier, currency and invoice total checked against purchase order"
    if Decimal(str(subtotal)) + Decimal(str(tax_amount)) != Decimal(str(total_amount)):
        match_status, match_notes = "exception", "Invoice subtotal plus tax does not equal invoice total"

    duplicate = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.company_id == company_id,
        AccountsInvoice.supplier_id == supplier_id,
        AccountsInvoice.invoice_number == invoice_number.strip(),
    ))
    if duplicate is not None:
        raise HTTPException(409, "This supplier invoice number already exists in this company")

    row = AccountsInvoice(
        id=str(uuid4()), company_id=company_id,
        purchase_order_id=purchase_order_id if purchase_order_type == "award" else None,
        manual_purchase_order_id=purchase_order_id if purchase_order_type == "manual" else None,
        supplier_id=supplier_id, invoice_number=invoice_number.strip(),
        invoice_date=invoice_date, currency=currency,
        subtotal=subtotal, tax_amount=tax_amount, total_amount=total_amount,
        status="pending_review", match_status=match_status, match_notes=match_notes,
        original_filename=name, content_type=content_type, file_size=len(payload),
        file_data=payload, uploaded_by=user.id,
    )
    db.add(row)
    try:
        db.flush()
        if lines_json:
            try:
                parsed_lines = InvoiceLinesCreate.model_validate(
                    {"lines": json.loads(lines_json)}
                )
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                raise HTTPException(422, "Invoice line details are not valid JSON") from exc
            _persist_invoice_lines(db, company_id, row, parsed_lines)
            _refresh_match(db, row)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(row)
    return _out(row)


@router.get("/{invoice_id}/lines")
def list_invoice_lines(
    company_id: str,
    invoice_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _member(db, company_id, user)
    invoice = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id,
        AccountsInvoice.company_id == company_id,
    ))
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    rows = db.scalars(
        select(AccountsInvoiceLine)
        .where(
            AccountsInvoiceLine.company_id == company_id,
            AccountsInvoiceLine.invoice_id == invoice_id,
        )
        .order_by(AccountsInvoiceLine.id)
    ).all()
    return [_invoice_line_out(row) for row in rows]


def _persist_invoice_lines(
    db: Session,
    company_id: str,
    invoice: AccountsInvoice,
    payload: InvoiceLinesCreate,
):
    existing_lines = db.scalar(select(func.count(AccountsInvoiceLine.id)).where(
        AccountsInvoiceLine.company_id == company_id,
        AccountsInvoiceLine.invoice_id == invoice.id,
    ))
    if existing_lines:
        raise HTTPException(409, "Invoice lines have already been recorded")

    po_type = "award" if invoice.purchase_order_id else "manual"
    po_id = invoice.purchase_order_id or invoice.manual_purchase_order_id
    if not po_id:
        raise HTTPException(409, "Invoice must be linked to a purchase order")
    po = _po(db, company_id, po_id, po_type)

    seen = set()
    prepared = []
    subtotal_sum = Decimal("0")
    tax_sum = Decimal("0")
    total_sum = Decimal("0")

    for line in payload.lines:
        if po_type == "award":
            if not line.purchase_order_item_id or line.manual_purchase_order_item_id:
                raise HTTPException(422, "Award PO invoice lines must reference an award PO line")
            line_key = line.purchase_order_item_id
            po_line = db.scalar(select(PurchaseOrderItem).where(
                PurchaseOrderItem.id == line_key,
                PurchaseOrderItem.purchase_order_id == po.id,
            ).with_for_update())
        else:
            if not line.manual_purchase_order_item_id or line.purchase_order_item_id:
                raise HTTPException(422, "Manual PO invoice lines must reference a manual PO line")
            line_key = line.manual_purchase_order_item_id
            po_line = db.scalar(select(ManualPurchaseOrderItem).where(
                ManualPurchaseOrderItem.id == line_key,
                ManualPurchaseOrderItem.purchase_order_id == po.id,
                ManualPurchaseOrderItem.company_id == company_id,
            ).with_for_update())

        if line_key in seen:
            raise HTTPException(422, "Do not repeat a purchase order line in one invoice")
        seen.add(line_key)
        if po_line is None:
            raise HTTPException(404, "Invoice line references a PO line outside this purchase order")
        if line.unit.strip().casefold() != po_line.unit.strip().casefold():
            raise HTTPException(422, f"Invoice unit does not match PO line {po_line.item_description}")
        if line.quantity <= 0:
            raise HTTPException(422, "Invoice line quantity must be positive")

        already_billed = db.scalar(
            select(func.coalesce(func.sum(AccountsInvoiceLine.quantity), 0))
            .join(AccountsInvoice, AccountsInvoice.id == AccountsInvoiceLine.invoice_id)
            .where(
                AccountsInvoiceLine.company_id == company_id,
                AccountsInvoice.status != "rejected",
                AccountsInvoice.id != invoice.id,
                (
                    AccountsInvoiceLine.purchase_order_item_id == line_key
                    if po_type == "award"
                    else AccountsInvoiceLine.manual_purchase_order_item_id == line_key
                ),
            )
        )
        if Decimal(str(already_billed or 0)) + line.quantity > Decimal(str(po_line.quantity)):
            raise HTTPException(422, f"Cumulative invoiced quantity exceeds ordered quantity for {po_line.item_description}")

        line_subtotal = (line.quantity * line.unit_price).quantize(Decimal("0.0001"))
        line_tax = line.tax_amount.quantize(Decimal("0.0001"))
        line_total = line_subtotal + line_tax
        subtotal_sum += line_subtotal
        tax_sum += line_tax
        total_sum += line_total
        prepared.append(AccountsInvoiceLine(
            company_id=company_id,
            invoice_id=invoice.id,
            purchase_order_item_id=line.purchase_order_item_id,
            manual_purchase_order_item_id=line.manual_purchase_order_item_id,
            description=po_line.item_description,
            quantity=line.quantity,
            unit=line.unit.strip(),
            unit_price=line.unit_price,
            line_subtotal=line_subtotal,
            tax_amount=line_tax,
            line_total=line_total,
        ))

    tolerance = Decimal("0.01")
    if abs(subtotal_sum - Decimal(str(invoice.subtotal))) > tolerance:
        raise HTTPException(422, "Invoice line subtotals do not equal the invoice subtotal")
    if abs(tax_sum - Decimal(str(invoice.tax_amount))) > tolerance:
        raise HTTPException(422, "Invoice line taxes do not equal the invoice tax amount")
    if abs(total_sum - Decimal(str(invoice.total_amount))) > tolerance:
        raise HTTPException(422, "Invoice line totals do not equal the invoice total")

    db.add_all(prepared)
    db.flush()
    return prepared


@router.post("/{invoice_id}/lines", status_code=201)
def create_invoice_lines(
    company_id: str,
    invoice_id: str,
    payload: InvoiceLinesCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _member(db, company_id, user)
    invoice = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id,
        AccountsInvoice.company_id == company_id,
    ).with_for_update())
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    if invoice.status != "pending_review":
        raise HTTPException(409, "Invoice lines can only be added while the invoice is pending review")
    try:
        prepared = _persist_invoice_lines(db, company_id, invoice, payload)
        _refresh_match(db, invoice)
        db.commit()
    except Exception:
        db.rollback()
        raise
    for row in prepared:
        db.refresh(row)
    return {
        "lines": [_invoice_line_out(row) for row in prepared],
        "match_status": invoice.match_status,
        "match_notes": invoice.match_notes,
    }


@router.get("/{invoice_id}/installments")
def list_installments(company_id: str, invoice_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _member(db, company_id, user)
    invoice = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id, AccountsInvoice.company_id == company_id
    ))
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    rows = db.scalars(select(AccountsInstallment).where(
        AccountsInstallment.invoice_id == invoice_id
    ).order_by(AccountsInstallment.due_date, AccountsInstallment.created_at)).all()
    return [_installment_out(row) for row in rows]


def _installment_out(row: AccountsInstallment):
    return {
        "id": row.id, "invoice_id": row.invoice_id,
        "amount": row.amount, "due_date": row.due_date,
        "status": row.status,
        "external_payment_reference": row.external_payment_reference,
        "paid_at": row.paid_at, "recorded_by": row.recorded_by,
        "created_at": row.created_at,
    }


@router.post("/{invoice_id}/installments", status_code=201)
def schedule_installments(company_id: str, invoice_id: str, payload: InstallmentSchedule, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _member(db, company_id, user, MANAGER_ROLES)
    invoice = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id, AccountsInvoice.company_id == company_id
    ).with_for_update())
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    if invoice.status != "approved":
        raise HTTPException(409, "Only approved invoices can be scheduled for payment")
    existing = db.scalars(select(AccountsInstallment).where(
        AccountsInstallment.invoice_id == invoice_id
    )).all()
    if existing:
        raise HTTPException(409, "A payment schedule already exists; existing installments cannot be overwritten")
    total = sum((item.amount for item in payload.installments), Decimal("0"))
    if total != Decimal(str(invoice.total_amount)):
        raise HTTPException(422, "Installment amounts must add up exactly to the approved invoice total")
    rows = []
    for item in payload.installments:
        row = AccountsInstallment(
            id=str(uuid4()), invoice_id=invoice_id, amount=item.amount,
            due_date=item.due_date, status="planned",
        )
        db.add(row)
        rows.append(row)
    db.commit()
    for row in rows:
        db.refresh(row)
    return [_installment_out(row) for row in rows]


@router.post("/{invoice_id}/installments/{installment_id}/record-payment")
def record_installment_payment(company_id: str, invoice_id: str, installment_id: str, payload: PaymentRecord, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _member(db, company_id, user, MANAGER_ROLES)
    invoice = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id, AccountsInvoice.company_id == company_id
    ))
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    if invoice.status != "approved":
        raise HTTPException(409, "Only approved invoices can have payments recorded")
    row = db.scalar(select(AccountsInstallment).where(
        AccountsInstallment.id == installment_id,
        AccountsInstallment.invoice_id == invoice_id,
    ).with_for_update())
    if row is None:
        raise HTTPException(404, "Installment not found")
    if row.status == "paid":
        raise HTTPException(409, "This installment is already marked as paid")
    row.status = "paid"
    row.external_payment_reference = payload.external_payment_reference.strip()
    row.paid_at = datetime.now(timezone.utc)
    row.recorded_by = user.id
    db.commit()
    db.refresh(row)
    return _installment_out(row)


@router.post("/{invoice_id}/installments/{installment_id}/prepare-ledger-payment", status_code=201)
def prepare_installment_ledger_payment(
    company_id: str,
    invoice_id: str,
    installment_id: str,
    payload: InstallmentLedgerPosting,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Prepare a draft payment journal after an installment has been marked paid."""
    _member(db, company_id, user, MANAGER_ROLES)
    invoice = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id,
        AccountsInvoice.company_id == company_id,
    ).with_for_update())
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    if invoice.status != "approved":
        raise HTTPException(409, "Only approved invoices can have payment journals")
    installment = db.scalar(select(AccountsInstallment).where(
        AccountsInstallment.id == installment_id,
        AccountsInstallment.invoice_id == invoice.id,
    ).with_for_update())
    if installment is None:
        raise HTTPException(404, "Installment not found")
    if installment.status != "paid":
        raise HTTPException(409, "Record the installment payment before preparing its ledger journal")
    invoice_journal = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "supplier_invoice",
        JournalEntry.reference_id == invoice.id,
        JournalEntry.status == "posted",
    ))
    if invoice_journal is None:
        raise HTTPException(409, "Post the supplier invoice journal before preparing its payment journal")
    invoice_reversal = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "reversal",
        JournalEntry.reference_id == invoice_journal.id,
        JournalEntry.status == "posted",
    ))
    if invoice_reversal:
        raise HTTPException(409, "The supplier invoice journal has been reversed; review the invoice before preparing payment")

    existing = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "supplier_payment",
        JournalEntry.reference_id == installment.id,
    ))
    if existing:
        return {"id": existing.id, "entry_number": existing.entry_number,
                "status": existing.status, "message": "A ledger journal already exists for this payment"}

    company = db.get(Company, company_id)
    if company is None or not company.currency:
        raise HTTPException(409, "Company base currency is not configured")
    base_currency = str(company.currency).upper()
    currency = str(invoice.currency).upper()
    rate = payload.exchange_rate.quantize(Decimal("0.00000001"))
    if currency == base_currency and rate != Decimal("1"):
        raise HTTPException(422, "Exchange rate must be 1 when payment currency equals company base currency")

    account_ids = [payload.payable_account_id, payload.cash_account_id]
    accounts = db.scalars(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.id.in_(account_ids),
        LedgerAccount.is_active.is_(True),
    )).all()
    account_map = {account.id: account for account in accounts}
    if len(account_map) != 2:
        raise HTTPException(422, "One or more selected payment accounts are inactive or outside this company")
    payable = account_map[payload.payable_account_id]
    cash = account_map[payload.cash_account_id]
    if payable.system_key != "accounts_payable" or payable.account_type != "liability":
        raise HTTPException(422, "Select the configured Accounts Payable control account")
    if cash.system_key not in ("cash", "bank") or cash.account_type != "asset":
        raise HTTPException(422, "Select a configured cash or bank asset account")

    paid_date = installment.paid_at.date() if isinstance(installment.paid_at, datetime) else date.today()
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.id == payload.period_id,
    ).with_for_update())
    if period is None or period.status != "open" or not (period.start_date <= paid_date <= period.end_date):
        raise HTTPException(409, "Choose an open fiscal period containing the payment date")

    amount = Decimal(str(installment.amount)).quantize(Decimal("0.0001"))
    base_amount = (amount * rate).quantize(Decimal("0.0001"))
    if base_amount <= 0:
        raise HTTPException(422, "Payment is too small to represent in company base currency")
    entry_id = str(uuid4())
    entry_number = f"JE-{paid_date:%Y%m%d}-{entry_id[:8].upper()}"
    request_hash = sha256(
        f"payment:{installment.id}:{period.id}:{payload.payable_account_id}:{payload.cash_account_id}:{rate}".encode()
    ).hexdigest()
    journal = JournalEntry(
        id=entry_id, company_id=company_id, period_id=period.id,
        entry_number=entry_number, entry_date=paid_date,
        description=f"Supplier payment {invoice.invoice_number} · {installment.external_payment_reference or installment.id}",
        currency=currency, base_currency=base_currency, exchange_rate=rate,
        status="draft", reference_type="supplier_payment", reference_id=installment.id,
        idempotency_key=f"ap-payment:{installment.id}", request_hash=request_hash,
        created_by=user.id,
    )
    db.add(journal)
    db.add_all([
        JournalLine(
            company_id=company_id, entry_id=entry_id, account_id=payload.payable_account_id,
            description=f"Settle supplier payable {invoice.invoice_number}",
            debit=amount, credit=Decimal("0"),
            base_debit=base_amount, base_credit=Decimal("0"),
        ),
        JournalLine(
            company_id=company_id, entry_id=entry_id, account_id=payload.cash_account_id,
            description=f"Payment reference {installment.external_payment_reference or ''}".strip(),
            debit=Decimal("0"), credit=amount,
            base_debit=Decimal("0"), base_credit=base_amount,
        ),
    ])
    try:
        db.commit()
        db.refresh(journal)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "supplier_payment",
            JournalEntry.reference_id == installment.id,
        ))
        if existing:
            return {"id": existing.id, "entry_number": existing.entry_number,
                    "status": existing.status, "message": "A ledger journal already exists for this payment"}
        raise HTTPException(409, "Payment journal could not be created")
    return {"id": journal.id, "entry_number": journal.entry_number,
            "status": journal.status,
            "message": "Payment journal draft created; review and post it from General Ledger"}


@router.get("/{invoice_id}/file")
def download_invoice(company_id: str, invoice_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _member(db, company_id, user)
    row = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id, AccountsInvoice.company_id == company_id
    ))
    if row is None:
        raise HTTPException(404, "Invoice not found")
    return StreamingResponse(BytesIO(row.file_data), media_type=row.content_type,
        headers={"Content-Disposition": f'attachment; filename="{row.original_filename}"'})


def _review(company_id: str, invoice_id: str, payload: InvoiceReview, db: Session, user: User, decision: str):
    _member(db, company_id, user, MANAGER_ROLES)
    row = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id, AccountsInvoice.company_id == company_id
    ).with_for_update())
    if row is None:
        raise HTTPException(404, "Invoice not found")
    if row.status != "pending_review":
        raise HTTPException(409, "Only pending invoices can be reviewed")
    if decision == "approved":
        _refresh_match(db, row)
    if decision == "approved" and row.match_status not in ("matched", "po_only"):
        raise HTTPException(409, "Resolve purchase order matching exceptions and wait for GRN before approval")
    if decision == "approved" and row.match_status == "po_only" and not (payload.note and payload.note.strip()):
        raise HTTPException(422, "A manager review note is required when approving an invoice without GRN matching")
    row.status = decision
    row.reviewed_by = user.id
    row.reviewed_at = datetime.now(timezone.utc)
    row.review_note = payload.note.strip() if payload.note else None
    db.commit()
    db.refresh(row)
    return _out(row)


@router.post("/{invoice_id}/approve")
def approve_invoice(company_id: str, invoice_id: str, payload: InvoiceReview, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _review(company_id, invoice_id, payload, db, user, "approved")


@router.post("/{invoice_id}/reject")
def reject_invoice(company_id: str, invoice_id: str, payload: InvoiceReview, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _review(company_id, invoice_id, payload, db, user, "rejected")


@router.post("/{invoice_id}/prepare-ledger-posting", status_code=201)
def prepare_invoice_ledger_posting(
    company_id: str,
    invoice_id: str,
    payload: InvoiceLedgerPosting,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Prepare an auditable draft journal for an approved supplier invoice.

    A manager allocates invoice net value to expense/asset accounts. Tax and
    payable control accounts are explicit. Posting remains a separate action.
    """
    _member(db, company_id, user, MANAGER_ROLES)
    invoice = db.scalar(select(AccountsInvoice).where(
        AccountsInvoice.id == invoice_id,
        AccountsInvoice.company_id == company_id,
    ).with_for_update())
    if invoice is None:
        raise HTTPException(404, "Invoice not found")
    if invoice.status != "approved":
        raise HTTPException(409, "Only approved supplier invoices can be prepared for ledger posting")

    # Serialize GRNI quantity consumption for all invoices linked to the same PO.
    if invoice.purchase_order_id:
        locked_po = db.scalar(select(PurchaseOrder).where(
            PurchaseOrder.id == invoice.purchase_order_id,
            PurchaseOrder.company_id == company_id,
        ).with_for_update())
    else:
        locked_po = db.scalar(select(ManualPurchaseOrder).where(
            ManualPurchaseOrder.id == invoice.manual_purchase_order_id,
            ManualPurchaseOrder.company_id == company_id,
        ).with_for_update())
    if locked_po is None:
        raise HTTPException(409, "The linked purchase order is no longer available in this company")

    existing = db.scalar(select(JournalEntry).where(
        JournalEntry.company_id == company_id,
        JournalEntry.reference_type == "supplier_invoice",
        JournalEntry.reference_id == invoice.id,
    ))
    if existing:
        return {"id": existing.id, "entry_number": existing.entry_number,
                "status": existing.status, "message": "A ledger journal already exists for this invoice"}

    company = db.get(Company, company_id)
    if company is None or not company.currency:
        raise HTTPException(409, "Company base currency is not configured")
    base_currency = str(company.currency).upper()
    currency = str(invoice.currency).upper()
    if len(currency) != 3 or not currency.isalpha():
        raise HTTPException(409, "Supplier invoice currency is invalid")
    rate = payload.exchange_rate.quantize(Decimal("0.00000001"))
    if currency == base_currency and rate != Decimal("1"):
        raise HTTPException(422, "Exchange rate must be 1 when invoice currency equals company base currency")

    entry_date = invoice.invoice_date.date() if isinstance(invoice.invoice_date, datetime) else invoice.invoice_date
    entry_date = entry_date or date.today()
    period = db.scalar(select(FiscalPeriod).where(
        FiscalPeriod.company_id == company_id,
        FiscalPeriod.id == payload.period_id,
    ).with_for_update())
    if period is None or period.status != "open" or not (period.start_date <= entry_date <= period.end_date):
        raise HTTPException(409, "Create or select an open fiscal period containing the invoice date")

    invoice_lines = db.scalars(select(AccountsInvoiceLine).where(
        AccountsInvoiceLine.company_id == company_id,
        AccountsInvoiceLine.invoice_id == invoice.id,
    ).order_by(AccountsInvoiceLine.id)).all()
    invoice_lines_by_id = {line.id: line for line in invoice_lines}

    inventory_line_costs = {}
    if not invoice_lines:
        if invoice.purchase_order_id:
            receipt_count = db.scalar(select(func.count(InventoryReceiptLine.id)).join(
                InventoryReceipt, InventoryReceipt.id == InventoryReceiptLine.receipt_id
            ).where(
                InventoryReceipt.company_id == company_id,
                InventoryReceipt.purchase_order_id == invoice.purchase_order_id,
                InventoryReceipt.status == "posted",
            )) or 0
        else:
            receipt_count = db.scalar(select(func.count(ManualInventoryReceiptLine.id)).join(
                ManualInventoryReceipt, ManualInventoryReceipt.id == ManualInventoryReceiptLine.receipt_id
            ).where(
                ManualInventoryReceipt.company_id == company_id,
                ManualInventoryReceipt.purchase_order_id == invoice.manual_purchase_order_id,
                ManualInventoryReceipt.status == "posted",
            )) or 0
        if receipt_count:
            raise HTTPException(
                409,
                "This invoice has received inventory but no line details. Add invoice lines so NOVA can clear GRNI without double-counting inventory.",
            )

    for invoice_line in invoice_lines:
        po_line_id = invoice_line.purchase_order_item_id or invoice_line.manual_purchase_order_item_id
        if not po_line_id:
            continue
        receipt_cost = _inventory_receipt_cost_for_po_line(
            db, company_id, po_line_id, manual=bool(invoice.manual_purchase_order_id)
        )
        if receipt_cost is None:
            continue

        prior_settlements = db.scalars(select(InventoryInvoiceCostSettlement).where(
            InventoryInvoiceCostSettlement.company_id == company_id,
            InventoryInvoiceCostSettlement.po_line_id == po_line_id,
            InventoryInvoiceCostSettlement.is_reversed.is_(False),
        ).order_by(InventoryInvoiceCostSettlement.created_at, InventoryInvoiceCostSettlement.id)).all()
        allocated_by_receipt = {}
        for prior in prior_settlements:
            if not prior.receipt_cost_allocations:
                raise HTTPException(
                    409,
                    "A previous invoice cleared this PO line without receipt-level allocation details. Reconcile that legacy GRNI settlement before preparing another invoice.",
                )
            for allocation in prior.receipt_cost_allocations:
                receipt_id = allocation["cost_transaction_id"]
                entry = allocated_by_receipt.setdefault(
                    receipt_id, {"quantity": Decimal("0"), "amount": Decimal("0")}
                )
                entry["quantity"] += Decimal(str(allocation["quantity"]))
                entry["amount"] += Decimal(str(allocation["amount_base"]))

        line_quantity = Decimal(str(invoice_line.quantity))
        remaining_to_allocate = line_quantity
        receipt_allocations = []
        grni_base = Decimal("0")
        available_quantity = Decimal("0")
        for receipt_tx in receipt_cost["transactions"]:
            prior = allocated_by_receipt.get(
                receipt_tx["id"], {"quantity": Decimal("0"), "amount": Decimal("0")}
            )
            remaining_qty = receipt_tx["quantity"] - prior["quantity"]
            remaining_cost = receipt_tx["total_cost"] - prior["amount"]
            if remaining_qty < 0 or remaining_cost < 0:
                raise HTTPException(409, "Previously settled GRNI quantity or value exceeds its original receipt cost")
            available_quantity += remaining_qty
            if remaining_to_allocate <= 0 or remaining_qty <= 0:
                continue
            take = min(remaining_to_allocate, remaining_qty)
            amount = (
                remaining_cost
                if take == remaining_qty
                else (remaining_cost * take / remaining_qty).quantize(Decimal("0.0001"))
            )
            receipt_allocations.append({
                "cost_transaction_id": receipt_tx["id"],
                "quantity": str(take),
                "amount_base": str(amount),
            })
            grni_base += amount
            remaining_to_allocate -= take
        if remaining_to_allocate > 0:
            raise HTTPException(
                409,
                f"Received inventory for invoice line '{invoice_line.description}' has already been fully or partly cleared by another supplier invoice.",
            )
        invoice_base = (Decimal(str(invoice_line.line_subtotal)) * rate).quantize(Decimal("0.0001"))
        inventory_line_costs[invoice_line.id] = {
            **receipt_cost,
            "po_line_id": po_line_id,
            "quantity": line_quantity,
            "receipt_cost_allocations": receipt_allocations,
            "grni_base": grni_base.quantize(Decimal("0.0001")),
            "invoice_base": invoice_base,
            "variance_base": invoice_base - grni_base.quantize(Decimal("0.0001")),
        }

    allocation_total = sum((item.amount for item in payload.allocations), Decimal("0"))
    invoice_subtotal = Decimal(str(invoice.subtotal)).quantize(Decimal("0.0001"))
    invoice_tax = Decimal(str(invoice.tax_amount)).quantize(Decimal("0.0001"))
    invoice_total = Decimal(str(invoice.total_amount)).quantize(Decimal("0.0001"))
    if allocation_total != invoice_subtotal:
        raise HTTPException(422, "Debit allocations must add up exactly to the invoice subtotal")
    if invoice_subtotal + invoice_tax != invoice_total:
        raise HTTPException(422, "Invoice total must equal subtotal plus tax before ledger posting")

    account_ids = {payload.payable_account_id}
    if payload.tax_account_id:
        account_ids.add(payload.tax_account_id)
    account_ids.update(item.account_id for item in payload.allocations)
    accounts = db.scalars(select(LedgerAccount).where(
        LedgerAccount.company_id == company_id,
        LedgerAccount.id.in_(account_ids),
        LedgerAccount.is_active.is_(True),
    )).all()
    account_map = {item.id: item for item in accounts}
    if len(account_map) != len(account_ids):
        raise HTTPException(422, "One or more selected ledger accounts are inactive or outside this company")
    payable = account_map[payload.payable_account_id]
    if payable.system_key != "accounts_payable" or payable.account_type != "liability":
        raise HTTPException(422, "Select the configured Accounts Payable control account")
    if Decimal(str(invoice.tax_amount)) > 0:
        if not payload.tax_account_id:
            raise HTTPException(422, "Select the input-tax recoverable account")
        tax_account = account_map[payload.tax_account_id]
        if tax_account.system_key != "vat_input" or tax_account.account_type != "asset":
            raise HTTPException(422, "Select the configured Input VAT recoverable account")
    elif payload.tax_account_id:
        raise HTTPException(422, "A tax account is not needed when the invoice has no tax")

    prepared_allocations = []
    if invoice_lines:
        allocated_by_line = {}
        for item in payload.allocations:
            if not item.invoice_line_id:
                raise HTTPException(422, "Each allocation must identify an invoice line")
            allocated_by_line[item.invoice_line_id] = allocated_by_line.get(item.invoice_line_id, Decimal("0")) + item.amount
            account = account_map[item.account_id]
            if account.account_type not in ("asset", "expense"):
                raise HTTPException(422, "Invoice cost allocations must use asset or expense accounts")
            prepared_allocations.append((item.account_id, item.amount, item.invoice_line_id))
        expected_ids = {line.id for line in invoice_lines if Decimal(str(line.line_subtotal)) > 0}
        if set(allocated_by_line) != expected_ids:
            raise HTTPException(422, "Every invoice line must be allocated exactly once or split across allocations")
        for line in invoice_lines:
            if allocated_by_line[line.id] != Decimal(str(line.line_subtotal)):
                raise HTTPException(422, f"Allocations do not match invoice line {line.description}")
    else:
        if any(item.invoice_line_id for item in payload.allocations):
            raise HTTPException(422, "This invoice has no recorded invoice lines; use general allocations")
        for item in payload.allocations:
            account = account_map[item.account_id]
            if account.account_type not in ("asset", "expense"):
                raise HTTPException(422, "Invoice cost allocations must use asset or expense accounts")
            prepared_allocations.append((item.account_id, item.amount, None))

    entry_id = str(uuid4())
    entry_number = f"JE-{entry_date:%Y%m%d}-{entry_id[:8].upper()}"
    request_data = {
        "invoice_id": invoice.id, "period_id": period.id,
        "payable_account_id": payload.payable_account_id,
        "tax_account_id": payload.tax_account_id,
        "exchange_rate": str(rate),
        "allocations": sorted([(a, str(v), line_id) for a, v, line_id in prepared_allocations]),
    }
    request_hash = sha256(json.dumps(request_data, sort_keys=True).encode()).hexdigest()
    journal = JournalEntry(
        id=entry_id, company_id=company_id, period_id=period.id,
        entry_number=entry_number, entry_date=entry_date,
        description=f"Supplier invoice {invoice.invoice_number}",
        currency=currency, base_currency=base_currency, exchange_rate=rate,
        status="draft", reference_type="supplier_invoice", reference_id=invoice.id,
        idempotency_key=f"ap-invoice:{invoice.id}", request_hash=request_hash,
        created_by=user.id,
    )
    db.add(journal)
    grni_account = _ensure_inventory_account(db, company_id, "accruals") if inventory_line_costs else None
    variance_account = _ensure_inventory_account(db, company_id, "purchase_price_variance") if inventory_line_costs else None
    debit_lines = []
    processed_inventory_lines = set()
    for account_id, amount, line_id in prepared_allocations:
        if line_id in inventory_line_costs:
            if line_id in processed_inventory_lines:
                continue
            processed_inventory_lines.add(line_id)
            settlement = inventory_line_costs[line_id]
            grni_base = settlement["grni_base"]
            invoice_line_amount = Decimal(str(invoice_lines_by_id[line_id].line_subtotal)).quantize(Decimal("0.0001"))
            variance_base = settlement["variance_base"]
            grni_transaction = (grni_base / rate).quantize(Decimal("0.0001"))
            if variance_base == 0:
                # Preserve exact invoice-currency balance when only base-currency
                # rounding leaves no accounting variance.
                grni_transaction = invoice_line_amount
            if grni_base > 0 and grni_transaction <= 0:
                raise HTTPException(422, "GRNI amount is below the invoice-currency precision")
            if grni_base > 0:
                debit_lines.append({
                    "account_id": grni_account.id,
                    "description": f"Clear GRNI for invoice line {line_id}",
                    "debit": grni_transaction,
                    "base_debit": grni_base,
                })
            variance_transaction = (invoice_line_amount - grni_transaction).quantize(Decimal("0.0001"))
            if variance_base != 0:
                if variance_transaction == 0 or (variance_transaction > 0) != (variance_base > 0):
                    raise HTTPException(422, "Inventory price variance cannot be represented safely at the selected currency precision")
                debit_lines.append({
                    "account_id": variance_account.id,
                    "description": f"Inventory purchase price variance for invoice line {line_id}",
                    "debit": variance_transaction if variance_transaction > 0 else Decimal("0"),
                    "credit": -variance_transaction if variance_transaction < 0 else Decimal("0"),
                    "base_debit": variance_base if variance_base > 0 else Decimal("0"),
                    "base_credit": -variance_base if variance_base < 0 else Decimal("0"),
                })
            continue
        debit = amount.quantize(Decimal("0.0001"))
        base_debit = (debit * rate).quantize(Decimal("0.0001"))
        if base_debit <= 0:
            raise HTTPException(422, "Invoice allocation is too small to represent in company base currency")
        debit_lines.append({
            "account_id": account_id,
            "description": f"Invoice cost allocation {line_id or ''}".strip(),
            "debit": debit,
            "base_debit": base_debit,
        })
    tax_amount = Decimal(str(invoice.tax_amount)).quantize(Decimal("0.0001"))
    if tax_amount > 0:
        base_tax = (tax_amount * rate).quantize(Decimal("0.0001"))
        if base_tax <= 0:
            raise HTTPException(422, "Input tax is too small to represent in company base currency")
        debit_lines.append({
            "account_id": payload.tax_account_id,
            "description": "Recoverable input tax",
            "debit": tax_amount,
            "base_debit": base_tax,
        })
    total = Decimal(str(invoice.total_amount)).quantize(Decimal("0.0001"))
    base_debit_total = sum((line["base_debit"] for line in debit_lines), Decimal("0"))
    base_credit_total = (
        sum((line.get("base_credit", Decimal("0")) for line in debit_lines), Decimal("0"))
        + (total * rate).quantize(Decimal("0.0001"))
    )
    if base_credit_total <= 0:
        raise HTTPException(422, "Invoice total is too small to represent in company base currency")
    rounding_delta = base_debit_total - base_credit_total
    if rounding_delta:
        if abs(rounding_delta) > Decimal("0.0001") * max(1, len(debit_lines)):
            raise HTTPException(422, "Invoice base-currency rounding difference exceeds permitted precision")
        if rounding_delta > 0:
            rounding_target = max(debit_lines, key=lambda item: item["base_debit"])
            rounding_target["base_debit"] -= rounding_delta
            if rounding_target["base_debit"] <= 0:
                raise HTTPException(422, "Invoice base-currency rounding cannot be allocated safely")
        else:
            base_credit_total += rounding_delta
            if base_credit_total <= 0:
                raise HTTPException(422, "Invoice base-currency credit rounding cannot be allocated safely")
    for line in debit_lines:
        db.add(JournalLine(
            company_id=company_id, entry_id=entry_id, account_id=line["account_id"],
            description=line["description"],
            debit=line["debit"], credit=line.get("credit", Decimal("0")),
            base_debit=line["base_debit"], base_credit=line.get("base_credit", Decimal("0")),
        ))
    db.add(JournalLine(
        company_id=company_id, entry_id=entry_id, account_id=payload.payable_account_id,
        description=f"Supplier payable {invoice.invoice_number}",
        debit=Decimal("0"), credit=total,
        base_debit=Decimal("0"), base_credit=base_credit_total,
    ))
    for invoice_line_id, settlement in inventory_line_costs.items():
        db.add(InventoryInvoiceCostSettlement(
            company_id=company_id,
            invoice_id=invoice.id,
            invoice_line_id=invoice_line_id,
            po_line_id=settlement["po_line_id"],
            item_id=settlement["item_id"],
            quantity=settlement["quantity"],
            currency=currency,
            exchange_rate=rate,
            receipt_cost_allocations=settlement["receipt_cost_allocations"],
            grni_amount_base=settlement["grni_base"],
            invoice_amount_base=settlement["invoice_base"],
            price_variance_base=settlement["variance_base"],
            journal_entry_id=entry_id,
            created_by=user.id,
        ))
    try:
        db.commit()
        db.refresh(journal)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(JournalEntry).where(
            JournalEntry.company_id == company_id,
            JournalEntry.reference_type == "supplier_invoice",
            JournalEntry.reference_id == invoice.id,
        ))
        if existing:
            return {"id": existing.id, "entry_number": existing.entry_number,
                    "status": existing.status, "message": "A ledger journal already exists for this invoice"}
        raise HTTPException(409, "Ledger journal could not be created for this invoice")
    return {"id": journal.id, "entry_number": journal.entry_number,
            "status": journal.status,
            "inventory_grni_lines_settled": len(inventory_line_costs),
            "inventory_price_variance_base": str(sum(
                (value["variance_base"] for value in inventory_line_costs.values()), Decimal("0")
            )),
            "message": (
                "Draft journal created; received inventory GRNI was cleared and any purchase-price variance was recorded. Review and post it from General Ledger."
                if inventory_line_costs else
                "Draft journal created; review and post it from General Ledger."
            )}


# CHEQUE REQUEST WORKFLOW
CHEQUE_CREATE_ROLES = ("company_admin", "procurement_manager", "procurement_user")
CHEQUE_READ_ROLES = ("company_admin", "procurement_manager", "procurement_user", "accounts_manager", "accounts_clerk")
CHEQUE_APPROVE_ROLES = ("company_admin", "procurement_manager")
CHEQUE_EXECUTE_ROLES = ("company_admin", "accounts_manager", "accounts_clerk")


class ChequeRequestCreate(BaseModel):
    invoice_id: str = Field(min_length=1, max_length=36)
    installment_id: str | None = Field(default=None, max_length=36)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    reason: str = Field(min_length=5, max_length=2000)


class ChequeRequestReview(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class ChequeRequestExecution(BaseModel):
    cheque_number: str = Field(min_length=1, max_length=100)
    note: str | None = Field(default=None, max_length=2000)


def _cheque_member(db: Session, company_id: str, user: User, roles):
    member = require_company_access(db, company_id, user, write=False)
    if member.role not in roles:
        raise HTTPException(403, "You do not have permission to perform this cheque request action")
    return member



def _cheque_attachment_out(db: Session, request_id: str):
    attachment = db.scalar(select(ChequeRequestAttachment).where(ChequeRequestAttachment.cheque_request_id == request_id))
    if attachment is None:
        return None
    return {"filename": attachment.original_filename, "content_type": attachment.content_type, "file_size": attachment.file_size}


def _cheque_out(db: Session, row: ChequeRequest):
    return {
        "id": row.id,
        "company_id": row.company_id,
        "request_number": row.request_number,
        "invoice_id": row.invoice_id,
        "installment_id": row.installment_id,
        "invoice_number": row.invoice_number_snapshot,
        "purchase_order_number": row.purchase_order_number_snapshot,
        "supplier_name": row.supplier_name_snapshot,
        "amount": row.amount,
        "currency": row.currency,
        "reason": row.reason,
        "status": row.status,
        "created_by": row.created_by,
        "reviewed_by": row.reviewed_by,
        "reviewed_at": row.reviewed_at,
        "review_note": row.review_note,
        "executed_by": row.executed_by,
        "executed_at": row.executed_at,
        "cheque_number": row.cheque_number,
        "execution_note": row.execution_note,
        "attachment": _cheque_attachment_out(db, row.id),
        "created_at": row.created_at,
    }




@router.post("/cheque-requests/{request_id}/attachment", status_code=201)
async def upload_cheque_request_attachment(company_id: str, request_id: str, file: UploadFile = File(...), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _cheque_member(db, company_id, user, CHEQUE_CREATE_ROLES)
    row = db.scalar(select(ChequeRequest).where(ChequeRequest.id == request_id, ChequeRequest.company_id == company_id))
    if row is None:
        raise HTTPException(404, "Cheque request not found")
    if row.created_by != user.id or row.status != "pending_procurement_approval":
        raise HTTPException(403, "Only the request creator can attach a file before review")
    if db.scalar(select(ChequeRequestAttachment).where(ChequeRequestAttachment.cheque_request_id == row.id)) is not None:
        raise HTTPException(409, "A file is already attached to this cheque request")
    filename = (file.filename or "attachment").replace(chr(92), "/").split("/")[-1].replace(chr(34), "")[:255]
    content_type = (file.content_type or "").lower()
    if content_type not in ("application/pdf", "image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "Upload a PDF, JPG, PNG or WEBP file")
    payload = await file.read(MAX_FILE_SIZE + 1)
    if not payload or len(payload) > MAX_FILE_SIZE:
        raise HTTPException(413, "File must be between 1 byte and 10 MB")
    valid = ((content_type == "application/pdf" and payload.startswith(b"%PDF-")) or (content_type == "image/jpeg" and payload.startswith(bytes([255,216,255]))) or (content_type == "image/png" and payload.startswith(bytes([137,80,78,71,13,10,26,10]))) or (content_type == "image/webp" and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP"))
    if not valid:
        raise HTTPException(415, "File content does not match its declared format")
    attachment = ChequeRequestAttachment(id=str(uuid4()), cheque_request_id=row.id, original_filename=filename, content_type=content_type, file_size=len(payload), file_data=payload, uploaded_by=user.id)
    db.add(attachment)
    db.commit()
    return {"filename": filename, "content_type": content_type, "file_size": len(payload)}


@router.get("/cheque-requests/{request_id}/attachment")
def download_cheque_request_attachment(company_id: str, request_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _cheque_member(db, company_id, user, CHEQUE_READ_ROLES)
    row = db.scalar(select(ChequeRequest).where(ChequeRequest.id == request_id, ChequeRequest.company_id == company_id))
    if row is None:
        raise HTTPException(404, "Cheque request not found")
    attachment = db.scalar(select(ChequeRequestAttachment).where(ChequeRequestAttachment.cheque_request_id == row.id))
    if attachment is None:
        raise HTTPException(404, "No file is attached to this cheque request")
    safe_name = attachment.original_filename.replace(chr(34), "")
    return StreamingResponse(BytesIO(attachment.file_data), media_type=attachment.content_type, headers={"Content-Disposition": "attachment; filename=" + chr(34) + safe_name + chr(34)})


@router.get("/cheque-requests/eligible-invoices")
def list_cheque_eligible_invoices(company_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _cheque_member(db, company_id, user, CHEQUE_CREATE_ROLES)
    invoices = db.scalars(
        select(AccountsInvoice)
        .where(AccountsInvoice.company_id == company_id, AccountsInvoice.status == "approved")
        .order_by(AccountsInvoice.created_at.desc())
    ).all()
    result = []
    for invoice in invoices:
        supplier = db.get(ProcurementSupplier, invoice.supplier_id)
        po_number = None
        if invoice.purchase_order_id:
            po = db.get(PurchaseOrder, invoice.purchase_order_id)
            po_number = po.po_number if po else None
        elif invoice.manual_purchase_order_id:
            po = db.get(ManualPurchaseOrder, invoice.manual_purchase_order_id)
            po_number = po.po_number if po else None
        installments = db.scalars(
            select(AccountsInstallment)
            .where(AccountsInstallment.invoice_id == invoice.id, AccountsInstallment.status == "planned")
            .order_by(AccountsInstallment.due_date)
        ).all()
        result.append({
            "id": invoice.id,
            "invoice_number": invoice.invoice_number,
            "supplier_id": invoice.supplier_id,
            "supplier_name": supplier.name if supplier else "—",
            "purchase_order_number": po_number,
            "total_amount": invoice.total_amount,
            "currency": invoice.currency,
            "installments": [{
                "id": item.id,
                "amount": item.amount,
                "due_date": item.due_date,
                "status": item.status,
            } for item in installments],
        })
    return result


@router.get("/cheque-requests")
def list_cheque_requests(company_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _cheque_member(db, company_id, user, CHEQUE_READ_ROLES)
    rows = db.scalars(
        select(ChequeRequest)
        .where(ChequeRequest.company_id == company_id)
        .order_by(ChequeRequest.created_at.desc())
    ).all()
    return [_cheque_out(db, row) for row in rows]


@router.post("/cheque-requests", status_code=201)
def create_cheque_request(company_id: str, payload: ChequeRequestCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _cheque_member(db, company_id, user, CHEQUE_CREATE_ROLES)
    invoice = db.scalar(
        select(AccountsInvoice).where(
            AccountsInvoice.id == payload.invoice_id,
            AccountsInvoice.company_id == company_id,
        )
    )
    if invoice is None:
        raise HTTPException(404, "Invoice not found in this company")
    if invoice.status != "approved":
        raise HTTPException(409, "A cheque request can only be created for an approved supplier invoice")

    installment = None
    if payload.installment_id:
        installment = db.scalar(
            select(AccountsInstallment).where(
                AccountsInstallment.id == payload.installment_id,
                AccountsInstallment.invoice_id == invoice.id,
            )
        )
        if installment is None:
            raise HTTPException(404, "Invoice installment not found")
        if installment.status != "planned":
            raise HTTPException(409, "Only planned invoice installments can be requested by cheque")
        if payload.amount > Decimal(str(installment.amount)):
            raise HTTPException(422, "Cheque request amount cannot exceed the selected installment amount")
        duplicate = db.scalar(
            select(ChequeRequest).where(
                ChequeRequest.company_id == company_id,
                ChequeRequest.installment_id == installment.id,
                ChequeRequest.status != "rejected",
            )
        )
        if duplicate:
            raise HTTPException(409, "An active cheque request already exists for this installment")
    else:
        active_statuses = ("pending_procurement_approval", "approved", "executed")
        existing = db.scalars(
            select(ChequeRequest).where(
                ChequeRequest.company_id == company_id,
                ChequeRequest.invoice_id == invoice.id,
                ChequeRequest.status.in_(active_statuses),
            )
        ).all()
        already_requested = sum((Decimal(str(item.amount)) for item in existing), Decimal("0"))
        if already_requested + payload.amount > Decimal(str(invoice.total_amount)):
            raise HTTPException(422, "Cheque requests cannot exceed the approved invoice total")

    supplier = db.get(ProcurementSupplier, invoice.supplier_id)
    if supplier is None or supplier.company_id != company_id:
        raise HTTPException(404, "Invoice supplier not found")
    po_number = None
    if invoice.purchase_order_id:
        po = db.get(PurchaseOrder, invoice.purchase_order_id)
        po_number = po.po_number if po else None
    elif invoice.manual_purchase_order_id:
        po = db.get(ManualPurchaseOrder, invoice.manual_purchase_order_id)
        po_number = po.po_number if po else None

    row = ChequeRequest(
        id=str(uuid4()),
        company_id=company_id,
        invoice_id=invoice.id,
        installment_id=installment.id if installment else None,
        request_number=f"CHQ-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:6].upper()}",
        supplier_name_snapshot=supplier.name,
        invoice_number_snapshot=invoice.invoice_number,
        purchase_order_number_snapshot=po_number,
        amount=payload.amount,
        currency=invoice.currency,
        reason=payload.reason.strip(),
        status="pending_procurement_approval",
        created_by=user.id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _cheque_out(db, row)


def _review_cheque_request(company_id: str, request_id: str, payload: ChequeRequestReview, db: Session, user: User, decision: str):
    _cheque_member(db, company_id, user, CHEQUE_APPROVE_ROLES)
    row = db.scalar(
        select(ChequeRequest).where(
            ChequeRequest.id == request_id,
            ChequeRequest.company_id == company_id,
        ).with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Cheque request not found")
    if row.status != "pending_procurement_approval":
        raise HTTPException(409, "Only cheque requests awaiting procurement approval can be reviewed")
    if row.created_by == user.id:
        raise HTTPException(403, "The request creator cannot approve or reject their own cheque request")
    if decision == "rejected" and not (payload.note and payload.note.strip()):
        raise HTTPException(422, "A reason is required when rejecting a cheque request")
    row.status = decision
    row.reviewed_by = user.id
    row.reviewed_at = datetime.now(timezone.utc)
    row.review_note = payload.note.strip() if payload.note else None
    db.commit()
    db.refresh(row)
    return _cheque_out(db, row)


@router.post("/cheque-requests/{request_id}/approve")
def approve_cheque_request(company_id: str, request_id: str, payload: ChequeRequestReview, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _review_cheque_request(company_id, request_id, payload, db, user, "approved")


@router.post("/cheque-requests/{request_id}/reject")
def reject_cheque_request(company_id: str, request_id: str, payload: ChequeRequestReview, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _review_cheque_request(company_id, request_id, payload, db, user, "rejected")


@router.post("/cheque-requests/{request_id}/execute")
def execute_cheque_request(company_id: str, request_id: str, payload: ChequeRequestExecution, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _cheque_member(db, company_id, user, CHEQUE_EXECUTE_ROLES)
    row = db.scalar(
        select(ChequeRequest).where(
            ChequeRequest.id == request_id,
            ChequeRequest.company_id == company_id,
        ).with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Cheque request not found")
    if row.status != "approved":
        raise HTTPException(409, "Only procurement-approved cheque requests can be executed by accounts")
    row.status = "executed"
    row.cheque_number = payload.cheque_number.strip()
    row.execution_note = payload.note.strip() if payload.note else None
    row.executed_by = user.id
    row.executed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _cheque_out(db, row)
