import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from wishlist_service.database import get_wishlists_db
from wishlist_service.schemas import (
    WishlistCreate,
    WishlistUpdate,
    WishlistResponse,
    ItemCreate,
    ItemUpdate,
    ItemResponse,
    MessageResponse,
)
from wishlist_service.service import WishlistService
from wishlist_service.dependencies import get_current_user

router = APIRouter(prefix="/api/wishlists", tags=["wishlists"])


# ── Exception Mapping ────────────────────────────────────────────

def _handle_service_error(error: ValueError) -> HTTPException:
    """Convert service ValueError to appropriate HTTPException."""
    message = str(error)

    if "not found" in message.lower():
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)

    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


# ── Wishlist CRUD ────────────────────────────────────────────────


@router.post("", response_model=WishlistResponse, status_code=status.HTTP_201_CREATED)
async def create_wishlist(
    data: WishlistCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    """Create a new wishlist."""
    service = WishlistService(db)
    try:
        result = await service.create_wishlist(current_user.id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise _handle_service_error(e)


@router.get("", response_model=list[WishlistResponse])
async def get_my_wishlists(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    """Get all wishlists for the current user."""
    service = WishlistService(db)
    return await service.get_my_wishlists(current_user.id)


@router.get("/{wishlist_id}", response_model=WishlistResponse)
async def get_wishlist(
    wishlist_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    """Get a single wishlist by ID."""
    service = WishlistService(db)
    try:
        return await service.get_wishlist(current_user.id, wishlist_id)
    except ValueError as e:
        raise _handle_service_error(e)


@router.patch("/{wishlist_id}", response_model=WishlistResponse)
async def update_wishlist(
    wishlist_id: uuid.UUID,
    data: WishlistUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    """Update a wishlist."""
    service = WishlistService(db)
    try:
        result = await service.update_wishlist(current_user.id, wishlist_id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise _handle_service_error(e)


@router.delete("/{wishlist_id}", response_model=MessageResponse)
async def delete_wishlist(
    wishlist_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    """Delete a wishlist."""
    service = WishlistService(db)
    try:
        result = await service.delete_wishlist(current_user.id, wishlist_id)
        await db.commit()
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise _handle_service_error(e)


# ── Item CRUD ────────────────────────────────────────────────────


@router.post(
    "/{wishlist_id}/items",
    response_model=ItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_item(
    wishlist_id: uuid.UUID,
    data: ItemCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    """Add an item to a wishlist."""
    service = WishlistService(db)
    try:
        result = await service.add_item(current_user.id, wishlist_id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise _handle_service_error(e)


@router.patch("/{wishlist_id}/items/{item_id}", response_model=ItemResponse)
async def update_item(
    wishlist_id: uuid.UUID,
    item_id: uuid.UUID,
    data: ItemUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    """Update an item."""
    service = WishlistService(db)
    try:
        result = await service.update_item(current_user.id, wishlist_id, item_id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise _handle_service_error(e)


@router.delete("/{wishlist_id}/items/{item_id}", response_model=MessageResponse)
async def delete_item(
    wishlist_id: uuid.UUID,
    item_id: uuid.UUID,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_wishlists_db),
):
    """Delete an item."""
    service = WishlistService(db)
    try:
        result = await service.delete_item(current_user.id, wishlist_id, item_id)
        await db.commit()
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise _handle_service_error(e)
