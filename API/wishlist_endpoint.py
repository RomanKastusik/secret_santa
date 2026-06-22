import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_wishlists_db
from models.user import User
from schemas.wishlist import (
    WishlistCreate, WishlistUpdate, WishlistResponse,
    ItemCreate, ItemUpdate, ItemResponse,
)
from schemas.user import MessageResponse
from services.wishlist_service import WishlistService
from API.dependencies import get_current_user

router = APIRouter(prefix="/api/wishlists", tags=["wishlists"])


@router.post("", response_model=WishlistResponse, status_code=status.HTTP_201_CREATED)
async def create_wishlist(
    data: WishlistCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    service = WishlistService(db)
    try:
        return await service.create_wishlist(current_user.id, data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Конфликт данных")


@router.get("", response_model=list[WishlistResponse])
async def get_my_wishlists(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    service = WishlistService(db)
    return await service.get_my_wishlists(current_user.id)


@router.get("/{wishlist_id}", response_model=WishlistResponse)
async def get_wishlist(
    wishlist_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    service = WishlistService(db)
    try:
        return await service.get_wishlist(current_user.id, wishlist_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(e))


@router.patch("/{wishlist_id}", response_model=WishlistResponse)
async def update_wishlist(
    wishlist_id: uuid.UUID,
    data: WishlistUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    service = WishlistService(db)
    try:
        return await service.update_wishlist(current_user.id, wishlist_id, data)
    except ValueError as e:
        await db.rollback()
        if "не найден" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Конфликт данных")


@router.delete("/{wishlist_id}", response_model=MessageResponse)
async def delete_wishlist(
    wishlist_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    service = WishlistService(db)
    try:
        result = await service.delete_wishlist(current_user.id, wishlist_id)
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{wishlist_id}/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def add_item(
    wishlist_id: uuid.UUID,
    data: ItemCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    service = WishlistService(db)
    try:
        return await service.add_item(current_user.id, wishlist_id, data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Конфликт данных")


@router.patch("/{wishlist_id}/items/{item_id}", response_model=ItemResponse)
async def update_item(
    wishlist_id: uuid.UUID,
    item_id: uuid.UUID,
    data: ItemUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    service = WishlistService(db)
    try:
        return await service.update_item(current_user.id, wishlist_id, item_id, data)
    except ValueError as e:
        await db.rollback()
        if "не найден" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{wishlist_id}/items/{item_id}", response_model=MessageResponse)
async def delete_item(
    wishlist_id: uuid.UUID,
    item_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    service = WishlistService(db)
    try:
        result = await service.delete_item(current_user.id, wishlist_id, item_id)
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(e))
