
"""Read-only audit history endpoints for purchase orders."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.procurement.quotations import require_company_access
from app.procurement.purchase_orders import (
    PurchaseOrder,
    PurchaseOrderAudit,
)
from app.procurement.manual_purchase_orders import (
    ManualPurchaseOrder,
    ManualPurchaseOrderAudit,
)
from app.security import get_current_user


router = APIRouter(
    prefix="/procurement",
    tags=["Purchase Order Audit"],
)


def _audit_response(records, db: Session) -> list[dict]:
    actor_ids = {record.actor_id for record in records}

    users = {}
    if actor_ids:
        users = {
            user.id: user
            for user in db.scalars(
                select(User).where(User.id.in_(actor_ids))
            ).all()
        }

    return [
        {
            "id": record.id,
            "purchase_order_id": record.purchase_order_id,
            "actor_id": record.actor_id,
            "actor_name": (
                users[record.actor_id].full_name
                if record.actor_id in users
                else "Unknown user"
            ),
            "action": record.action,
            "reason": record.reason,
            "before_state": record.before_state,
            "after_state": record.after_state,
            "created_at": record.created_at,
        }
        for record in records
    ]


@router.get(
    "/companies/{company_id}/purchase-orders/{order_id}/audit"
)
def get_purchase_order_audit(
    company_id: str,
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_company_access(db, company_id, user, write=False)

    order = db.scalar(
        select(PurchaseOrder).where(
            PurchaseOrder.id == order_id,
            PurchaseOrder.company_id == company_id,
        )
    )

    if order is None:
        raise HTTPException(404, "Purchase order not found")

    records = db.scalars(
        select(PurchaseOrderAudit)
        .where(
            PurchaseOrderAudit.purchase_order_id == order_id,
            PurchaseOrderAudit.company_id == company_id,
        )
        .order_by(
            PurchaseOrderAudit.created_at.desc(),
            PurchaseOrderAudit.id.desc(),
        )
    ).all()

    return _audit_response(records, db)


@router.get(
    "/companies/{company_id}/manual-purchase-orders/{order_id}/audit"
)
def get_manual_purchase_order_audit(
    company_id: str,
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_company_access(db, company_id, user, write=False)

    order = db.scalar(
        select(ManualPurchaseOrder).where(
            ManualPurchaseOrder.id == order_id,
            ManualPurchaseOrder.company_id == company_id,
        )
    )

    if order is None:
        raise HTTPException(
            404,
            "Manual purchase order not found",
        )

    records = db.scalars(
        select(ManualPurchaseOrderAudit)
        .where(
            ManualPurchaseOrderAudit.purchase_order_id == order_id,
            ManualPurchaseOrderAudit.company_id == company_id,
        )
        .order_by(
            ManualPurchaseOrderAudit.created_at.desc(),
            ManualPurchaseOrderAudit.id.desc(),
        )
    ).all()

    return _audit_response(records, db)
