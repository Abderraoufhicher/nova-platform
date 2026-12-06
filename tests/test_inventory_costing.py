from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main  # noqa: F401 - register all ORM models
from app.db import Base
from app.models import User
from app.procurement.models import Company
from app.procurement.inventory_models import (
    InventoryBin,
    InventoryBalance,
    InventoryItem,
    InventoryMovement,
    InventoryValuationBalance,
    InventoryCostTransaction,
    InventoryWarehouse,
)
from app.procurement.inventory_costing import (
    receive_cost,
    issue_cost,
    transfer_cost,
    return_cost,
)


@pytest.fixture
def costing_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        user = User(
            phone="+971500000091",
            full_name="Inventory Cost Test",
            hashed_password="test-password",
            role="client",
        )
        company = Company(name="Cost Test Company", country="AE", currency="AED")
        db.add_all([user, company])
        db.flush()
        warehouses = [
            InventoryWarehouse(
                company_id=company.id,
                warehouse_code=f"COST-{index}",
                name=f"Cost warehouse {index}",
                created_by=user.id,
                is_active=True,
            )
            for index in (1, 2)
        ]
        item = InventoryItem(
            company_id=company.id,
            sku="COST-ITEM-001",
            name="Weighted average test item",
            unit="EA",
            minimum_stock=Decimal("0"),
            tracking_mode="none",
            created_by=user.id,
            is_active=True,
        )
        db.add_all([*warehouses, item])
        db.commit()
        yield {
            "db": db,
            "user": user,
            "company": company,
            "warehouses": warehouses,
            "item": item,
        }
    Base.metadata.drop_all(engine)
    engine.dispose()


def movement(context, warehouse, movement_type):
    row = InventoryMovement(
        id=str(uuid4()),
        company_id=context["company"].id,
        warehouse_id=warehouse.id,
        item_id=context["item"].id,
        movement_type=movement_type,
        quantity=Decimal("1"),
        created_by=context["user"].id,
    )
    context["db"].add(row)
    context["db"].flush()
    return row


def pool_for(context, warehouse):
    return context["db"].scalar(select(InventoryValuationBalance).where(
        InventoryValuationBalance.company_id == context["company"].id,
        InventoryValuationBalance.warehouse_id == warehouse.id,
        InventoryValuationBalance.item_id == context["item"].id,
    ))


def test_moving_weighted_average_receipts_and_issues(costing_db):
    ctx = costing_db
    db, warehouse, item = ctx["db"], ctx["warehouses"][0], ctx["item"]

    first = movement(ctx, warehouse, "receipt")
    first_tx = receive_cost(
        db, company_id=ctx["company"].id, warehouse_id=warehouse.id,
        item_id=item.id, movement=first, quantity=Decimal("10"),
        unit_price=Decimal("10"), purchase_currency="AED",
        exchange_rate=None, user_id=ctx["user"].id,
    )
    second = movement(ctx, warehouse, "receipt")
    second_tx = receive_cost(
        db, company_id=ctx["company"].id, warehouse_id=warehouse.id,
        item_id=item.id, movement=second, quantity=Decimal("10"),
        unit_price=Decimal("20"), purchase_currency="AED",
        exchange_rate=Decimal("1"), user_id=ctx["user"].id,
    )

    pool = pool_for(ctx, warehouse)
    assert pool.quantity == Decimal("20.0000")
    assert pool.total_cost == Decimal("300.0000")
    assert pool.average_unit_cost == Decimal("15.00000000")
    assert first_tx.total_cost == Decimal("100.0000")
    assert second_tx.total_cost == Decimal("200.0000")

    issue = movement(ctx, warehouse, "issue")
    issue_tx = issue_cost(
        db, company_id=ctx["company"].id, warehouse_id=warehouse.id,
        item_id=item.id, movement=issue, quantity=Decimal("5"),
        user_id=ctx["user"].id,
    )
    assert issue_tx.total_cost == Decimal("75.0000")
    assert pool.quantity == Decimal("15.0000")
    assert pool.total_cost == Decimal("225.0000")
    assert pool.average_unit_cost == Decimal("15.00000000")
    assert issue_tx.accounting_status == "pending_period"


def test_foreign_currency_receipt_is_converted_to_company_base_currency(costing_db):
    ctx = costing_db
    warehouse, item = ctx["warehouses"][0], ctx["item"]
    receipt = movement(ctx, warehouse, "receipt")
    tx = receive_cost(
        ctx["db"], company_id=ctx["company"].id, warehouse_id=warehouse.id,
        item_id=item.id, movement=receipt, quantity=Decimal("3"),
        unit_price=Decimal("10"), purchase_currency="USD",
        exchange_rate=Decimal("3.67"), user_id=ctx["user"].id,
    )
    assert tx.currency == "AED"
    assert tx.unit_cost == Decimal("36.70000000")
    assert tx.total_cost == Decimal("110.1000")
    assert pool_for(ctx, warehouse).average_unit_cost == Decimal("36.70000000")


def test_transfer_preserves_cost_without_changing_company_total(costing_db):
    ctx = costing_db
    source, destination = ctx["warehouses"]
    item = ctx["item"]
    receipt = movement(ctx, source, "receipt")
    receive_cost(
        ctx["db"], company_id=ctx["company"].id, warehouse_id=source.id,
        item_id=item.id, movement=receipt, quantity=Decimal("10"),
        unit_price=Decimal("5"), purchase_currency="AED",
        exchange_rate=None, user_id=ctx["user"].id,
    )
    outgoing = movement(ctx, source, "transfer_out")
    incoming = movement(ctx, destination, "transfer_in")
    source_tx, destination_tx = transfer_cost(
        ctx["db"], company_id=ctx["company"].id,
        source_warehouse_id=source.id, destination_warehouse_id=destination.id,
        item_id=item.id, outgoing=outgoing, incoming=incoming,
        quantity=Decimal("4"), user_id=ctx["user"].id,
    )
    assert source_tx.total_cost == Decimal("20.0000")
    assert destination_tx.total_cost == Decimal("20.0000")
    assert pool_for(ctx, source).total_cost == Decimal("30.0000")
    assert pool_for(ctx, destination).total_cost == Decimal("20.0000")
    assert pool_for(ctx, source).total_cost + pool_for(ctx, destination).total_cost == Decimal("50.0000")
    assert source_tx.accounting_status == "not_required"
    assert destination_tx.accounting_status == "not_required"


def test_partial_returns_reinstate_original_issue_cost_without_rounding_drift(costing_db):
    ctx = costing_db
    warehouse, item = ctx["warehouses"][0], ctx["item"]
    receipt = movement(ctx, warehouse, "receipt")
    receive_cost(
        ctx["db"], company_id=ctx["company"].id, warehouse_id=warehouse.id,
        item_id=item.id, movement=receipt, quantity=Decimal("10"),
        unit_price=Decimal("7.25"), purchase_currency="AED",
        exchange_rate=None, user_id=ctx["user"].id,
    )
    issue = movement(ctx, warehouse, "issue")
    issue_tx = issue_cost(
        ctx["db"], company_id=ctx["company"].id, warehouse_id=warehouse.id,
        item_id=item.id, movement=issue, quantity=Decimal("4"),
        user_id=ctx["user"].id,
    )
    returned = []
    for quantity in (Decimal("1"), Decimal("3")):
        return_movement = movement(ctx, warehouse, "stock_return")
        returned.append(return_cost(
            ctx["db"], company_id=ctx["company"].id, warehouse_id=warehouse.id,
            item_id=item.id, movement=return_movement,
            issue_movement_id=issue.id, quantity=quantity,
            user_id=ctx["user"].id,
        ))
    assert sum((row.total_cost for row in returned), Decimal("0")) == issue_tx.total_cost
    assert pool_for(ctx, warehouse).quantity == Decimal("10.0000")
    assert pool_for(ctx, warehouse).total_cost == Decimal("72.5000")


def test_issue_cannot_make_valued_inventory_negative(costing_db):
    ctx = costing_db
    warehouse = ctx["warehouses"][0]
    issue = movement(ctx, warehouse, "issue")
    with pytest.raises(HTTPException) as error:
        issue_cost(
            ctx["db"], company_id=ctx["company"].id, warehouse_id=warehouse.id,
            item_id=ctx["item"].id, movement=issue, quantity=Decimal("1"),
            user_id=ctx["user"].id,
        )
    assert error.value.status_code == 409


def test_receipt_does_not_mix_unvalued_legacy_on_hand_stock(costing_db):
    ctx = costing_db
    db, warehouse, item = ctx["db"], ctx["warehouses"][0], ctx["item"]
    bin_row = InventoryBin(
        company_id=ctx["company"].id,
        warehouse_id=warehouse.id,
        bin_code="LEGACY",
        name="Legacy stock bin",
        is_default=True,
        is_active=True,
        created_by=ctx["user"].id,
    )
    db.add(bin_row)
    db.flush()
    db.add(InventoryBalance(
        company_id=ctx["company"].id,
        warehouse_id=warehouse.id,
        item_id=item.id,
        bin_id=bin_row.id,
        quantity=Decimal("5"),
    ))
    db.flush()
    receipt = movement(ctx, warehouse, "receipt")
    with pytest.raises(HTTPException) as error:
        receive_cost(
            db, company_id=ctx["company"].id, warehouse_id=warehouse.id,
            item_id=item.id, movement=receipt, quantity=Decimal("2"),
            unit_price=Decimal("8"), purchase_currency="AED",
            exchange_rate=None, user_id=ctx["user"].id,
        )
    assert error.value.status_code == 409
    assert pool_for(ctx, warehouse) is None
