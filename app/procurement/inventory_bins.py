"""Company-scoped warehouse bin management."""
from datetime import datetime
from fastapi import Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User
from app.security import get_current_user
from app.procurement.inventory import router, check_membership, get_warehouse, MANAGER_ROLES
from app.procurement.inventory_models import InventoryBin, InventoryBalance

class BinCreate(BaseModel):
    warehouse_id: str
    bin_code: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=160)
    zone: str | None = None
    aisle: str | None = None
    rack: str | None = None
    shelf: str | None = None
    is_default: bool = False

class BinUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    zone: str | None = None
    aisle: str | None = None
    rack: str | None = None
    shelf: str | None = None
    is_active: bool = True
    is_default: bool = False

class BinOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    company_id: str
    warehouse_id: str
    bin_code: str
    name: str
    zone: str | None
    aisle: str | None
    rack: str | None
    shelf: str | None
    is_default: bool
    is_active: bool
    created_at: datetime

def get_inventory_bin(db: Session, company_id: str, warehouse_id: str, bin_id: str, lock: bool = False):
    stmt = select(InventoryBin).where(InventoryBin.id == bin_id, InventoryBin.company_id == company_id,
        InventoryBin.warehouse_id == warehouse_id, InventoryBin.is_active.is_(True))
    if lock: stmt = stmt.with_for_update()
    record = db.scalar(stmt)
    if record is None: raise HTTPException(404, "Bin not found, inactive, or outside this warehouse")
    return record

def get_default_bin(db: Session, company_id: str, warehouse_id: str, lock: bool = False):
    stmt = select(InventoryBin).where(InventoryBin.company_id == company_id,
        InventoryBin.warehouse_id == warehouse_id, InventoryBin.is_active.is_(True),
        InventoryBin.is_default.is_(True))
    if lock: stmt = stmt.with_for_update()
    record = db.scalar(stmt)
    if record is None: raise HTTPException(409, "Warehouse has no active default bin")
    return record

@router.get("/companies/{company_id}/inventory/bins", response_model=list[BinOut])
def list_bins(company_id: str, warehouse_id: str | None = None,
    user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_membership(db, company_id, user)
    stmt = select(InventoryBin).where(InventoryBin.company_id == company_id, InventoryBin.is_active.is_(True))
    if warehouse_id:
        get_warehouse(db, company_id, warehouse_id)
        stmt = stmt.where(InventoryBin.warehouse_id == warehouse_id)
    return list(db.scalars(stmt.order_by(InventoryBin.warehouse_id, InventoryBin.is_default.desc(), InventoryBin.bin_code)).all())

@router.post("/companies/{company_id}/inventory/bins", response_model=BinOut, status_code=201)
def create_bin(company_id: str, data: BinCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_membership(db, company_id, user, MANAGER_ROLES)
    warehouse = get_warehouse(db, company_id, data.warehouse_id, lock=True)
    if data.is_default:
        db.query(InventoryBin).filter(InventoryBin.company_id == company_id, InventoryBin.warehouse_id == warehouse.id).update({InventoryBin.is_default: False}, synchronize_session=False)
    record = InventoryBin(company_id=company_id, warehouse_id=warehouse.id, bin_code=data.bin_code.strip().upper(),
        name=data.name.strip(), zone=data.zone, aisle=data.aisle, rack=data.rack, shelf=data.shelf,
        is_default=data.is_default, created_by=user.id)
    db.add(record)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Bin code already exists in this warehouse")
    db.refresh(record)
    return record

@router.put("/companies/{company_id}/inventory/bins/{bin_id}", response_model=BinOut)
def update_bin(company_id: str, bin_id: str, data: BinUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_membership(db, company_id, user, MANAGER_ROLES)
    record = db.scalar(select(InventoryBin).where(InventoryBin.id == bin_id, InventoryBin.company_id == company_id).with_for_update())
    if record is None: raise HTTPException(404, "Bin not found")
    if record.is_default and not data.is_active: raise HTTPException(409, "Default bin cannot be deactivated")
    if record.is_default and not data.is_default: raise HTTPException(409, "Assign another bin as the default before removing this designation")
    if data.is_default and not data.is_active: raise HTTPException(409, "An inactive bin cannot be the default")
    if not data.is_active:
        count = db.scalar(select(func.count(InventoryBalance.id)).where(InventoryBalance.bin_id == record.id, InventoryBalance.quantity > 0))
        if count: raise HTTPException(409, "Move all stock out before deactivating this bin")
    if data.is_default:
        db.query(InventoryBin).filter(InventoryBin.company_id == company_id, InventoryBin.warehouse_id == record.warehouse_id, InventoryBin.id != record.id).update({InventoryBin.is_default: False}, synchronize_session=False)
    record.name, record.zone, record.aisle, record.rack, record.shelf = data.name.strip(), data.zone, data.aisle, data.rack, data.shelf
    record.is_active, record.is_default = data.is_active, data.is_default
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "The warehouse default bin changed concurrently; refresh and retry")
    db.refresh(record)
    return record
