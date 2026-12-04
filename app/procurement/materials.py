"""Company-scoped shared material catalog for NOVA."""

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.db import Base, get_db
from app.models import User
from app.procurement.quotations import require_company_access
from app.security import get_current_user


def new_id() -> str:
    return str(uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MaterialCatalogItem(Base):
    __tablename__ = "material_catalog_items"
    __table_args__ = (
        UniqueConstraint("company_id", "item_no", name="uq_material_item_company_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    item_no: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    unit: Mapped[str] = mapped_column(String(30), nullable=False)
    material_category: Mapped[str | None] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class MaterialCatalogCategory(Base):
    __tablename__ = "material_catalog_categories"
    __table_args__ = (UniqueConstraint("company_id", "name", name="uq_material_category_company_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class MaterialCatalogUnit(Base):
    __tablename__ = "material_catalog_units"
    __table_args__ = (UniqueConstraint("company_id", "name", name="uq_material_unit_company_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


router = APIRouter(prefix="/procurement/companies/{company_id}/material-catalog", tags=["Material Catalog"])


class CatalogItemInput(BaseModel):
    id: str | None = Field(default=None, max_length=36)
    item_no: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=2000)
    unit: str = Field(min_length=1, max_length=30)
    material_category: str | None = Field(default=None, max_length=120)
    is_active: bool = True

    @field_validator("item_no", "description", "unit")
    @classmethod
    def clean_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value

    @field_validator("material_category")
    @classmethod
    def clean_category(cls, value):
        value = value.strip() if value else None
        return value or None


class CatalogImport(BaseModel):
    items: list[CatalogItemInput] = Field(default_factory=list, max_length=5000)
    categories: list[str] = Field(default_factory=list, max_length=500)
    units: list[str] = Field(default_factory=list, max_length=200)


class CatalogSettings(BaseModel):
    categories: list[str] = Field(default_factory=list, max_length=500)
    units: list[str] = Field(default_factory=list, max_length=200)


def clean_names(values: list[str], max_length: int) -> list[str]:
    result = []
    seen = set()
    for raw in values:
        value = str(raw or "").strip()
        key = value.casefold()
        if value and len(value) <= max_length and key not in seen:
            seen.add(key)
            result.append(value)
    return result


def catalog_response(db: Session, company_id: str) -> dict:
    items = db.scalars(
        select(MaterialCatalogItem)
        .where(MaterialCatalogItem.company_id == company_id)
        .order_by(MaterialCatalogItem.item_no)
    ).all()
    categories = db.scalars(
        select(MaterialCatalogCategory.name)
        .where(MaterialCatalogCategory.company_id == company_id)
        .order_by(MaterialCatalogCategory.name)
    ).all()
    units = db.scalars(
        select(MaterialCatalogUnit.name)
        .where(MaterialCatalogUnit.company_id == company_id)
        .order_by(MaterialCatalogUnit.name)
    ).all()
    return {
        "items": [
            {
                "id": item.id,
                "company_id": item.company_id,
                "item_no": item.item_no,
                "description": item.description,
                "unit": item.unit,
                "material_category": item.material_category,
                "category": item.material_category,
                "is_active": item.is_active,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
            }
            for item in items
        ],
        "categories": list(categories),
        "units": list(units),
    }


def upsert_names(db: Session, model, company_id: str, values: list[str], max_length: int):
    existing = {
        value.casefold()
        for value in db.scalars(select(model.name).where(model.company_id == company_id)).all()
    }
    for value in clean_names(values, max_length):
        if value.casefold() not in existing:
            db.add(model(company_id=company_id, name=value))
            existing.add(value.casefold())


@router.get("")
def get_material_catalog(
    company_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_company_access(db, company_id, user, write=False)
    return catalog_response(db, company_id)


@router.post("/import")
def import_material_catalog(
    company_id: str,
    payload: CatalogImport,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Idempotently merge legacy browser data without overwriting newer server records."""
    require_company_access(db, company_id, user, write=True)
    existing_by_number = {
        row.item_no.casefold(): row
        for row in db.scalars(select(MaterialCatalogItem).where(MaterialCatalogItem.company_id == company_id)).all()
    }
    imported = 0
    for item in payload.items:
        key = item.item_no.casefold()
        if key in existing_by_number:
            continue
        candidate_id = item.id if item.id and len(item.id) <= 36 else new_id()
        if db.get(MaterialCatalogItem, candidate_id) is not None:
            candidate_id = new_id()
        row = MaterialCatalogItem(
            id=candidate_id,
            company_id=company_id,
            item_no=item.item_no,
            description=item.description,
            unit=item.unit,
            material_category=item.material_category,
            is_active=item.is_active,
            created_by=user.id,
        )
        db.add(row)
        existing_by_number[key] = row
        imported += 1
    upsert_names(db, MaterialCatalogCategory, company_id, payload.categories, 120)
    upsert_names(db, MaterialCatalogUnit, company_id, payload.units, 30)
    for item in payload.items:
        if item.material_category:
            upsert_names(db, MaterialCatalogCategory, company_id, [item.material_category], 120)
        upsert_names(db, MaterialCatalogUnit, company_id, [item.unit], 30)
    db.commit()
    return {**catalog_response(db, company_id), "imported_items": imported}


@router.post("/items", status_code=201)
def create_material_item(
    company_id: str,
    payload: CatalogItemInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_company_access(db, company_id, user, write=True)
    duplicate = db.scalar(
        select(MaterialCatalogItem).where(
            MaterialCatalogItem.company_id == company_id,
            MaterialCatalogItem.item_no.ilike(payload.item_no),
        )
    )
    if duplicate:
        raise HTTPException(409, "Item number already exists in this company")
    item = MaterialCatalogItem(
        company_id=company_id,
        item_no=payload.item_no,
        description=payload.description,
        unit=payload.unit,
        material_category=payload.material_category,
        is_active=payload.is_active,
        created_by=user.id,
    )
    db.add(item)
    upsert_names(db, MaterialCatalogCategory, company_id, [payload.material_category or ""], 120)
    upsert_names(db, MaterialCatalogUnit, company_id, [payload.unit], 30)
    db.commit()
    db.refresh(item)
    return catalog_response(db, company_id)


@router.put("/items/{item_id}")
def update_material_item(
    company_id: str,
    item_id: str,
    payload: CatalogItemInput,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_company_access(db, company_id, user, write=True)
    item = db.scalar(select(MaterialCatalogItem).where(
        MaterialCatalogItem.id == item_id,
        MaterialCatalogItem.company_id == company_id,
    ))
    if item is None:
        raise HTTPException(404, "Material item not found")
    duplicate = db.scalar(select(MaterialCatalogItem).where(
        MaterialCatalogItem.company_id == company_id,
        MaterialCatalogItem.item_no.ilike(payload.item_no),
        MaterialCatalogItem.id != item_id,
    ))
    if duplicate:
        raise HTTPException(409, "Item number already exists in this company")
    item.item_no = payload.item_no
    item.description = payload.description
    item.unit = payload.unit
    item.material_category = payload.material_category
    item.is_active = payload.is_active
    item.updated_at = utc_now()
    upsert_names(db, MaterialCatalogCategory, company_id, [payload.material_category or ""], 120)
    upsert_names(db, MaterialCatalogUnit, company_id, [payload.unit], 30)
    db.commit()
    return catalog_response(db, company_id)


@router.delete("/items/{item_id}")
def delete_material_item(
    company_id: str,
    item_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_company_access(db, company_id, user, write=True)
    item = db.scalar(select(MaterialCatalogItem).where(
        MaterialCatalogItem.id == item_id,
        MaterialCatalogItem.company_id == company_id,
    ))
    if item is None:
        raise HTTPException(404, "Material item not found")
    item.is_active = False
    db.commit()
    return {"success": True}


@router.put("/settings")
def update_material_catalog_settings(
    company_id: str,
    payload: CatalogSettings,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_company_access(db, company_id, user, write=True)
    upsert_names(db, MaterialCatalogCategory, company_id, payload.categories, 120)
    upsert_names(db, MaterialCatalogUnit, company_id, payload.units, 30)
    db.commit()
    return catalog_response(db, company_id)
