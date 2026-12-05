"""Company-scoped NOVA Developer intake and approval API.

No endpoint in this module can modify NOVA Core or execute generated code.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.models import Company, CompanyMembership
from app.procurement.developer_models import CompanyDevelopmentRequest, CompanyDevelopmentAudit
from app.security import get_current_user

router = APIRouter(prefix="/procurement", tags=["NOVA Developer"])

READ_ROLES = ("company_admin", "procurement_manager", "procurement_user")
REQUEST_ROLES = ("company_admin", "procurement_manager")
APPROVAL_ROLES = ("company_admin",)


class DevelopmentRequestCreate(BaseModel):
    request_text: str = Field(min_length=10, max_length=12000)
    language: str = Field(default="ar", pattern="^(ar|fr|en)$")


class DevelopmentDecision(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


def _membership(db: Session, company_id: str, user: User):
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


def _out(item: CompanyDevelopmentRequest):
    return {
        "id": item.id,
        "company_id": item.company_id,
        "request_text": item.request_text,
        "language": item.language,
        "status": item.status,
        "proposed_plan": item.proposed_plan,
        "implementation_summary": item.implementation_summary,
        "test_report": item.test_report,
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "approved_at": item.approved_at,
    }


@router.get("/companies/{company_id}/developer/requests")
def list_development_requests(company_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _membership(db, company_id, user)
    rows = db.scalars(
        select(CompanyDevelopmentRequest)
        .where(CompanyDevelopmentRequest.company_id == company_id)
        .order_by(CompanyDevelopmentRequest.created_at.desc())
        .limit(100)
    ).all()
    return [_out(row) for row in rows]


@router.post("/companies/{company_id}/developer/requests", status_code=201)
def create_development_request(company_id: str, payload: DevelopmentRequestCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    membership = _membership(db, company_id, user)
    if membership.role not in REQUEST_ROLES:
        raise HTTPException(status_code=403, detail="Only the company owner/admin or procurement manager can submit development requests")
    item = CompanyDevelopmentRequest(
        company_id=company_id,
        created_by=user.id,
        request_text=payload.request_text.strip(),
        language=payload.language,
        status="submitted",
    )
    db.add(item)
    db.flush()
    db.add(CompanyDevelopmentAudit(
        company_id=company_id,
        request_id=item.id,
        actor_id=user.id,
        action="request_submitted",
        details={"status": "submitted"},
    ))
    db.commit()
    db.refresh(item)
    return _out(item)


@router.post("/companies/{company_id}/developer/requests/{request_id}/approve")
def approve_development_request(company_id: str, request_id: str, payload: DevelopmentDecision, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    membership = _membership(db, company_id, user)
    if membership.role not in APPROVAL_ROLES:
        raise HTTPException(status_code=403, detail="Only the company owner/admin can approve development work")
    item = db.scalar(select(CompanyDevelopmentRequest).where(
        CompanyDevelopmentRequest.id == request_id,
        CompanyDevelopmentRequest.company_id == company_id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Development request not found")
    if item.status not in ("submitted", "changes_requested"):
        raise HTTPException(status_code=409, detail="This request is not awaiting approval")
    item.status = "approved_for_sandbox"
    item.approved_by = user.id
    item.approved_at = datetime.now(timezone.utc)
    item.updated_at = datetime.now(timezone.utc)
    db.add(CompanyDevelopmentAudit(
        company_id=company_id,
        request_id=item.id,
        actor_id=user.id,
        action="approved_for_sandbox",
        details={"note": payload.note or "", "scope": "company_only"},
    ))
    db.commit()
    db.refresh(item)
    return _out(item)


@router.post("/companies/{company_id}/developer/requests/{request_id}/reject")
def reject_development_request(company_id: str, request_id: str, payload: DevelopmentDecision, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    membership = _membership(db, company_id, user)
    if membership.role not in APPROVAL_ROLES:
        raise HTTPException(status_code=403, detail="Only the company owner/admin can reject development work")
    item = db.scalar(select(CompanyDevelopmentRequest).where(
        CompanyDevelopmentRequest.id == request_id,
        CompanyDevelopmentRequest.company_id == company_id,
    ))
    if item is None:
        raise HTTPException(status_code=404, detail="Development request not found")
    if item.status not in ("submitted", "changes_requested"):
        raise HTTPException(status_code=409, detail="This request is not awaiting a decision")
    item.status = "rejected"
    item.updated_at = datetime.now(timezone.utc)
    db.add(CompanyDevelopmentAudit(
        company_id=company_id,
        request_id=item.id,
        actor_id=user.id,
        action="rejected",
        details={"note": payload.note or ""},
    ))
    db.commit()
    db.refresh(item)
    return _out(item)
