import os
import threading
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import Order, OrderItem, Product, Store, User
from app.order_service import (
    OrderServiceError,
    create_order_transaction,
    update_order_status_transaction,
)
from app.schemas import OrderCreate


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    with Session(engine, expire_on_commit=False) as session:
        client = User(
            phone="+11111111",
            full_name="Client",
            hashed_password="x",
            role="client",
        )
        owner = User(
            phone="+22222222",
            full_name="Owner",
            hashed_password="x",
            role="store_owner",
        )
        other = User(
            phone="+33333333",
            full_name="Other",
            hashed_password="x",
            role="client",
        )
        admin = User(
            phone="+44444444",
            full_name="Admin",
            hashed_password="x",
            role="admin",
        )

        session.add_all([client, owner, other, admin])
        session.flush()

        store = Store(
            owner_id=owner.id,
            name="Shop",
            city="City",
            phone="123",
            is_approved=True,
        )
        session.add(store)
        session.flush()

        product = Product(
            store_id=store.id,
            name="Item",
            category="General",
            unit="each",
            price=Decimal("4.50"),
            stock_qty=1,
        )
        session.add(product)
        session.commit()

        yield session, client, owner, other, admin, store
