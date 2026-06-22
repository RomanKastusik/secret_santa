import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.wishlist import Wishlist, WishlistItem


class WishlistRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, user_id: uuid.UUID, title: str, description: str | None, main: bool) -> Wishlist:
        wishlist = Wishlist(
            user_id=user_id, title=title,
            description=description, main=main,
        )
        self.session.add(wishlist)
        await self.session.flush()
        return wishlist

    async def get_by_id(self, wishlist_id: uuid.UUID) -> Wishlist | None:
        stmt = select(Wishlist).where(
            Wishlist.id == wishlist_id, Wishlist.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_user(self, user_id: uuid.UUID) -> list[Wishlist]:
        stmt = select(Wishlist).where(
            Wishlist.user_id == user_id, Wishlist.deleted_at.is_(None),
        ).order_by(Wishlist.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_main_by_user(self, user_id: uuid.UUID) -> Wishlist | None:
        stmt = select(Wishlist).where(
            Wishlist.user_id == user_id, Wishlist.main.is_(True), Wishlist.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update(self, wishlist_id: uuid.UUID, **kwargs) -> Wishlist | None:
        kwargs["updated_at"] = datetime.now(timezone.utc)
        stmt = (
            update(Wishlist)
            .where(Wishlist.id == wishlist_id, Wishlist.deleted_at.is_(None))
            .values(**kwargs)
            .returning(Wishlist)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def soft_delete(self, wishlist_id: uuid.UUID) -> None:
        stmt = (
            update(Wishlist)
            .where(Wishlist.id == wishlist_id, Wishlist.deleted_at.is_(None))
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()

    async def clear_main(self, user_id: uuid.UUID) -> None:
        stmt = (
            update(Wishlist)
            .where(Wishlist.user_id == user_id, Wishlist.main.is_(True), Wishlist.deleted_at.is_(None))
            .values(main=False, updated_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()


class WishlistItemRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, wishlist_id: uuid.UUID, title: str, link: str | None, description: str | None, price: float | None) -> WishlistItem:
        item = WishlistItem(
            wishlist_id=wishlist_id, title=title,
            link=link, description=description, price=price,
        )
        self.session.add(item)
        await self.session.flush()
        return item

    async def get_by_id(self, item_id: uuid.UUID) -> WishlistItem | None:
        stmt = select(WishlistItem).where(
            WishlistItem.id == item_id, WishlistItem.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_wishlist(self, wishlist_id: uuid.UUID) -> list[WishlistItem]:
        stmt = select(WishlistItem).where(
            WishlistItem.wishlist_id == wishlist_id, WishlistItem.deleted_at.is_(None),
        ).order_by(WishlistItem.created_at)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_wishlists(self, wishlist_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[WishlistItem]]:
        stmt = select(WishlistItem).where(
            WishlistItem.wishlist_id.in_(wishlist_ids),
            WishlistItem.deleted_at.is_(None),
        ).order_by(WishlistItem.created_at)
        result = await self.session.execute(stmt)
        items_by_wishlist: dict[uuid.UUID, list[WishlistItem]] = {}
        for item in result.scalars().all():
            items_by_wishlist.setdefault(item.wishlist_id, []).append(item)
        return items_by_wishlist

    async def update(self, item_id: uuid.UUID, **kwargs) -> WishlistItem | None:
        kwargs["updated_at"] = datetime.now(timezone.utc)
        stmt = (
            update(WishlistItem)
            .where(WishlistItem.id == item_id, WishlistItem.deleted_at.is_(None))
            .values(**kwargs)
            .returning(WishlistItem)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def soft_delete(self, item_id: uuid.UUID) -> None:
        stmt = (
            update(WishlistItem)
            .where(WishlistItem.id == item_id, WishlistItem.deleted_at.is_(None))
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()
