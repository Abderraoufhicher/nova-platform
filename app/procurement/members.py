
"""Company membership administration and employee permissions."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.award_models import MembershipPermissionAudit
from app.procurement.member_schemas import (
    MembershipOut,
    MembershipPermissionUpdate,
    MembershipRoleUpdate,
)
from app.procurement.models import Company, CompanyMembership
from app.procurement.router import require_membership
from app.security import get_current_user


router = APIRouter(
    prefix="/procurement/companies/{company_id}/members",
    tags=["Company Members"],
)


class MembershipPermissionAuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    membership_id: str
    actor_id: int
    target_user_id: int
    action: str
    before_state: dict
    after_state: dict
    created_at: datetime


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
    """Prevent removing the final active company administrator."""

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


def require_membership_manager(
    company_id: str,
    db: Session,
    user: User,
) -> CompanyMembership:
    """Only company admins and procurement managers may delegate awards."""

    return require_membership(
        company_id,
        db,
        user,
        allowed_roles=("company_admin", "procurement_manager"),
    )


def record_permission_change(
    db: Session,
    company_id: str,
    target: CompanyMembership,
    actor: User,
    action: str,
    before_state: dict[str, Any],
    after_state: dict[str, Any],
) -> None:
    db.add(
        MembershipPermissionAudit(
            company_id=company_id,
            membership_id=target.id,
            actor_id=actor.id,
            target_user_id=target.user_id,
            action=action,
            before_state=before_state,
            after_state=after_state,
        )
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
        allowed_roles=("company_admin", "procurement_manager"),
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

    # A user who is no longer a procurement user must not retain
    # delegated award approval if their role is changed.
    if (
        target.role == "procurement_user"
        and payload.role != "procurement_user"
        and target.can_approve_awards
    ):
        before_state = {
            "role": target.role,
            "can_approve_awards": True,
        }

        target.can_approve_awards = False

        record_permission_change(
            db=db,
            company_id=company_id,
            target=target,
            actor=user,
            action="award_approval_revoked_role_change",
            before_state=before_state,
            after_state={
                "role": payload.role,
                "can_approve_awards": False,
            },
        )

    target.role = payload.role

    db.commit()
    db.refresh(target)

    return target


@router.patch(
    "/{membership_id}/award-permission",
    response_model=MembershipOut,
)
def update_member_award_permission(
    company_id: str,
    membership_id: str,
    payload: MembershipPermissionUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    actor_membership = require_membership_manager(
        company_id,
        db,
        user,
    )

    target = get_membership_or_404(
        db,
        company_id,
        membership_id,
    )

    if not target.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot change permissions of an inactive employee",
        )

    if target.user_id == user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot grant or change your own award permission",
        )

    if target.role != "procurement_user":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Award approval delegation is only available "
                "for procurement users"
            ),
        )

    # Procurement managers can delegate only to procurement users.
    # Company admins can also manage this permission.
    if actor_membership.role not in (
        "company_admin",
        "procurement_manager",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot manage employee award permissions",
        )

    new_value = payload.can_approve_awards
    old_value = bool(target.can_approve_awards)

    if new_value == old_value:
        return target

    before_state = {
        "role": target.role,
        "can_approve_awards": old_value,
    }

    target.can_approve_awards = new_value

    after_state = {
        "role": target.role,
        "can_approve_awards": new_value,
    }

    record_permission_change(
        db=db,
        company_id=company_id,
        target=target,
        actor=user,
        action=(
            "award_approval_granted"
            if new_value
            else "award_approval_revoked"
        ),
        before_state=before_state,
        after_state=after_state,
    )

    db.commit()
    db.refresh(target)

    return target


@router.get(
    "/permission-audit",
    response_model=list[MembershipPermissionAuditOut],
)
def list_permission_audit(
    company_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    require_membership_manager(
        company_id,
        db,
        user,
    )

    statement = (
        select(MembershipPermissionAudit)
        .where(MembershipPermissionAudit.company_id == company_id)
        .order_by(MembershipPermissionAudit.created_at.desc())
        .limit(200)
    )

    return list(db.scalars(statement).all())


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
