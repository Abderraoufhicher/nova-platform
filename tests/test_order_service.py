from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import Order, OrderItem, Product, Store, User
from app.order_service import OrderServiceError, create_order_transaction, update_order_status_transaction
from app.schemas import OrderCreate


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        client = User(phone="+11111111", full_name="Client", hashed_password="x", role="client")
        owner = User(phone="+22222222", full_name="Owner", hashed_password="x", role="store_owner")
        other = User(phone="+33333333", full_name="Other", hashed_password="x", role="client")
        admin = User(phone="+44444444", full_name="Admin", hashed_password="x", role="admin")
        session.add_all([client, owner, other, admin])
        session.flush()
        store = Store(owner_id=owner.id, name="Shop", city="City", phone="123", is_approved=True)
        session.add(store)
        session.flush()
        product = Product(store_id=store.id, name="Item", category="General", unit="each", price=Decimal("4.50"), stock_qty=1)
        session.add(product)
        session.commit()
        yield session, client, owner, other, admin, store, product
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_order_reserves_inventory_and_snapshots_price(db):
    session, client, _, _, _, store, product = db
    order = create_order_transaction(session, client, store.id, None, [type("Line", (), {"product_id": product.id, "qty": 1})()])
    assert order.status == "pending"
    assert session.get(Product, product.id).stock_qty == 0
    line = session.scalar(select(OrderItem).where(OrderItem.order_id == order.id))
    assert line.unit_price == Decimal("4.50")


def test_insufficient_stock_rejects_order_without_partial_order(db):
    session, client, _, _, _, store, product = db
    with pytest.raises(OrderServiceError) as error:
        create_order_transaction(session, client, store.id, None, [type("Line", (), {"product_id": product.id, "qty": 2})()])
    assert error.value.status_code == 409
    assert session.scalar(select(Order).where(Order.client_id == client.id)) is None
    assert session.get(Product, product.id).stock_qty == 1


def test_duplicate_lines_are_aggregated_before_stock_check(db):
    session, client, _, _, _, store, product = db
    lines = [type("Line", (), {"product_id": product.id, "qty": 1})(), type("Line", (), {"product_id": product.id, "qty": 1})()]
    with pytest.raises(OrderServiceError):
        create_order_transaction(session, client, store.id, None, lines)
    assert session.get(Product, product.id).stock_qty == 1


def test_cancel_restores_stock_once_and_rejects_repeat(db):
    session, client, _, _, _, store, product = db
    order = create_order_transaction(session, client, store.id, None, [type("Line", (), {"product_id": product.id, "qty": 1})()])
    update_order_status_transaction(session, order.id, client, "cancelled")
    assert session.get(Product, product.id).stock_qty == 1
    with pytest.raises(OrderServiceError) as error:
        update_order_status_transaction(session, order.id, client, "cancelled")
    assert error.value.status_code == 409
    assert session.get(Product, product.id).stock_qty == 1


def test_only_order_owner_or_store_owner_can_readjust_status(db):
    session, client, owner, other, admin, store, product = db
    order = create_order_transaction(session, client, store.id, None, [type("Line", (), {"product_id": product.id, "qty": 1})()])
    with pytest.raises(OrderServiceError) as error:
        update_order_status_transaction(session, order.id, other, "cancelled")
    assert error.value.status_code == 403
    updated = update_order_status_transaction(session, order.id, owner, "confirmed")
    assert updated.status == "confirmed"
    assert update_order_status_transaction(session, order.id, admin, "shipped").status == "shipped"


def test_invalid_transition_is_rejected(db):
    session, client, owner, _, _, store, product = db
    order = create_order_transaction(session, client, store.id, None, [type("Line", (), {"product_id": product.id, "qty": 1})()])
    with pytest.raises(OrderServiceError) as error:
        update_order_status_transaction(session, order.id, owner, "delivered")
    assert error.value.status_code == 409
    assert session.get(Order, order.id).status == "pending"


def test_order_schema_rejects_non_positive_quantities():
    with pytest.raises(ValueError):
        OrderCreate(store_id=1, items=[{"product_id": 2, "qty": 0}])
    with pytest.raises(ValueError):
        OrderCreate(store_id=1, items=[{"product_id": 2, "qty": -1}])


def test_unapproved_store_cannot_accept_orders(db):
    session, client, _, _, _, store, product = db
    store.is_approved = False
    session.commit()
    with pytest.raises(OrderServiceError) as error:
        create_order_transaction(session, client, store.id, None, [type("Line", (), {"product_id": product.id, "qty": 1})()])
    assert error.value.status_code == 404
    assert session.get(Product, product.id).stock_qty == 1
