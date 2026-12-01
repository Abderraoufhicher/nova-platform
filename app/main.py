
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.procurement.router import router as procurement_router
from app.procurement.members import router as members_router
from app.procurement.rfq_router import router as rfq_router
from app.procurement.quotations import router as quotations_router
from app.procurement.purchase_orders import router as purchase_orders_router

from app.config import settings
from app.db import Base, engine, get_db
from app.models import Order, Product, Store, User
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
    require_roles,
    verify_password,
)

app = FastAPI(title="Nova Platform API")

app.include_router(procurement_router)
app.include_router(members_router)
app.include_router(rfq_router)
app.include_router(quotations_router)
app.include_router(purchase_orders_router)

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


# =========================================================
# AUTHENTICATION
# =========================================================

@app.post("/auth/register", response_model=UserOut, status_code=201)
def register(
    data: UserCreate,
    db: Session = Depends(get_db),
):
    email = data.email.strip().lower()

    user = User(
        email=email,
        phone=data.phone,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=data.role,
        email_verified=False,
    )

    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email or phone already registered",
        )

    db.refresh(user)
    return user


@app.post("/auth/login", response_model=Token)
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form.username.strip().lower()

    email_key = f"email:{email}"

    client_ip = request.client.host if request.client else "unknown"
    ip_key = f"ip:{client_ip}"

    check_login_rate_limit([email_key, ip_key])

    user = db.scalar(
        select(User).where(User.email == email)
    )

    if (
        not user
        or not verify_password(
            form.password,
            user.hashed_password,
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.email_verified:
        raise HTTPException(
            status_code=403,
            detail="Please verify your email before signing in",
        )

    clear_login_failures(email_key)

    return Token(
        access_token=create_access_token(str(user.id))
    )


@app.get("/auth/me", response_model=UserOut)
def me(
    user: User = Depends(get_current_user),
):
    return user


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
            404,
            "Store not found",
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
            404,
            "Store not found",
        )

    if store.owner_id != user.id and user.role != "admin":
        raise HTTPException(
            403,
            "Not your store",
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
            404,
            "Store not found",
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
            404,
            "Store not found",
        )

    store.is_approved = True

    db.commit()
    db.refresh(store)

    return store
