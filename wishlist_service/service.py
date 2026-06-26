import logging
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from wishlist_service.models import Wishlist, WishlistItem
from wishlist_service.schemas import (
    WishlistCreate,
    WishlistUpdate,
    WishlistResponse,
    ItemCreate,
    ItemUpdate,
    ItemResponse,
)
from wishlist_service.repo import WishlistRepository, WishlistItemRepository

logger = logging.getLogger(__name__)


class WishlistService:
    """Business logic for wishlists and their items."""

    MAX_ITEMS_PER_WISHLIST = 100

    def __init__(self, session: AsyncSession):
        self.wishlist_repo = WishlistRepository(session)
        self.item_repo = WishlistItemRepository(session)

    # ── Wishlist CRUD ─────────────────────────────────────────────

    async def create_wishlist(
        self,
        user_id: uuid.UUID,
        data: WishlistCreate,
    ) -> WishlistResponse:
        """Create a new wishlist for the user."""
        if data.main:
            await self.wishlist_repo.clear_main(user_id)

        wishlist = await self.wishlist_repo.create(
            user_id=user_id,
            title=data.title,
            description=data.description,
            main=data.main,
        )
        await self.wishlist_repo.session.refresh(wishlist, ["items"])
        return WishlistResponse.model_validate(wishlist)

    async def get_my_wishlists(self, user_id: uuid.UUID) -> list[WishlistResponse]:
        """Get all wishlists for a user with their items."""
        wishlists = await self.wishlist_repo.get_by_user(user_id)
        if not wishlists:
            return []

        wishlist_ids = [w.id for w in wishlists]
        items_map = await self.item_repo.get_by_wishlists(wishlist_ids)

        result = []
        for wishlist in wishlists:
            resp = WishlistResponse.model_validate(wishlist)
            resp.items = [ItemResponse.model_validate(i) for i in items_map.get(wishlist.id, [])]
            result.append(resp)
        return result

    async def get_wishlist(
        self,
        user_id: uuid.UUID,
        wishlist_id: uuid.UUID,
    ) -> WishlistResponse:
        """Get a single wishlist by ID (must belong to the user)."""
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Wishlist not found")

        items = await self.item_repo.get_by_wishlist(wishlist_id)
        resp = WishlistResponse.model_validate(wishlist)
        resp.items = [ItemResponse.model_validate(i) for i in items]
        return resp

    async def update_wishlist(
        self,
        user_id: uuid.UUID,
        wishlist_id: uuid.UUID,
        data: WishlistUpdate,
    ) -> WishlistResponse:
        """Update a wishlist (only owner)."""
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Wishlist not found")

        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("No data provided for update")

        if update_data.get("main") is True:
            await self.wishlist_repo.clear_main(user_id)

        updated = await self.wishlist_repo.update(wishlist_id, **update_data)
        await self.wishlist_repo.session.refresh(updated, ["items"])
        return WishlistResponse.model_validate(updated)

    async def delete_wishlist(
        self,
        user_id: uuid.UUID,
        wishlist_id: uuid.UUID,
    ) -> dict:
        """Soft-delete a wishlist (only owner)."""
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Wishlist not found")

        await self.wishlist_repo.soft_delete(wishlist_id)
        return {"message": "Wishlist deleted"}

    # ── Item CRUD ─────────────────────────────────────────────────

    async def add_item(
        self,
        user_id: uuid.UUID,
        wishlist_id: uuid.UUID,
        data: ItemCreate,
    ) -> ItemResponse:
        """Add an item to a wishlist (only owner)."""
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Wishlist not found")

        existing_count = await self.item_repo.count_by_wishlist(wishlist_id)
        if existing_count >= self.MAX_ITEMS_PER_WISHLIST:
            raise ValueError(
                f"Maximum {self.MAX_ITEMS_PER_WISHLIST} items per wishlist"
            )

        item = await self.item_repo.create(
            wishlist_id=wishlist_id,
            title=data.title,
            link=data.link,
            description=data.description,
            price=data.price,
        )
        return ItemResponse.model_validate(item)

    async def update_item(
        self,
        user_id: uuid.UUID,
        wishlist_id: uuid.UUID,
        item_id: uuid.UUID,
        data: ItemUpdate,
    ) -> ItemResponse:
        """Update an item (only owner of the wishlist)."""
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Wishlist not found")

        item = await self.item_repo.get_by_id(item_id)
        if not item or item.wishlist_id != wishlist_id:
            raise ValueError("Item not found")

        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("No data provided for update")

        updated = await self.item_repo.update(item_id, **update_data)
        return ItemResponse.model_validate(updated)

    async def delete_item(
        self,
        user_id: uuid.UUID,
        wishlist_id: uuid.UUID,
        item_id: uuid.UUID,
    ) -> dict:
        """Soft-delete an item (only owner of the wishlist)."""
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Wishlist not found")

        item = await self.item_repo.get_by_id(item_id)
        if not item or item.wishlist_id != wishlist_id:
            raise ValueError("Item not found")

        await self.item_repo.soft_delete(item_id)
        return {"message": "Item deleted"}
