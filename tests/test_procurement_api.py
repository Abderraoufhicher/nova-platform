
"""Tests for NOVA company-scoped procurement API."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import User
from app.procurement.models import CompanyMembership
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

    active_user["session_factory"] = TestingSession

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    def override_get_current_user():
        return active_user["user"]

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = (
        override_get_current_user
    )

    client = TestClient(app)

    try:
        yield client, active_user, user_one, user_two
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


def create_company(client):
    response = client.post(
        "/procurement/companies",
        json={
            "name": "NOVA Test Company",
            "legal_name": "NOVA Test Company LLC",
            "country": "AE",
            "currency": "AED",
        },
    )
    assert response.status_code == 201
    return response.json()


def create_supplier(client, company_id, code="SUP-001"):
    return client.post(
        f"/procurement/companies/{company_id}/suppliers",
        json={
            "supplier_code": code,
            "name": "Test Supplier",
            "country": "AE",
            "email": "supplier@example.com",
            "phone": "+971500000003",
        },
    )


def purchase_request_payload(description="Test purchase"):
    return {
        "department": "Procurement",
        "description": description,
        "priority": "normal",
        "items": [
            {
                "item_description": "Steel round bar",
                "specification": "ASTM A36",
                "quantity": 10,
                "unit": "pcs",
                "estimated_unit_price": 25,
                "currency": "AED",
            }
        ],
    }


def add_membership(active_user, company_id, user_id, role):
    SessionFactory = active_user["session_factory"]
    with SessionFactory() as db:
        membership = CompanyMembership(
            company_id=company_id,
            user_id=user_id,
            role=role,
            is_active=True,
        )
        db.add(membership)
        db.commit()
        db.refresh(membership)
        return membership.id


def set_membership_role(active_user, company_id, user_id, role):
    SessionFactory = active_user["session_factory"]
    with SessionFactory() as db:
        membership = db.scalar(
            select(CompanyMembership).where(
                CompanyMembership.company_id == company_id,
                CompanyMembership.user_id == user_id,
            )
        )
        assert membership is not None
        membership.role = role
        db.commit()


def test_company_supplier_purchase_request_and_tenant_isolation(
    procurement_client,
):
    client, active_user, user_one, user_two = procurement_client

    company = create_company(client)
    company_id = company["id"]

    supplier_response = create_supplier(client, company_id)
    assert supplier_response.status_code == 201

    request_response = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json=purchase_request_payload(),
    )
    assert request_response.status_code == 201
    assert len(request_response.json()["items"]) == 1

    active_user["user"] = user_two

    denied = create_supplier(client, company_id, "SUP-002")
    assert denied.status_code == 403

    denied_request = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json=purchase_request_payload(),
    )
    assert denied_request.status_code == 403


def test_non_member_cannot_create_supplier(procurement_client):
    client, active_user, user_one, user_two = procurement_client

    company = create_company(client)
    active_user["user"] = user_two

    response = create_supplier(client, company["id"])
    assert response.status_code == 403


def test_procurement_rejects_blank_text_fields(procurement_client):
    client, active_user, user_one, user_two = procurement_client

    company_response = client.post(
        "/procurement/companies",
        json={"name": "  "},
    )
    assert company_response.status_code == 422

    company = create_company(client)
    company_id = company["id"]

    supplier_response = client.post(
        f"/procurement/companies/{company_id}/suppliers",
        json={"name": "  "},
    )
    assert supplier_response.status_code == 422

    request_response = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json={
            "items": [
                {
                    "item_description": "  ",
                    "quantity": 1,
                    "unit": "pcs",
                }
            ]
        },
    )
    assert request_response.status_code == 422


def test_viewer_can_read_but_cannot_create(procurement_client):
    client, active_user, user_one, user_two = procurement_client

    company = create_company(client)
    company_id = company["id"]

    create_supplier(client, company_id)
    client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json=purchase_request_payload(),
    )

    add_membership(
        active_user,
        company_id,
        user_two.id,
        "viewer",
    )
    active_user["user"] = user_two

    suppliers = client.get(
        f"/procurement/companies/{company_id}/suppliers"
    )
    assert suppliers.status_code == 200
    assert len(suppliers.json()) == 1

    requests = client.get(
        f"/procurement/companies/{company_id}/purchase-requests"
    )
    assert requests.status_code == 200
    assert len(requests.json()) == 1

    supplier_create = create_supplier(
        client,
        company_id,
        "SUP-VIEWER",
    )
    assert supplier_create.status_code == 403

    request_create = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json=purchase_request_payload(),
    )
    assert request_create.status_code == 403


def test_requester_only_sees_own_purchase_requests(procurement_client):
    client, active_user, user_one, user_two = procurement_client

    company = create_company(client)
    company_id = company["id"]

    first = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json=purchase_request_payload("Admin request"),
    )
    assert first.status_code == 201

    add_membership(
        active_user,
        company_id,
        user_two.id,
        "requester",
    )
    active_user["user"] = user_two

    own = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json=purchase_request_payload("Requester own request"),
    )
    assert own.status_code == 201

    requests = client.get(
        f"/procurement/companies/{company_id}/purchase-requests"
    )
    assert requests.status_code == 200
    assert len(requests.json()) == 1
    assert requests.json()[0]["requested_by"] == user_two.id


@pytest.mark.parametrize(
    "role",
    [
        "company_admin",
        "procurement_manager",
        "procurement_user",
        "requester",
    ],
)
def test_authorized_roles_can_create_purchase_requests(
    procurement_client,
    role,
):
    client, active_user, user_one, user_two = procurement_client

    company = create_company(client)
    company_id = company["id"]

    set_membership_role(
        active_user,
        company_id,
        user_one.id,
        role,
    )

    response = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json=purchase_request_payload(),
    )
    assert response.status_code == 201


def test_only_company_admin_can_manage_members(procurement_client):
    client, active_user, user_one, user_two = procurement_client

    company = create_company(client)
    company_id = company["id"]

    membership_id = add_membership(
        active_user,
        company_id,
        user_two.id,
        "requester",
    )

    members_url = (
        f"/procurement/companies/{company_id}/members"
    )

    response = client.get(members_url)
    assert response.status_code == 200
    assert len(response.json()) == 2

    active_user["user"] = user_two

    denied = client.get(members_url)
    assert denied.status_code == 403

    denied_update = client.patch(
        f"{members_url}/{membership_id}/role",
        json={"role": "viewer"},
    )
    assert denied_update.status_code == 403


def test_last_admin_cannot_be_demoted_or_deactivated(
    procurement_client,
):
    client, active_user, user_one, user_two = procurement_client

    company = create_company(client)
    company_id = company["id"]

    SessionFactory = active_user["session_factory"]
    with SessionFactory() as db:
        membership = db.scalar(
            select(CompanyMembership).where(
                CompanyMembership.company_id == company_id,
                CompanyMembership.user_id == user_one.id,
            )
        )
        assert membership is not None
        membership_id = membership.id

    members_url = (
        f"/procurement/companies/{company_id}/members"
    )

    demote = client.patch(
        f"{members_url}/{membership_id}/role",
        json={"role": "procurement_user"},
    )
    assert demote.status_code == 409

    deactivate = client.patch(
        f"{members_url}/{membership_id}/deactivate"
    )
    assert deactivate.status_code == 409


def test_non_member_cannot_access_member_management(
    procurement_client,
):
    client, active_user, user_one, user_two = procurement_client

    company = create_company(client)
    company_id = company["id"]

    active_user["user"] = user_two

    response = client.get(
        f"/procurement/companies/{company_id}/members"
    )
    assert response.status_code == 403
