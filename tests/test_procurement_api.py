
"""Integration tests for NOVA company-scoped procurement APIs."""

import os

os.environ.setdefault(
    "SECRET_KEY",
    "test-only-random-secret-0123456789-abcdefgh",
)
os.environ.setdefault("DATABASE_URL", "sqlite:///./nova-test-app.db")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import User
from app.security import get_current_user


@pytest.fixture
def procurement_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    TestingSession = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )

    with TestingSession() as db:
        user_one = User(
            phone="+971500000001",
            full_name="NOVA User One",
            hashed_password="test-hash",
            role="client",
        )
        user_two = User(
            phone="+971500000002",
            full_name="NOVA User Two",
            hashed_password="test-hash",
            role="client",
        )
        db.add_all([user_one, user_two])
        db.commit()

        active_user = {"user": user_one}

        def override_db():
            session = TestingSession()
            try:
                yield session
            finally:
                session.close()

        def override_user():
            return active_user["user"]

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_current_user] = override_user

        client = TestClient(app)

        yield client, active_user, user_one, user_two

        app.dependency_overrides.clear()

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_company_supplier_purchase_request_and_tenant_isolation(
    procurement_client,
):
    client, active_user, user_one, user_two = procurement_client

    # User one creates a company and automatically becomes its admin.
    response = client.post(
        "/procurement/companies",
        json={
            "name": "NOVA Test Company One",
            "country": "AE",
            "currency": "AED",
        },
    )
    assert response.status_code == 201

    company_one = response.json()
    company_one_id = company_one["id"]

    # The creator must be able to see the company.
    response = client.get("/procurement/companies")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == company_one_id

    # Add a supplier to company one.
    response = client.post(
        f"/procurement/companies/{company_one_id}/suppliers",
        json={
            "supplier_code": "SUP-001",
            "name": "Test Steel Supplier",
            "country": "AE",
            "email": "supplier@example.com",
            "phone": "+971500000010",
        },
    )
    assert response.status_code == 201
    assert response.json()["company_id"] == company_one_id

    # Create a purchase request with one item.
    response = client.post(
        f"/procurement/companies/{company_one_id}/purchase-requests",
        json={
            "department": "Production",
            "description": "Material requirement",
            "priority": "high",
            "items": [
                {
                    "item_description": "Steel round bar",
                    "specification": "S275",
                    "quantity": "25.0000",
                    "unit": "ton",
                    "estimated_unit_price": "1200.0000",
                    "currency": "AED",
                }
            ],
        },
    )
    assert response.status_code == 201

    purchase_request = response.json()
    assert purchase_request["company_id"] == company_one_id
    assert purchase_request["status"] == "draft"
    assert len(purchase_request["items"]) == 1
    assert purchase_request["items"][0]["item_description"] == "Steel round bar"

    # User two must not access company one's suppliers or requests.
    active_user["user"] = user_two

    response = client.get(
        f"/procurement/companies/{company_one_id}/suppliers"
    )
    assert response.status_code == 403

    response = client.get(
        f"/procurement/companies/{company_one_id}/purchase-requests"
    )
    assert response.status_code == 403

    # User two creates a separate company.
    response = client.post(
        "/procurement/companies",
        json={"name": "NOVA Test Company Two"},
    )
    assert response.status_code == 201

    company_two_id = response.json()["id"]
    assert company_two_id != company_one_id

    # User two sees only their own company.
    response = client.get("/procurement/companies")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [company_two_id]

    # User one must not see company two.
    active_user["user"] = user_one
    response = client.get("/procurement/companies")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [company_one_id]


def test_non_member_cannot_create_supplier(procurement_client):
    client, active_user, user_one, user_two = procurement_client

    response = client.post(
        "/procurement/companies",
        json={"name": "Private Company"},
    )
    assert response.status_code == 201
    company_id = response.json()["id"]

    active_user["user"] = user_two

    response = client.post(
        f"/procurement/companies/{company_id}/suppliers",
        json={"name": "Unauthorized Supplier"},
    )
    assert response.status_code == 403
def test_procurement_rejects_blank_text_fields(procurement_client):
    client, active_user, user_one, user_two = procurement_client

    # Company name cannot contain only spaces.
    response = client.post(
        "/procurement/companies",
        json={"name": "   "},
    )
    assert response.status_code == 422

    # Create a valid company for the remaining checks.
    response = client.post(
        "/procurement/companies",
        json={"name": "Validation Test Company"},
    )
    assert response.status_code == 201
    company_id = response.json()["id"]

    # Supplier name cannot contain only spaces.
    response = client.post(
        f"/procurement/companies/{company_id}/suppliers",
        json={"name": "   "},
    )
    assert response.status_code == 422

    # Purchase request item description cannot be blank.
    response = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json={
            "items": [
                {
                    "item_description": "   ",
                    "quantity": "1",
                    "unit": "ton",
                }
            ]
        },
    )
    assert response.status_code == 422

    # Unit cannot contain only spaces.
    response = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json={
            "items": [
                {
                    "item_description": "Steel round bar",
                    "quantity": "1",
                    "unit": "   ",
                }
            ]
        },
    )
    assert response.status_code == 422
