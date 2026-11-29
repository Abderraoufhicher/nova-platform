from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import Base, engine, get_db
from app.models import Order, OrderItem, Product, Store, User
from app.schemas import (
    OrderCreate,
    OrderOut,
    OrderStatusUpdate,
    ProductCreate,
    ProductOut,
    StoreCreate,
    StoreOut,
    Token,
    UserCreate,
    UserOut,
)
from app.security import (
    check_login_rate_limit,
    clear_login_failures,
    create_access_token,
    get_current_user,
    hash_password,
    record_login_failure,
    require_roles,
    verify_password,
)

app = FastAPI(title="Nova Platform API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)


# ---------- Auth ----------

@app.post("/auth/register", response_model=UserOut, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    user = User(
        phone=data.phone,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Phone already registered")
    db.refresh(user)
    return user


@app.post("/auth/login", response_model=Token)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    # Keep OAuth2's existing username field as the phone number for frontend compatibility.
    phone_key = f"phone:{form.username.strip()}"
    client_ip = request.client.host if request.client else "unknown"
    ip_key = f"ip:{client_ip}"
    check_login_rate_limit([phone_key, ip_key])
    user = db.scalar(select(User).where(User.phone == form.username.strip()))
    if not user or not verify_password(form.password, user.hashed_password):
        record_login_failure([phone_key, ip_key])
        raise HTTPException(
            status_code=401,
            detail="Incorrect phone or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    clear_login_failures(phone_key)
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
    if not store or not store.is_approved:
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
    store = db.get(Store, store_id)
    if not store or not store.is_approved:
        raise HTTPException(404, "Store not found")
    return list(db.scalars(select(Product).where(Product.store_id == store_id)))


@app.get("/products", response_model=list[ProductOut])
def search_products(
    q: str | None = None,
    category: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(Product).join(Store).where(Store.is_approved.is_(True))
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
        order.items.append(OrderItem(order_id=order.id, product_id=product.id, qty=qty, unit_price=product.price))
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
