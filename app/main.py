import json

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
from app.models import (
    AgentEvent,
    Order,
    Product,
    ProcurementCompany,
    Store,
    User,
)
from app.schemas import (
    AgentEventCreate,
    AgentEventOut,
    OrderCreate,
    OrderOut,
    OrderStatusUpdate,
    ProductCreate,
    ProductOut,
    ProcurementCompanyCreate,
    ProcurementCompanyOut,
    StoreCreate,
    StoreOut,
    Token,
    UserCreate,
    UserOut,
)
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)

app = FastAPI(title="Nova Platform API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


# ---------- Auth ----------

@app.post("/auth/register", response_model=UserOut)
def register(data: UserCreate, db: Session = Depends(get_db)):
    if data.role not in ("client", "store_owner"):
        raise HTTPException(400, "Invalid role")
    exists = db.scalar(select(User).where(User.phone == data.phone))
    if exists:
        raise HTTPException(400, "Phone already registered")
    user = User(
        phone=data.phone,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.phone == form.username))
    if not user or not verify_password(form.password, user.hashed_password):
        raise HTTPException(401, "Incorrect phone or password")
    return Token(access_token=create_access_token(str(user.id)))


@app.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


# ---------- Stores ----------

@app.post("/stores", response_model=StoreOut)
def create_store(
    data: StoreCreate,
    user: User = Depends(require_roles("store_owner", "admin")),
    db: Session = Depends(get_db),
):
    store = Store(**data.model_dump(), owner_id=user.id, is_approved=user.role == "admin")
    db.add(store)
    db.commit()
    db.refresh(store)
    return store


@app.get("/stores", response_model=list[StoreOut])
def list_stores(city: str | None = None, db: Session = Depends(get_db)):
    q = select(Store).where(Store.is_approved.is_(True))
    if city:
        q = q.where(Store.city == city)
    return list(db.scalars(q))


@app.get("/stores/{store_id}", response_model=StoreOut)
def get_store(store_id: int, db: Session = Depends(get_db)):
    store = db.get(Store, store_id)
    if not store:
        raise HTTPException(404, "Store not found")
    return store


# ---------- Products ----------

@app.post("/stores/{store_id}/products", response_model=ProductOut)
def create_product(
    store_id: int,
    data: ProductCreate,
    user: User = Depends(require_roles("store_owner", "admin")),
    db: Session = Depends(get_db),
):
    store = db.get(Store, store_id)
    if not store:
        raise HTTPException(404, "Store not found")
    if store.owner_id != user.id and user.role != "admin":
        raise HTTPException(403, "Not your store")
    product = Product(**data.model_dump(), store_id=store_id)
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@app.get("/stores/{store_id}/products", response_model=list[ProductOut])
def list_products(store_id: int, db: Session = Depends(get_db)):
    return list(db.scalars(select(Product).where(Product.store_id == store_id)))


@app.get("/products", response_model=list[ProductOut])
def search_products(
    q: str | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(Product)
    if q:
        query = query.where(Product.name.ilike(f"%{q}%"))
    if category:
        query = query.where(Product.category == category)
    return list(db.scalars(query))


# ---------- Orders ----------

@app.post("/orders", response_model=OrderOut)
def create_order(
    data: OrderCreate,
    user: User = Depends(require_roles("client")),
    db: Session = Depends(get_db),
):
    if not data.items:
        raise HTTPException(400, "Order must have items")
    total_items = []
    for item in data.items:
        product = db.get(Product, item.product_id)
        if not product or product.store_id != data.store_id:
            raise HTTPException(400, f"Invalid product {item.product_id}")
        if product.stock_qty < item.qty:
            raise HTTPException(400, f"Insufficient stock for {product.name}")
        total_items.append((product, item.qty))
    order = Order(client_id=user.id, store_id=data.store_id, note=data.note)
    db.add(order)
    db.flush()
    for product, qty in total_items:
        order.items.append(
            __import__("app.models", fromlist=["OrderItem"]).OrderItem(
                order_id=order.id, product_id=product.id, qty=qty, unit_price=product.price
            )
        )
        product.stock_qty -= qty
    db.commit()
    db.refresh(order)
    return order


@app.get("/orders", response_model=list[OrderOut])
def list_my_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(Order)
    if user.role == "store_owner":
        q = q.where(Order.store_id.in_(select(Store.id).where(Store.owner_id == user.id)))
    else:
        q = q.where(Order.client_id == user.id)
    return list(db.scalars(q))


@app.patch("/orders/{order_id}/status", response_model=OrderOut)
def update_status(
    order_id: int,
    data: OrderStatusUpdate,
    user: User = Depends(require_roles("store_owner", "admin")),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    store = db.get(Store, order.store_id)
    if user.role != "admin" and store.owner_id != user.id:
        raise HTTPException(403, "Not your store")
    if data.status not in ("pending", "confirmed", "shipped", "delivered", "cancelled"):
        raise HTTPException(400, "Invalid status")
    order.status = data.status
    db.commit()
    db.refresh(order)
    return order


# ---------- Procurement companies (agents integration) ----------

@app.post("/procurement/companies", response_model=ProcurementCompanyOut)
def create_procurement_company(
    data: ProcurementCompanyCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = ProcurementCompany(**data.model_dump(), owner_id=user.id)
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


@app.get("/procurement/companies", response_model=list[ProcurementCompanyOut])
def list_procurement_companies(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(ProcurementCompany)
    if user.role != "admin":
        q = q.where(ProcurementCompany.owner_id == user.id)
    return list(db.scalars(q))


# ---------- Agent events (uAgents -> platform) ----------

@app.post("/agents/events", response_model=AgentEventOut)
def receive_agent_event(
    data: AgentEventCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = db.get(ProcurementCompany, data.company_id)
    if not company:
        raise HTTPException(404, "Procurement company not found")
    if user.role != "admin" and company.owner_id != user.id:
        raise HTTPException(403, "Not your company")
    existing = db.scalar(select(AgentEvent).where(AgentEvent.event_key == data.event_key))
    if existing:
        return existing  # idempotent replay
    event = AgentEvent(
        event_key=data.event_key,
        company_id=data.company_id,
        event_type=data.event_type,
        request_id=data.request_id,
        rfq_id=data.rfq_id,
        source_agent=data.source_agent,
        payload_json=json.dumps(data.payload, default=str),
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@app.get("/agents/events", response_model=list[AgentEventOut])
def list_agent_events(
    company_id: int | None = None,
    event_type: str | None = None,
    request_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = select(AgentEvent)
    if user.role != "admin":
        allowed = select(ProcurementCompany.id).where(ProcurementCompany.owner_id == user.id)
        q = q.where(AgentEvent.company_id.in_(allowed))
    if company_id:
        q = q.where(AgentEvent.company_id == company_id)
    if event_type:
        q = q.where(AgentEvent.event_type == event_type)
    if request_id:
        q = q.where(AgentEvent.request_id == request_id)
    return list(db.scalars(q.order_by(AgentEvent.id.desc())))


# ---------- Admin ----------

@app.get("/admin/stores", response_model=list[StoreOut])
def admin_pending(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return list(db.scalars(select(Store).where(Store.is_approved.is_(False))))


@app.patch("/admin/stores/{store_id}/approve", response_model=StoreOut)
def admin_approve_store(
    store_id: int,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    store = db.get(Store, store_id)
    if not store:
        raise HTTPException(404, "Store not found")
    store.is_approved = True
    db.commit()
    db.refresh(store)
    return store
