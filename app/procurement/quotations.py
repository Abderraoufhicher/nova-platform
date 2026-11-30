
"""Supplier quotation submission and comparison endpoints."""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.models import (
    Company,
    CompanyMembership,
    ProcurementQuotation,
    ProcurementQuotationItem,
    ProcurementRFQ,
    ProcurementRFQItem,
    ProcurementRFQSupplier,
    ProcurementSupplier,
)
from app.procurement.schemas import (
    ProcurementQuotationCreate,
    ProcurementQuotationOut,
)
from app.security import get_current_user

router = APIRouter(prefix="/procurement", tags=["Procurement Quotations"])

WRITE_ROLES = ("company_admin", "procurement_manager", "procurement_user")
CENT = Decimal("0.0001")


def now_utc():
    return datetime.now(timezone.utc)


def require_company_access(db, company_id, user, write=False):
    company = db.get(Company, company_id)
    if company is None or not company.is_active:
        raise HTTPException(404, "Company not found")

    membership = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.company_id == company_id,
            CompanyMembership.user_id == user.id,
            CompanyMembership.is_active.is_(True),
        )
    )

    if membership is None:
        raise HTTPException(403, "You are not an active member of this company")

    if write and membership.role not in WRITE_ROLES:
        raise HTTPException(403, "You do not have permission to manage quotations")

    return membership


def get_rfq_or_404(db, company_id, rfq_id, lock=False):
    statement = select(ProcurementRFQ).where(
        ProcurementRFQ.id == rfq_id,
        ProcurementRFQ.company_id == company_id,
    )
    if lock:
        statement = statement.with_for_update()

    rfq = db.scalar(statement)
    if rfq is None:
        raise HTTPException(404, "RFQ not found")
    return rfq


def quotation_response(db, quotation):
    items = list(
        db.scalars(
            select(ProcurementQuotationItem)
            .where(ProcurementQuotationItem.quotation_id == quotation.id)
            .order_by(ProcurementQuotationItem.id)
        ).all()
    )

    return ProcurementQuotationOut(
        id=quotation.id,
        rfq_supplier_id=quotation.rfq_supplier_id,
        quotation_number=quotation.quotation_number,
        status=quotation.status,
        currency=quotation.currency,
        subtotal=quotation.subtotal,
        tax_amount=quotation.tax_amount,
        discount_amount=quotation.discount_amount,
        total_amount=quotation.total_amount,
        delivery_days=quotation.delivery_days,
        payment_terms=quotation.payment_terms,
        delivery_terms=quotation.delivery_terms,
        validity_until=quotation.validity_until,
        supplier_notes=quotation.supplier_notes,
        received_at=quotation.received_at,
        created_at=quotation.created_at,
        items=items,
    )


@router.post(
    "/companies/{company_id}/rfqs/{rfq_id}/suppliers/{rfq_supplier_id}/quotation",
    response_model=ProcurementQuotationOut,
    status_code=201,
)
def create_quotation(
    company_id: str,
    rfq_id: str,
    rfq_supplier_id: str,
    payload: ProcurementQuotationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_company_access(db, company_id, user, write=True)

    rfq = get_rfq_or_404(db, company_id, rfq_id, lock=True)

    if rfq.status != "issued":
        raise HTTPException(
            409,
            "Quotations can only be submitted for issued RFQs",
        )

    if rfq.closing_at is not None:
        closing_at = rfq.closing_at
        if closing_at.tzinfo is None:
            closing_at = closing_at.replace(tzinfo=timezone.utc)
        if closing_at <= now_utc():
            raise HTTPException(409, "The RFQ submission deadline has passed")

    invitation = db.scalar(
        select(ProcurementRFQSupplier)
        .where(
            ProcurementRFQSupplier.id == rfq_supplier_id,
            ProcurementRFQSupplier.rfq_id == rfq_id,
        )
        .with_for_update()
    )

    if invitation is None:
        raise HTTPException(404, "Supplier invitation not found for this RFQ")

    supplier = db.scalar(
        select(ProcurementSupplier).where(
            ProcurementSupplier.id == invitation.supplier_id,
            ProcurementSupplier.company_id == company_id,
            ProcurementSupplier.is_active.is_(True),
        )
    )

    if supplier is None:
        raise HTTPException(404, "Supplier not found in this company or inactive")

    existing = db.scalar(
        select(ProcurementQuotation).where(
            ProcurementQuotation.rfq_supplier_id == rfq_supplier_id
        )
    )
    if existing is not None:
        raise HTTPException(
            409,
            "A quotation has already been submitted for this invitation",
        )

    rfq_items = list(
        db.scalars(
            select(ProcurementRFQItem).where(
                ProcurementRFQItem.rfq_id == rfq_id
            )
        ).all()
    )

    allowed_ids = {item.id for item in rfq_items}
    submitted_ids = [item.rfq_item_id for item in payload.items]

    if len(submitted_ids) != len(set(submitted_ids)):
        raise HTTPException(422, "Duplicate RFQ item entries are not allowed")

    if set(submitted_ids) != allowed_ids:
        raise HTTPException(
            422,
            "Quotation must include every RFQ item and no unrelated items",
        )

    if payload.currency != rfq.currency:
        raise HTTPException(422, "Quotation currency must match the RFQ currency")

    line_items = []
    subtotal = Decimal("0")

    for item in payload.items:
        line_total = (item.quantity * item.unit_price).quantize(
            CENT,
            rounding=ROUND_HALF_UP,
        )
        subtotal += line_total
        line_items.append((item, line_total))

    subtotal = subtotal.quantize(CENT, rounding=ROUND_HALF_UP)
    tax_amount = payload.tax_amount.quantize(CENT, rounding=ROUND_HALF_UP)
    discount_amount = payload.discount_amount.quantize(
        CENT,
        rounding=ROUND_HALF_UP,
    )

    if discount_amount > subtotal + tax_amount:
        raise HTTPException(
            422,
            "Discount cannot exceed subtotal plus tax",
        )

    total_amount = (
        subtotal + tax_amount - discount_amount
    ).quantize(CENT, rounding=ROUND_HALF_UP)

    quotation = ProcurementQuotation(
        rfq_supplier_id=rfq_supplier_id,
        quotation_number=payload.quotation_number,
        status="submitted",
        currency=payload.currency,
        subtotal=subtotal,
        tax_amount=tax_amount,
        discount_amount=discount_amount,
        total_amount=total_amount,
        delivery_days=payload.delivery_days,
        payment_terms=payload.payment_terms,
        delivery_terms=payload.delivery_terms,
        validity_until=payload.validity_until,
        supplier_notes=payload.supplier_notes,
        received_at=now_utc(),
    )

    try:
        db.add(quotation)
        db.flush()

        db.add_all(
            [
                ProcurementQuotationItem(
                    quotation_id=quotation.id,
                    rfq_item_id=item.rfq_item_id,
                    quoted_description=item.quoted_description,
                    quoted_specification=item.quoted_specification,
                    quantity=item.quantity,
                    unit=item.unit,
                    unit_price=item.unit_price,
                    line_total=line_total,
                    currency=payload.currency,
                    lead_time_days=item.lead_time_days,
                    notes=item.notes,
                )
                for item, line_total in line_items
            ]
        )

        invitation.responded_at = now_utc()
        invitation.invitation_status = "responded"

        db.commit()
        db.refresh(quotation)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "A quotation already exists or the submitted data conflicts",
        )

    return quotation_response(db, quotation)


@router.get(
    "/companies/{company_id}/rfqs/{rfq_id}/quotations",
    response_model=list[ProcurementQuotationOut],
)
def list_quotations(
    company_id: str,
    rfq_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_company_access(db, company_id, user)
    get_rfq_or_404(db, company_id, rfq_id)

    statement = (
        select(ProcurementQuotation)
        .join(
            ProcurementRFQSupplier,
            ProcurementRFQSupplier.id
            == ProcurementQuotation.rfq_supplier_id,
        )
        .where(ProcurementRFQSupplier.rfq_id == rfq_id)
        .order_by(ProcurementQuotation.received_at.asc())
    )

    quotations = list(db.scalars(statement).all())
    return [
        quotation_response(db, quotation)
        for quotation in quotations
    ]


@router.get(
    "/companies/{company_id}/rfqs/{rfq_id}/quotations/{quotation_id}",
    response_model=ProcurementQuotationOut,
)
def get_quotation(
    company_id: str,
    rfq_id: str,
    quotation_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_company_access(db, company_id, user)
    get_rfq_or_404(db, company_id, rfq_id)

    quotation = db.scalar(
        select(ProcurementQuotation)
        .join(
            ProcurementRFQSupplier,
            ProcurementRFQSupplier.id
            == ProcurementQuotation.rfq_supplier_id,
        )
        .where(
            ProcurementQuotation.id == quotation_id,
            ProcurementRFQSupplier.rfq_id == rfq_id,
        )
    )

    if quotation is None:
        raise HTTPException(404, "Quotation not found")

    return quotation_response(db, quotation)
