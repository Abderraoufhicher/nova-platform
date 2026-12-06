
"""Inventory API for NOVA ERP."""

from decimal import Decimal
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, select, func, case
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.security import get_current_user
from app.procurement.models import CompanyMembership
from app.procurement.quotations import require_company_access
from app.procurement.materials import MaterialCatalogItem
from app.procurement.purchase_orders import (
    PurchaseOrder,
    PurchaseOrderItem,
)
from app.procurement.manual_purchase_orders import (
    ManualPurchaseOrder,
    ManualPurchaseOrderItem,
)
from app.procurement.inventory_costing import receive_cost, valuation_snapshot, _company_currency
from app.procurement.inventory_models import InventoryValuationBalance, InventoryCostTransaction
from app.procurement.inventory_models import (
    InventoryWarehouse,
    InventoryBin,
    InventoryItem,
    InventoryBalance,
    InventoryReceipt,
    InventoryReceiptLine,
    InventoryMovement,
    ManualInventoryReceipt,
    ManualInventoryReceiptLine,
)

router = APIRouter(prefix="/procurement", tags=["Inventory"])

MANAGER_ROLES = ("company_admin", "procurement_manager")
WRITE_ROLES = (
    "company_admin",
    "procurement_manager",
    "procurement_user",
)


def make_id() -> str:
    return str(uuid4())


def check_membership(
    db: Session,
    company_id: str,
    user: User,
    roles: tuple[str, ...] | None = None,
):
    member: CompanyMembership = require_company_access(
        db, company_id, user, write=False
    )

    if roles and member.role not in roles:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission for this inventory action",
        )

    return member


def validate_catalog_inventory_link(
    db: Session,
    company_id: str,
    sku: str,
    unit: str,
    catalog_item_id: str | None,
    exclude_item_id: str | None = None,
    allow_inactive: bool = False,
):
    if not catalog_item_id:
        return None

    catalog_item = db.scalar(
        select(MaterialCatalogItem)
        .where(
            MaterialCatalogItem.id == catalog_item_id,
            MaterialCatalogItem.company_id == company_id,
        )
        .with_for_update()
    )
    if catalog_item is None:
        raise HTTPException(404, "Material catalog item not found in this company")
    if not catalog_item.is_active and not allow_inactive:
        raise HTTPException(409, "Inactive material catalog items cannot be linked")
    if catalog_item.item_no.strip().casefold() != sku.strip().casefold():
        raise HTTPException(409, "Inventory SKU must exactly match the material item number")
    if catalog_item.unit.strip().casefold() != unit.strip().casefold():
        raise HTTPException(409, "Inventory unit must match the material catalog unit")

    duplicate = db.scalar(
        select(InventoryItem).where(
            InventoryItem.company_id == company_id,
            InventoryItem.material_catalog_item_id == catalog_item.id,
            InventoryItem.id != (exclude_item_id or ""),
        )
    )
    if duplicate is not None:
        raise HTTPException(409, "This material is already linked to another inventory item")
    return catalog_item


def get_warehouse(
    db: Session,
    company_id: str,
    warehouse_id: str,
    lock: bool = False,
):
    stmt = select(InventoryWarehouse).where(
        InventoryWarehouse.id == warehouse_id,
        InventoryWarehouse.company_id == company_id,
        InventoryWarehouse.is_active.is_(True),
    )

    if lock:
        stmt = stmt.with_for_update()

    warehouse = db.scalar(stmt)

    if warehouse is None:
        raise HTTPException(404, "Warehouse not found or inactive")

    return warehouse


class WarehouseCreate(BaseModel):
    warehouse_code: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=2, max_length=200)
    location: str | None = None
    description: str | None = None


class WarehouseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    warehouse_code: str
    name: str
    location: str | None
    description: str | None
    is_active: bool
    created_at: datetime


class InventoryItemCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=80)
    tracking_mode: str = Field(default="none", pattern="^(none|lot|serial)$")
    material_catalog_item_id: str | None = Field(default=None, max_length=36)
    name: str = Field(min_length=2, max_length=250)
    description: str | None = None
    specification: str | None = None
    category: str | None = None
    unit: str = Field(min_length=1, max_length=30)
    minimum_stock: Decimal = Field(default=Decimal("0"), ge=0)


class InventoryItemUpdate(InventoryItemCreate):
    is_active: bool = True


class InventoryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    sku: str
    material_catalog_item_id: str | None
    name: str
    description: str | None
    specification: str | None
    category: str | None
    unit: str
    minimum_stock: Decimal
    tracking_mode: str
    is_active: bool
    created_at: datetime


class LotAllocationInput(BaseModel):
    lot_number: str = Field(min_length=1, max_length=100)
    quantity: Decimal = Field(gt=0)
    manufacture_date: datetime | None = None
    expiry_date: datetime | None = None


class ReceiptLineCreate(BaseModel):
    purchase_order_item_id: str
    item_id: str | None = None
    bin_id: str | None = None
    quantity: Decimal = Field(gt=0)
    lot_allocations: list[LotAllocationInput] = Field(default_factory=list)
    serial_numbers: list[str] = Field(default_factory=list)
    notes: str | None = None


class ReceiptCreate(BaseModel):
    warehouse_id: str
    purchase_order_id: str
    purchase_order_type: str = Field(default="rfq", pattern="^(rfq|manual)$")
    # Company-base-currency units per one unit of the PO currency; required for foreign-currency receipts.
    exchange_rate: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=8)
    receipt_number: str = Field(min_length=1, max_length=80)
    supplier_delivery_note: str | None = None
    notes: str | None = None
    lines: list[ReceiptLineCreate] = Field(min_length=1)


class ValuationSeedCreate(BaseModel):
    warehouse_id: str
    item_id: str
    unit_cost: Decimal = Field(ge=0, max_digits=18, decimal_places=4)
    reference: str = Field(min_length=3, max_length=120)


class BalanceOut(BaseModel):
    item_id: str
    bin_id: str
    bin_code: str
    bin_name: str
    sku: str
    item_name: str
    unit: str
    warehouse_id: str
    warehouse_name: str
    quantity: Decimal
    reserved_quantity: Decimal
    available_quantity: Decimal
    minimum_stock: Decimal
    below_minimum: bool
    suggested_replenishment: Decimal


class MovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    warehouse_id: str
    item_id: str
    bin_id: str
    receipt_line_id: str | None
    movement_type: str
    quantity: Decimal
    reference_type: str | None
    reference_id: str | None
    notes: str | None
    created_by: int
    created_at: datetime


@router.post(
    "/companies/{company_id}/inventory/warehouses",
    response_model=WarehouseOut,
    status_code=201,
)
def create_warehouse(
    company_id: str,
    data: WarehouseCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, MANAGER_ROLES)

    warehouse = InventoryWarehouse(
        company_id=company_id,
        warehouse_code=data.warehouse_code.strip().upper(),
        name=data.name.strip(),
        location=data.location,
        description=data.description,
        created_by=user.id,
    )

    db.add(warehouse)
    db.flush()
    db.add(InventoryBin(
        company_id=company_id, warehouse_id=warehouse.id,
        bin_code="DEFAULT", name="Default", is_default=True, created_by=user.id,
    ))

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "Warehouse code already exists in this company"
        )

    db.refresh(warehouse)
    return warehouse


@router.get(
    "/companies/{company_id}/inventory/warehouses",
    response_model=list[WarehouseOut],
)
def list_warehouses(
    company_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)

    return list(
        db.scalars(
            select(InventoryWarehouse)
            .where(
                InventoryWarehouse.company_id == company_id,
                InventoryWarehouse.is_active.is_(True),
            )
            .order_by(InventoryWarehouse.name)
        ).all()
    )


@router.post(
    "/companies/{company_id}/inventory/items",
    response_model=InventoryItemOut,
    status_code=201,
)
def create_inventory_item(
    company_id: str,
    data: InventoryItemCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, MANAGER_ROLES)

    item = InventoryItem(
        company_id=company_id,
        sku=data.sku.strip().upper(),
        material_catalog_item_id=(
            validate_catalog_inventory_link(
                db, company_id, data.sku, data.unit,
                data.material_catalog_item_id,
            ).id
            if data.material_catalog_item_id else None
        ),
        name=data.name.strip(),
        description=data.description,
        specification=data.specification,
        category=data.category,
        unit=data.unit.strip(),
        minimum_stock=data.minimum_stock,
        tracking_mode=data.tracking_mode,
        created_by=user.id,
    )

    db.add(item)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "SKU already exists in this company"
        )

    db.refresh(item)
    return item


@router.get(
    "/companies/{company_id}/inventory/items",
    response_model=list[InventoryItemOut],
)
def list_inventory_items(
    company_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)

    return list(
        db.scalars(
            select(InventoryItem)
            .where(
                InventoryItem.company_id == company_id,
                InventoryItem.is_active.is_(True),
            )
            .order_by(InventoryItem.name)
        ).all()
    )


@router.put(
    "/companies/{company_id}/inventory/items/{item_id}",
    response_model=InventoryItemOut,
)
def update_inventory_item(
    company_id: str,
    item_id: str,
    data: InventoryItemUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, MANAGER_ROLES)
    item = db.scalar(select(InventoryItem).where(
        InventoryItem.id == item_id,
        InventoryItem.company_id == company_id,
    ))
    if item is None:
        raise HTTPException(404, "Inventory item not found")

    duplicate = db.scalar(select(InventoryItem).where(
        InventoryItem.company_id == company_id,
        InventoryItem.sku == data.sku.strip().upper(),
        InventoryItem.id != item_id,
    ))
    if duplicate:
        raise HTTPException(409, "SKU already exists in this company")

    if data.tracking_mode != item.tracking_mode:
        history_exists = db.scalar(select(func.count(InventoryMovement.id)).where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.item_id == item_id,
        ))
        stocked_for_tracking = db.scalar(select(func.count(InventoryBalance.id)).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.item_id == item_id,
            InventoryBalance.quantity > 0,
        ))
        if history_exists or stocked_for_tracking:
            raise HTTPException(409, "Tracking mode cannot be changed after stock or movement history exists")

    if not data.is_active:
        stocked = db.scalar(select(func.count(InventoryBalance.id)).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.item_id == item_id,
            InventoryBalance.quantity > 0,
        ))
        if stocked:
            raise HTTPException(
                409,
                "This item has stock on hand. Transfer or issue its stock before deactivation.",
            )

    catalog_link_id = data.material_catalog_item_id or item.material_catalog_item_id
    if catalog_link_id:
        catalog_item = validate_catalog_inventory_link(
            db, company_id, data.sku, data.unit,
            catalog_link_id,
            exclude_item_id=item.id,
            allow_inactive=(catalog_link_id == item.material_catalog_item_id),
        )
        item.material_catalog_item_id = catalog_item.id

    item.sku = data.sku.strip().upper()
    item.name = data.name.strip()
    item.description = data.description
    item.specification = data.specification
    item.category = data.category
    item.unit = data.unit.strip()
    item.minimum_stock = data.minimum_stock
    item.tracking_mode = data.tracking_mode
    item.is_active = data.is_active

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Inventory item could not be updated")
    db.refresh(item)
    return item


@router.get(
    "/companies/{company_id}/inventory/balances",
    response_model=list[BalanceOut],
)
def list_inventory_balances(
    company_id: str,
    warehouse_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)
    reservations = (
        select(
            InventoryMovement.company_id.label("company_id"),
            InventoryMovement.warehouse_id.label("warehouse_id"),
            InventoryMovement.item_id.label("item_id"),
            InventoryMovement.bin_id.label("bin_id"),
            func.sum(case(
                (InventoryMovement.movement_type == "stock_reservation", InventoryMovement.quantity),
                else_=-InventoryMovement.quantity,
            )).label("reserved_quantity"),
        )
        .where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.movement_type.in_(("stock_reservation", "stock_reservation_release")),
        )
        .group_by(
            InventoryMovement.company_id, InventoryMovement.warehouse_id,
            InventoryMovement.item_id, InventoryMovement.bin_id,
        )
    ).subquery("inventory_reserved_totals")
    warehouse_reservations = (
        select(
            reservations.c.company_id,
            reservations.c.warehouse_id,
            reservations.c.item_id,
            func.sum(reservations.c.reserved_quantity).label("reserved_quantity"),
        )
        .group_by(
            reservations.c.company_id,
            reservations.c.warehouse_id,
            reservations.c.item_id,
        )
    ).subquery("inventory_warehouse_reserved_totals")
    warehouse_stock = (
        select(
            InventoryBalance.company_id.label("company_id"),
            InventoryBalance.warehouse_id.label("warehouse_id"),
            InventoryBalance.item_id.label("item_id"),
            func.sum(InventoryBalance.quantity).label("total_quantity"),
        )
        .where(InventoryBalance.company_id == company_id)
        .group_by(
            InventoryBalance.company_id,
            InventoryBalance.warehouse_id,
            InventoryBalance.item_id,
        )
    ).subquery("inventory_warehouse_stock_totals")
    stmt = (
        select(
            InventoryItem.id.label("item_id"), InventoryItem.sku,
            InventoryItem.name.label("item_name"), InventoryItem.unit,
            InventoryWarehouse.id.label("warehouse_id"),
            InventoryWarehouse.name.label("warehouse_name"),
            InventoryBin.id.label("bin_id"), InventoryBin.bin_code,
            InventoryBin.name.label("bin_name"),
            InventoryBin.is_default.label("is_default_bin"),
            func.coalesce(InventoryBalance.quantity, 0).label("quantity"),
            func.coalesce(reservations.c.reserved_quantity, 0).label("reserved_quantity"),
            func.coalesce(warehouse_stock.c.total_quantity, 0).label("warehouse_quantity"),
            func.coalesce(warehouse_reservations.c.reserved_quantity, 0).label("warehouse_reserved_quantity"),
            InventoryItem.minimum_stock,
        )
        .select_from(InventoryItem)
        .join(InventoryWarehouse, InventoryWarehouse.company_id == InventoryItem.company_id)
        .join(InventoryBin, and_(
            InventoryBin.company_id == company_id,
            InventoryBin.warehouse_id == InventoryWarehouse.id,
            InventoryBin.is_active.is_(True),
        ))
        .outerjoin(reservations, and_(
            reservations.c.company_id == company_id,
            reservations.c.warehouse_id == InventoryWarehouse.id,
            reservations.c.item_id == InventoryItem.id,
            reservations.c.bin_id == InventoryBin.id,
        ))
        .outerjoin(warehouse_stock, and_(
            warehouse_stock.c.company_id == company_id,
            warehouse_stock.c.warehouse_id == InventoryWarehouse.id,
            warehouse_stock.c.item_id == InventoryItem.id,
        ))
        .outerjoin(warehouse_reservations, and_(
            warehouse_reservations.c.company_id == company_id,
            warehouse_reservations.c.warehouse_id == InventoryWarehouse.id,
            warehouse_reservations.c.item_id == InventoryItem.id,
        ))
        .outerjoin(InventoryBalance, and_(
            InventoryBalance.company_id == company_id,
            InventoryBalance.item_id == InventoryItem.id,
            InventoryBalance.warehouse_id == InventoryWarehouse.id,
            InventoryBalance.bin_id == InventoryBin.id,
        ))
        .where(
            InventoryItem.company_id == company_id,
            InventoryItem.is_active.is_(True),
            InventoryWarehouse.company_id == company_id,
            InventoryWarehouse.is_active.is_(True),
        )
    )
    if warehouse_id:
        get_warehouse(db, company_id, warehouse_id)
        stmt = stmt.where(InventoryWarehouse.id == warehouse_id)
    rows = db.execute(stmt.order_by(
        InventoryItem.name, InventoryWarehouse.name, InventoryBin.bin_code
    )).all()
    result = []
    for row in rows:
        quantity = Decimal(str(row.quantity))
        reserved = Decimal(str(row.reserved_quantity))
        warehouse_quantity = Decimal(str(row.warehouse_quantity))
        warehouse_reserved = Decimal(str(row.warehouse_reserved_quantity))
        warehouse_available = warehouse_quantity - warehouse_reserved
        result.append(BalanceOut(
            item_id=row.item_id, sku=row.sku, item_name=row.item_name,
            unit=row.unit, warehouse_id=row.warehouse_id,
            warehouse_name=row.warehouse_name, bin_id=row.bin_id,
            bin_code=row.bin_code, bin_name=row.bin_name,
            quantity=quantity, reserved_quantity=reserved,
            available_quantity=max(quantity - reserved, Decimal("0")),
            minimum_stock=row.minimum_stock,
            below_minimum=warehouse_available < Decimal(str(row.minimum_stock)),
            suggested_replenishment=(
                max(Decimal(str(row.minimum_stock)) - warehouse_available, Decimal("0"))
                if row.is_default_bin else Decimal("0")
            ),
        ))
    return result


@router.get(
    "/companies/{company_id}/inventory/movements",
    response_model=list[MovementOut],
)
def list_inventory_movements(
    company_id: str,
    warehouse_id: str | None = None,
    item_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)

    stmt = select(InventoryMovement).where(
        InventoryMovement.company_id == company_id
    )

    if warehouse_id:
        get_warehouse(db, company_id, warehouse_id)
        stmt = stmt.where(
            InventoryMovement.warehouse_id == warehouse_id
        )

    if item_id:
        item = db.scalar(
            select(InventoryItem).where(
                InventoryItem.id == item_id,
                InventoryItem.company_id == company_id,
            )
        )
        if item is None:
            raise HTTPException(404, "Inventory item not found")

        stmt = stmt.where(InventoryMovement.item_id == item_id)

    return list(
        db.scalars(
            stmt.order_by(
                InventoryMovement.created_at.desc()
            )
        ).all()
    )


@router.get(
    "/companies/{company_id}/inventory/purchase-orders/{purchase_order_id}/received-quantities"
)
def get_purchase_order_received_quantities(
    company_id: str,
    purchase_order_id: str,
    purchase_order_type: str = "rfq",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return received and remaining quantities for either PO source."""
    check_membership(db, company_id, user)

    if purchase_order_type == "manual":
        order_model = ManualPurchaseOrder
        item_model = ManualPurchaseOrderItem
        receipt_model = ManualInventoryReceipt
        receipt_line_model = ManualInventoryReceiptLine
    elif purchase_order_type == "rfq":
        order_model = PurchaseOrder
        item_model = PurchaseOrderItem
        receipt_model = InventoryReceipt
        receipt_line_model = InventoryReceiptLine
    else:
        raise HTTPException(422, "Purchase order type must be 'rfq' or 'manual'")

    order = db.scalar(
        select(order_model).where(
            order_model.id == purchase_order_id,
            order_model.company_id == company_id,
        )
    )
    if order is None:
        raise HTTPException(404, "Purchase order not found")

    received_subquery = (
        select(
            receipt_line_model.purchase_order_item_id.label("po_item_id"),
            func.coalesce(func.sum(receipt_line_model.quantity), 0).label(
                "received_quantity"
            ),
        )
        .join(
            receipt_model,
            receipt_model.id == receipt_line_model.receipt_id,
        )
        .where(
            receipt_model.company_id == company_id,
            receipt_model.purchase_order_id == purchase_order_id,
            receipt_model.status == "posted",
        )
        .group_by(receipt_line_model.purchase_order_item_id)
        .subquery()
    )

    rows = db.execute(
        select(
            item_model,
            func.coalesce(
                received_subquery.c.received_quantity, 0
            ).label("received_quantity"),
        )
        .outerjoin(
            received_subquery,
            received_subquery.c.po_item_id == item_model.id,
        )
        .where(item_model.purchase_order_id == purchase_order_id)
        .order_by(item_model.id)
    ).all()

    result_lines = []
    for po_item, received_value in rows:
        ordered = Decimal(str(po_item.quantity or 0))
        received = Decimal(str(received_value or 0))
        remaining = max(Decimal("0"), ordered - received)
        result_lines.append({
            "purchase_order_item_id": po_item.id,
            "ordered_quantity": str(ordered),
            "received_quantity": str(received),
            "remaining_quantity": str(remaining),
            "unit": po_item.unit,
        })

    return {
        "purchase_order_id": order.id,
        "purchase_order_number": order.po_number,
        "purchase_order_type": purchase_order_type,
        "lines": result_lines,
    }


@router.post(
    "/companies/{company_id}/inventory/receipts",
    status_code=201,
)
def receive_purchase_order(
    company_id: str,
    data: ReceiptCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)

    if len({line.purchase_order_item_id for line in data.lines}) != len(data.lines):
        raise HTTPException(
            422, "Do not repeat the same purchase order item in one receipt"
        )

    if data.purchase_order_type == "manual":
        order_model = ManualPurchaseOrder
        item_model = ManualPurchaseOrderItem
        receipt_model = ManualInventoryReceipt
        receipt_line_model = ManualInventoryReceiptLine
        movement_reference_type = "manual_purchase_order"
    elif data.purchase_order_type == "rfq":
        order_model = PurchaseOrder
        item_model = PurchaseOrderItem
        receipt_model = InventoryReceipt
        receipt_line_model = InventoryReceiptLine
        movement_reference_type = "purchase_order"
    else:
        raise HTTPException(422, "Purchase order type must be 'rfq' or 'manual'")

    warehouse = get_warehouse(
        db, company_id, data.warehouse_id, lock=True
    )
    order = db.scalar(
        select(order_model)
        .where(
            order_model.id == data.purchase_order_id,
            order_model.company_id == company_id,
        )
        .with_for_update()
    )
    if order is None:
        raise HTTPException(404, "Purchase order not found")
    if order.status != "issued":
        raise HTTPException(
            409, "Only issued purchase orders can be received"
        )

    duplicate_receipt = db.scalar(
        select(InventoryReceipt.id).where(
            InventoryReceipt.company_id == company_id,
            InventoryReceipt.receipt_number == data.receipt_number.strip(),
        )
    )
    duplicate_manual_receipt = db.scalar(
        select(ManualInventoryReceipt.id).where(
            ManualInventoryReceipt.company_id == company_id,
            ManualInventoryReceipt.receipt_number == data.receipt_number.strip(),
        )
    )
    if duplicate_receipt or duplicate_manual_receipt:
        raise HTTPException(409, "Receipt number already exists in this company")

    receipt = receipt_model(
        company_id=company_id,
        warehouse_id=warehouse.id,
        purchase_order_id=order.id,
        receipt_number=data.receipt_number.strip(),
        supplier_delivery_note=data.supplier_delivery_note,
        notes=data.notes,
        status="posted",
        received_by=user.id,
    )
    db.add(receipt)
    db.flush()

    response_lines = []
    for line in data.lines:
        line_bin = (
            get_inventory_bin(db, company_id, warehouse.id, line.bin_id, lock=True)
            if line.bin_id else get_default_bin(db, company_id, warehouse.id, lock=True)
        )
        po_item = db.scalar(
            select(item_model)
            .where(
                item_model.id == line.purchase_order_item_id,
                item_model.purchase_order_id == order.id,
            )
            .with_for_update()
        )
        if po_item is None:
            raise HTTPException(404, "Purchase order line not found")

        item = None
        catalog_item = None
        catalog_item_id = getattr(po_item, "catalog_item_id", None)
        item_no = (getattr(po_item, "item_no", None) or "").strip()

        # Manual purchase-order lines can carry the exact company catalog ID.
        # Never resolve a catalog reference outside the active company.
        if catalog_item_id:
            catalog_item = db.scalar(
                select(MaterialCatalogItem).where(
                    MaterialCatalogItem.id == catalog_item_id,
                    MaterialCatalogItem.company_id == company_id,
                )
            )
            if catalog_item is None:
                raise HTTPException(
                    409, "The purchase order references a material outside this company"
                )
            if not catalog_item.is_active:
                raise HTTPException(409, "The referenced catalog material is inactive")
            item_no = catalog_item.item_no.strip()

        linked_catalog_inventory_item = None
        if catalog_item is not None:
            linked_catalog_inventory_item = db.scalar(
                select(InventoryItem).where(
                    InventoryItem.company_id == company_id,
                    InventoryItem.material_catalog_item_id == catalog_item.id,
                ).with_for_update()
            )

        if line.item_id:
            item = db.scalar(
                select(InventoryItem).where(
                    InventoryItem.id == line.item_id,
                    InventoryItem.company_id == company_id,
                    InventoryItem.is_active.is_(True),
                )
            )
            if item is None:
                raise HTTPException(404, "Inventory item not found or inactive")
            if linked_catalog_inventory_item is not None and linked_catalog_inventory_item.id != item.id:
                raise HTTPException(
                    409, "This catalog material is already linked to another inventory item"
                )
            if item.unit.strip().casefold() != po_item.unit.strip().casefold():
                raise HTTPException(
                    409,
                    f"Unit mismatch for item {item.sku}: inventory unit is "
                    f"{item.unit}, purchase order unit is {po_item.unit}",
                )
            if item_no and item.sku.strip().casefold() != item_no.casefold():
                raise HTTPException(
                    409,
                    "Selected inventory item does not match the purchase-order material code",
                )
        elif linked_catalog_inventory_item is not None:
            item = linked_catalog_inventory_item
        elif item_no:
            # Stable material-code match only. Names are descriptive and must
            # never be used as an identity key.
            item = db.scalar(
                select(InventoryItem).where(
                    InventoryItem.company_id == company_id,
                    InventoryItem.sku == item_no.upper(),
                    InventoryItem.is_active.is_(True),
                )
            )
            if item is None:
                item = InventoryItem(
                    company_id=company_id,
                    sku=item_no.upper(),
                    name=(catalog_item.description if catalog_item else po_item.item_description).strip()[:250],
                    description=(catalog_item.description if catalog_item else po_item.item_description).strip(),
                    specification=getattr(po_item, "specification", None),
                    category=(catalog_item.material_category if catalog_item else getattr(po_item, "category", None)),
                    unit=po_item.unit.strip(),
                    minimum_stock=Decimal("0"),
                    created_by=user.id,
                )
                db.add(item)
                db.flush()
            if item.unit.strip().casefold() != po_item.unit.strip().casefold():
                raise HTTPException(
                    409,
                    f"Unit mismatch for material code {item_no}: inventory unit is "
                    f"{item.unit}, purchase order unit is {po_item.unit}",
                )
        else:
            # Legacy PO lines without a catalog code receive a deterministic
            # line-specific SKU. This avoids unsafe fuzzy name matching while
            # keeping older issued purchase orders receivable.
            generated_sku = f"PO-{po_item.id[:16].upper()}"
            item = db.scalar(
                select(InventoryItem).where(
                    InventoryItem.company_id == company_id,
                    InventoryItem.sku == generated_sku,
                    InventoryItem.is_active.is_(True),
                )
            )
            if item is None:
                description = (po_item.item_description or "").strip()
                if len(description) < 2:
                    raise HTTPException(
                        422, "Purchase order item description is required"
                    )
                item = InventoryItem(
                    company_id=company_id,
                    sku=generated_sku,
                    name=description[:250],
                    description=description,
                    specification=getattr(po_item, "specification", None),
                    category=getattr(po_item, "category", None),
                    unit=po_item.unit.strip(),
                    minimum_stock=Decimal("0"),
                    created_by=user.id,
                )
                db.add(item)
                db.flush()
            if item.unit.strip().casefold() != po_item.unit.strip().casefold():
                raise HTTPException(
                    409,
                    f"Unit mismatch for generated stock item {generated_sku}",
                )

        if catalog_item is not None:
            if item.material_catalog_item_id and item.material_catalog_item_id != catalog_item.id:
                raise HTTPException(
                    409, "Selected inventory item is linked to a different catalog material"
                )
            if item.material_catalog_item_id is None:
                item.material_catalog_item_id = catalog_item.id

        received_before = db.scalar(
            select(func.coalesce(func.sum(receipt_line_model.quantity), 0))
            .join(
                receipt_model,
                receipt_model.id == receipt_line_model.receipt_id,
            )
            .where(
                receipt_model.company_id == company_id,
                receipt_model.purchase_order_id == order.id,
                receipt_model.status == "posted",
                receipt_line_model.purchase_order_item_id == po_item.id,
            )
        )
        received_before = Decimal(str(received_before or 0))
        ordered_quantity = Decimal(str(po_item.quantity))
        requested_quantity = Decimal(str(line.quantity))
        remaining = ordered_quantity - received_before
        if requested_quantity > remaining:
            raise HTTPException(
                409,
                f"Receiving quantity exceeds remaining quantity for "
                f"'{po_item.item_description}'. Remaining: {remaining} {po_item.unit}",
            )

        receipt_line = receipt_line_model(
            receipt_id=receipt.id,
            purchase_order_item_id=po_item.id,
            item_id=item.id,
            quantity=requested_quantity,
            unit=po_item.unit,
            notes=line.notes,
        )
        db.add(receipt_line)
        db.flush()

        balance = db.scalar(
            select(InventoryBalance)
            .where(
                InventoryBalance.company_id == company_id,
                InventoryBalance.warehouse_id == warehouse.id,
                InventoryBalance.item_id == item.id,
                InventoryBalance.bin_id == line_bin.id,
            )
            .with_for_update()
        )
        if balance is None:
            balance = InventoryBalance(
                company_id=company_id,
                warehouse_id=warehouse.id,
                item_id=item.id,
                bin_id=line_bin.id,
                quantity=Decimal("0"),
            )
            db.add(balance)
            db.flush()
        balance.quantity = Decimal(str(balance.quantity)) + requested_quantity

        movement = InventoryMovement(
            company_id=company_id,
            warehouse_id=warehouse.id,
            item_id=item.id,
            bin_id=line_bin.id,
            receipt_line_id=(
                receipt_line.id if data.purchase_order_type == "rfq" else None
            ),
            source_receipt_line_id=(
                receipt_line.id if data.purchase_order_type == "manual" else None
            ),
            movement_type="receipt",
            quantity=requested_quantity,
            reference_type=movement_reference_type,
            reference_id=order.id,
            notes=line.notes or data.notes,
            created_by=user.id,
        )
        db.add(movement)
        db.flush()
        from app.procurement.inventory_tracking import apply_receipt_tracking
        apply_receipt_tracking(
            db=db,
            company_id=company_id,
            item=item,
            warehouse_id=warehouse.id,
            bin_id=line_bin.id,
            quantity=requested_quantity,
            movement=movement,
            lot_allocations=line.lot_allocations,
            serial_numbers=line.serial_numbers,
            created_by=user.id,
        )
        cost_record = receive_cost(
            db,
            company_id=company_id,
            warehouse_id=warehouse.id,
            item_id=item.id,
            movement=movement,
            quantity=requested_quantity,
            unit_price=(
                Decimal(str(po_item.unit_price))
                * (
                    Decimal("1")
                    - (
                        Decimal(str(getattr(order, "discount_amount", 0) or 0))
                        / Decimal(str(order.subtotal))
                    )
                )
                if Decimal(str(getattr(order, "subtotal", 0) or 0)) > 0
                else Decimal(str(po_item.unit_price))
            ),
            purchase_currency=order.currency,
            exchange_rate=data.exchange_rate,
            user_id=user.id,
        )
        response_lines.append({
            "purchase_order_item_id": po_item.id,
            "item_id": item.id,
            "sku": item.sku,
            "item_name": item.name,
            "quantity_received": str(requested_quantity),
            "unit": po_item.unit,
            "remaining_after_receipt": str(remaining - requested_quantity),
        })

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "Receipt could not be saved because of a duplicate or conflicting record",
        )

    return {
        "message": "Inventory receipt posted successfully",
        "receipt_id": receipt.id,
        "receipt_number": receipt.receipt_number,
        "purchase_order_id": order.id,
        "purchase_order_number": order.po_number,
        "purchase_order_type": data.purchase_order_type,
        "warehouse_id": warehouse.id,
        "warehouse_name": warehouse.name,
        "received_by": user.id,
        "received_at": receipt.received_at,
        "lines": response_lines,
    }


# Register stock issue and warehouse transfer endpoints.
from app.procurement import inventory_operations
from app.procurement import inventory_adjustments


@router.get("/companies/{company_id}/inventory/receipts")
def list_inventory_receipts(
    company_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)
    records = []
    for receipt_model, line_model, order_model, order_type in (
        (InventoryReceipt, InventoryReceiptLine, PurchaseOrder, "rfq"),
        (ManualInventoryReceipt, ManualInventoryReceiptLine, ManualPurchaseOrder, "manual"),
    ):
        receipts = db.scalars(
            select(receipt_model)
            .where(receipt_model.company_id == company_id)
            .order_by(receipt_model.received_at.desc())
        ).all()
        for receipt in receipts:
            order = db.get(order_model, receipt.purchase_order_id)
            warehouse = db.get(InventoryWarehouse, receipt.warehouse_id)
            lines = db.scalars(
                select(line_model).where(line_model.receipt_id == receipt.id)
            ).all()
            records.append({
                "id": receipt.id,
                "receipt_number": receipt.receipt_number,
                "purchase_order_id": receipt.purchase_order_id,
                "purchase_order_number": getattr(order, "po_number", None),
                "purchase_order_type": order_type,
                "supplier_name": getattr(order, "supplier_name_snapshot", None) or "—",
                "warehouse_name": warehouse.name if warehouse else "—",
                "supplier_delivery_note": receipt.supplier_delivery_note,
                "notes": receipt.notes,
                "status": receipt.status,
                "received_by": receipt.received_by,
                "received_at": receipt.received_at,
                "lines": [{
                    "item_id": line.item_id,
                    "item_name": (db.get(InventoryItem, line.item_id).name if db.get(InventoryItem, line.item_id) else "—"),
                    "sku": (db.get(InventoryItem, line.item_id).sku if db.get(InventoryItem, line.item_id) else "—"),
                    "quantity": line.quantity,
                    "unit": line.unit,
                    "notes": line.notes,
                } for line in lines],
            })
    return sorted(records, key=lambda item: item["received_at"], reverse=True)


# Register warehouse-bin endpoints after the router has been defined.
from app.procurement.inventory_bins import get_default_bin, get_inventory_bin  # noqa: E402


# Tracking routes are registered after the inventory router and models exist.
from app.procurement import inventory_tracking  # noqa: E402,F401


@router.get("/companies/{company_id}/inventory/valuation")
def get_inventory_valuation(
    company_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)
    return {
        "costing_method": "moving_weighted_average",
        "cost_pool": "company_item_warehouse",
        "bin_policy": "bins_share_the_warehouse_average",
        "balances": valuation_snapshot(db, company_id),
    }


@router.post("/companies/{company_id}/inventory/valuation/seed", status_code=201)
def seed_existing_inventory_valuation(
    company_id: str,
    data: ValuationSeedCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, MANAGER_ROLES)
    warehouse = get_warehouse(db, company_id, data.warehouse_id, lock=True)
    item = db.scalar(select(InventoryItem).where(
        InventoryItem.company_id == company_id,
        InventoryItem.id == data.item_id,
        InventoryItem.is_active.is_(True),
    ).with_for_update())
    if item is None:
        raise HTTPException(404, "Inventory item not found or inactive")
    reference = data.reference.strip()
    currency = _company_currency(db, company_id)
    existing = db.scalar(select(InventoryMovement).where(
        InventoryMovement.company_id == company_id,
        InventoryMovement.warehouse_id == warehouse.id,
        InventoryMovement.item_id == item.id,
        InventoryMovement.movement_type == "valuation_seed",
        InventoryMovement.reference_id == reference,
    ))
    if existing is not None:
        tx = db.scalar(select(InventoryCostTransaction).where(
            InventoryCostTransaction.company_id == company_id,
            InventoryCostTransaction.movement_id == existing.id,
        ))
        if tx is None or Decimal(str(tx.unit_cost)) != Decimal(str(data.unit_cost)):
            raise HTTPException(409, "This valuation reference was already used with different cost data")
        return {
            "message": "Existing inventory valuation was already initialized",
            "movement_id": existing.id,
            "quantity": str(tx.quantity),
            "unit_cost": str(tx.unit_cost),
            "total_cost": str(tx.total_cost),
            "currency": currency,
            "idempotent_replay": True,
        }
    pool = db.scalar(select(InventoryValuationBalance).where(
        InventoryValuationBalance.company_id == company_id,
        InventoryValuationBalance.warehouse_id == warehouse.id,
        InventoryValuationBalance.item_id == item.id,
    ).with_for_update())
    if pool is not None:
        raise HTTPException(409, "This item already has a valuation balance in the selected warehouse")
    on_hand = Decimal(str(db.scalar(select(func.coalesce(func.sum(InventoryBalance.quantity), 0)).where(
        InventoryBalance.company_id == company_id,
        InventoryBalance.warehouse_id == warehouse.id,
        InventoryBalance.item_id == item.id,
    )) or 0))
    if on_hand <= 0:
        raise HTTPException(409, "There is no existing physical stock to initialize")
    movement = InventoryMovement(
        company_id=company_id, warehouse_id=warehouse.id, item_id=item.id,
        movement_type="valuation_seed", quantity=on_hand,
        reference_type="valuation_seed", reference_id=reference,
        notes="Initial moving weighted-average valuation | " + reference,
        created_by=user.id,
    )
    db.add(movement)
    db.flush()
    tx = receive_cost(
        db, company_id=company_id, warehouse_id=warehouse.id, item_id=item.id,
        movement=movement, quantity=on_hand, unit_price=data.unit_cost,
        purchase_currency=currency, exchange_rate=None, user_id=user.id,
        movement_type="valuation_seed",
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Inventory valuation initialization conflicted with another update")
    return {
        "message": "Existing inventory valuation initialized successfully",
        "movement_id": movement.id,
        "quantity": str(tx.quantity),
        "unit_cost": str(tx.unit_cost),
        "total_cost": str(tx.total_cost),
        "currency": currency,
        "idempotent_replay": False,
    }


@router.get("/companies/{company_id}/inventory/valuation/{item_id}/transactions")
def list_inventory_cost_transactions(
    company_id: str,
    item_id: str,
    warehouse_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)
    filters = [
        InventoryCostTransaction.company_id == company_id,
        InventoryCostTransaction.item_id == item_id,
    ]
    if warehouse_id:
        filters.append(InventoryCostTransaction.warehouse_id == warehouse_id)
    rows = db.scalars(select(InventoryCostTransaction).where(*filters).order_by(
        InventoryCostTransaction.created_at.desc(), InventoryCostTransaction.id.desc()
    ).limit(500)).all()
    return [{
        "id": row.id, "movement_id": row.movement_id,
        "reference_movement_id": row.reference_movement_id,
        "warehouse_id": row.warehouse_id, "movement_type": row.movement_type,
        "currency": row.currency, "quantity": str(row.quantity),
        "unit_cost": str(row.unit_cost), "total_cost": str(row.total_cost),
        "journal_entry_id": row.journal_entry_id,
        "accounting_status": row.accounting_status,
        "quantity_before": str(row.quantity_before),
        "quantity_after": str(row.quantity_after),
        "value_before": str(row.value_before), "value_after": str(row.value_after),
        "created_at": row.created_at,
    } for row in rows]
