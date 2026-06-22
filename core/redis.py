import redis.asyncio as redis

from core.config import settings


class RedisDatabase:
    def __init__(self):
        self.client = None

    async def connect(self):
        self.client = redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            protocol=2,
        )

    async def disconnect(self):
        if self.client:
            await self.client.close()

    async def ping(self):
        if self.client:
            return await self.client.ping()
        return False


redis_db = RedisDatabase()
