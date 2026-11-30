
"""Company-scoped procurement API routes for NOVA."""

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
    ProcurementSupplier,
    PurchaseRequest,
    PurchaseRequestItem,
)
from app.procurement.schemas import (
    CompanyCreate,
    CompanyOut,
    PurchaseRequestCreate,
    PurchaseRequestItemOut,
    PurchaseRequestOut,
    SupplierCreate,
    SupplierOut,
)
from app.security import get_current_user

router = APIRouter(prefix="/procurement", tags=["Procurement"])


def require_membership(
    company_id: str,
    db: Session,
    user: User,
    allowed_roles: tuple[str, ...] | None = None,
) -> CompanyMembership:
    """Verify active company access and optionally restrict roles."""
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

    if allowed_roles is not None and membership.role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to perform this action",
        )

    return membership


@router.post(
    "/companies",
    response_model=CompanyOut,
    status_code=status.HTTP_201_CREATED,
)
def create_company(
    payload: CompanyCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    company = Company(
        name=payload.name,
        legal_name=payload.legal_name,
        country=payload.country,
        currency=payload.currency,
    )
    db.add(company)

    try:
        db.flush()
        membership = CompanyMembership(
            company_id=company.id,
            user_id=user.id,
            role="company_admin",
            is_active=True,
        )
        db.add(membership)
        db.commit()
        db.refresh(company)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create company",
        )

    return company


@router.get("/companies", response_model=list[CompanyOut])
def list_companies(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    statement = (
        select(Company)
        .join(
            CompanyMembership,
            CompanyMembership.company_id == Company.id,
        )
        .where(
            CompanyMembership.user_id == user.id,
            CompanyMembership.is_active.is_(True),
            Company.is_active.is_(True),
        )
        .order_by(Company.name)
    )
    return list(db.scalars(statement).all())


@router.post(
    "/companies/{company_id}/suppliers",
    response_model=SupplierOut,
    status_code=status.HTTP_201_CREATED,
)
def create_supplier(
    company_id: str,
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_membership(
        company_id,
        db,
        user,
        allowed_roles=(
            "company_admin",
            "procurement_manager",
            "procurement_user",
        ),
    )

    supplier = ProcurementSupplier(
        company_id=company_id,
        supplier_code=payload.supplier_code,
        name=payload.name,
        country=payload.country,
        email=payload.email,
        phone=payload.phone,
        whatsapp=payload.whatsapp,
        address=payload.address,
        notes=payload.notes,
    )
    db.add(supplier)

    try:
        db.commit()
        db.refresh(supplier)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Supplier code already exists for this company",
        )

    return supplier


@router.get(
    "/companies/{company_id}/suppliers",
    response_model=list[SupplierOut],
)
def list_suppliers(
    company_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_membership(company_id, db, user)

    statement = (
        select(ProcurementSupplier)
        .where(
            ProcurementSupplier.company_id == company_id,
            ProcurementSupplier.is_active.is_(True),
        )
        .order_by(ProcurementSupplier.name)
    )
    return list(db.scalars(statement).all())


@router.post(
    "/companies/{company_id}/purchase-requests",
    response_model=PurchaseRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def create_purchase_request(
    company_id: str,
    payload: PurchaseRequestCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_membership(
        company_id,
        db,
        user,
        allowed_roles=(
            "company_admin",
            "procurement_manager",
            "procurement_user",
            "requester",
        ),
    )

    request = PurchaseRequest(
        company_id=company_id,
        request_number=(
            f"PR-{datetime.now(timezone.utc):%Y%m%d}-"
            f"{uuid4().hex[:8].upper()}"
        ),
        requested_by=user.id,
        department=payload.department,
        description=payload.description,
        priority=payload.priority,
        status="draft",
        required_date=payload.required_date,
    )
    db.add(request)

    try:
        db.flush()

        items = [
            PurchaseRequestItem(
                purchase_request_id=request.id,
                item_description=item.item_description,
                specification=item.specification,
                quantity=item.quantity,
                unit=item.unit,
                estimated_unit_price=item.estimated_unit_price,
                currency=item.currency,
                notes=item.notes,
            )
            for item in payload.items
        ]
        db.add_all(items)
        db.commit()
        db.refresh(request)

        for item in items:
            db.refresh(item)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Could not create purchase request",
        )

    return PurchaseRequestOut(
        id=request.id,
        company_id=request.company_id,
        request_number=request.request_number,
        requested_by=request.requested_by,
        department=request.department,
        description=request.description,
        priority=request.priority,
        status=request.status,
        required_date=request.required_date,
        created_at=request.created_at,
        items=[
            PurchaseRequestItemOut.model_validate(item)
            for item in items
        ],
    )


@router.get(
    "/companies/{company_id}/purchase-requests",
    response_model=list[PurchaseRequestOut],
)
def list_purchase_requests(
    company_id: str,
    request_status: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    membership = require_membership(company_id, db, user)

    statement = select(PurchaseRequest).where(
        PurchaseRequest.company_id == company_id
    )

    if membership.role == "requester":
        statement = statement.where(
            PurchaseRequest.requested_by == user.id
        )

    if request_status:
        statement = statement.where(
            PurchaseRequest.status == request_status
        )

    statement = statement.order_by(PurchaseRequest.created_at.desc())
    requests = list(db.scalars(statement).all())

    results = []

    for request in requests:
        items = list(
            db.scalars(
                select(PurchaseRequestItem).where(
                    PurchaseRequestItem.purchase_request_id == request.id
                )
            ).all()
        )

        results.append(
            PurchaseRequestOut(
                id=request.id,
                company_id=request.company_id,
                request_number=request.request_number,
                requested_by=request.requested_by,
                department=request.department,
                description=request.description,
                priority=request.priority,
                status=request.status,
                required_date=request.required_date,
                created_at=request.created_at,
                items=[
                    PurchaseRequestItemOut.model_validate(item)
                    for item in items
                ],
            )
        )

    return results
