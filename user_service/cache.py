import logging
from datetime import timedelta

import redis.asyncio as redis

from user_service.config import settings

logger = logging.getLogger(__name__)

OTP_TTL = timedelta(minutes=5)
REFRESH_TTL = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
BLACKLIST_TTL = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)


class RedisDatabase:
    def __init__(self):
        self.client = None

    async def connect(self):
        try:
            self.client = redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                protocol=2,
            )
            await self.client.ping()
            logger.info("Redis connected")
        except Exception as e:
            logger.warning(f"Redis unavailable: {e}. OTP and blacklist will be disabled.")
            self.client = None

    async def disconnect(self):
        if self.client:
            await self.client.close()

    @property
    def is_available(self) -> bool:
        return self.client is not None


redis_db = RedisDatabase()


class RedisRepository:
    async def set_otp(self, phone: str, otp_code: str) -> None:
        if not redis_db.is_available:
            logger.warning("Redis unavailable — OTP cannot be stored")
            return
        key = f"otp:{phone}"
        await redis_db.client.setex(key, OTP_TTL, otp_code)
        logger.info(f"OTP set for {phone[:4]}***")

    async def get_otp(self, phone: str) -> str | None:
        if not redis_db.is_available:
            return None
        key = f"otp:{phone}"
        return await redis_db.client.get(key)

    async def delete_otp(self, phone: str) -> None:
        if not redis_db.is_available:
            return
        key = f"otp:{phone}"
        await redis_db.client.delete(key)

    async def set_refresh_token(self, user_id: str, token: str) -> None:
        if not redis_db.is_available:
            return
        key = f"refresh:{user_id}"
        await redis_db.client.setex(key, REFRESH_TTL, token)

    async def get_refresh_token(self, user_id: str) -> str | None:
        if not redis_db.is_available:
            return None
        key = f"refresh:{user_id}"
        return await redis_db.client.get(key)

    async def delete_refresh_token(self, user_id: str) -> None:
        if not redis_db.is_available:
            return
        key = f"refresh:{user_id}"
        await redis_db.client.delete(key)

    async def blacklist_token(self, jti: str, ttl: timedelta) -> None:
        if not redis_db.is_available:
            return
        key = f"blacklist:{jti}"
        await redis_db.client.setex(key, ttl, "1")

    async def is_token_blacklisted(self, jti: str) -> bool:
        if not redis_db.is_available:
            return False
        key = f"blacklist:{jti}"
        return await redis_db.client.exists(key) > 0
