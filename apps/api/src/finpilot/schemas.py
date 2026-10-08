"""Validated API request and response schemas for identity and workspaces."""

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class MembershipRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    FINANCE_USER = "finance_user"
    VIEWER = "viewer"


class AssignableRole(StrEnum):
    ADMIN = "admin"
    FINANCE_USER = "finance_user"
    VIEWER = "viewer"


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    organization_name: str = Field(min_length=2, max_length=150)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().casefold()

    @field_validator("organization_name")
    @classmethod
    def normalize_organization_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Organization name must contain at least 2 characters")
        return normalized


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().casefold()


class OrganizationCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    industry: str | None = Field(default=None, max_length=100)
    financial_year_start_month: int = Field(default=4, ge=1, le=12)
    currency: str = Field(default="INR", min_length=3, max_length=3, pattern="^[A-Z]{3}$")
    gstin: str | None = Field(default=None, min_length=15, max_length=15)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Organization name must contain at least 2 characters")
        return normalized


class OrganizationUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    industry: str | None = Field(default=None, max_length=100)
    financial_year_start_month: int | None = Field(default=None, ge=1, le=12)
    currency: str | None = Field(default=None, min_length=3, max_length=3, pattern="^[A-Z]{3}$")
    gstin: str | None = Field(default=None, min_length=15, max_length=15)

    @field_validator("name", "industry")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("gstin")
    @classmethod
    def normalize_gstin(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None


class AddMemberRequest(BaseModel):
    email: EmailStr
    role: AssignableRole

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().casefold()


class ChangeRoleRequest(BaseModel):
    role: AssignableRole


class UserResponse(BaseModel):
    id: UUID
    email: str


class OrganizationResponse(BaseModel):
    id: UUID
    name: str
    industry: str | None
    financial_year_start_month: int
    currency: str
    gstin: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MembershipResponse(BaseModel):
    organization: OrganizationResponse
    role: MembershipRole


class AuthResponse(BaseModel):
    user: UserResponse
    memberships: list[MembershipResponse]
    csrf_token: str


class MemberResponse(BaseModel):
    user_id: UUID
    email: str
    role: MembershipRole
    joined_at: datetime
