```python
"""API tests for NOVA supplier quotations."""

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
def quotation_client():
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
            phone="+971511000001",
            full_name="Quotation Admin",
            hashed_password="test-hash",
            role="client",
        )
        user_two = User(
            phone="+971511000002",
            full_name="Quotation Viewer",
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


def prepare_issued_rfq(client):
    company_response = client.post(
        "/procurement/companies",
        json={
            "name": "Quotation Test Company",
            "legal_name": "Quotation Test Company LLC",
            "country": "AE",
            "currency": "AED",
        },
    )
    assert company_response.status_code == 201
    company = company_response.json()
    company_id = company["id"]

    supplier_response = client.post(
        f"/procurement/companies/{company_id}/suppliers",
        json={
            "supplier_code": "QUOT-SUP-001",
            "name": "Steel Supplier",
            "country": "AE",
            "email": "supplier@example.com",
            "phone": "+971511000003",
        },
    )
    assert supplier_response.status_code == 201
    supplier = supplier_response.json()

    request_response = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json={
            "department": "Procurement",
            "description": "Steel materials",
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
        },
    )
    assert request_response.status_code == 201
    purchase_request = request_response.json()

    rfq_response = client.post(
        f"/procurement/companies/{company_id}/rfqs",
        json={
            "purchase_request_id": purchase_request["id"],
            "title": "Steel Round Bar RFQ",
            "description": "Request for supplier quotation",
            "currency": "AED",
            "supplier_ids": [supplier["id"]],
        },
    )
    assert rfq_response.status_code == 201
    rfq = rfq_response.json()

    issue_response = client.post(
        f"/procurement/companies/{company_id}/rfqs/{rfq['id']}/issue"
    )
    assert issue_response.status_code == 200

    rfq_item = rfq["items"][0]
    invitation = rfq["suppliers"][0]

    return {
        "company_id": company_id,
        "supplier": supplier,
        "rfq": rfq,
        "rfq_item": rfq_item,
        "invitation": invitation,
    }


def quotation_url(data):
    return (
        f"/procurement/companies/{data['company_id']}"
        f"/rfqs/{data['rfq']['id']}"
        f"/suppliers/{data['invitation']['id']}/quotation"
    )


def quotation_payload(data):
    return {
        "quotation_number": "SUP-QUOT-001",
        "currency": "AED",
        "tax_amount": 5,
        "discount_amount": 2,
        "delivery_days": 7,
        "payment_terms": "30 days",
        "delivery_terms": "Delivered to site",
        "supplier_notes": "Offer valid for 15 days",
        "items": [
            {
                "rfq_item_id": data["rfq_item"]["id"],
                "quoted_description": "Steel round bar",
                "quoted_specification": "ASTM A36",
                "quantity": 10,
                "unit": "pcs",
                "unit_price": 25,
                "lead_time_days": 7,
                "notes": "Standard material",
            }
        ],
    }


def test_create_quotation_calculates_totals_and_returns_items(
    quotation_client,
):
    client, active_user, user_one, user_two = quotation_client
    data = prepare_issued_rfq(client)

    response = client.post(
        quotation_url(data),
        json=quotation_payload(data),
    )

    assert response.status_code == 201
    result = response.json()

    assert
