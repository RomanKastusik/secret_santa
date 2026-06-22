import re
import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

PHONE_RE = re.compile(r"^\+?[1-9]\d{7,14}$")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,50}$")
OTP_RE = re.compile(r"^\d{6}$")


def validate_phone(v: str) -> str:
    if not PHONE_RE.match(v):
        raise ValueError("неправильный формат телефона, ожидается +799****4567")
    return v


def validate_username(v: str) -> str:
    if not USERNAME_RE.match(v):
        raise ValueError("username: 3-50 символов, только буквы, цифры и _")
    return v


def validate_otp(v: str) -> str:
    if not OTP_RE.match(v):
        raise ValueError("OTP код должен состоять из 6 цифр")
    return v


class RegisterRequest(BaseModel):
    phone: str
    password: str = Field(..., min_length=6, max_length=128)
    username: str | None = None

    _phone = field_validator("phone", mode="before")(validate_phone)
    _username = field_validator("username", mode="before")(validate_username)


class LoginRequest(BaseModel):
    phone: str
    password: str = Field(..., min_length=6, max_length=128)

    _phone = field_validator("phone", mode="before")(validate_phone)


class VerifyOtpRequest(BaseModel):
    phone: str
    otp_code: str = Field(..., min_length=6, max_length=6)

    _phone = field_validator("phone", mode="before")(validate_phone)
    _otp_code = field_validator("otp_code", mode="before")(validate_otp)


class RefreshRequest(BaseModel):
    refresh_token: str


class EditProfileRequest(BaseModel):
    username: str | None = None
    avatar_url: str | None = Field(None, max_length=500)
    description: str | None = Field(None, max_length=500)

    _username = field_validator("username", mode="before")(validate_username)


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=6, max_length=128)
    otp_code: str = Field(..., min_length=6, max_length=6)

    _otp_code = field_validator("otp_code", mode="before")(validate_otp)


class UserResponse(BaseModel):
    id: uuid.UUID
    username: str
    phone: str
    roles: list[str]
    avatar_url: str | None
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_user(cls, user) -> "UserResponse":
        return cls(
            id=user.id,
            username=user.username,
            phone=user.phone,
            roles=[role.user_roles for role in user.roles],
            avatar_url=user.avatar_url,
            description=user.description,
            created_at=user.created_at,
        )


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class MessageResponse(BaseModel):
    message: str
