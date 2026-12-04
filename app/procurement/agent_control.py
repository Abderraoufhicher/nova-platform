"""Company-scoped NOVA procurement agent control and reporting API.

Instructions are stored as durable operating playbooks. They are not represented
as live agent training until the private agent bridge is connected and confirms sync.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AgentEvent, User
from app.procurement.models import (
    AgentInstructionProfile,
    Company,
    CompanyMembership,
)
from app.security import get_current_user

router = APIRouter(prefix="/procurement", tags=["Agent Control"])

WRITE_ROLES = ("company_admin", "procurement_manager")
READ_ROLES = ("company_admin", "procurement_manager", "procurement_user")
AGENTS = {
    "procurement_manager": "Procurement Manager Agent",
    "quotation_analysis": "Quotation Analysis Agent",
    "negotiation": "Negotiation Agent",
    "purchase_orders": "Purchase Orders Agent",
    "supplier_follow_up": "Supplier Follow-up Agent",
    "inventory_demand_forecasting": "Inventory & Demand Forecasting Agent",
}


class AgentInstructionUpdate(BaseModel):
    instructions: str = Field(min_length=1, max_length=12000)


def _membership(db: Session, company_id: str, user: User, write: bool = False):
    company = db.get(Company, company_id)
    if company is None or not company.is_active:
        raise HTTPException(status_code=404, detail="Company not found")
    membership = db.scalar(select(CompanyMembership).where(
        CompanyMembership.company_id == company_id,
        CompanyMembership.user_id == user.id,
        CompanyMembership.is_active.is_(True),
    ))
    if membership is None or membership.role not in READ_ROLES:
        raise HTTPException(status_code=403, detail="Active procurement company membership is required")
    if write and membership.role not in WRITE_ROLES:
        raise HTTPException(status_code=403, detail="Only company admins and procurement managers can change agent instructions")
    return membership


def _event_out(event: AgentEvent):
    payload = event.payload if isinstance(event.payload, dict) else {}
    return {
        "id": event.id,
        "event_type": event.event_type,
        "request_id": event.request_id,
        "rfq_id": event.rfq_id,
        "source_agent": event.source_agent,
        "payload": payload,
        "created_at": event.created_at,
    }


@router.get("/companies/{company_id}/agent-control")
def get_agent_control(company_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    membership = _membership(db, company_id, user)
    instructions = {
        item.agent_key: item.instructions
        for item in db.scalars(select(AgentInstructionProfile).where(
            AgentInstructionProfile.company_id == company_id
        )).all()
    }
    events = list(db.scalars(select(AgentEvent).where(
        AgentEvent.company_id == company_id
    ).order_by(AgentEvent.created_at.desc(), AgentEvent.id.desc()).limit(250)).all())

    latest_status = {}
    for event in events:
        if event.source_agent not in latest_status and event.event_type == "agent_status":
            latest_status[event.source_agent] = _event_out(event)

    agents = []
    for key, label in AGENTS.items():
        latest = latest_status.get(key)
        payload = latest["payload"] if latest else {}
        agents.append({
            "agent_key": key,
            "name": label,
            "status": str(payload.get("status") or "not_reported") if latest else "not_reported",
            "status_detail": str(payload.get("detail") or payload.get("message") or "") if latest else "",
            "last_seen_at": latest["created_at"] if latest else None,
            "instructions": instructions.get(key, ""),
        })

    bridge_url = os.getenv("NOVA_AGENT_BRIDGE_URL", "").strip()
    bridge_token = os.getenv("NOVA_AGENT_BRIDGE_TOKEN", "").strip()
    return {
        "company_id": company_id,
        "agents": agents,
        "recent_events": [_event_out(event) for event in events[:40]],
        "can_manage": membership.role in WRITE_ROLES,
        "runtime": {
            "configured": bool(bridge_url and bridge_token),
            "status": "configured_not_verified" if bridge_url and bridge_token else "not_configured",
            "message": "Bridge credentials exist; live reachability has not been checked." if bridge_url and bridge_token else "The private uAgents bridge is not connected to NOVA Platform.",
        },
        "instructions_sync": "pending_bridge_connection",
    }


@router.get("/companies/{company_id}/agent-reports")
def get_agent_reports(company_id: str, limit: int = 100, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _membership(db, company_id, user)
    limit = max(1, min(limit, 200))
    events = db.scalars(select(AgentEvent).where(
        AgentEvent.company_id == company_id
    ).order_by(AgentEvent.created_at.desc(), AgentEvent.id.desc()).limit(limit)).all()
    return [_event_out(event) for event in events]


@router.put("/companies/{company_id}/agent-instructions/{agent_key}")
def update_agent_instructions(company_id: str, agent_key: str, payload: AgentInstructionUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _membership(db, company_id, user, write=True)
    if agent_key not in AGENTS:
        raise HTTPException(status_code=404, detail="Unknown NOVA procurement agent")
    instruction_text = payload.instructions.strip()
    if not instruction_text:
        raise HTTPException(status_code=422, detail="Instructions cannot be blank")
    profile = db.scalar(select(AgentInstructionProfile).where(
        AgentInstructionProfile.company_id == company_id,
        AgentInstructionProfile.agent_key == agent_key,
    ))
    if profile is None:
        profile = AgentInstructionProfile(
            company_id=company_id,
            agent_key=agent_key,
            instructions=instruction_text,
            updated_by=user.id,
        )
        db.add(profile)
    else:
        profile.instructions = instruction_text
        profile.updated_by = user.id
        profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(profile)
    return {
        "agent_key": profile.agent_key,
        "instructions": profile.instructions,
        "updated_at": profile.updated_at,
        "sync_status": "pending_bridge_connection",
        "message": "Saved in NOVA Platform. It will not affect the running uAgent until bridge synchronization is implemented and confirmed.",
    }
