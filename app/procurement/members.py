
"""Company membership administration endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.models import Company, CompanyMembership
from app.procurement.schemas import (
    MembershipOut,
    MembershipRoleUpdate,
)
from app.procurement.router import require_membership
from app.security import get_current_user

router = APIRouter(
    prefix="/procurement/companies/{company_id}/members",
    tags=["Company Members"],
)


def get_membership_or_404(
    db: Session,
    company_id: str,
    membership_id: str,
) -> CompanyMembership:
    membership = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.id == membership_id,
            CompanyMembership.company_id == company_id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company membership not found",
        )
    return membership


def ensure_another_active_admin(
    db: Session,
    company_id: str,
    target: CompanyMembership,
) -> None:
    """Prevent removing the final active administrator.

    Locking the company row serializes concurrent administrator changes
    for the same company on databases that support SELECT FOR UPDATE.
    """
    if target.role != "company_admin" or not target.is_active:
        return

    company = db.scalar(
        select(Company)
        .where(Company.id == company_id)
        .with_for_update()
    )

    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found",
        )

    admin_count = db.scalar(
        select(func.count()).select_from(CompanyMembership).where(
            CompanyMembership.company_id == company_id,
            CompanyMembership.role == "company_admin",
            CompanyMembership.is_active.is_(True),
        )
    )

    if admin_count <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The company must have at least one active administrator",
        )


@router.get("", response_model=list[MembershipOut])
def list_members(
    company_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_membership(
        company_id,
        db,
        user,
        allowed_roles=("company_admin",),
    )

    statement = (
        select(CompanyMembership)
        .where(CompanyMembership.company_id == company_id)
        .order_by(CompanyMembership.created_at.asc())
    )
    return list(db.scalars(statement).all())


@router.patch(
    "/{membership_id}/role",
    response_model=MembershipOut,
)
def update_member_role(
    company_id: str,
    membership_id: str,
    payload: MembershipRoleUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_membership(
        company_id,
        db,
        user,
        allowed_roles=("company_admin",),
    )

    target = get_membership_or_404(
        db,
        company_id,
        membership_id,
    )

    if target.role == "company_admin" and payload.role != "company_admin":
        ensure_another_active_admin(db, company_id, target)

    target.role = payload.role

    db.commit()
    db.refresh(target)
    return target


@router.patch(
    "/{membership_id}/deactivate",
    response_model=MembershipOut,
)
def deactivate_member(
    company_id: str,
    membership_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_membership(
        company_id,
        db,
        user,
        allowed_roles=("company_admin",),
    )

    target = get_membership_or_404(
        db,
        company_id,
        membership_id,
    )

    if target.is_active:
        ensure_another_active_admin(db, company_id, target)
        target.is_active = False

    db.commit()
    db.refresh(target)
    return target
