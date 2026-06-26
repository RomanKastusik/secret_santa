from __future__ import annotations

import re
import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from user_service.models import User

# ── Validators ───────────────────────────────────────────────────

PHONE_RE = re.compile(r"^\+?[1-9]\d{7,14}$")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,50}$")
OTP_RE = re.compile(r"^\d{6}$")


def validate_phone(v: str) -> str:
    if not PHONE_RE.match(v):
        raise ValueError("неправильный формат телефона")
    return v


def validate_username(v: str) -> str:
    if not USERNAME_RE.match(v):
        raise ValueError("username: 3-50 символов, только буквы, цифры и _")
    return v


def validate_otp(v: str) -> str:
    if not OTP_RE.match(v):
        raise ValueError("OTP код должен состоять из 6 цифр")
    return v


def validate_password_strength(v: str) -> str:
    """Ensure password meets minimum security requirements."""
    if len(v) < 6:
        raise ValueError("пароль должен содержать минимум 6 символов")
    if not any(c.isdigit() for c in v):
        raise ValueError("пароль должен содержать хотя бы одну цифру")
    if not any(c.isalpha() for c in v):
        raise ValueError("пароль должен содержать хотя бы одну букву")
    return v


# ── Request Schemas ──────────────────────────────────────────────


class RegisterRequest(BaseModel):
    """Schema for user registration."""

    phone: str
    password: str = Field(..., min_length=6, max_length=128)
    username: str | None = None

    _validate_phone = field_validator("phone", mode="before")(validate_phone)
    _validate_username = field_validator("username", mode="before")(validate_username)
    _validate_password = field_validator("password", mode="before")(validate_password_strength)


class LoginRequest(BaseModel):
    """Schema for user login."""

    phone: str
    password: str = Field(..., min_length=6, max_length=128)

    _validate_phone = field_validator("phone", mode="before")(validate_phone)


class VerifyOtpRequest(BaseModel):
    """Schema for OTP verification."""

    phone: str
    otp_code: str = Field(..., min_length=6, max_length=6)

    _validate_phone = field_validator("phone", mode="before")(validate_phone)
    _validate_otp = field_validator("otp_code", mode="before")(validate_otp)


class RefreshRequest(BaseModel):
    """Schema for token refresh."""

    refresh_token: str


class EditProfileRequest(BaseModel):
    """Schema for profile editing."""

    username: str | None = None
    avatar_url: str | None = Field(None, max_length=500)
    description: str | None = Field(None, max_length=500)

    _validate_username = field_validator("username", mode="before")(validate_username)


class ChangePasswordRequest(BaseModel):
    """Schema for password change (requires OTP)."""

    old_password: str
    new_password: str = Field(..., min_length=6, max_length=128)
    otp_code: str = Field(..., min_length=6, max_length=6)

    _validate_otp = field_validator("otp_code", mode="before")(validate_otp)
    _validate_password = field_validator("new_password", mode="before")(validate_password_strength)


class ChangePhoneRequest(BaseModel):
    """Schema for phone number change (requires OTP on old phone)."""

    new_phone: str
    password: str = Field(..., min_length=6, max_length=128)
    otp_code: str = Field(..., min_length=6, max_length=6)

    _validate_phone = field_validator("new_phone", mode="before")(validate_phone)
    _validate_otp = field_validator("otp_code", mode="before")(validate_otp)


# ── Response Schemas ───────────────────────────────────────────


class UserResponse(BaseModel):
    """User data returned to the client."""

    id: uuid.UUID
    username: str
    phone: str
    roles: list[str]
    avatar_url: str | None
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_user(cls, user: User) -> "UserResponse":
        return cls(
            id=user.id,
            username=user.username,
            phone=user.phone,
            roles=[role.user_roles for role in user.roles],
            avatar_url=user.avatar_url,
            description=user.description,
            created_at=user.created_at,
        )


class RoleRequest(BaseModel):
    """Schema for adding/removing roles."""

    role_name: str


class TokenResponse(BaseModel):
    """Tokens returned after login/register."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    """Generic message response."""

    message: str
