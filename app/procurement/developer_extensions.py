"""Safe declarative company extensions for NOVA Developer.

This module creates company-owned data modules (fields + records) without executing
arbitrary Python/JavaScript or touching shared NOVA Core.
"""
from datetime import date, datetime, timezone
from math import isfinite
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db import Base, get_db
from app.models import User
from app.procurement.models import Company, CompanyMembership
from app.security import get_current_user

router = APIRouter(prefix="/procurement", tags=["NOVA Developer Modules"])
READ_ROLES = ("company_admin", "procurement_manager", "procurement_user")
WRITE_ROLES = ("company_admin", "procurement_manager", "procurement_user")
ADMIN_ROLES = ("company_admin",)
ALLOWED_TYPES = {"text", "number", "date", "boolean", "select"}


def now():
    return datetime.now(timezone.utc)


class CompanyCustomModule(Base):
    __tablename__ = "company_custom_modules"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    fields: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now, nullable=False)


class CompanyCustomRecord(Base):
    __tablename__ = "company_custom_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    module_id: Mapped[str] = mapped_column(ForeignKey("company_custom_modules.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    data: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now, nullable=False)


class FieldDefinition(BaseModel):
    key: str = Field(min_length=1, max_length=40, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    label: str = Field(min_length=1, max_length=80)
    type: str
    required: bool = False
    options: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("type")
    @classmethod
    def validate_type(cls, value):
        if value not in ALLOWED_TYPES:
            raise ValueError("Unsupported field type")
        return value

    @field_validator("options")
    @classmethod
    def validate_options(cls, value):
        cleaned = [item.strip() for item in value]
        if any(not item or len(item) > 80 for item in cleaned):
            raise ValueError("Invalid select option")
        if len(cleaned) != len(set(cleaned)):
            raise ValueError("Select options must be unique")
        return cleaned


class ModuleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    fields: list[FieldDefinition] = Field(min_length=1, max_length=30)

    @field_validator("fields")
    @classmethod
    def unique_keys_and_select_options(cls, fields):
        keys = [item.key for item in fields]
        if len(keys) != len(set(keys)):
            raise ValueError("Field keys must be unique")
        for item in fields:
            if item.type == "select" and not item.options:
                raise ValueError("Select fields need at least one option")
            if item.type != "select" and item.options:
                raise ValueError("Options are only valid for select fields")
        return fields


class RecordPayload(BaseModel):
    data: dict = Field(default_factory=dict)


def membership(db: Session, company_id: str, user: User):
    company = db.get(Company, company_id)
    if company is None or not company.is_active:
        raise HTTPException(404, "Company not found")
    member = db.scalar(select(CompanyMembership).where(
        CompanyMembership.company_id == company_id,
        CompanyMembership.user_id == user.id,
        CompanyMembership.is_active.is_(True),
    ))
    if member is None or member.role not in READ_ROLES:
        raise HTTPException(403, "Active company membership is required")
    return member


def module_or_404(db: Session, company_id: str, module_id: str):
    item = db.scalar(select(CompanyCustomModule).where(
        CompanyCustomModule.id == module_id,
        CompanyCustomModule.company_id == company_id,
        CompanyCustomModule.is_active.is_(True),
    ))
    if item is None:
        raise HTTPException(404, "Custom module not found")
    return item


def validate_data(module: CompanyCustomModule, data: dict):
    definitions = {field["key"]: field for field in module.fields}
    unknown = set(data) - set(definitions)
    if unknown:
        raise HTTPException(422, detail={"message": "Unknown fields", "fields": sorted(unknown)})
    clean = {}
    for key, definition in definitions.items():
        value = data.get(key)
        if value in (None, ""):
            if definition.get("required"):
                raise HTTPException(422, detail=f"{definition['label']} is required")
            if key in data:
                clean[key] = None
            continue
        kind = definition["type"]
        if kind == "text":
            if not isinstance(value, str) or len(value) > 4000:
                raise HTTPException(422, detail=f"{definition['label']} must be text up to 4000 characters")
            clean[key] = value
        elif kind == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
                raise HTTPException(422, detail=f"{definition['label']} must be a finite number")
            clean[key] = value
        elif kind == "boolean":
            if not isinstance(value, bool):
                raise HTTPException(422, detail=f"{definition['label']} must be true or false")
            clean[key] = value
        elif kind == "date":
            if not isinstance(value, str):
                raise HTTPException(422, detail=f"{definition['label']} must be a date")
            try:
                date.fromisoformat(value)
            except ValueError:
                raise HTTPException(422, detail=f"{definition['label']} must use ISO date format")
            clean[key] = value
        elif kind == "select":
            if value not in definition.get("options", []):
                raise HTTPException(422, detail=f"Invalid option for {definition['label']}")
            clean[key] = value
    return clean


def module_out(item):
    return {"id": item.id, "company_id": item.company_id, "name": item.name,
            "description": item.description, "fields": item.fields,
            "created_at": item.created_at, "updated_at": item.updated_at}


def record_out(item):
    return {"id": item.id, "module_id": item.module_id, "data": item.data,
            "created_at": item.created_at, "updated_at": item.updated_at}


@router.get("/companies/{company_id}/developer/modules")
def list_modules(company_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    membership(db, company_id, user)
    rows = db.scalars(select(CompanyCustomModule).where(
        CompanyCustomModule.company_id == company_id,
        CompanyCustomModule.is_active.is_(True),
    ).order_by(CompanyCustomModule.created_at.desc())).all()
    return [module_out(row) for row in rows]


@router.post("/companies/{company_id}/developer/modules", status_code=201)
def create_module(company_id: str, payload: ModuleCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    member = membership(db, company_id, user)
    if member.role not in ADMIN_ROLES:
        raise HTTPException(403, "Only the company owner/admin can create modules")
    item = CompanyCustomModule(company_id=company_id, created_by=user.id, name=payload.name.strip(),
        description=payload.description, fields=[field.model_dump() for field in payload.fields])
    db.add(item)
    db.commit()
    db.refresh(item)
    return module_out(item)


@router.delete("/companies/{company_id}/developer/modules/{module_id}", status_code=204)
def archive_module(company_id: str, module_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    member = membership(db, company_id, user)
    if member.role not in ADMIN_ROLES:
        raise HTTPException(403, "Only the company owner/admin can archive modules")
    item = module_or_404(db, company_id, module_id)
    item.is_active = False
    item.updated_at = now()
    db.commit()
    return None


@router.get("/companies/{company_id}/developer/modules/{module_id}/records")
def list_records(company_id: str, module_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    membership(db, company_id, user)
    module_or_404(db, company_id, module_id)
    rows = db.scalars(select(CompanyCustomRecord).where(
        CompanyCustomRecord.company_id == company_id,
        CompanyCustomRecord.module_id == module_id,
    ).order_by(CompanyCustomRecord.created_at.desc()).limit(500)).all()
    return [record_out(row) for row in rows]


@router.post("/companies/{company_id}/developer/modules/{module_id}/records", status_code=201)
def create_record(company_id: str, module_id: str, payload: RecordPayload, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    member = membership(db, company_id, user)
    if member.role not in WRITE_ROLES:
        raise HTTPException(403, "Not allowed to add records")
    module = module_or_404(db, company_id, module_id)
    item = CompanyCustomRecord(company_id=company_id, module_id=module_id, created_by=user.id,
        data=validate_data(module, payload.data))
    db.add(item)
    db.commit()
    db.refresh(item)
    return record_out(item)


@router.put("/companies/{company_id}/developer/modules/{module_id}/records/{record_id}")
def update_record(company_id: str, module_id: str, record_id: str, payload: RecordPayload, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    member = membership(db, company_id, user)
    if member.role not in WRITE_ROLES:
        raise HTTPException(403, "Not allowed to update records")
    module = module_or_404(db, company_id, module_id)
    item = db.scalar(select(CompanyCustomRecord).where(
        CompanyCustomRecord.id == record_id,
        CompanyCustomRecord.company_id == company_id,
        CompanyCustomRecord.module_id == module_id,
    ))
    if item is None:
        raise HTTPException(404, "Record not found")
    item.data = validate_data(module, payload.data)
    item.updated_at = now()
    db.commit()
    db.refresh(item)
    return record_out(item)


@router.delete("/companies/{company_id}/developer/modules/{module_id}/records/{record_id}", status_code=204)
def delete_record(company_id: str, module_id: str, record_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    member = membership(db, company_id, user)
    if member.role not in WRITE_ROLES:
        raise HTTPException(403, "Not allowed to delete records")
    item = db.scalar(select(CompanyCustomRecord).where(
        CompanyCustomRecord.id == record_id,
        CompanyCustomRecord.company_id == company_id,
        CompanyCustomRecord.module_id == module_id,
    ))
    if item is None:
        raise HTTPException(404, "Record not found")
    db.delete(item)
    db.commit()
    return None
