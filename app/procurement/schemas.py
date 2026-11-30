
"""Validated API schemas for NOVA procurement."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CompanyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    legal_name: str | None = Field(default=None, max_length=250)
    country: str = Field(default="AE", min_length=2, max_length=2)
    currency: str = Field(default="AED", min_length=3, max_length=3)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Company name must contain at least 2 characters")
        return value

    @field_validator("legal_name")
    @classmethod
    def clean_legal_name(cls, value):
        value = value.strip() if value else None
        return value or None

    @field_validator("country", "currency")
    @classmethod
    def uppercase_codes(cls, value: str) -> str:
        return value.strip().upper()


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    legal_name: str | None
    country: str
    currency: str
    is_active: bool
    created_at: datetime


class SupplierCreate(BaseModel):
    supplier_code: str | None = Field(default=None, max_length=60)
    name: str = Field(min_length=2, max_length=200)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    whatsapp: str | None = Field(default=None, max_length=40)
    address: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Supplier name must contain at least 2 characters")
        return value

    @field_validator("supplier_code", "email", "phone", "whatsapp")
    @classmethod
    def clean_optional_text(cls, value):
        value = value.strip() if value else None
        return value or None

    @field_validator("country")
    @classmethod
    def uppercase_country(cls, value):
        value = value.strip().upper() if value else None
        return value or None


class SupplierUpdate(BaseModel):
    supplier_code: str | None = Field(default=None, max_length=60)
    name: str | None = Field(default=None, min_length=2, max_length=200)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    whatsapp: str | None = Field(default=None, max_length=40)
    address: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def clean_updated_name(cls, value):
        if value is None:
            return None
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Supplier name must contain at least 2 characters")
        return value

    @field_validator("supplier_code", "email", "phone", "whatsapp")
    @classmethod
    def clean_updated_optional_text(cls, value):
        value = value.strip() if value else None
        return value or None

    @field_validator("country")
    @classmethod
    def uppercase_updated_country(cls, value):
        value = value.strip().upper() if value else None
        return value or None


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    supplier_code: str | None
    name: str
    country: str | None
    email: str | None
    phone: str | None
    whatsapp: str | None
    address: str | None
    notes: str | None
    is_active: bool
    created_at: datetime


class SupplierContactCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    job_title: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    is_primary: bool = False

    @field_validator("name")
    @classmethod
    def clean_contact_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Contact name must contain at least 2 characters")
        return value

    @field_validator("job_title", "email", "phone")
    @classmethod
    def clean_contact_optional_text(cls, value):
        value = value.strip() if value else None
        return value or None


class SupplierContactUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    job_title: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    is_primary: bool | None = None

    @field_validator("name")
    @classmethod
    def clean_updated_contact_name(cls, value):
        if value is None:
            return None
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Contact name must contain at least 2 characters")
        return value

    @field_validator("job_title", "email", "phone")
    @classmethod
    def clean_updated_optional_text(cls, value):
        value = value.strip() if value else None
        return value or None


class SupplierContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    supplier_id: str
    name: str
    job_title: str | None
    email: str | None
    phone: str | None
    is_primary: bool
    created_at: datetime


class PurchaseRequestItemCreate(BaseModel):
    item_description: str = Field(min_length=2, max_length=5000)
    specification: str | None = None
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    unit: str = Field(min_length=1, max_length=30)
    estimated_unit_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=18,
        decimal_places=4,
    )
    currency: str = Field(default="AED", min_length=3, max_length=3)
    notes: str | None = None

    @field_validator("item_description")
    @classmethod
    def clean_description(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Item description must contain at least 2 characters")
        return value

    @field_validator("unit")
    @classmethod
    def clean_unit(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Unit cannot be empty")
        return value

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, value: str) -> str:
        return value.strip().upper()


class PurchaseRequestCreate(BaseModel):
    department: str | None = Field(default=None, max_length=120)
    description: str | None = None
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    required_date: datetime | None = None
    items: list[PurchaseRequestItemCreate] = Field(
        min_length=1,
        max_length=200,
    )

    @field_validator("department")
    @classmethod
    def clean_department(cls, value):
        value = value.strip() if value else None
        return value or None


class PurchaseRequestItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    purchase_request_id: str
    item_description: str
    specification: str | None
    quantity: Decimal
    unit: str
    estimated_unit_price: Decimal | None
    currency: str
    notes: str | None


class PurchaseRequestOut(BaseModel):
    id: str
    company_id: str
    request_number: str
    requested_by: int
    department: str | None
    description: str | None
    priority: str
    status: str
    required_date: datetime | None
    created_at: datetime
    items: list[PurchaseRequestItemOut]


MembershipRole = Literal[
    "company_admin",
    "procurement_manager",
    "procurement_user",
    "requester",
    "viewer",
]


class MembershipCreate(BaseModel):
    user_id: int = Field(gt=0)
    role: MembershipRole = "requester"


class MembershipRoleUpdate(BaseModel):
    role: MembershipRole


class MembershipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    user_id: int
    role: MembershipRole
    is_active: bool
    created_at: datetime
