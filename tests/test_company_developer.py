import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.models import User
from app.procurement.developer import router as developer_router
from app.procurement.developer_extensions import router as developer_extensions_router
from app.procurement.developer_models import CompanyDevelopmentAudit, CompanyDevelopmentRequest
from app.procurement.models import Company, CompanyMembership
from app.security import create_access_token


@pytest.fixture
def developer_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        with Session(engine) as db:
            yield db

    application = FastAPI()
    application.include_router(developer_router)
    application.include_router(developer_extensions_router)
    application.dependency_overrides[get_db] = override_get_db

    with Session(engine) as db:
        owner = User(email="owner-a@example.com", email_verified=True, full_name="Owner A", hashed_password="unused", role="client")
        other_owner = User(email="owner-b@example.com", email_verified=True, full_name="Owner B", hashed_password="unused", role="client")
        manager = User(email="manager-a@example.com", email_verified=True, full_name="Manager A", hashed_password="unused", role="client")
        company_a = Company(name="Company A")
        company_b = Company(name="Company B")
        db.add_all([owner, other_owner, manager, company_a, company_b])
        db.flush()
        db.add_all([
            CompanyMembership(company_id=company_a.id, user_id=owner.id, role="company_admin", is_active=True),
            CompanyMembership(company_id=company_b.id, user_id=other_owner.id, role="company_admin", is_active=True),
            CompanyMembership(company_id=company_a.id, user_id=manager.id, role="procurement_manager", is_active=True),
        ])
        db.commit()
        tokens = {
            "owner": create_access_token(str(owner.id)),
            "other_owner": create_access_token(str(other_owner.id)),
            "manager": create_access_token(str(manager.id)),
        }
        ids = {"a": company_a.id, "b": company_b.id}

    with TestClient(application) as client:
        yield client, ids, tokens

    application.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def auth(client, token):
    client.headers.update({"Authorization": "Bearer " + token})


def test_company_owner_can_submit_and_approve_company_scoped_request(developer_client):
    client, ids, tokens = developer_client
    auth(client, tokens["owner"])
    created = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests",
        json={"request_text": "Add a dedicated HR module to our company workspace", "language": "en"},
    )
    assert created.status_code == 201, created.text
    request_id = created.json()["id"]
    assert created.json()["status"] == "submitted"

    approved = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests/{request_id}/approve",
        json={"note": "Proceed to isolated tests"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved_for_sandbox"

    rows = client.get(f"/procurement/companies/{ids['a']}/developer/requests")
    assert rows.status_code == 200
    assert [row["id"] for row in rows.json()] == [request_id]


def test_company_data_is_not_visible_across_company_boundaries(developer_client):
    client, ids, tokens = developer_client
    auth(client, tokens["owner"])
    created = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests",
        json={"request_text": "Add an internal project tracking section", "language": "en"},
    )
    assert created.status_code == 201

    auth(client, tokens["other_owner"])
    foreign_list = client.get(f"/procurement/companies/{ids['a']}/developer/requests")
    foreign_create = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests",
        json={"request_text": "Try to modify another company's account", "language": "en"},
    )
    assert foreign_list.status_code == 403
    assert foreign_create.status_code == 403

    own_list = client.get(f"/procurement/companies/{ids['b']}/developer/requests")
    assert own_list.status_code == 200
    assert own_list.json() == []


def test_procurement_manager_can_submit_but_cannot_approve(developer_client):
    client, ids, tokens = developer_client
    auth(client, tokens["manager"])
    created = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests",
        json={"request_text": "Add a material request dashboard for procurement", "language": "en"},
    )
    assert created.status_code == 201, created.text
    request_id = created.json()["id"]

    decision = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests/{request_id}/approve",
        json={"note": ""},
    )
    assert decision.status_code == 403


def test_development_request_requires_authenticated_company_member(developer_client):
    client, ids, _ = developer_client
    response = client.get(f"/procurement/companies/{ids['a']}/developer/requests")
    assert response.status_code == 401



def test_owner_can_create_company_module_and_records_are_company_isolated(developer_client):
    client, ids, tokens = developer_client
    auth(client, tokens["owner"])
    created = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules",
        json={
            "name": "HR Requests",
            "description": "Company-only HR register",
            "fields": [
                {"key": "employee_name", "label": "Employee", "type": "text", "required": True},
                {"key": "days", "label": "Days", "type": "number", "required": True},
                {"key": "status", "label": "Status", "type": "select", "options": ["Pending", "Approved"]},
            ],
        },
    )
    assert created.status_code == 201, created.text
    module_id = created.json()["id"]

    record = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules/{module_id}/records",
        json={"data": {"employee_name": "Test User", "days": 3, "status": "Pending"}},
    )
    assert record.status_code == 201, record.text
    assert record.json()["data"]["days"] == 3

    auth(client, tokens["other_owner"])
    foreign = client.get(
        f"/procurement/companies/{ids['a']}/developer/modules/{module_id}/records"
    )
    assert foreign.status_code == 403


def test_custom_module_rejects_unknown_fields_and_non_admin_creation(developer_client):
    client, ids, tokens = developer_client
    auth(client, tokens["manager"])
    denied = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules",
        json={"name": "Private", "fields": [{"key": "title", "label": "Title", "type": "text"}]},
    )
    assert denied.status_code == 403

    auth(client, tokens["owner"])
    created = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules",
        json={"name": "Assets", "fields": [{"key": "asset", "label": "Asset", "type": "text", "required": True}]},
    )
    assert created.status_code == 201
    invalid = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules/{created.json()['id']}/records",
        json={"data": {"unexpected": "value"}},
    )
    assert invalid.status_code == 422



def test_company_module_validates_dates_finite_numbers_and_select_options(developer_client):
    client, ids, tokens = developer_client
    auth(client, tokens["owner"])
    invalid_options = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules",
        json={"name": "Bad options", "fields": [
            {"key": "state", "label": "State", "type": "select", "options": ["Open", "Open"]}
        ]},
    )
    assert invalid_options.status_code == 422

    created = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules",
        json={"name": "Validation", "fields": [
            {"key": "due_date", "label": "Due date", "type": "date"},
            {"key": "amount", "label": "Amount", "type": "number"},
        ]},
    )
    assert created.status_code == 201, created.text
    module_id = created.json()["id"]

    bad_date = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules/{module_id}/records",
        json={"data": {"due_date": "tomorrow", "amount": 5}},
    )
    assert bad_date.status_code == 422

    bad_number = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules/{module_id}/records",
        content='{"data":{"due_date":"2026-12-05","amount":Infinity}}',
        headers={"Content-Type": "application/json"},
    )
    assert bad_number.status_code == 422


def test_company_admin_can_archive_only_own_module(developer_client):
    client, ids, tokens = developer_client
    auth(client, tokens["owner"])
    created = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules",
        json={"name": "Temporary", "fields": [{"key": "title", "label": "Title", "type": "text"}]},
    )
    assert created.status_code == 201, created.text
    module_id = created.json()["id"]

    auth(client, tokens["other_owner"])
    foreign_archive = client.delete(
        f"/procurement/companies/{ids['a']}/developer/modules/{module_id}"
    )
    assert foreign_archive.status_code == 403

    auth(client, tokens["owner"])
    archived = client.delete(
        f"/procurement/companies/{ids['a']}/developer/modules/{module_id}"
    )
    assert archived.status_code == 204
    listed = client.get(f"/procurement/companies/{ids['a']}/developer/modules")
    assert all(row["id"] != module_id for row in listed.json())



def test_approved_request_builds_idempotent_company_only_sandbox_module(developer_client):
    client, ids, tokens = developer_client
    auth(client, tokens["owner"])
    created = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests",
        json={"request_text": "Add HR employee records and leave management", "language": "en"},
    )
    assert created.status_code == 201, created.text
    request_id = created.json()["id"]

    not_approved = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests/{request_id}/build-sandbox-module",
        json={},
    )
    assert not_approved.status_code == 409

    approved = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests/{request_id}/approve",
        json={"note": "Approved for isolated sandbox"},
    )
    assert approved.status_code == 200

    built = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests/{request_id}/build-sandbox-module",
        json={},
    )
    assert built.status_code == 201, built.text
    assert built.json()["module"]["name"] == "Employees and Leave"
    assert built.json()["request"]["test_report"]["passed"] is True
    assert len(built.json()["modules"]) == 3
    module_id = built.json()["module"]["id"]
    employee = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules/{module_id}/records",
        json={"data": {
            "employee_name": "Test Employee", "employee_code": "E-001",
            "annual_leave_balance": 10, "employment_status": "Active",
        }},
    )
    assert employee.status_code == 201, employee.text
    leave_module = next(row for row in built.json()["modules"] if row["name"] == "Leave Requests")
    leave = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules/{leave_module['id']}/records",
        json={"data": {
            "employee_code": "E-001", "employee_name": "Test Employee",
            "leave_type": "Annual", "start_date": "2026-12-10",
            "end_date": "2026-12-12", "days": 3,
        }},
    )
    assert leave.status_code == 201, leave.text
    assert leave.json()["data"]["status"] == "Pending"
    leave_id = leave.json()["id"]
    attempted_status_change = client.put(
        f"/procurement/companies/{ids['a']}/developer/modules/{leave_module['id']}/records/{leave_id}",
        json={"data": {
            "employee_code": "E-001", "employee_name": "Test Employee",
            "leave_type": "Annual", "start_date": "2026-12-10",
            "end_date": "2026-12-12", "days": 3, "status": "Approved",
        }},
    )
    assert attempted_status_change.status_code == 200
    assert attempted_status_change.json()["data"]["status"] == "Pending"
    auth(client, tokens["manager"])
    decision = client.post(
        f"/procurement/companies/{ids['a']}/developer/modules/{leave_module['id']}/records/{leave_id}/leave-decision",
        json={"decision": "Approved", "note": "Approved by manager"},
    )
    assert decision.status_code == 200, decision.text
    assert decision.json()["data"]["status"] == "Approved"
    assert decision.json()["data"]["review_note"] == "Approved by manager"
    employee_rows = client.get(
        f"/procurement/companies/{ids['a']}/developer/modules/{module_id}/records"
    )
    assert employee_rows.status_code == 200
    assert employee_rows.json()[0]["data"]["annual_leave_balance"] == 7
    auth(client, tokens["owner"])

    repeated = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests/{request_id}/build-sandbox-module",
        json={},
    )
    assert repeated.status_code == 201
    assert repeated.json()["reused"] is True
    assert repeated.json()["module"]["id"] == module_id

    auth(client, tokens["other_owner"])
    foreign = client.post(
        f"/procurement/companies/{ids['a']}/developer/requests/{request_id}/build-sandbox-module",
        json={},
    )
    assert foreign.status_code == 403
