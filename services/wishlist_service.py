import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from models.wishlist import Wishlist
from repositories.wishlist_repo import WishlistRepository, WishlistItemRepository
from schemas.wishlist import (
    WishlistCreate, WishlistUpdate, WishlistResponse,
    ItemCreate, ItemUpdate, ItemResponse,
)

logger = logging.getLogger(__name__)


class WishlistService:
    def __init__(self, session: AsyncSession):
        self.wishlist_repo = WishlistRepository(session)
        self.item_repo = WishlistItemRepository(session)

    async def create_wishlist(self, user_id: uuid.UUID, data: WishlistCreate) -> WishlistResponse:
        if data.main:
            await self.wishlist_repo.clear_main(user_id)

        wishlist = await self.wishlist_repo.create(
            user_id=user_id, title=data.title,
            description=data.description, main=data.main,
        )
        logger.info(f"Вишлист создан: {wishlist.id} для user_id={user_id}")
        return WishlistResponse.model_validate(wishlist)

    async def get_my_wishlists(self, user_id: uuid.UUID) -> list[WishlistResponse]:
        wishlists = await self.wishlist_repo.get_by_user(user_id)
        if not wishlists:
            return []

        wishlist_ids = [w.id for w in wishlists]
        items_by_wishlist = await self.item_repo.get_by_wishlists(wishlist_ids)

        result = []
        for w in wishlists:
            resp = WishlistResponse.model_validate(w)
            resp.items = [ItemResponse.model_validate(i) for i in items_by_wishlist.get(w.id, [])]
            result.append(resp)
        return result

    async def get_wishlist(self, user_id: uuid.UUID, wishlist_id: uuid.UUID) -> WishlistResponse:
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Вишлист не найден")

        items = await self.item_repo.get_by_wishlist(wishlist_id)
        resp = WishlistResponse.model_validate(wishlist)
        resp.items = [ItemResponse.model_validate(i) for i in items]
        return resp

    async def update_wishlist(self, user_id: uuid.UUID, wishlist_id: uuid.UUID, data: WishlistUpdate) -> WishlistResponse:
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Вишлист не найден")

        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("Нет данных для обновления")

        if update_data.get("main") is True:
            await self.wishlist_repo.clear_main(user_id)

        updated = await self.wishlist_repo.update(wishlist_id, **update_data)
        logger.info(f"Вишлист обновлён: {wishlist_id}")
        return WishlistResponse.model_validate(updated)

    async def delete_wishlist(self, user_id: uuid.UUID, wishlist_id: uuid.UUID) -> dict:
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Вишлист не найден")

        await self.wishlist_repo.soft_delete(wishlist_id)
        logger.info(f"Вишлист удалён: {wishlist_id}")
        return {"message": "Вишлист удалён"}

    async def add_item(self, user_id: uuid.UUID, wishlist_id: uuid.UUID, data: ItemCreate) -> ItemResponse:
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Вишлист не найден")

        item = await self.item_repo.create(
            wishlist_id=wishlist_id, title=data.title,
            link=data.link, description=data.description, price=data.price,
        )
        logger.info(f"Item добавлен: {item.id} в вишлист {wishlist_id}")
        return ItemResponse.model_validate(item)

    async def update_item(self, user_id: uuid.UUID, wishlist_id: uuid.UUID, item_id: uuid.UUID, data: ItemUpdate) -> ItemResponse:
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Вишлист не найден")

        item = await self.item_repo.get_by_id(item_id)
        if not item or item.wishlist_id != wishlist_id:
            raise ValueError("Item не найден")

        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("Нет данных для обновления")

        updated = await self.item_repo.update(item_id, **update_data)
        logger.info(f"Item обновлён: {item_id}")
        return ItemResponse.model_validate(updated)

    async def delete_item(self, user_id: uuid.UUID, wishlist_id: uuid.UUID, item_id: uuid.UUID) -> dict:
        wishlist = await self.wishlist_repo.get_by_id(wishlist_id)
        if not wishlist or wishlist.user_id != user_id:
            raise ValueError("Вишлист не найден")

        item = await self.item_repo.get_by_id(item_id)
        if not item or item.wishlist_id != wishlist_id:
            raise ValueError("Item не найден")

        await self.item_repo.soft_delete(item_id)
        logger.info(f"Item удалён: {item_id}")
        return {"message": "Item удалён"}
