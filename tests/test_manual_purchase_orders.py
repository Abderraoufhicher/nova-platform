
import pytest
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

# Import the application to register all SQLAlchemy models.
import app.main  # noqa: F401

from app.db import Base
from app.models import User
from app.procurement.models import (
    Company,
    CompanyMembership,
    ProcurementSupplier,
)
from app.procurement.manual_purchase_orders import (
    ManualPurchaseOrder,
    ManualPurchaseOrderAudit,
    ManualPurchaseOrderCreate,
    ManualPurchaseOrderItem,
    IssueManualPurchaseOrderRequest,
    CancelManualPurchaseOrderRequest,
    create_manual_purchase_order,
    issue_manual_purchase_order,
    cancel_manual_purchase_order,
)


@pytest.fixture
def procurement_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    with Session(engine, expire_on_commit=False) as db:
        manager = User(
            phone="+971500000001",
            full_name="Procurement Manager",
            hashed_password="test-password",
            role="client",
        )
        buyer = User(
            phone="+971500000002",
            full_name="Procurement Buyer",
            hashed_password="test-password",
            role="client",
        )
        company = Company(
            name="NOVA Test Company",
            country="AE",
            currency="AED",
        )

        db.add_all([manager, buyer, company])
        db.flush()

        db.add_all([
            CompanyMembership(
                company_id=company.id,
                user_id=manager.id,
                role="procurement_manager",
                is_active=True,
            ),
            CompanyMembership(
                company_id=company.id,
                user_id=buyer.id,
                role="procurement_user",
                is_active=True,
            ),
        ])

        supplier = ProcurementSupplier(
            company_id=company.id,
            name="Test Steel Supplier",
            supplier_code="TEST-001",
            is_active=True,
        )
        db.add(supplier)
        db.commit()

        yield {
            "db": db,
            "manager": manager,
            "buyer": buyer,
            "company": company,
            "supplier": supplier,
        }

    Base.metadata.drop_all(engine)
    engine.dispose()


def create_payload(supplier_id):
    return ManualPurchaseOrderCreate(
        supplier_id=supplier_id,
        currency="AED",
        project_name="Test Construction Project",
        cost_center="CC-100",
        tax_amount=Decimal("15"),
        discount_amount=Decimal("10"),
        payment_terms="30 days",
        delivery_terms="Delivered to site",
        delivery_days=7,
        delivery_location="Dubai, UAE",
        items=[
            {
                "item_description": "Steel Round Bar",
                "specification": "Grade S275",
                "category": "Structural Steel",
                "quantity": Decimal("3"),
                "unit": "TON",
                "unit_price": Decimal("100"),
            },
            {
                "item_description": "Steel Plate",
                "specification": "Grade S275",
                "category": "Steel Plates",
                "quantity": Decimal("2"),
                "unit": "PCS",
                "unit_price": Decimal("50"),
            },
        ],
    )


def create_order(context):
    return create_manual_purchase_order(
        company_id=context["company"].id,
        payload=create_payload(context["supplier"].id),
        user=context["manager"],
        db=context["db"],
    )


def test_create_manual_po_saves_project_categories_and_totals(
    procurement_db,
):
    context = procurement_db
    db = context["db"]

    result = create_order(context)

    assert result["status"] == "draft"
    assert result["project_name"] == "Test Construction Project"
    assert result["cost_center"] == "CC-100"
    assert result["currency"] == "AED"

    # 300 + 100 + 15 tax - 10 discount = 405
    assert Decimal(str(result["subtotal"])) == Decimal("400.0000")
    assert Decimal(str(result["tax_amount"])) == Decimal("15.0000")
    assert Decimal(str(result["discount_amount"])) == Decimal("10.0000")
    assert Decimal(str(result["total_amount"])) == Decimal("405.0000")

    assert len(result["items"]) == 2

    # Validate categories by item description, not database return order.
    categories_by_description = {
        item["item_description"]: item["category"]
        for item in result["items"]
    }

    assert categories_by_description == {
        "Steel Round Bar": "Structural Steel",
        "Steel Plate": "Steel Plates",
    }

    saved = db.get(ManualPurchaseOrder, result["id"])
    assert saved is not None
    assert saved.created_by == context["manager"].id

    audit = db.scalar(
        select(ManualPurchaseOrderAudit).where(
            ManualPurchaseOrderAudit.purchase_order_id == saved.id
        )
    )
    assert audit is not None
    assert audit.action == "created"
    assert audit.actor_id == context["manager"].id


def test_issue_manual_po_records_user_date_and_audit(procurement_db):
    context = procurement_db
    result = create_order(context)

    issued = issue_manual_purchase_order(
        company_id=context["company"].id,
        order_id=result["id"],
        payload=IssueManualPurchaseOrderRequest(
            comment="Approved for supplier issuance"
        ),
        user=context["manager"],
        db=context["db"],
    )

    assert issued["status"] == "issued"
    assert issued["issued_by"] == context["manager"].id
    assert issued["issued_at"] is not None

    audits = context["db"].scalars(
        select(ManualPurchaseOrderAudit).where(
            ManualPurchaseOrderAudit.purchase_order_id == result["id"]
        )
    ).all()

    assert any(a.action == "issued" for a in audits)


def test_cancellation_records_reason_user_and_audit(procurement_db):
    context = procurement_db
    result = create_order(context)

    cancelled = cancel_manual_purchase_order(
        company_id=context["company"].id,
        order_id=result["id"],
        payload=CancelManualPurchaseOrderRequest(
            reason="Supplier could not meet delivery deadline"
        ),
        user=context["manager"],
        db=context["db"],
    )

    assert cancelled["status"] == "cancelled"
    assert cancelled["cancellation_reason"] == (
        "Supplier could not meet delivery deadline"
    )
    assert cancelled["cancelled_by"] == context["manager"].id
    assert cancelled["cancelled_at"] is not None

    audit = context["db"].scalar(
        select(ManualPurchaseOrderAudit).where(
            ManualPurchaseOrderAudit.purchase_order_id == result["id"],
            ManualPurchaseOrderAudit.action == "cancelled",
        )
    )

    assert audit is not None
    assert audit.actor_id == context["manager"].id
    assert audit.reason == "Supplier could not meet delivery deadline"


def test_invalid_or_empty_cancellation_reason_is_rejected():
    with pytest.raises(Exception):
        CancelManualPurchaseOrderRequest(reason="  ")


def test_discount_cannot_exceed_subtotal_plus_tax(procurement_db):
    context = procurement_db
    payload = create_payload(context["supplier"].id)
    payload.discount_amount = Decimal("9999")

    with pytest.raises(HTTPException) as error:
        create_manual_purchase_order(
            company_id=context["company"].id,
            payload=payload,
            user=context["manager"],
            db=context["db"],
        )

    assert error.value.status_code == 422


def test_procurement_user_cannot_issue_purchase_order(procurement_db):
    context = procurement_db
    result = create_order(context)

    with pytest.raises(HTTPException) as error:
        issue_manual_purchase_order(
            company_id=context["company"].id,
            order_id=result["id"],
            payload=IssueManualPurchaseOrderRequest(
                comment="Attempted issue"
            ),
            user=context["buyer"],
            db=context["db"],
        )

    assert error.value.status_code == 403

    saved = context["db"].get(ManualPurchaseOrder, result["id"])
    assert saved.status == "draft"


def test_already_issued_order_cannot_be_issued_again(procurement_db):
    context = procurement_db
    result = create_order(context)

    issue_manual_purchase_order(
        company_id=context["company"].id,
        order_id=result["id"],
        payload=IssueManualPurchaseOrderRequest(
            comment="First issue"
        ),
        user=context["manager"],
        db=context["db"],
    )

    with pytest.raises(HTTPException) as error:
        issue_manual_purchase_order(
            company_id=context["company"].id,
            order_id=result["id"],
            payload=IssueManualPurchaseOrderRequest(
                comment="Second issue"
            ),
            user=context["manager"],
            db=context["db"],
        )

    assert error.value.status_code == 409


def test_cancelled_order_cannot_be_cancelled_again(procurement_db):
    context = procurement_db
    result = create_order(context)

    cancel_manual_purchase_order(
        company_id=context["company"].id,
        order_id=result["id"],
        payload=CancelManualPurchaseOrderRequest(
            reason="First cancellation"
        ),
        user=context["manager"],
        db=context["db"],
    )

    with pytest.raises(HTTPException) as error:
        cancel_manual_purchase_order(
            company_id=context["company"].id,
            order_id=result["id"],
            payload=CancelManualPurchaseOrderRequest(
                reason="Second cancellation"
            ),
            user=context["manager"],
            db=context["db"],
        )

    assert error.value.status_code == 409
