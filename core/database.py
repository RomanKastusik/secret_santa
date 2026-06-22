from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase

from core.config import settings


def _to_async_url(url: str) -> str:
    url = url.strip()
    if url.startswith("postgresql+psycopg2://"):
        url = url.replace("postgresql+psycopg2://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgresql+psycopg://"):
        url = url.replace("postgresql+psycopg://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    return url


DATABASE_URL = _to_async_url(settings.DATABASE_URL)

engine = create_async_engine(
    DATABASE_URL,
    echo=settings.DB_ECHO,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

WISHLISTS_DATABASE_URL = _to_async_url(settings.DATABASE_WISHLISTS_URL) if settings.DATABASE_WISHLISTS_URL else ""

wishlists_engine = create_async_engine(
    WISHLISTS_DATABASE_URL,
    echo=settings.DB_ECHO,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
) if WISHLISTS_DATABASE_URL else None

wishlists_session = async_sessionmaker(
    wishlists_engine,
    class_=AsyncSession,
    expire_on_commit=False,
) if wishlists_engine else None

DATABASE_EVENTS_URL = _to_async_url(settings.DATABASE_EVENTS_URL) if settings.DATABASE_EVENTS_URL else ""

events_engine = create_async_engine(
    DATABASE_EVENTS_URL,
    echo=settings.DB_ECHO,
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,
) if DATABASE_EVENTS_URL else None

events_session = async_sessionmaker(
    events_engine,
    class_=AsyncSession,
    expire_on_commit=False,
) if events_engine else None


class Base(DeclarativeBase):
    ...


class WishlistsBase(DeclarativeBase):
    ...


class EventsBase(DeclarativeBase):
    ...


async def get_db() -> AsyncSession:
    async with async_session() as session:
        yield session


async def get_wishlists_db() -> AsyncSession:
    async with wishlists_session() as session:
        yield session


async def get_events_db() -> AsyncSession:
    async with events_session() as session:
        yield session


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def init_wishlists_db():
    if wishlists_engine:
        async with wishlists_engine.begin() as conn:
            await conn.run_sync(WishlistsBase.metadata.create_all)


async def init_events_db():
    if events_engine:
        async with events_engine.begin() as conn:
            await conn.run_sync(EventsBase.metadata.create_all)
