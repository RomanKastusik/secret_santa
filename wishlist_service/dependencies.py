import uuid
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from wishlist_service.database import get_wishlists_db

security = HTTPBearer(auto_error=False)


class UserWishlist:
    def __init__(self, id: uuid.UUID):
        self.id = id


async def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(security)) -> UserWishlist:
    if not credentials:
        raise HTTPException(status_code=401, detail="No token")
    try:
        from shared.security import decode_access_token
        payload = decode_access_token(credentials.credentials)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")
    if payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Wrong token type")
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="No sub")
    return UserWishlist(id=uuid.UUID(user_id))
