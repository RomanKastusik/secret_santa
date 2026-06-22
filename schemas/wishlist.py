import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ItemCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    link: str | None = Field(None, max_length=500)
    description: str | None = None
    price: float | None = None


class ItemUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    link: str | None = Field(None, max_length=500)
    description: str | None = None
    price: float | None = None


class ItemResponse(BaseModel):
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


class WishlistCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    main: bool = False


class WishlistUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    main: bool | None = None


class WishlistResponse(BaseModel):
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
