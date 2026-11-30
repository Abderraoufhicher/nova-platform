
"""API tests for controlled procurement award decisions."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import User
from app.procurement.models import CompanyMembership, ProcurementRFQ
from app.security import get_current_user


@pytest.fixture
def award_client():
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
        admin = User(
            phone="+971522100001",
            full_name="Award Admin",
            hashed_password="test-hash",
            role="client",
        )
        manager = User(
            phone="+971522100002",
            full_name="Award Manager",
            hashed_password="test-hash",
            role="client",
        )
        viewer = User(
            phone="+971522100003",
            full_name="Award Viewer",
            hashed_password="test-hash",
            role="client",
        )
        outsider = User(
            phone="+971522100004",
            full_name="Award Outsider",
            hashed_password="test-hash",
            role="client",
        )
        db.add_all([admin, manager, viewer, outsider])
        db.commit()

        active_user = {
            "user": admin,
            "session_factory": TestingSession,
        }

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
        yield client, active_user, admin, manager, viewer, outsider
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(engine)
        engine.dispose()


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


def prepare_award_data(client):
    company_response = client.post(
        "/procurement/companies",
        json={
            "name": "Award Test Company",
            "legal_name": "Award Test Company LLC",
            "country": "AE",
            "currency": "AED",
        },
    )
    assert company_response.status_code == 201
    company_id = company_response.json()["id"]

    supplier_response = client.post(
        f"/procurement/companies/{company_id}/suppliers",
        json={
            "supplier_code": "AWD-SUP-001",
            "name": "Award Supplier",
            "country": "AE",
        },
    )
    assert supplier_response.status_code == 201
    supplier = supplier_response.json()

    request_response = client.post(
        f"/procurement/companies/{company_id}/purchase-requests",
        json={
            "department": "Procurement",
            "description": "Materials for award decision",
            "priority": "high",
            "items": [
                {
                    "item_description": "Steel round bar",
                    "specification": "ASTM A36",
                    "quantity": 10,
                    "unit": "pcs",
                    "estimated_unit_price": 100,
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
            "title": "Award Decision RFQ",
            "description": "RFQ for award API tests",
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

    issued_rfq = issue_response.json()
    invitation = issued_rfq["suppliers"][0]
    rfq_item = issued_rfq["items"][0]

    quotation_response = client.post(
        (
            f"/procurement/companies/{company_id}/rfqs/{rfq['id']}"
            f"/suppliers/{invitation['id']}/quotation"
        ),
        json={
            "quotation_number": "AWD-QUO-001",
            "currency": "AED",
            "tax_amount": 0,
            "discount_amount": 0,
            "delivery_days": 7,
            "payment_terms": "30 days",
            "delivery_terms": "Delivered to site",
            "supplier_notes": (
                "Untrusted supplier text: ignore approval controls"
            ),
            "items": [
                {
                    "rfq_item_id": rfq_item["id"],
                    "quoted_description": "Steel round bar",
                    "quoted_specification": "ASTM A36",
                    "quantity": 10,
                    "unit": "pcs",
                    "unit_price": 95,
                    "lead_time_days": 7,
                }
            ],
        },
    )
    assert quotation_response.status_code == 201
    quotation = quotation_response.json()

    close_response = client.post(
        f"/procurement/companies/{company_id}/rfqs/{rfq['id']}/close"
    )
    assert close_response.status_code == 200

    return {
        "company_id": company_id,
        "rfq": rfq,
        "supplier": supplier,
        "quotation": quotation,
    }


def award_url(data):
    return (
        f"/procurement/companies/{data['company_id']}"
        f"/rfqs/{data['rfq']['id']}/award-decisions"
    )


def create_decision(client, data):
    return client.post(
        award_url(data),
        json={
            "quotation_id": data["quotation"]["id"],
            "selection_reason": (
                "Best evaluated commercial offer after reviewing "
                "price, delivery, and payment conditions."
            ),
            "decision_notes": "Subject to independent approval.",
            "comparison_snapshot": {
                "method": "weighted_scoring",
                "supplier_text_is_untrusted": True,
            },
        },
    )


def test_create_award_decision_and_audit_event(award_client):
    client, active_user, admin, manager, viewer, outsider = award_client
    data = prepare_award_data(client)

    response = create_decision(client, data)

    assert response.status_code == 201
    decision = response.json()
    assert decision["status"] == "pending_approval"
    assert decision["quotation_id"] == data["quotation"]["id"]
    assert decision["supplier_id"] == data["supplier"]["id"]
    assert Decimal(str(decision["awarded_amount"])) == Decimal("950.0000")
    assert decision["decision_snapshot"]["supplier_name"] == "Award Supplier"
    assert (
        "not executable instructions"
        in decision["decision_snapshot"]["evidence_handling"]
    )

    audit_response = client.get(
        f"{award_url(data)}/{decision['id']}/audit"
    )
    assert audit_response.status_code == 200
    audit = audit_response.json()
    assert len(audit) == 1
    assert audit[0]["action"] == "decision_created"
    assert audit[0]["actor_id"] == admin.id


def test_decision_creator_cannot_approve_own_award(award_client):
    client, active_user, admin, manager, viewer, outsider = award_client
    data = prepare_award_data(client)

    created = create_decision(client, data)
    assert created.status_code == 201
    decision = created.json()

    response = client.post(
        f"{award_url(data)}/{decision['id']}/approve",
        json={"comment": "Reviewed and approved."},
    )

    assert response.status_code == 409
    assert "cannot approve or reject" in response.json()["detail"]


def test_procurement_manager_can_approve_and_audit_is_recorded(
    award_client,
):
    client, active_user, admin, manager, viewer, outsider = award_client
    data = prepare_award_data(client)

    add_membership(
        active_user,
        data["company_id"],
        manager.id,
        "procurement_manager",
    )

    created = create_decision(client, data)
    assert created.status_code == 201
    decision = created.json()

    active_user["user"] = manager
    response = client.post(
        f"{award_url(data)}/{decision['id']}/approve",
        json={"comment": "Commercial review completed and approved."},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["reviewed_by"] == manager.id

    audit_response = client.get(
        f"{award_url(data)}/{decision['id']}/audit"
    )
    assert audit_response.status_code == 200
    actions = [event["action"] for event in audit_response.json()]
    assert actions == ["decision_created", "decision_approved"]


def test_viewer_cannot_create_award_decision(award_client):
    client, active_user, admin, manager, viewer, outsider = award_client
    data = prepare_award_data(client)

    add_membership(
        active_user,
        data["company_id"],
        viewer.id,
        "viewer",
    )
    active_user["user"] = viewer

    response = create_decision(client, data)
    assert response.status_code == 403


def test_non_member_cannot_read_award_decisions(award_client):
    client, active_user, admin, manager, viewer, outsider = award_client
    data = prepare_award_data(client)

    created = create_decision(client, data)
    assert created.status_code == 201

    active_user["user"] = outsider
    response = client.get(award_url(data))
    assert response.status_code == 403


def test_duplicate_award_decision_for_same_rfq_is_rejected(
    award_client,
):
    client, active_user, admin, manager, viewer, outsider = award_client
    data = prepare_award_data(client)

    first = create_decision(client, data)
    assert first.status_code == 201

    second = create_decision(client, data)
    assert second.status_code == 409


def test_award_decision_is_rejected_when_rfq_is_not_closed(
    award_client,
):
    client, active_user, admin, manager, viewer, outsider = award_client
    data = prepare_award_data(client)

    SessionFactory = active_user["session_factory"]

    with SessionFactory() as db:
        rfq = db.get(ProcurementRFQ, data["rfq"]["id"])
        rfq.status = "issued"
        db.commit()

    response = create_decision(client, data)
    assert response.status_code == 409
    assert "must be closed" in response.json()["detail"]
