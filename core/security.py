import bcrypt
import jwt
from datetime import datetime, timedelta, timezone
from typing import Any

from core.config import settings


def hash_password(password: str) -> bytes:
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password_bytes, salt)


def verify_password(password: str, hashed_password: bytes) -> bool:
    password_bytes = password.encode("utf-8")
    if isinstance(hashed_password, memoryview):
        hashed_password = bytes(hashed_password)
    return bcrypt.checkpw(password_bytes, hashed_password)


def create_access_token(data: dict[str, Any]) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode.update({"exp": expire})
    result = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return result.decode("utf-8") if isinstance(result, bytes) else result


def create_refresh_token(data: dict[str, Any]) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    to_encode.update({"exp": expire})
    result = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return result.decode("utf-8") if isinstance(result, bytes) else result


def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
