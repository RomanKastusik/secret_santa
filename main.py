import asyncio
import logging
import os
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from core.database import init_db, init_wishlists_db, init_events_db
from core.redis import redis_db
from API.endpoint import router
from API.wishlist_endpoint import router as wishlist_router
from API.event_endpoint import router as event_router
from models import user, wishlist, event

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)
ALLOWED_ORIGINS = [o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()]

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Запуск User Service...")
    await redis_db.connect()
    try:
        await redis_db.ping()
        logger.info("Redis подключён")
    except Exception as e:
        logger.error(f"Redis недоступен: {e}")
    await init_db()
    await init_wishlists_db()
    await init_events_db()
    logger.info("БД инициализированы")
    logger.info("User Service запущен")
    yield
    await redis_db.disconnect()
    logger.info("User Service остановлен")

app = FastAPI(
    title="Тайный Санта — User Service",
    version="0.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(wishlist_router)
app.include_router(event_router)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)
