import os
import threading
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

os.environ.setdefault("SECRET_KEY", "test-only-random-secret-0123456789-abcdefgh")
os.environ.setdefault("DATABASE_URL", "sqlite:///./nova-test-app.db")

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


def _line(product_id: int, qty: int):
    return type("Line", (), {"product_id": product_id, "qty": qty})()


def test_order_reserves_inventory_and_snapshots_price(db):
    session, client, _, _, _, store, product = db
    order = create_order_transaction(session, client, store.id, None, [_line(product.id, 1)])
    assert order.status == "pending"
    assert session.get(Product, product.id).stock_qty == 0
    assert session.scalar(select(OrderItem).where(OrderItem.order_id == order.id)).unit_price == Decimal("4.50")



def test_order_works_when_authentication_already_opened_transaction(db):
    session, client, _, _, _, store, product = db

    # Force a database query to simulate authentication.
    session.expire(client)
    session.get(User, client.id)

    assert session.in_transaction()

    order = create_order_transaction(
        session, client, store.id, None, [_line(product.id, 1)]
    )

    assert order.id is not None
    assert session.get(Product, product.id).stock_qty == 0
    assert not session.in_transaction()


def test_insufficient_stock_rolls_back_order_and_inventory(db):
    session, client, _, _, _, store, product = db
    with pytest.raises(OrderServiceError) as error:
        create_order_transaction(session, client, store.id, None, [_line(product.id, 2)])
    assert error.value.status_code == 409
    assert session.scalar(select(Order).where(Order.client_id == client.id)) is None
    assert session.get(Product, product.id).stock_qty == 1


def test_duplicate_lines_are_aggregated_before_stock_check(db):
    session, client, _, _, _, store, product = db
    with pytest.raises(OrderServiceError):
        create_order_transaction(session, client, store.id, None, [_line(product.id, 1), _line(product.id, 1)])
    assert session.get(Product, product.id).stock_qty == 1


def test_cancel_restores_stock_once_and_rejects_repeat(db):
    session, client, _, _, _, store, product = db
    order = create_order_transaction(session, client, store.id, None, [_line(product.id, 1)])
    update_order_status_transaction(session, order.id, client, "cancelled")
    assert session.get(Product, product.id).stock_qty == 1
    with pytest.raises(OrderServiceError) as error:
        update_order_status_transaction(session, order.id, client, "cancelled")
    assert error.value.status_code == 409
    assert session.get(Product, product.id).stock_qty == 1


def test_wrong_client_cannot_cancel_and_owner_admin_can_transition(db):
    session, client, owner, other, admin, store, product = db
    order = create_order_transaction(session, client, store.id, None, [_line(product.id, 1)])
    with pytest.raises(OrderServiceError) as error:
        update_order_status_transaction(session, order.id, other, "cancelled")
    assert error.value.status_code == 403
    assert update_order_status_transaction(session, order.id, owner, "confirmed").status == "confirmed"
    assert update_order_status_transaction(session, order.id, admin, "shipped").status == "shipped"


def test_invalid_transition_rolls_back(db):
    session, client, owner, _, _, store, product = db
    order = create_order_transaction(session, client, store.id, None, [_line(product.id, 1)])
    with pytest.raises(OrderServiceError) as error:
        update_order_status_transaction(session, order.id, owner, "delivered")
    assert error.value.status_code == 409
    assert session.get(Order, order.id).status == "pending"


def test_schema_rejects_non_positive_quantities():
    for qty in (0, -1):
        with pytest.raises(ValueError):
            OrderCreate(store_id=1, items=[{"product_id": 2, "qty": qty}])


def test_unapproved_store_cannot_accept_orders(db):
    session, client, _, _, _, store, product = db
    store.is_approved = False
    session.commit()
    with pytest.raises(OrderServiceError) as error:
        create_order_transaction(session, client, store.id, None, [_line(product.id, 1)])
    assert error.value.status_code == 404
    assert session.get(Product, product.id).stock_qty == 1


def test_postgres_concurrent_last_item_sale():
    database_url = os.getenv("TEST_POSTGRES_URL")
    if not database_url:
        pytest.skip("Set TEST_POSTGRES_URL to a dedicated disposable PostgreSQL test database")
    url = make_url(database_url)
    if not url.drivername.startswith("postgresql"):
        pytest.fail("TEST_POSTGRES_URL must point to PostgreSQL")
    schema = f"nova_test_{uuid4().hex}"
    admin_engine = create_engine(url)
    with admin_engine.begin() as conn:
        conn.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
    test_url = url.update_query_dict({"options": f"-csearch_path={schema}"})
    engine = create_engine(test_url, pool_size=4)
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            client1 = User(phone="+11111111", full_name="C1", hashed_password="x", role="client")
            client2 = User(phone="+22222222", full_name="C2", hashed_password="x", role="client")
            owner = User(phone="+33333333", full_name="O", hashed_password="x", role="store_owner")
            session.add_all([client1, client2, owner])
            session.flush()
            store = Store(owner_id=owner.id, name="S", city="C", phone="1", is_approved=True)
            session.add(store)
            session.flush()
            product = Product(store_id=store.id, name="P", category="C", unit="each", price=Decimal("1.00"), stock_qty=1)
            session.add(product)
            session.commit()
            ids = client1.id, client2.id, owner.id, store.id, product.id

        barrier = threading.Barrier(2)
        outcomes = []
        def buy(client_id):
            with Session(engine) as session:
                client = session.get(User, client_id)
                barrier.wait(timeout=10)
                try:
                    create_order_transaction(session, client, ids[3], None, [_line(ids[4], 1)])
                    outcomes.append("sold")
                except OrderServiceError:
                    outcomes.append("rejected")

        threads = [threading.Thread(target=buy, args=(ids[0],)), threading.Thread(target=buy, args=(ids[1],))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=20)
        assert all(not thread.is_alive() for thread in threads)
        assert sorted(outcomes) == ["rejected", "sold"]
        with Session(engine) as session:
            assert session.get(Product, ids[4]).stock_qty == 0
            assert session.query(Order).count() == 1
    finally:
        engine.dispose()
        with admin_engine.begin() as conn:
            conn.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        admin_engine.dispose()
