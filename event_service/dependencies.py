import uuid
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer(auto_error=False)


class UserEvent:
    def __init__(self, id: uuid.UUID, roles: list[str] | None = None):
        self.id = id
        self.roles = roles or []


async def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(security)) -> UserEvent:
    if not credentials:
        raise HTTPException(status_code=401, detail="No token")
    try:
        from shared.security import decode_access_token
        payload = decode_access_token(credentials.credentials)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Wrong type")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="No sub")
    roles = payload.get("roles", [])
    return UserEvent(id=uuid.UUID(user_id), roles=roles)


def require_organizer(user: UserEvent = Depends(get_current_user)) -> UserEvent:
    """Require SUPERADMIN or ORGANIZER role."""
    if "SUPERADMIN" not in user.roles and "ORGANIZER" not in user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуются права организатора",
        )
    return user
