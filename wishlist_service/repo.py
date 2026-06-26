import logging
import uuid
from datetime import datetime, timezone

import httpx
from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession
from wishlist_service.models import Wishlist, WishlistItem
from wishlist_service.config import settings

logger = logging.getLogger(__name__)


async def _verify_user_exists(user_id: uuid.UUID) -> bool:
    """Check if user exists via User Service HTTP call."""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{settings.USER_SERVICE_URL}/api/users/{user_id}",
                timeout=5.0,
            )
            return resp.status_code == 200
    except Exception as e:
        logger.warning(f"User service unreachable: {e}. Assuming user exists.")
        return True  # fail-open: if service down, allow operation


class WishlistRepository:
    """Database operations for wishlists table."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: uuid.UUID,
        title: str,
        description: str | None,
        main: bool,
    ) -> Wishlist:
        """Create a new wishlist."""
        if not await _verify_user_exists(user_id):
            raise ValueError("User does not exist")
        wishlist = Wishlist(
            user_id=user_id,
            title=title,
            description=description,
            main=main,
        )
        self.session.add(wishlist)
        await self.session.flush()
        return wishlist

    async def get_by_id(self, wishlist_id: uuid.UUID) -> Wishlist | None:
        """Get wishlist by ID (excluding soft-deleted)."""
        stmt = select(Wishlist).where(
            Wishlist.id == wishlist_id,
            Wishlist.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user(self, user_id: uuid.UUID) -> list[Wishlist]:
        """Get all wishlists for a user (excluding soft-deleted)."""
        stmt = (
            select(Wishlist)
            .where(
                Wishlist.user_id == user_id,
                Wishlist.deleted_at.is_(None),
            )
            .order_by(Wishlist.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, wishlist_id: uuid.UUID, **kwargs) -> Wishlist | None:
        """Update a wishlist (excluding soft-deleted)."""
        kwargs["updated_at"] = datetime.now(timezone.utc)
        stmt = (
            update(Wishlist)
            .where(
                Wishlist.id == wishlist_id,
                Wishlist.deleted_at.is_(None),
            )
            .values(**kwargs)
            .returning(Wishlist)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def soft_delete(self, wishlist_id: uuid.UUID) -> None:
        """Soft-delete a wishlist."""
        stmt = (
            update(Wishlist)
            .where(
                Wishlist.id == wishlist_id,
                Wishlist.deleted_at.is_(None),
            )
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()

    async def clear_main(self, user_id: uuid.UUID) -> None:
        """Set main=False for all user's wishlists."""
        stmt = (
            update(Wishlist)
            .where(
                Wishlist.user_id == user_id,
                Wishlist.main.is_(True),
                Wishlist.deleted_at.is_(None),
            )
            .values(main=False, updated_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()


class WishlistItemRepository:
    """Database operations for items table."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        wishlist_id: uuid.UUID,
        title: str,
        link: str | None,
        description: str | None,
        price: float | None,
    ) -> WishlistItem:
        """Create a new item."""
        item = WishlistItem(
            wishlist_id=wishlist_id,
            title=title,
            link=link,
            description=description,
            price=price,
        )
        self.session.add(item)
        await self.session.flush()
        return item

    async def get_by_id(self, item_id: uuid.UUID) -> WishlistItem | None:
        """Get item by ID (excluding soft-deleted)."""
        stmt = select(WishlistItem).where(
            WishlistItem.id == item_id,
            WishlistItem.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_wishlist(self, wishlist_id: uuid.UUID) -> list[WishlistItem]:
        """Get all items for a wishlist (excluding soft-deleted)."""
        stmt = (
            select(WishlistItem)
            .where(
                WishlistItem.wishlist_id == wishlist_id,
                WishlistItem.deleted_at.is_(None),
            )
            .order_by(WishlistItem.created_at)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_wishlists(
        self,
        wishlist_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, list[WishlistItem]]:
        """Get items for multiple wishlists, grouped by wishlist_id."""
        stmt = (
            select(WishlistItem)
            .where(
                WishlistItem.wishlist_id.in_(wishlist_ids),
                WishlistItem.deleted_at.is_(None),
            )
            .order_by(WishlistItem.created_at)
        )
        result = await self.session.execute(stmt)
        grouped: dict[uuid.UUID, list[WishlistItem]] = {}
        for item in result.scalars().all():
            grouped.setdefault(item.wishlist_id, []).append(item)
        return grouped

    async def count_by_wishlist(self, wishlist_id: uuid.UUID) -> int:
        """Count items in a wishlist (excluding soft-deleted)."""
        stmt = (
            select(func.count())
            .where(
                WishlistItem.wishlist_id == wishlist_id,
                WishlistItem.deleted_at.is_(None),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one() or 0

    async def update(self, item_id: uuid.UUID, **kwargs) -> WishlistItem | None:
        """Update an item (excluding soft-deleted)."""
        kwargs["updated_at"] = datetime.now(timezone.utc)
        stmt = (
            update(WishlistItem)
            .where(
                WishlistItem.id == item_id,
                WishlistItem.deleted_at.is_(None),
            )
            .values(**kwargs)
            .returning(WishlistItem)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def soft_delete(self, item_id: uuid.UUID) -> None:
        """Soft-delete an item."""
        stmt = (
            update(WishlistItem)
            .where(
                WishlistItem.id == item_id,
                WishlistItem.deleted_at.is_(None),
            )
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()
