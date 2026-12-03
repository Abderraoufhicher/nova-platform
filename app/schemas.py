from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UserCreate(BaseModel):
    phone: str
    full_name: str
    password: str
    role: str = "client"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    phone: str
    full_name: str
    role: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class StoreCreate(BaseModel):
    name: str
    description: str | None = None
    city: str
    phone: str


class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    city: str
    phone: str
    is_approved: bool
    owner_id: int


class ProductCreate(BaseModel):
    name: str
    description: str | None = None
    category: str
    unit: str
    price: float
    stock_qty: int = 0


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    name: str
    description: str | None
    category: str
    unit: str
    price: float
    stock_qty: int


class OrderItemIn(BaseModel):
    product_id: int
    qty: int


class OrderCreate(BaseModel):
    store_id: int
    note: str | None = None
    items: list[OrderItemIn]


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    qty: int
    unit_price: float


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    store_id: int
    status: str
    note: str | None
    created_at: datetime
    items: list[OrderItemOut]


class OrderStatusUpdate(BaseModel):
    status: str


# ---------- Procurement (agents integration) ----------


class ProcurementCompanyCreate(BaseModel):
    name: str
    country: str = ""
    currency: str = "AED"


class ProcurementCompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    country: str
    currency: str
    owner_id: int


class AgentEventCreate(BaseModel):
    company_id: int
    event_key: str
    event_type: str
    request_id: str = ""
    rfq_id: str | None = None
    source_agent: str
    payload: dict = {}


class AgentEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_key: str
    company_id: int
    event_type: str
    request_id: str
    rfq_id: str | None
    source_agent: str
    payload: dict
    created_at: datetime
