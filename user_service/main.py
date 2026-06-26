import asyncio
import logging
import os
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from user_service.config import settings
from user_service.database import init_db
from user_service.cache import redis_db

# ── Logging ──────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ── Lifespan ─────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("Starting User Service...")
    await init_db()
    await redis_db.connect()

    # Auto-create superadmin on first startup
    if os.getenv("AUTO_CREATE_SUPERADMIN", "").lower() == "true":
        try:
            from init_db_superadmin import create_superadmin
            await create_superadmin()
        except Exception as e:
            logger.warning(f"Superadmin creation failed (non-critical): {e}")

    logger.info(f"User Service ready on port {settings.PORT}")
    yield
    await redis_db.disconnect()
    logger.info("User Service shutting down...")


# ── App ──────────────────────────────────────────────────────────

app = FastAPI(
    title="User Service",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Global Exception Handler ─────────────────────────────────────


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all handler for unhandled exceptions — returns detail, not 500."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": f"Internal server error: {exc}"},
    )


# ── Router ───────────────────────────────────────────────────────

from user_service.endpoints import router

app.include_router(router)


# ── Entry Point ──────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "user_service.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=True,
    )
