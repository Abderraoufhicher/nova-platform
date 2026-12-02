
"""Schemas for company membership and employee permissions."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


MembershipRole = Literal[
    "company_admin",
    "procurement_manager",
    "procurement_user",
    "requester",
    "viewer",
]


class MembershipRoleUpdate(BaseModel):
    role: MembershipRole


class MembershipPermissionUpdate(BaseModel):
    can_approve_awards: bool


class MembershipInvite(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    role: Literal[
        "procurement_manager",
        "procurement_user",
        "requester",
        "viewer",
    ] = "requester"
    can_approve_awards: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()

        if (
            len(value) < 5
            or "@" not in value
            or value.startswith("@")
            or value.endswith("@")
            or "." not in value.rsplit("@", 1)[-1]
            or " " in value
        ):
            raise ValueError("A valid email address is required")

        return value

    @field_validator("can_approve_awards")
    @classmethod
    def validate_award_permission(cls, value: bool, info):
        return value


class MembershipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_id: str
    user_id: int
    role: MembershipRole
    can_approve_awards: bool = False
    is_active: bool
    created_at: datetime


class MembershipInviteOut(BaseModel):
    membership: MembershipOut
    message: str
    invitation_sent: bool = False
