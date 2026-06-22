import logging
from datetime import timedelta

from core.redis import redis_db
from core.config import settings

logger = logging.getLogger(__name__)

OTP_TTL = timedelta(minutes=5)
REFRESH_TTL = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
BLACKLIST_TTL = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)


class RedisRepository:

    async def set_otp(self, phone: str, otp_code: str) -> None:
        key = f"otp:{phone}"
        await redis_db.client.setex(key, OTP_TTL, otp_code)
        logger.info(f"OTP установлен для {phone}")

    async def get_otp(self, phone: str) -> str | None:
        key = f"otp:{phone}"
        return await redis_db.client.get(key)

    async def delete_otp(self, phone: str) -> None:
        key = f"otp:{phone}"
        await redis_db.client.delete(key)

    async def set_refresh_token(self, user_id: str, token: str) -> None:
        key = f"refresh:{user_id}"
        await redis_db.client.setex(key, REFRESH_TTL, token)

    async def get_refresh_token(self, user_id: str) -> str | None:
        key = f"refresh:{user_id}"
        return await redis_db.client.get(key)

    async def delete_refresh_token(self, user_id: str) -> None:
        key = f"refresh:{user_id}"
        await redis_db.client.delete(key)

    async def blacklist_token(self, jti: str, ttl: timedelta) -> None:
        key = f"blacklist:{jti}"
        await redis_db.client.setex(key, ttl, "1")

    async def is_token_blacklisted(self, jti: str) -> bool:
        key = f"blacklist:{jti}"
        return await redis_db.client.exists(key) > 0
