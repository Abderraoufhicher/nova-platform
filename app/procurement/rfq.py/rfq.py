
"""RFQ lifecycle API for NOVA procurement."""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.models import (
    Company,
    CompanyMembership,
    ProcurementRFQ,
    ProcurementRFQItem,
    ProcurementRFQSupplier,
    ProcurementSupplier,
    PurchaseRequest,
    PurchaseRequestItem,
)
from app.procurement.schemas import (
    ProcurementRFQCreate,
    ProcurementRFQItemOut,
    ProcurementRFQOut,
    ProcurementRFQSupplierOut,
)
from app.security import get_current_user

router = APIRouter(prefix="/procurement", tags=["Procurement RFQs"])

RFQ_WRITE_ROLES = (
    "company_admin",
    "procurement_manager",
    "procurement_user",
)


def require_company_access(
    db: Session,
    company_id: str,
    user: User,
    write: bool = False,
) -> CompanyMembership:
    company = db.get(Company, company_id)

    if company is None or not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found",
        )

    membership = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.company_id == company_id,
            CompanyMembership.user_id == user.id,
            CompanyMembership.is_active.is_(True),
        )
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not an active member of this company",
        )

    if write and membership.role not in RFQ_WRITE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to manage RFQs",
        )

    return membership


def get_rfq_or_404(
    db: Session,
    company_id: str,
    rfq_id: str,
) -> ProcurementRFQ:
    rfq = db.scalar(
        select(ProcurementRFQ).where(
            ProcurementRFQ.id == rfq_id,
            ProcurementRFQ.company_id == company_id,
        )
    )

    if rfq is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="RFQ not found",
        )

    return rfq


def build_rfq_response(
    db: Session,
    rfq: ProcurementRFQ,
) -> ProcurementRFQOut:
    items = list(
        db.scalars(
            select(ProcurementRFQItem)
            .where(ProcurementRFQItem.rfq_id == rfq.id)
            .order_by(ProcurementRFQItem.id)
        ).all()
    )

    suppliers = list(
        db.scalars(
            select(ProcurementRFQSupplier)
            .where(ProcurementRFQSupplier.rfq_id == rfq.id)
            .order_by(ProcurementRFQSupplier.created_at)
        ).all()
    )

    return ProcurementRFQOut(
        id=rfq.id,
        company_id=rfq.company_id,
        purchase_request_id=rfq.purchase_request_id,
        rfq_number=rfq.rfq_number,
        title=rfq.title,
        description=rfq.description,
        status=rfq.status,
        currency=rfq.currency,
        delivery_location=rfq.delivery_location,
        delivery_terms=rfq.delivery_terms,
        payment_terms=rfq.payment_terms,
        closing_at=rfq.closing_at,
        issued_at=rfq.issued_at,
        created_by=rfq.created_by,
        created_at=rfq.created_at,
        updated_at=rfq.updated_at,
        items=[
            ProcurementRFQItemOut.model_validate(item)
            for item in items
        ],
        suppliers=[
            ProcurementRFQSupplierOut.model_validate(supplier)
            for supplier in suppliers
        ],
    )


@router.post(
    "/companies/{company_id}/rfqs",
    response_model=ProcurementRFQOut,
    status_code=status.HTTP_201_CREATED,
)
def create_rfq(
    company_id: str,
    payload: ProcurementRFQCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_company_access(db, company_id, user, write=True)

    purchase_request = db.scalar(
        select(PurchaseRequest).where(
            PurchaseRequest.id == payload.purchase_request_id,
            PurchaseRequest.company_id == company_id,
        )
    )

    if purchase_request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase request not found in this company",
        )

    if purchase_request.status in ("cancelled", "rejected"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot create an RFQ from a cancelled or rejected request",
        )

    request_items = list(
        db.scalars(
            select(PurchaseRequestItem).where(
                PurchaseRequestItem.purchase_request_id
                == purchase_request.id
            )
        ).all()
    )

    if not request_items:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Purchase request has no items",
        )

    if (
        payload.closing_at is not None
        and payload.closing_at <= datetime.now(timezone.utc)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="RFQ closing date must be in the future",
        )

    suppliers = list(
        db.scalars(
            select(ProcurementSupplier).where(
                ProcurementSupplier.company_id == company_id,
                ProcurementSupplier.id.in_(payload.supplier_ids),
                ProcurementSupplier.is_active.is_(True),
            )
        ).all()
    )

    if len(suppliers) != len(payload.supplier_ids):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="One or more suppliers are invalid or inactive",
        )

    rfq = ProcurementRFQ(
        company_id=company_id,
        purchase_request_id=purchase_request.id,
        rfq_number=(
            f"RFQ-{datetime.now(timezone.utc):%Y%m%d}-"
            f"{uuid4().hex[:8].upper()}"
        ),
        title=payload.title,
        description=payload.description,
        status="draft",
        currency=payload.currency,
        delivery_location=payload.delivery_location,
        delivery_terms=payload.delivery_terms,
        payment_terms=payload.payment_terms,
        closing_at=payload.closing_at,
        created_by=user.id,
    )

    try:
        db.add(rfq)
        db.flush()

        rfq_items = [
            ProcurementRFQItem(
                rfq_id=rfq.id,
                source_purchase_request_item_id=item.id,
                item_description=item.item_description,
                specification=item.specification,
                quantity=item.quantity,
                unit=item.unit,
                currency=payload.currency,
                notes=item.notes,
            )
            for item in request_items
        ]

        invitations = [
            ProcurementRFQSupplier(
                rfq_id=rfq.id,
                supplier_id=supplier.id,
                invitation_status="pending",
                communication_channel="email",
            )
            for supplier in suppliers
        ]

        db.add_all(rfq_items)
        db.add_all(invitations)
        db.commit()
        db.refresh(rfq)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create RFQ",
        )

    return build_rfq_response(db, rfq)


@router.get(
    "/companies/{company_id}/rfqs",
    response_model=list[ProcurementRFQOut],
)
def list_rfqs(
    company_id: str,
    rfq_status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_company_access(db, company_id, user)

    statement = select(ProcurementRFQ).where(
        ProcurementRFQ.company_id == company_id
    )

    if rfq_status is not None:
        statement = statement.where(
            ProcurementRFQ.status == rfq_status
        )

    statement = statement.order_by(
        ProcurementRFQ.created_at.desc()
    )

    rfqs = list(db.scalars(statement).all())

    return [
        build_rfq_response(db, rfq)
        for rfq in rfqs
    ]


@router.get(
    "/companies/{company_id}/rfqs/{rfq_id}",
    response_model=ProcurementRFQOut,
)
def get_rfq(
    company_id: str,
    rfq_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_company_access(db, company_id, user)
    rfq = get_rfq_or_404(db, company_id, rfq_id)

    return build_rfq_response(db, rfq)


@router.post(
    "/companies/{company_id}/rfqs/{rfq_id}/issue",
    response_model=ProcurementRFQOut,
)
def issue_rfq(
    company_id: str,
    rfq_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_company_access(db, company_id, user, write=True)
    rfq = get_rfq_or_404(db, company_id, rfq_id)

    if rfq.status != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft RFQs can be issued",
        )

    item_count = db.scalar(
        select(ProcurementRFQItem.id)
        .where(ProcurementRFQItem.rfq_id == rfq.id)
        .limit(1)
    )

    supplier_count = db.scalar(
        select(ProcurementRFQSupplier.id)
        .where(ProcurementRFQSupplier.rfq_id == rfq.id)
        .limit(1)
    )

    if item_count is None or supplier_count is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="RFQ must contain at least one item and one supplier",
        )

    if (
        rfq.closing_at is not None
        and rfq.closing_at <= datetime.now(timezone.utc)
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="RFQ closing date has already passed",
        )

    rfq.status = "issued"
    rfq.issued_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(rfq)

    return build_rfq_response(db, rfq)


@router.post(
    "/companies/{company_id}/rfqs/{rfq_id}/close",
    response_model=ProcurementRFQOut,
)
def close_rfq(
    company_id: str,
    rfq_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_company_access(db, company_id, user, write=True)
    rfq = get_rfq_or_404(db, company_id, rfq_id)

    if rfq.status != "issued":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only issued RFQs can be closed",
        )

    rfq.status = "closed"

    db.commit()
    db.refresh(rfq)

    return build_rfq_response(db, rfq)
