"""Company-owned deployment preferences for NOVA Infrastructure Manager.

This first slice stores hosting intent only. It does not connect to, inspect, or
execute commands on customer infrastructure and never stores credentials.
"""
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db import Base, get_db
from app.models import User
from app.procurement.models import Company, CompanyMembership
from app.security import get_current_user

router = APIRouter(prefix="/procurement", tags=["NOVA Infrastructure Manager"])
READ_ROLES = {
    "company_admin", "procurement_manager", "procurement_user",
    "finance_manager", "finance_user", "accountant", "accounts_clerk",
    "hr_manager", "hr_user", "project_manager", "project_user",
    "warehouse_manager", "warehouse_user", "operations_manager",
    "department_manager", "viewer", "employee",
}
ADMIN_ROLES = {"company_admin"}
DATA_CLASSES = {
    "business_records", "employee_records", "financial_records",
    "supplier_records", "customer_records", "documents", "audit_logs",
}


def _now():
    return datetime.now(timezone.utc)


class CompanyInfrastructureProfile(Base):
    __tablename__ = "company_infrastructure_profiles"
    __table_args__ = (UniqueConstraint("company_id", name="uq_company_infrastructure_profile"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    deployment_mode: Mapped[str] = mapped_column(String(40), nullable=False, default="cloud_hosted")
    data_region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    data_classes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    backup_mode: Mapped[str] = mapped_column(String(40), nullable=False, default="provider_managed")
    encryption_mode: Mapped[str] = mapped_column(String(40), nullable=False, default="provider_managed")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="planning")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)


class CompanyInfrastructureAudit(Base):
    __tablename__ = "company_infrastructure_audits"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id: Mapped[str] = mapped_column(ForeignKey("company_infrastructure_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)


class InfrastructureProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deployment_mode: Literal["cloud_hosted", "customer_hosted", "customer_managed_database", "hybrid"]
    data_region: str | None = Field(default=None, max_length=100)
    data_classes: list[str] = Field(default_factory=list, max_length=7)
    backup_mode: Literal["provider_managed", "customer_managed", "encrypted_daily", "hybrid"]
    encryption_mode: Literal["provider_managed", "customer_managed_key", "hybrid"]
    
    @classmethod
    def validate_data_classes(cls, values):
        return values


def _member(db: Session, company_id: str, user: User):
    company = db.get(Company, company_id)
    if company is None or not company.is_active:
        raise HTTPException(status_code=404, detail="Company not found")
    membership = db.scalar(select(CompanyMembership).where(
        CompanyMembership.company_id == company_id,
        CompanyMembership.user_id == user.id,
        CompanyMembership.is_active.is_(True),
    ))
    if membership is None or membership.role not in READ_ROLES:
        raise HTTPException(status_code=403, detail="Active company membership is required")
    return membership


def _out(profile: CompanyInfrastructureProfile):
    return {
        "id": profile.id,
        "company_id": profile.company_id,
        "deployment_mode": profile.deployment_mode,
        "data_region": profile.data_region,
        "data_classes": list(profile.data_classes or []),
        "backup_mode": profile.backup_mode,
        "encryption_mode": profile.encryption_mode,
        "status": profile.status,
        "created_at": profile.created_at,
        "updated_at": profile.updated_at,
    }


@router.get("/companies/{company_id}/infrastructure/profile")
def get_infrastructure_profile(
    company_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _member(db, company_id, user)
    profile = db.scalar(select(CompanyInfrastructureProfile).where(
        CompanyInfrastructureProfile.company_id == company_id
    ))
    if profile is None:
        return {"company_id": company_id, "configured": False, "status": "not_configured"}
    return {"configured": True, **_out(profile)}


@router.put("/companies/{company_id}/infrastructure/profile")
def save_infrastructure_profile(
    company_id: str,
    payload: InfrastructureProfileInput,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    membership = _member(db, company_id, user)
    if membership.role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Only the company owner/admin can change infrastructure preferences")
    invalid_classes = sorted(set(payload.data_classes) - DATA_CLASSES)
    if invalid_classes or len(payload.data_classes) != len(set(payload.data_classes)):
        raise HTTPException(status_code=422, detail="Unsupported or duplicate data class")
    profile = db.scalar(select(CompanyInfrastructureProfile).where(
        CompanyInfrastructureProfile.company_id == company_id
    ))
    creating = profile is None
    if creating:
        profile = CompanyInfrastructureProfile(company_id=company_id, created_by=user.id, updated_by=user.id)
        db.add(profile)
        db.flush()
    previous = {
        "deployment_mode": profile.deployment_mode,
        "data_region": profile.data_region,
        "data_classes": list(profile.data_classes or []),
        "backup_mode": profile.backup_mode,
        "encryption_mode": profile.encryption_mode,
    }
    profile.deployment_mode = payload.deployment_mode
    profile.data_region = payload.data_region.strip() if payload.data_region else None
    profile.data_classes = payload.data_classes
    profile.backup_mode = payload.backup_mode
    profile.encryption_mode = payload.encryption_mode
    profile.updated_by = user.id
    profile.updated_at = _now()
    # This is a desired-state profile, not proof of a connected or deployed customer server.
    profile.status = "planning"
    db.add(CompanyInfrastructureAudit(
        company_id=company_id,
        profile_id=profile.id,
        actor_id=user.id,
        action="profile_created" if creating else "profile_updated",
        details={"previous": previous, "new": {
            "deployment_mode": profile.deployment_mode,
            "data_region": profile.data_region,
            "data_classes": list(profile.data_classes or []),
            "backup_mode": profile.backup_mode,
            "encryption_mode": profile.encryption_mode,
        }},
    ))
    db.commit()
    db.refresh(profile)
    return {"configured": True, **_out(profile),
            "notice": "Preferences saved only. No customer server has been connected or changed."}
