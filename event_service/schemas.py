import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class EventCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    min_price: float | None = None
    max_price: float | None = None
    start_date: datetime
    end_date: datetime
    registr_deadline: datetime


class EventUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    registr_deadline: datetime | None = None


class EventResponse(BaseModel):
    id: uuid.UUID
    creator_id: uuid.UUID
    title: str
    description: str
    min_price: float | None
    max_price: float | None
    start_date: datetime
    end_date: datetime
    registr_deadline: datetime
    status: str
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    model_config = {"from_attributes": True}


class EventParticipantResponse(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    santa_id: uuid.UUID
    recipient_id: uuid.UUID | None
    wishlist_id: uuid.UUID | None
    gift_sent: bool
    model_config = {"from_attributes": True}


class JoinEventRequest(BaseModel):
    wishlist_id: uuid.UUID | None = None


class DrawResponse(BaseModel):
    message: str
    participants: list[EventParticipantResponse]


class MessageResponse(BaseModel):
    message: str
