
"""Stock issue and inter-warehouse transfer APIs for NOVA ERP."""

from datetime import date
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.security import get_current_user

from app.procurement.inventory import (
    router,
    check_membership,
    get_warehouse,
    make_id,
    WRITE_ROLES,
    LotAllocationInput,
)
from app.procurement.inventory_models import (
    InventoryItem,
    InventoryBalance,
    InventoryMovement,
    InventoryWarehouse,
    InventoryLot,
    InventoryLotBalance,
    InventorySerial,
    InventoryMovementTracking,
    InventoryCostTransaction,
)
from app.procurement.inventory_bins import get_default_bin, get_inventory_bin
from app.procurement.inventory_tracking import (
    TrackingLotAllocationInput, apply_issue_tracking, apply_transfer_tracking,
    apply_return_tracking, apply_receipt_tracking, apply_reservation_tracking,
    apply_reservation_release_tracking,
)
from app.procurement.inventory_costing import (
    receive_cost, issue_cost, transfer_cost, return_cost, _company_currency,
)


def resolve_inventory_bin(db: Session, company_id: str, warehouse_id: str, bin_id: str | None = None):
    if bin_id:
        return get_inventory_bin(db, company_id, warehouse_id, bin_id, lock=True)
    return get_default_bin(db, company_id, warehouse_id, lock=True)


def get_active_reservations(db: Session, company_id: str, warehouse_id: str, item_id: str, bin_id: str | None = None):
    """Return active reservation movements and their unreleased quantities."""
    movements = list(db.scalars(
        select(InventoryMovement).where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.warehouse_id == warehouse_id,
            InventoryMovement.item_id == item_id,
            *([InventoryMovement.bin_id == bin_id] if bin_id else []),
            InventoryMovement.movement_type.in_(
                ("stock_reservation", "stock_reservation_release")
            ),
        ).order_by(InventoryMovement.created_at, InventoryMovement.id)
    ).all())
    reservations = {
        movement.id: {
            "movement": movement,
            "quantity": Decimal(str(movement.quantity)),
            "released": Decimal("0"),
        }
        for movement in movements
        if movement.movement_type == "stock_reservation"
    }
    for movement in movements:
        if movement.movement_type == "stock_reservation_release":
            reservation = reservations.get(movement.reference_id or "")
            if reservation:
                reservation["released"] += Decimal(str(movement.quantity))
    return [
        {**entry, "remaining": entry["quantity"] - entry["released"]}
        for entry in reservations.values()
        if entry["quantity"] > entry["released"]
    ]


def get_reserved_quantity(db: Session, company_id: str, warehouse_id: str, item_id: str, bin_id: str | None = None) -> Decimal:
    return sum(
        (entry["remaining"] for entry in get_active_reservations(
            db, company_id, warehouse_id, item_id, bin_id
        )),
        Decimal("0"),
    )


class OpeningBalanceCreate(BaseModel):
    warehouse_id: str
    bin_id: str | None = None
    item_id: str
    quantity: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(ge=0, max_digits=18, decimal_places=4)
    lot_allocations: list[LotAllocationInput] = Field(default_factory=list)
    serial_numbers: list[str] = Field(default_factory=list)
    reference: str = Field(min_length=1, max_length=120)
    notes: str | None = None


class StockIssueCreate(BaseModel):
    warehouse_id: str
    bin_id: str | None = None
    item_id: str
    quantity: Decimal = Field(gt=0)
    lot_allocations: list[TrackingLotAllocationInput] = Field(default_factory=list)
    serial_ids: list[str] = Field(default_factory=list)
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = None


class StockReservationCreate(BaseModel):
    warehouse_id: str
    bin_id: str | None = None
    item_id: str
    quantity: Decimal = Field(gt=0)
    lot_allocations: list[TrackingLotAllocationInput] = Field(default_factory=list)
    serial_ids: list[str] = Field(default_factory=list)
    reference: str = Field(min_length=1, max_length=120)
    notes: str | None = None


class StockReservationRelease(BaseModel):
    notes: str | None = None


class StockReservationFulfill(BaseModel):
    reference: str = Field(min_length=1, max_length=120)
    notes: str | None = None


class StockReturnCreate(BaseModel):
    issue_movement_id: str
    warehouse_id: str
    bin_id: str | None = None
    quantity: Decimal = Field(gt=0)
    lot_allocations: list[TrackingLotAllocationInput] = Field(default_factory=list)
    serial_ids: list[str] = Field(default_factory=list)
    reference: str = Field(min_length=1, max_length=120)
    notes: str | None = None


class StockTransferCreate(BaseModel):
    source_warehouse_id: str
    source_bin_id: str | None = None
    destination_warehouse_id: str
    destination_bin_id: str | None = None
    item_id: str
    quantity: Decimal = Field(gt=0)
    lot_allocations: list[TrackingLotAllocationInput] = Field(default_factory=list)
    serial_ids: list[str] = Field(default_factory=list)
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = None


@router.get(
    "/companies/{company_id}/inventory/reservations",
)
def list_inventory_reservations(
    company_id: str,
    warehouse_id: str | None = None,
    item_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)
    filters = [
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type.in_(
            ("stock_reservation", "stock_reservation_release")
        ),
    ]
    if warehouse_id:
        filters.append(InventoryMovement.warehouse_id == warehouse_id)
    if item_id:
        filters.append(InventoryMovement.item_id == item_id)

    movements = list(db.scalars(
        select(InventoryMovement).where(*filters)
        .order_by(InventoryMovement.created_at, InventoryMovement.id)
    ).all())
    reservations = {
        movement.id: {
            "movement": movement,
            "quantity": Decimal(str(movement.quantity)),
            "released": Decimal("0"),
        }
        for movement in movements
        if movement.movement_type == "stock_reservation"
    }
    for movement in movements:
        if movement.movement_type == "stock_reservation_release":
            entry = reservations.get(movement.reference_id or "")
            if entry:
                entry["released"] += Decimal(str(movement.quantity))

    result = []
    for entry in reservations.values():
        reservation = entry["movement"]
        remaining = entry["quantity"] - entry["released"]
        if remaining <= 0:
            continue
        item = db.scalar(select(InventoryItem).where(
            InventoryItem.id == reservation.item_id,
            InventoryItem.company_id == company_id,
        ))
        warehouse = db.scalar(select(InventoryWarehouse).where(
            InventoryWarehouse.id == reservation.warehouse_id,
            InventoryWarehouse.company_id == company_id,
        ))
        raw_reference = reservation.notes or ""
        reference = raw_reference.split(" | ", 1)[0]
        notes = raw_reference.split(" | ", 1)[1] if " | " in raw_reference else ""
        result.append({
            "id": reservation.id,
            "warehouse_id": reservation.warehouse_id,
            "bin_id": reservation.bin_id,
            "item_id": reservation.item_id,
            "item_name": item.name if item else reservation.item_id,
            "sku": item.sku if item else "",
            "unit": item.unit if item else "",
            "warehouse_name": warehouse.name if warehouse else reservation.warehouse_id,
            "quantity": str(entry["quantity"]),
            "released_quantity": str(entry["released"]),
            "remaining_quantity": str(remaining),
            "reference": reference,
            "notes": notes,
            "created_at": reservation.created_at,
            "active": True,
        })
    result.sort(key=lambda row: row["created_at"], reverse=True)
    return result


@router.post(
    "/companies/{company_id}/inventory/reservations",
    status_code=201,
)
def reserve_inventory_stock(
    company_id: str,
    data: StockReservationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)
    warehouse = get_warehouse(db, company_id, data.warehouse_id, lock=True)
    bin_record = resolve_inventory_bin(db, company_id, warehouse.id, data.bin_id)
    item = db.scalar(select(InventoryItem).where(
        InventoryItem.id == data.item_id,
        InventoryItem.company_id == company_id,
        InventoryItem.is_active.is_(True),
    ))
    if item is None:
        raise HTTPException(404, "Inventory item not found or inactive")
    balance = db.scalar(select(InventoryBalance).where(
        InventoryBalance.company_id == company_id,
        InventoryBalance.warehouse_id == warehouse.id,
        InventoryBalance.item_id == item.id,
        InventoryBalance.bin_id == bin_record.id,
    ).with_for_update())
    if balance is None:
        raise HTTPException(409, "No stock balance exists for this item")
    on_hand = Decimal(str(balance.quantity))
    reserved = get_reserved_quantity(db, company_id, warehouse.id, item.id, bin_record.id)
    available = on_hand - reserved
    quantity = Decimal(str(data.quantity))
    reference = data.reference.strip()
    if not reference:
        raise HTTPException(422, "Reservation reference is required")
    reservation_id = str(uuid5(
        NAMESPACE_URL,
        f"nova-stock-reservation:{company_id}:{warehouse.id}:{item.id}:{reference.casefold()}",
    ))
    existing_reservation = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == reservation_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "stock_reservation",
    ))
    if existing_reservation is not None:
        if Decimal(str(existing_reservation.quantity)) != quantity or (data.bin_id is not None and existing_reservation.bin_id != data.bin_id):
            raise HTTPException(409, "This reservation reference was already used with a different quantity")
        replay_balance = db.scalar(select(InventoryBalance).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse.id,
            InventoryBalance.item_id == item.id,
            InventoryBalance.bin_id == existing_reservation.bin_id,
        ))
        replay_reserved = get_reserved_quantity(db, company_id, warehouse.id, item.id, existing_reservation.bin_id)
        replay_on_hand = Decimal(str(replay_balance.quantity)) if replay_balance else Decimal("0")
        return {
            "message": "Stock reservation was already recorded",
            "reservation_id": reservation_id,
            "warehouse_id": warehouse.id,
            "item_id": item.id,
            "quantity": str(quantity),
            "reserved_after": str(replay_reserved),
            "available_after": str(replay_on_hand - replay_reserved),
            "unit": item.unit,
            "idempotent_replay": True,
        }
    if quantity > available:
        raise HTTPException(
            409,
            f"Insufficient available stock. On hand: {on_hand}, reserved: {reserved}, available: {available} {item.unit}",
        )
    movement = InventoryMovement(
        id=reservation_id,
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        bin_id=bin_record.id,
        movement_type="stock_reservation",
        quantity=quantity,
        reference_type="stock_reservation",
        reference_id=reservation_id,
        notes=reference + ((" | " + data.notes.strip()) if data.notes and data.notes.strip() else ""),
        created_by=user.id,
    )
    db.add(movement)
    db.flush()
    apply_reservation_tracking(
        db=db, company_id=company_id, item=item, warehouse_id=warehouse.id,
        bin_id=bin_record.id, quantity=quantity, movement=movement,
        lot_allocations=data.lot_allocations, serial_ids=data.serial_ids,
    )
    try:
        db.commit()
        db.refresh(movement)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Stock reservation could not be saved")
    return {
        "message": "Stock reserved successfully",
        "reservation_id": reservation_id,
        "warehouse_id": warehouse.id,
        "item_id": item.id,
        "quantity": str(quantity),
        "reserved_after": str(reserved + quantity),
        "available_after": str(available - quantity),
        "unit": item.unit,
    }


@router.post(
    "/companies/{company_id}/inventory/reservations/{reservation_id}/release",
)
def release_inventory_reservation(
    company_id: str,
    reservation_id: str,
    data: StockReservationRelease,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)
    reservation = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == reservation_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "stock_reservation",
    ).with_for_update())
    if reservation is None:
        raise HTTPException(404, "Stock reservation not found")
    item = db.scalar(select(InventoryItem).where(
        InventoryItem.id == reservation.item_id,
        InventoryItem.company_id == company_id,
    ))
    if item is None:
        raise HTTPException(409, "Reservation item is not valid for this company")
    # Releasing a reservation must remain possible even if the warehouse
    # was subsequently deactivated; it does not create a stock movement.
    warehouse = db.scalar(select(InventoryWarehouse).where(
        InventoryWarehouse.id == reservation.warehouse_id,
        InventoryWarehouse.company_id == company_id,
    ).with_for_update())
    if warehouse is None:
        raise HTTPException(404, "Reservation warehouse not found")
    balance = db.scalar(select(InventoryBalance).where(
        InventoryBalance.company_id == company_id,
        InventoryBalance.warehouse_id == warehouse.id,
        InventoryBalance.item_id == reservation.item_id,
        InventoryBalance.bin_id == reservation.bin_id,
    ).with_for_update())
    release_id = str(uuid5(
        NAMESPACE_URL,
        f"nova-stock-reservation-release:{reservation.id}",
    ))
    existing_release = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == release_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "stock_reservation_release",
    ))
    if existing_release is not None:
        on_hand = Decimal(str(balance.quantity)) if balance else Decimal("0")
        reserved_after = get_reserved_quantity(
            db, company_id, warehouse.id, reservation.item_id
        )
        return {
            "message": "Stock reservation was already released",
            "reservation_id": reservation.id,
            "released_quantity": str(existing_release.quantity),
            "reserved_after": str(reserved_after),
            "available_after": str(on_hand - reserved_after),
            "movement_id": existing_release.id,
            "idempotent_replay": True,
        }

    active_rows = get_active_reservations(
        db, company_id, warehouse.id, reservation.item_id, reservation.bin_id
    )
    active = next(
        (row for row in active_rows if row["movement"].id == reservation.id),
        None,
    )
    remaining = active["remaining"] if active else Decimal("0")
    if remaining <= 0:
        raise HTTPException(409, "This reservation has already been fully released")
    release_quantity = remaining
    release = InventoryMovement(
        id=release_id,
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=reservation.item_id,
        bin_id=reservation.bin_id,
        movement_type="stock_reservation_release",
        quantity=release_quantity,
        reference_type="stock_reservation",
        reference_id=reservation.id,
        notes=data.notes,
        created_by=user.id,
    )
    db.add(release)
    db.flush()
    apply_reservation_release_tracking(
        db=db, company_id=company_id, item=item,
        reservation=reservation, release_movement=release,
    )
    try:
        db.commit()
        db.refresh(release)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Reservation release could not be saved")
    on_hand = Decimal(str(balance.quantity)) if balance else Decimal("0")
    reserved_after = get_reserved_quantity(
        db, company_id, warehouse.id, reservation.item_id
    )
    return {
        "message": "Stock reservation released successfully",
        "reservation_id": reservation.id,
        "released_quantity": str(release_quantity),
        "reserved_after": str(reserved_after),
        "available_after": str(on_hand - reserved_after),
        "movement_id": release.id,
        "idempotent_replay": False,
    }


@router.post(
    "/companies/{company_id}/inventory/reservations/{reservation_id}/fulfill",
    status_code=201,
)
def fulfill_inventory_reservation(
    company_id: str,
    reservation_id: str,
    data: StockReservationFulfill,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Convert one active reservation into an issue without releasing stock availability in between."""
    check_membership(db, company_id, user, WRITE_ROLES)
    reservation = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == reservation_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "stock_reservation",
    ).with_for_update())
    if reservation is None:
        raise HTTPException(404, "Stock reservation not found")
    item = db.scalar(select(InventoryItem).where(
        InventoryItem.id == reservation.item_id,
        InventoryItem.company_id == company_id,
    ))
    if item is None:
        raise HTTPException(409, "Reservation item is not valid for this company")
    warehouse = get_warehouse(db, company_id, reservation.warehouse_id, lock=True)
    balance = db.scalar(select(InventoryBalance).where(
        InventoryBalance.company_id == company_id,
        InventoryBalance.warehouse_id == warehouse.id,
        InventoryBalance.item_id == item.id,
        InventoryBalance.bin_id == reservation.bin_id,
    ).with_for_update())
    reference = data.reference.strip()
    if not reference:
        raise HTTPException(422, "An issue reference is required")
    issue_id = str(uuid5(
        NAMESPACE_URL,
        f"nova-stock-reservation-fulfillment:{reservation.id}",
    ))
    existing_issue = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == issue_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "issue",
    ))
    if existing_issue is not None:
        expected_prefix = f"Reference: {reference} | Fulfilled reservation:"
        if not (existing_issue.notes or "").casefold().startswith(expected_prefix.casefold()):
            raise HTTPException(409, "This reservation was already fulfilled with a different issue reference")
        return {
            "message": "Reservation was already fulfilled",
            "reservation_id": reservation.id,
            "movement_id": existing_issue.id,
            "quantity": str(existing_issue.quantity),
            "warehouse_id": warehouse.id,
            "item_id": item.id,
            "idempotent_replay": True,
        }
    release_id = str(uuid5(
        NAMESPACE_URL,
        f"nova-stock-reservation-release:{reservation.id}",
    ))
    existing_release = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == release_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "stock_reservation_release",
    ))
    if existing_release is not None:
        raise HTTPException(409, "This reservation has already been released and cannot be fulfilled")
    active_rows = get_active_reservations(
        db, company_id, warehouse.id, item.id, reservation.bin_id
    )
    active = next((row for row in active_rows if row["movement"].id == reservation.id), None)
    quantity = active["remaining"] if active else Decimal("0")
    if quantity <= 0:
        raise HTTPException(409, "This reservation has no remaining quantity to fulfill")
    on_hand = Decimal(str(balance.quantity)) if balance else Decimal("0")
    if on_hand < quantity:
        raise HTTPException(409, "On-hand stock is lower than the reserved quantity; reconcile stock before fulfillment")
    allocations = list(db.scalars(select(InventoryMovementTracking).where(
        InventoryMovementTracking.company_id == company_id,
        InventoryMovementTracking.movement_id == reservation.id,
    ).with_for_update()).all())
    lot_allocations = [row for row in allocations if row.lot_id]
    serial_allocations = [row for row in allocations if row.serial_id]
    if item.tracking_mode == "none" and allocations:
        raise HTTPException(409, "Untracked reservation unexpectedly contains tracking allocations")
    if item.tracking_mode == "lot":
        if serial_allocations or not lot_allocations or sum(
            (Decimal(str(row.quantity)) for row in lot_allocations), Decimal("0")
        ) != quantity:
            raise HTTPException(409, "Reservation lot allocations do not reconcile to its remaining quantity")
        for allocation in lot_allocations:
            lot = db.scalar(select(InventoryLot).where(
                InventoryLot.id == allocation.lot_id,
                InventoryLot.company_id == company_id,
                InventoryLot.item_id == item.id,
            ).with_for_update())
            if lot is None:
                raise HTTPException(409, "A reserved lot is no longer valid for this item")
            if lot.expiry_date and lot.expiry_date.date() < date.today():
                raise HTTPException(409, f"Expired lot '{lot.lot_number}' cannot be issued")
            lot_balance = db.scalar(select(InventoryLotBalance).where(
                InventoryLotBalance.company_id == company_id,
                InventoryLotBalance.warehouse_id == warehouse.id,
                InventoryLotBalance.item_id == item.id,
                InventoryLotBalance.bin_id == reservation.bin_id,
                InventoryLotBalance.lot_id == lot.id,
            ).with_for_update())
            amount = Decimal(str(allocation.quantity))
            if lot_balance is None or Decimal(str(lot_balance.quantity)) < amount:
                raise HTTPException(409, f"Lot '{lot.lot_number}' has insufficient physical balance")
            lot_balance.quantity = Decimal(str(lot_balance.quantity)) - amount
    elif item.tracking_mode == "serial":
        if lot_allocations or quantity != quantity.to_integral_value() or len(serial_allocations) != int(quantity):
            raise HTTPException(409, "Reservation serial allocations do not reconcile to its remaining quantity")
        serial_ids = [row.serial_id for row in serial_allocations]
        serial_rows = list(db.scalars(select(InventorySerial).where(
            InventorySerial.company_id == company_id,
            InventorySerial.item_id == item.id,
            InventorySerial.id.in_(serial_ids),
        ).with_for_update()).all())
        if len(serial_rows) != len(serial_ids):
            raise HTTPException(409, "A reserved serial number no longer exists")
        for serial in serial_rows:
            if (
                serial.status != "reserved"
                or serial.current_warehouse_id != warehouse.id
                or serial.current_bin_id != reservation.bin_id
            ):
                raise HTTPException(409, f"Serial '{serial.serial_number}' is no longer reserved at the original bin")
    elif item.tracking_mode not in ("none", "lot", "serial"):
        raise HTTPException(409, "Unsupported inventory tracking mode")

    issue = InventoryMovement(
        id=issue_id,
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        bin_id=reservation.bin_id,
        movement_type="issue",
        quantity=quantity,
        reference_type="stock_issue",
        reference_id=issue_id,
        notes=f"Reference: {reference} | Fulfilled reservation: {reservation.id}" + (
            f" | {data.notes.strip()}" if data.notes and data.notes.strip() else ""
        ),
        created_by=user.id,
    )
    release = InventoryMovement(
        id=release_id,
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        bin_id=reservation.bin_id,
        movement_type="stock_reservation_release",
        quantity=quantity,
        reference_type="stock_reservation",
        reference_id=reservation.id,
        notes=f"Fulfilled by issue {issue_id}",
        created_by=user.id,
    )
    db.add_all([issue, release])
    db.flush()
    if balance is not None:
        balance.quantity = on_hand - quantity
    for allocation in allocations:
        db.add(InventoryMovementTracking(
            company_id=company_id,
            movement_id=release.id,
            lot_id=allocation.lot_id,
            serial_id=allocation.serial_id,
            quantity=allocation.quantity,
        ))
        db.add(InventoryMovementTracking(
            company_id=company_id,
            movement_id=issue.id,
            lot_id=allocation.lot_id,
            serial_id=allocation.serial_id,
            quantity=allocation.quantity,
        ))
    if item.tracking_mode == "serial":
        for serial in serial_rows:
            serial.status = "issued"
            serial.current_warehouse_id = None
            serial.current_bin_id = None
            serial.last_movement_id = issue.id
    issue_cost(
        db, company_id=company_id, warehouse_id=warehouse.id, item_id=item.id,
        movement=issue, quantity=quantity, user_id=user.id,
    )
    try:
        db.commit()
        db.refresh(issue)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Reservation fulfillment could not be posted")
    reserved_after = get_reserved_quantity(
        db, company_id, warehouse.id, item.id, reservation.bin_id
    )
    return {
        "message": "Reserved stock issued successfully",
        "reservation_id": reservation.id,
        "movement_id": issue.id,
        "release_movement_id": release.id,
        "warehouse_id": warehouse.id,
        "item_id": item.id,
        "quantity": str(quantity),
        "unit": item.unit,
        "balance_after": str(balance.quantity if balance else 0),
        "reserved_after": str(reserved_after),
        "idempotent_replay": False,
    }


@router.get(
    "/companies/{company_id}/inventory/returnable-issues",
)
def list_returnable_stock_issues(
    company_id: str,
    item_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user)
    filters = [
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "issue",
    ]
    if item_id:
        filters.append(InventoryMovement.item_id == item_id)
    issues = list(db.scalars(
        select(InventoryMovement).where(*filters)
        .order_by(InventoryMovement.created_at.desc())
    ).all())
    returned_rows = db.execute(
        select(
            InventoryMovement.reference_id,
            func.coalesce(func.sum(InventoryMovement.quantity), 0),
        )
        .where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.movement_type == "stock_return",
            InventoryMovement.reference_type == "stock_issue",
        )
        .group_by(InventoryMovement.reference_id)
    ).all()
    returned_by_issue = {
        issue_id: Decimal(str(quantity or 0))
        for issue_id, quantity in returned_rows
        if issue_id
    }
    result = []
    for issue in issues:
        returned = returned_by_issue.get(issue.id, Decimal("0"))
        issued = Decimal(str(issue.quantity))
        remaining = issued - returned
        if remaining <= 0:
            continue
        item = db.scalar(select(InventoryItem).where(
            InventoryItem.id == issue.item_id,
            InventoryItem.company_id == company_id,
        ))
        warehouse = db.scalar(select(InventoryWarehouse).where(
            InventoryWarehouse.id == issue.warehouse_id,
            InventoryWarehouse.company_id == company_id,
        ))
        result.append({
            "issue_movement_id": issue.id,
            "item_id": issue.item_id,
            "item_name": item.name if item else issue.item_id,
            "sku": item.sku if item else "",
            "unit": item.unit if item else "",
            "original_warehouse_id": issue.warehouse_id,
            "original_warehouse_name": warehouse.name if warehouse else issue.warehouse_id,
            "original_bin_id": issue.bin_id,
            "issued_quantity": str(issued),
            "returned_quantity": str(returned),
            "remaining_quantity": str(remaining),
            "issued_at": issue.created_at,
            "issue_reference": (
                (issue.notes or "").split("Reference: ", 1)[1].split(" | ", 1)[0]
                if "Reference: " in (issue.notes or "")
                else issue.reference_id
            ),
            "notes": issue.notes,
        })
    return result


@router.post(
    "/companies/{company_id}/inventory/returns",
    status_code=201,
)
def return_issued_inventory_stock(
    company_id: str,
    data: StockReturnCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)
    issue = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == data.issue_movement_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "issue",
    ).with_for_update())
    if issue is None:
        raise HTTPException(404, "Original stock issue was not found in this company")
    item = db.scalar(select(InventoryItem).where(
        InventoryItem.id == issue.item_id,
        InventoryItem.company_id == company_id,
    ))
    if item is None:
        raise HTTPException(409, "Original issue item is not valid for this company")
    reference = data.reference.strip()
    if not reference:
        raise HTTPException(422, "Return reference is required")
    quantity = Decimal(str(data.quantity))
    return_id = str(uuid5(
        NAMESPACE_URL,
        f"nova-stock-return:{company_id}:{issue.id}:{reference.casefold()}",
    ))
    existing_return = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == return_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "stock_return",
    ))
    if existing_return is not None:
        if (
            Decimal(str(existing_return.quantity)) != quantity
            or existing_return.warehouse_id != data.warehouse_id
            or (data.bin_id is not None and existing_return.bin_id != data.bin_id)
        ):
            raise HTTPException(
                409,
                "This return reference was already used with a different quantity or destination warehouse",
            )
        previous_warehouse = db.scalar(select(InventoryWarehouse).where(
            InventoryWarehouse.id == existing_return.warehouse_id,
            InventoryWarehouse.company_id == company_id,
        ))
        balance = db.scalar(select(InventoryBalance).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == existing_return.warehouse_id,
            InventoryBalance.item_id == issue.item_id,
            InventoryBalance.bin_id == existing_return.bin_id,
        ))
        return {
            "message": "Stock return was already recorded",
            "return_id": return_id,
            "issue_movement_id": issue.id,
            "warehouse_id": existing_return.warehouse_id,
            "warehouse_name": previous_warehouse.name if previous_warehouse else existing_return.warehouse_id,
            "item_id": item.id,
            "quantity": str(quantity),
            "balance_after": str(balance.quantity if balance else 0),
            "idempotent_replay": True,
        }

    warehouse = get_warehouse(db, company_id, data.warehouse_id, lock=True)
    bin_record = resolve_inventory_bin(db, company_id, warehouse.id, data.bin_id)
    if existing_return is not None and existing_return.bin_id != bin_record.id:
        raise HTTPException(409, "This return reference was already used with a different destination bin")

    returned_before = db.scalar(select(
        func.coalesce(func.sum(InventoryMovement.quantity), 0)
    ).where(
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "stock_return",
        InventoryMovement.reference_type == "stock_issue",
        InventoryMovement.reference_id == issue.id,
    ))
    returned_before = Decimal(str(returned_before or 0))
    issued_quantity = Decimal(str(issue.quantity))
    remaining = issued_quantity - returned_before
    if quantity > remaining:
        raise HTTPException(
            409,
            f"Return quantity exceeds the unreturned issued quantity: {remaining} {item.unit}",
        )

    balance = db.scalar(select(InventoryBalance).where(
        InventoryBalance.company_id == company_id,
        InventoryBalance.warehouse_id == warehouse.id,
        InventoryBalance.item_id == item.id,
        InventoryBalance.bin_id == bin_record.id,
    ).with_for_update())
    if balance is None:
        balance = InventoryBalance(
            company_id=company_id,
            warehouse_id=warehouse.id,
            item_id=item.id,
            bin_id=bin_record.id,
            quantity=Decimal("0"),
        )
        db.add(balance)
        db.flush()
    balance.quantity = Decimal(str(balance.quantity)) + quantity

    movement = InventoryMovement(
        id=return_id,
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        bin_id=bin_record.id,
        movement_type="stock_return",
        quantity=quantity,
        reference_type="stock_issue",
        reference_id=issue.id,
        notes=reference + ((" | " + data.notes.strip()) if data.notes and data.notes.strip() else ""),
        created_by=user.id,
    )
    db.add(movement)
    db.flush()
    apply_return_tracking(
        db=db, company_id=company_id, item=item, issue_movement_id=issue.id,
        warehouse_id=warehouse.id, bin_id=bin_record.id, quantity=quantity,
        movement=movement, lot_allocations=data.lot_allocations, serial_ids=data.serial_ids,
    )
    return_cost(
        db, company_id=company_id, warehouse_id=warehouse.id, item_id=item.id,
        movement=movement, issue_movement_id=issue.id, quantity=quantity, user_id=user.id,
    )
    try:
        db.commit()
        db.refresh(movement)
        db.refresh(balance)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Stock return could not be posted")
    return {
        "message": "Stock return posted successfully",
        "return_id": return_id,
        "movement_id": movement.id,
        "issue_movement_id": issue.id,
        "warehouse_id": warehouse.id,
        "warehouse_name": warehouse.name,
        "item_id": item.id,
        "item_name": item.name,
        "quantity": str(quantity),
        "unit": item.unit,
        "remaining_returnable_quantity": str(remaining - quantity),
        "balance_after": str(balance.quantity),
        "idempotent_replay": False,
    }


@router.post(
    "/companies/{company_id}/inventory/opening-balances",
    status_code=201,
)
def create_inventory_opening_balance(
    company_id: str,
    data: OpeningBalanceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Opening stock changes the accounting basis of inventory and is restricted
    # to company administrators and procurement managers.
    check_membership(db, company_id, user, ("company_admin", "procurement_manager"))

    warehouse = get_warehouse(db, company_id, data.warehouse_id, lock=True)
    bin_record = resolve_inventory_bin(db, company_id, warehouse.id, data.bin_id)
    item = db.scalar(
        select(InventoryItem).where(
            InventoryItem.id == data.item_id,
            InventoryItem.company_id == company_id,
            InventoryItem.is_active.is_(True),
        )
    )
    if item is None:
        raise HTTPException(404, "Inventory item not found or inactive")

    reference = data.reference.strip()
    if not reference:
        raise HTTPException(422, "Opening-balance reference is required")
    idempotency_id = str(uuid5(
        NAMESPACE_URL,
        f"nova-inventory-opening:{company_id}:{warehouse.id}:{item.id}:{reference.casefold()}",
    ))

    previous_request = db.scalar(
        select(InventoryMovement).where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.warehouse_id == warehouse.id,
            InventoryMovement.item_id == item.id,
            InventoryMovement.bin_id == bin_record.id,
            InventoryMovement.movement_type == "opening_balance",
            InventoryMovement.reference_id == idempotency_id,
        )
    )
    if previous_request is not None:
        if Decimal(str(previous_request.quantity)) != Decimal(str(data.quantity)) or (data.bin_id is not None and previous_request.bin_id != data.bin_id):
            raise HTTPException(409, "This opening-balance reference was already used with a different quantity")
        previous_cost = db.scalar(select(InventoryCostTransaction).where(
            InventoryCostTransaction.company_id == company_id,
            InventoryCostTransaction.movement_id == previous_request.id,
        ))
        if previous_cost is None or Decimal(str(previous_cost.unit_cost)) != Decimal(str(data.unit_cost)):
            raise HTTPException(409, "This opening-balance reference was already used with a different unit cost")
        current_balance = db.scalar(
            select(InventoryBalance).where(
                InventoryBalance.company_id == company_id,
                InventoryBalance.warehouse_id == warehouse.id,
                InventoryBalance.item_id == item.id,
                InventoryBalance.bin_id == previous_request.bin_id,
            )
        )
        return {
            "message": "Opening balance was already recorded",
            "movement_id": previous_request.id,
            "reference_id": idempotency_id,
            "warehouse_id": warehouse.id,
            "item_id": item.id,
            "quantity": str(previous_request.quantity),
            "unit": item.unit,
            "balance_after": str(current_balance.quantity if current_balance else 0),
            "idempotent_replay": True,
        }

    existing_opening = db.scalar(
        select(InventoryMovement.id).where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.warehouse_id == warehouse.id,
            InventoryMovement.item_id == item.id,
            InventoryMovement.movement_type == "opening_balance",
        ).limit(1)
    )
    if existing_opening:
        raise HTTPException(409, "An opening balance has already been recorded for this item and warehouse")

    any_movement = db.scalar(
        select(InventoryMovement.id).where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.warehouse_id == warehouse.id,
            InventoryMovement.item_id == item.id,
            InventoryMovement.bin_id == bin_record.id,
        ).limit(1)
    )
    if any_movement:
        raise HTTPException(409, "Opening balance is only allowed before the first stock movement")

    balance = db.scalar(
        select(InventoryBalance)
        .where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse.id,
            InventoryBalance.item_id == item.id,
            InventoryBalance.bin_id == bin_record.id,
        )
        .with_for_update()
    )
    if balance is not None and Decimal(str(balance.quantity)) != 0:
        raise HTTPException(409, "A non-zero stock balance already exists")

    if balance is None:
        balance = InventoryBalance(
            company_id=company_id,
            warehouse_id=warehouse.id,
            item_id=item.id,
            bin_id=bin_record.id,
            quantity=Decimal("0"),
        )
        db.add(balance)
        db.flush()

    quantity = Decimal(str(data.quantity))
    balance.quantity = quantity
    movement = InventoryMovement(
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        bin_id=bin_record.id,
        movement_type="opening_balance",
        quantity=quantity,
        reference_type="opening_balance",
        reference_id=idempotency_id,
        notes="Opening balance reference: " + reference + (
            " | " + data.notes.strip() if data.notes and data.notes.strip() else ""
        ),
        created_by=user.id,
    )
    db.add(movement)
    db.flush()
    apply_receipt_tracking(
        db=db, company_id=company_id, item=item, warehouse_id=warehouse.id,
        bin_id=bin_record.id, quantity=quantity, movement=movement,
        lot_allocations=data.lot_allocations, serial_numbers=data.serial_numbers,
        created_by=user.id,
    )
    receive_cost(
        db, company_id=company_id, warehouse_id=warehouse.id, item_id=item.id,
        movement=movement, quantity=quantity, unit_price=data.unit_cost,
        purchase_currency=_company_currency(db, company_id),
        exchange_rate=None, user_id=user.id, movement_type="opening_balance",
    )

    try:
        db.commit()
        db.refresh(movement)
        db.refresh(balance)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Opening balance could not be posted due to a concurrent stock change")

    return {
        "message": "Inventory opening balance posted successfully",
        "movement_id": movement.id,
        "reference_id": idempotency_id,
        "warehouse_id": warehouse.id,
        "warehouse_name": warehouse.name,
        "item_id": item.id,
        "item_name": item.name,
        "quantity": str(quantity),
        "unit": item.unit,
        "balance_after": str(balance.quantity),
        "idempotent_replay": False,
    }


@router.post(
    "/companies/{company_id}/inventory/issues",
    status_code=201,
)
def issue_inventory_stock(
    company_id: str,
    data: StockIssueCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)

    warehouse = get_warehouse(
        db, company_id, data.warehouse_id, lock=True
    )
    bin_record = resolve_inventory_bin(db, company_id, warehouse.id, data.bin_id)

    item = db.scalar(
        select(InventoryItem).where(
            InventoryItem.id == data.item_id,
            InventoryItem.company_id == company_id,
            InventoryItem.is_active.is_(True),
        )
    )

    if item is None:
        raise HTTPException(404, "Inventory item not found or inactive")

    balance = db.scalar(
        select(InventoryBalance)
        .where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse.id,
            InventoryBalance.item_id == item.id,
            InventoryBalance.bin_id == bin_record.id,
        )
        .with_for_update()
    )

    on_hand = (
        Decimal(str(balance.quantity))
        if balance is not None
        else Decimal("0")
    )
    reserved = get_reserved_quantity(db, company_id, warehouse.id, item.id, bin_record.id)
    available = on_hand - reserved

    quantity = Decimal(str(data.quantity))
    reference = data.reference.strip() if data.reference and data.reference.strip() else None
    issue_id = (
        str(uuid5(NAMESPACE_URL, f"nova-stock-issue:{company_id}:{warehouse.id}:{item.id}:{reference.casefold()}"))
        if reference else make_id()
    )
    existing_issue = db.scalar(select(InventoryMovement).where(
        InventoryMovement.id == issue_id,
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "issue",
    )) if reference else None
    if existing_issue is not None:
        if Decimal(str(existing_issue.quantity)) != quantity or (data.bin_id is not None and existing_issue.bin_id != data.bin_id):
            raise HTTPException(409, "This issue reference was already used with a different quantity")
        replay_balance = db.scalar(select(InventoryBalance).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == warehouse.id,
            InventoryBalance.item_id == item.id,
            InventoryBalance.bin_id == existing_issue.bin_id,
        ))
        return {
            "message": "Stock issue was already posted",
            "movement_id": existing_issue.id,
            "reference_id": existing_issue.reference_id,
            "warehouse_id": warehouse.id,
            "warehouse_name": warehouse.name,
            "item_id": item.id,
            "item_name": item.name,
            "quantity": str(quantity),
            "unit": item.unit,
            "balance_after": str(replay_balance.quantity if replay_balance else 0),
            "idempotent_replay": True,
        }

    if quantity > available:
        raise HTTPException(
            409,
            f"Insufficient available stock. On hand: {on_hand}, reserved: {reserved}, available: {available} {item.unit}",
        )

    if balance is None:
        raise HTTPException(409, "No stock balance exists for this item")

    # Issue only the requested quantity; keep outstanding reservations
    # intact so available stock remains on_hand minus reserved.
    balance.quantity = on_hand - quantity

    reference_id = issue_id

    movement = InventoryMovement(
        id=issue_id,
        company_id=company_id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        bin_id=bin_record.id,
        movement_type="issue",
        quantity=quantity,
        reference_type="stock_issue",
        reference_id=reference_id,
        notes=(
            (f"Reference: {reference}" if reference else "")
            + ((" | " + data.notes.strip()) if data.notes and data.notes.strip() else "")
        ) or None,
        created_by=user.id,
    )

    db.add(movement)
    db.flush()
    apply_issue_tracking(
        db=db, company_id=company_id, item=item, warehouse_id=warehouse.id,
        bin_id=bin_record.id, quantity=quantity, movement=movement,
        lot_allocations=data.lot_allocations, serial_ids=data.serial_ids,
    )
    issue_cost(
        db, company_id=company_id, warehouse_id=warehouse.id, item_id=item.id,
        movement=movement, quantity=quantity, user_id=user.id,
    )

    try:
        db.commit()
        db.refresh(movement)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Stock issue could not be posted")

    return {
        "message": "Stock issue posted successfully",
        "movement_id": movement.id,
        "reference_id": reference_id,
        "warehouse_id": warehouse.id,
        "warehouse_name": warehouse.name,
        "item_id": item.id,
        "item_name": item.name,
        "quantity": str(quantity),
        "unit": item.unit,
        "balance_after": str(balance.quantity),
        "idempotent_replay": False,
    }


@router.post(
    "/companies/{company_id}/inventory/transfers",
    status_code=201,
)
def transfer_inventory_stock(
    company_id: str,
    data: StockTransferCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    check_membership(db, company_id, user, WRITE_ROLES)

    if data.source_warehouse_id == data.destination_warehouse_id:
        raise HTTPException(
            422,
            "Source and destination warehouses must be different",
        )

    # Lock both warehouses in a stable order.
    warehouse_ids = sorted([
        data.source_warehouse_id,
        data.destination_warehouse_id,
    ])

    locked_warehouses = {}

    for warehouse_id in warehouse_ids:
        locked_warehouses[warehouse_id] = get_warehouse(
            db,
            company_id,
            warehouse_id,
            lock=True,
        )

    source = locked_warehouses[data.source_warehouse_id]
    destination = locked_warehouses[data.destination_warehouse_id]
    source_bin = resolve_inventory_bin(db, company_id, source.id, data.source_bin_id)
    destination_bin = resolve_inventory_bin(db, company_id, destination.id, data.destination_bin_id)

    item = db.scalar(
        select(InventoryItem).where(
            InventoryItem.id == data.item_id,
            InventoryItem.company_id == company_id,
            InventoryItem.is_active.is_(True),
        )
    )

    if item is None:
        raise HTTPException(404, "Inventory item not found or inactive")

    balances = {}

    # Lock existing balances in a stable order.
    for warehouse_id in sorted([source.id, destination.id]):
        balances[warehouse_id] = db.scalar(
            select(InventoryBalance)
            .where(
                InventoryBalance.company_id == company_id,
                InventoryBalance.warehouse_id == warehouse_id,
                InventoryBalance.item_id == item.id,
                InventoryBalance.bin_id == (source_bin.id if warehouse_id == source.id else destination_bin.id),
            )
            .with_for_update()
        )

    source_balance = balances[source.id]
    destination_balance = balances[destination.id]
    quantity = Decimal(str(data.quantity))
    reference = data.reference.strip() if data.reference and data.reference.strip() else None
    transfer_id = (
        str(uuid5(NAMESPACE_URL, f"nova-stock-transfer:{company_id}:{source.id}:{destination.id}:{item.id}:{reference.casefold()}"))
        if reference else make_id()
    )
    existing_outgoing = db.scalar(select(InventoryMovement).where(
        InventoryMovement.company_id == company_id,
        InventoryMovement.movement_type == "transfer_out",
        InventoryMovement.reference_type == "stock_transfer",
        InventoryMovement.reference_id == transfer_id,
    )) if reference else None
    if existing_outgoing is not None:
        existing_incoming = db.scalar(select(InventoryMovement).where(
            InventoryMovement.company_id == company_id,
            InventoryMovement.movement_type == "transfer_in",
            InventoryMovement.reference_type == "stock_transfer",
            InventoryMovement.reference_id == transfer_id,
        ))
        if (
            Decimal(str(existing_outgoing.quantity)) != quantity
            or (data.source_bin_id is not None and existing_outgoing.bin_id != source_bin.id)
            or existing_incoming is None
            or (data.destination_bin_id is not None and existing_incoming.bin_id != destination_bin.id)
            or Decimal(str(existing_incoming.quantity)) != quantity
        ):
            raise HTTPException(409, "This transfer reference conflicts with an existing transfer")
        replay_source_balance = db.scalar(select(InventoryBalance).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == source.id,
            InventoryBalance.item_id == item.id,
            InventoryBalance.bin_id == existing_outgoing.bin_id,
        ))
        replay_destination_balance = db.scalar(select(InventoryBalance).where(
            InventoryBalance.company_id == company_id,
            InventoryBalance.warehouse_id == destination.id,
            InventoryBalance.item_id == item.id,
            InventoryBalance.bin_id == existing_incoming.bin_id,
        ))
        return {
            "message": "Stock transfer was already posted",
            "transfer_id": transfer_id,
            "item_id": item.id,
            "item_name": item.name,
            "quantity": str(quantity),
            "unit": item.unit,
            "source_warehouse_id": source.id,
            "source_warehouse_name": source.name,
            "source_balance_after": str(replay_source_balance.quantity if replay_source_balance else 0),
            "destination_warehouse_id": destination.id,
            "destination_warehouse_name": destination.name,
            "destination_balance_after": str(replay_destination_balance.quantity if replay_destination_balance else 0),
            "outgoing_movement_id": existing_outgoing.id,
            "incoming_movement_id": existing_incoming.id,
            "idempotent_replay": True,
        }

    if source_balance is None:
        raise HTTPException(
            409,
            "No stock balance exists in the source warehouse",
        )

    source_quantity = Decimal(str(source_balance.quantity))
    reserved_quantity = get_reserved_quantity(
        db, company_id, source.id, item.id, source_bin.id
    )
    available_quantity = source_quantity - reserved_quantity

    if quantity > available_quantity:
        raise HTTPException(
            409,
            f"Insufficient available stock in source warehouse. "
            f"On hand: {source_quantity}, reserved: {reserved_quantity}, "
            f"available: {available_quantity} {item.unit}",
        )

    if destination_balance is None:
        destination_balance = InventoryBalance(
            company_id=company_id,
            warehouse_id=destination.id,
            item_id=item.id,
            bin_id=destination_bin.id,
            quantity=Decimal("0"),
        )
        db.add(destination_balance)
        db.flush()

    source_balance.quantity = source_quantity - quantity

    destination_balance.quantity = (
        Decimal(str(destination_balance.quantity)) + quantity
    )

    movement_notes = (
        (f"Reference: {reference}" if reference else "")
        + ((" | " + data.notes.strip()) if data.notes and data.notes.strip() else "")
    ) or None

    # One linked outgoing movement.
    outgoing = InventoryMovement(
        company_id=company_id,
        warehouse_id=source.id,
        item_id=item.id,
        bin_id=source_bin.id,
        movement_type="transfer_out",
        quantity=quantity,
        reference_type="stock_transfer",
        reference_id=transfer_id,
        notes=movement_notes,
        created_by=user.id,
    )

    # One linked incoming movement.
    incoming = InventoryMovement(
        company_id=company_id,
        warehouse_id=destination.id,
        item_id=item.id,
        bin_id=destination_bin.id,
        movement_type="transfer_in",
        quantity=quantity,
        reference_type="stock_transfer",
        reference_id=transfer_id,
        notes=movement_notes,
        created_by=user.id,
    )

    db.add_all([outgoing, incoming])
    db.flush()
    apply_transfer_tracking(
        db=db, company_id=company_id, item=item,
        source_warehouse_id=source.id, source_bin_id=source_bin.id,
        destination_warehouse_id=destination.id, destination_bin_id=destination_bin.id,
        quantity=quantity, outgoing=outgoing, incoming=incoming,
        lot_allocations=data.lot_allocations, serial_ids=data.serial_ids,
    )
    transfer_cost(
        db, company_id=company_id, source_warehouse_id=source.id,
        destination_warehouse_id=destination.id, item_id=item.id,
        outgoing=outgoing, incoming=incoming, quantity=quantity, user_id=user.id,
    )

    try:
        db.commit()
        db.refresh(outgoing)
        db.refresh(incoming)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409,
            "Stock transfer could not be posted",
        )

    return {
        "message": "Stock transfer posted successfully",
        "transfer_id": transfer_id,
        "item_id": item.id,
        "item_name": item.name,
        "quantity": str(quantity),
        "unit": item.unit,
        "source_warehouse_id": source.id,
        "source_warehouse_name": source.name,
        "source_balance_after": str(source_balance.quantity),
        "destination_warehouse_id": destination.id,
        "destination_warehouse_name": destination.name,
        "destination_balance_after": str(destination_balance.quantity),
        "outgoing_movement_id": outgoing.id,
        "incoming_movement_id": incoming.id,
        "idempotent_replay": False,
    }
