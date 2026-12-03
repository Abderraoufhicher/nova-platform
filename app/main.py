
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth_router import router as auth_router
from app.procurement.router import router as procurement_router
from app.procurement.members import router as members_router
from app.procurement.rfq_router import router as rfq_router
from app.procurement.quotations import router as quotations_router
from app.procurement.awards import router as awards_router
from app.procurement.purchase_orders import router as purchase_orders_router
from app.procurement.manual_purchase_orders import (
    router as manual_purchase_orders_router,
)
from app.procurement.purchase_order_audit import (
    router as purchase_order_audit_router,
)
from app.procurement.inventory import router as inventory_router
from app.procurement.accounts import router as accounts_router
from app.procurement.accounts_models import AccountsInvoice  # noqa: F401

from app.config import settings
from app.db import Base, engine, get_db
from app.models import AgentEvent, Order, Product, Store, User
from app.procurement.models import CompanyMembership
from app.order_service import (
    OrderServiceError,
    create_order_transaction,
    update_order_status_transaction,
)
from app.schemas import (
    OrderCreate,
    OrderOut,
    OrderStatusUpdate,
    ProductCreate,
    ProductOut,
    StoreCreate,
    StoreOut,
    AgentEventCreate,
    AgentEventOut,
)
from app.security import get_current_user, require_roles


app = FastAPI(
    title="Nova Platform API",
    version="1.0.0",
)

# Authentication
app.include_router(auth_router)

# Procurement
app.include_router(procurement_router)
app.include_router(members_router)
app.include_router(rfq_router)
app.include_router(quotations_router)
app.include_router(inventory_router)
app.include_router(accounts_router)

# Supplier award decisions and approval workflow
app.include_router(awards_router, prefix="/procurement")

# Purchase orders generated from approved awards
app.include_router(purchase_orders_router)

# Manual purchase orders independent from RFQ and awards
app.include_router(manual_purchase_orders_router)

# Purchase order audit history
app.include_router(purchase_order_audit_router)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
    ],
)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


# =========================================================
# STORES
# =========================================================

@app.post("/stores", response_model=StoreOut)
def create_store(
    data: StoreCreate,
    user: User = Depends(
        require_roles("store_owner", "admin")
    ),
    db: Session = Depends(get_db),
):
    store = Store(
        **data.model_dump(),
        owner_id=user.id,
        is_approved=user.role == "admin",
    )

    db.add(store)
    db.commit()
    db.refresh(store)

    return store


@app.get("/stores", response_model=list[StoreOut])
def list_stores(
    city: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(Store).where(
        Store.is_approved.is_(True)
    )

    if city:
        query = query.where(Store.city == city)

    return list(db.scalars(query))


@app.get("/stores/{store_id}", response_model=StoreOut)
def get_store(
    store_id: int,
    db: Session = Depends(get_db),
):
    store = db.get(Store, store_id)

    if not store or not store.is_approved:
        raise HTTPException(
            status_code=404,
            detail="Store not found",
        )

    return store


# =========================================================
# PRODUCTS
# =========================================================

@app.post(
    "/stores/{store_id}/products",
    response_model=ProductOut,
)
def create_product(
    store_id: int,
    data: ProductCreate,
    user: User = Depends(
        require_roles("store_owner", "admin")
    ),
    db: Session = Depends(get_db),
):
    store = db.get(Store, store_id)

    if not store:
        raise HTTPException(
            status_code=404,
            detail="Store not found",
        )

    if store.owner_id != user.id and user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Not your store",
        )

    product = Product(
        **data.model_dump(),
        store_id=store_id,
    )

    db.add(product)
    db.commit()
    db.refresh(product)

    return product


@app.get(
    "/stores/{store_id}/products",
    response_model=list[ProductOut],
)
def list_products(
    store_id: int,
    db: Session = Depends(get_db),
):
    store = db.get(Store, store_id)

    if not store or not store.is_approved:
        raise HTTPException(
            status_code=404,
            detail="Store not found",
        )

    return list(
        db.scalars(
            select(Product).where(
                Product.store_id == store_id
            )
        )
    )


@app.get("/products", response_model=list[ProductOut])
def search_products(
    q: str | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
):
    query = (
        select(Product)
        .join(Store)
        .where(Store.is_approved.is_(True))
    )

    if q:
        query = query.where(
            Product.name.ilike(f"%{q}%")
        )

    if category:
        query = query.where(
            Product.category == category
        )

    return list(db.scalars(query))


# =========================================================
# ORDERS
# =========================================================

@app.post(
    "/orders",
    response_model=OrderOut,
    status_code=201,
)
def create_order(
    data: OrderCreate,
    user: User = Depends(require_roles("client")),
    db: Session = Depends(get_db),
):
    try:
        order = create_order_transaction(
            db,
            user,
            data.store_id,
            data.note,
            data.items,
        )

        response = OrderOut.model_validate(order)
        db.commit()

        return response

    except OrderServiceError as error:
        db.rollback()

        raise HTTPException(
            status_code=error.status_code,
            detail=error.detail,
        )

    except Exception:
        db.rollback()
        raise


@app.get("/orders", response_model=list[OrderOut])
def list_my_orders(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = select(Order)

    if user.role == "store_owner":
        query = query.where(
            Order.store_id.in_(
                select(Store.id).where(
                    Store.owner_id == user.id
                )
            )
        )

    elif user.role != "admin":
        query = query.where(
            Order.client_id == user.id
        )

    return list(
        db.scalars(
            query.order_by(
                Order.created_at.desc(),
                Order.id.desc(),
            )
        )
    )


@app.patch(
    "/orders/{order_id}/status",
    response_model=OrderOut,
)
def update_status(
    order_id: int,
    data: OrderStatusUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        order = update_order_status_transaction(
            db,
            order_id,
            user,
            data.status,
        )

        response = OrderOut.model_validate(order)
        db.commit()

        return response

    except OrderServiceError as error:
        db.rollback()

        raise HTTPException(
            status_code=error.status_code,
            detail=error.detail,
        )

    except Exception:
        db.rollback()
        raise


# =========================================================
# ADMIN
# =========================================================

@app.get(
    "/admin/stores",
    response_model=list[StoreOut],
)
def admin_pending(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(Store).where(
                Store.is_approved.is_(False)
            )
        )
    )


@app.patch(
    "/admin/stores/{store_id}/approve",
    response_model=StoreOut,
)
def admin_approve_store(
    store_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    store = db.get(Store, store_id)

    if not store:
        raise HTTPException(
            status_code=404,
            detail="Store not found",
        )

    store.is_approved = True

    db.commit()
    db.refresh(store)

    return store


# =========================================================
# PROCUREMENT AGENT EVENT INGESTION
# =========================================================

@app.post(
    "/agents/events",
    response_model=AgentEventOut,
    status_code=201,
    tags=["Procurement Agents"],
)
def ingest_agent_event(
    payload: AgentEventCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Persist an idempotent agent event, scoped to a company the JWT user belongs to."""
    membership = db.scalar(
        select(CompanyMembership).where(
            CompanyMembership.company_id == payload.company_id,
            CompanyMembership.user_id == user.id,
            CompanyMembership.is_active.is_(True),
        )
    )
    if membership is None or membership.role not in (
        "company_admin", "procurement_manager", "procurement_user"
    ):
        raise HTTPException(status_code=403, detail="Active procurement company membership is required")

    existing = db.scalar(
        select(AgentEvent).where(
            AgentEvent.company_id == payload.company_id,
            AgentEvent.event_key == payload.event_key,
        )
    )
    if existing is not None:
        same_event = (
            existing.event_type == payload.event_type
            and existing.request_id == payload.request_id
            and existing.rfq_id == payload.rfq_id
            and existing.source_agent == payload.source_agent
            and existing.payload == payload.payload
        )
        if not same_event:
            raise HTTPException(status_code=409, detail="Event key was already used for a different event")
        return existing

    event = AgentEvent(
        company_id=payload.company_id,
        event_key=payload.event_key,
        event_type=payload.event_type,
        request_id=payload.request_id,
        rfq_id=payload.rfq_id,
        source_agent=payload.source_agent,
        payload=payload.payload,
    )
    db.add(event)
    try:
        db.commit()
        db.refresh(event)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(AgentEvent).where(
                AgentEvent.company_id == payload.company_id,
                AgentEvent.event_key == payload.event_key,
            )
        )
        if existing is None:
            raise
        if (
            existing.event_type != payload.event_type
            or existing.request_id != payload.request_id
            or existing.rfq_id != payload.rfq_id
            or existing.source_agent != payload.source_agent
            or existing.payload != payload.payload
        ):
            raise HTTPException(status_code=409, detail="Event key was already used for a different event")
        return existing
    return event
