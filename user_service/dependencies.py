import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from shared.security import decode_access_token
from user_service.database import get_db
from user_service.models import User
from user_service.cache import RedisRepository

security = HTTPBearer(auto_error=False)


async def get_redis_repo() -> RedisRepository:
    """Provide Redis repository instance."""
    return RedisRepository()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
    redis_repo: RedisRepository = Depends(get_redis_repo),
) -> User:
    """Extract and validate current user from JWT token."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Токен не предоставлен",
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Невалидный токен: {e}",
        )
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный тип токена",
        )

    jti = payload.get("jti")
    if jti and await redis_repo.is_token_blacklisted(jti):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Токен отозван",
        )

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный токен",
        )

    from user_service.repo import UserRepository
    user = await UserRepository(db).get_by_id(uuid.UUID(user_id))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пользователь не найден",
        )
    return user


async def require_admin(user: User = Depends(get_current_user)) -> User:
    """Require SUPERADMIN role."""
    if "SUPERADMIN" not in [r.user_roles for r in user.roles]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуются права администратора",
        )
    return user


async def require_organizer(user: User = Depends(get_current_user)) -> User:
    """Require SUPERADMIN or ORGANIZER role."""
    names = [r.user_roles for r in user.roles]
    if "SUPERADMIN" not in names and "ORGANIZER" not in names:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуются права организатора",
        )
    return user
