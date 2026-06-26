import uuid
from datetime import datetime
from pydantic import BaseModel, Field


# ── Request Schemas ──────────────────────────────────────────────


class ItemCreate(BaseModel):
    """Schema for adding a wishlist item."""

    title: str = Field(..., min_length=1, max_length=200, description="Item title")
    link: str | None = Field(None, max_length=500, description="Item link URL")
    description: str | None = None
    price: float | None = Field(None, ge=0, description="Item price (must be >= 0)")


class ItemUpdate(BaseModel):
    """Schema for updating a wishlist item (all fields optional)."""

    title: str | None = Field(None, min_length=1, max_length=200)
    link: str | None = Field(None, max_length=500)
    description: str | None = None
    price: float | None = Field(None, ge=0)


class WishlistCreate(BaseModel):
    """Schema for creating a wishlist."""

    title: str = Field(..., min_length=1, max_length=200, description="Wishlist title")
    description: str | None = None
    main: bool = False


class WishlistUpdate(BaseModel):
    """Schema for updating a wishlist (all fields optional)."""

    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    main: bool | None = None


# ── Response Schemas ───────────────────────────────────────────


class ItemResponse(BaseModel):
    """Item data returned to the client."""

    id: uuid.UUID
    wishlist_id: uuid.UUID
    title: str
    link: str | None
    description: str | None
    price: float | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None

    model_config = {"from_attributes": True}


class WishlistResponse(BaseModel):
    """Wishlist data returned to the client."""

    id: uuid.UUID
    user_id: uuid.UUID
    title: str
    description: str | None
    main: bool
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    items: list[ItemResponse] = []

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    """Generic message response."""

    message: str
