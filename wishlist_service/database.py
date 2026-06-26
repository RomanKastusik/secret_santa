import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

from wishlist_service.config import settings

engine = create_async_engine(
    settings.DATABASE_WISHLISTS_URL, echo=False, pool_size=10, max_overflow=20, pool_recycle=3600,
)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class WishlistsBase(DeclarativeBase):
    ...


async def get_wishlists_db() -> AsyncSession:
    async with async_session() as session:
        yield session


async def init_wishlists_db():
    async with engine.begin() as conn:
        await conn.run_sync(WishlistsBase.metadata.create_all)
