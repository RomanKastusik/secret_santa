import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_events_db, get_wishlists_db
from models.user import User
from schemas.event import (
    EventCreate, EventUpdate, EventResponse,
    EventParticipantResponse, JoinEventRequest, DrawResponse,
)
from schemas.user import MessageResponse
from services.event_service import EventService
from API.dependencies import get_current_user, require_organizer
from repositories.wishlist_repo import WishlistRepository

router = APIRouter(prefix="/api/events", tags=["events"])


@router.post("", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def create_event(
    data: EventCreate,
    current_user: User = Depends(require_organizer),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.create_event(current_user.id, data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Конфликт данных")


@router.get("/active", response_model=list[EventResponse])
async def get_active_events(db: AsyncSession = Depends(get_events_db)):
    service = EventService(db)
    return await service.get_active_events()


@router.get("/past", response_model=list[EventResponse])
async def get_past_events(db: AsyncSession = Depends(get_events_db)):
    service = EventService(db)
    return await service.get_past_events()


@router.get("/archived", response_model=list[EventResponse])
async def get_archived_events(db: AsyncSession = Depends(get_events_db)):
    service = EventService(db)
    return await service.get_archived_events()


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(event_id: uuid.UUID, db: AsyncSession = Depends(get_events_db)):
    service = EventService(db)
    try:
        return await service.get_event(event_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(e))


@router.patch("/{event_id}", response_model=EventResponse)
async def update_event(
    event_id: uuid.UUID,
    data: EventUpdate,
    current_user: User = Depends(require_organizer),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.update_event(current_user.id, event_id, data)
    except ValueError as e:
        await db.rollback()
        if "не найдено" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/start", response_model=EventResponse)
async def start_event(
    event_id: uuid.UUID,
    current_user: User = Depends(require_organizer),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.start_event(current_user.id, event_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/complete", response_model=EventResponse)
async def complete_event(
    event_id: uuid.UUID,
    current_user: User = Depends(require_organizer),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.complete_event(current_user.id, event_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/archive", response_model=EventResponse)
async def archive_event(
    event_id: uuid.UUID,
    current_user: User = Depends(require_organizer),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.archive_event(current_user.id, event_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/participants", response_model=EventParticipantResponse, status_code=status.HTTP_201_CREATED)
async def add_participant(
    event_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: User = Depends(require_organizer),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.add_participant(current_user.id, event_id, user_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Конфликт данных")


@router.post("/{event_id}/join", response_model=EventParticipantResponse, status_code=status.HTTP_201_CREATED)
async def join_event(
    event_id: uuid.UUID,
    data: JoinEventRequest,
    current_user: User = Depends(get_current_user),
    events_db: AsyncSession = Depends(get_events_db),
    wishlists_db: AsyncSession = Depends(get_wishlists_db),
):
    service = EventService(events_db)
    wishlist_repo = WishlistRepository(wishlists_db) if wishlists_db else None
    try:
        return await service.join_event(current_user.id, event_id, data, wishlist_repo=wishlist_repo)
    except ValueError as e:
        await events_db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await events_db.rollback()
        raise HTTPException(status_code=409, detail="Конфликт данных")


@router.delete("/{event_id}/leave", response_model=MessageResponse)
async def leave_event(
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        result = await service.leave_event(current_user.id, event_id)
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/draw", response_model=DrawResponse)
async def perform_draw(
    event_id: uuid.UUID,
    current_user: User = Depends(require_organizer),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.perform_draw(current_user.id, event_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{event_id}/participants", response_model=list[EventParticipantResponse])
async def get_event_participants(
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    participant = await service.participant_repo.get_by_event_and_santa(current_user.id, event_id)
    if not participant:
        raise HTTPException(status_code=403, detail="Вы не участвуете в этом мероприятии")
    return await service.get_event_participants(event_id)


@router.get("/{event_id}/my-participation", response_model=EventParticipantResponse)
async def get_my_participation(
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.get_my_participation(current_user.id, event_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(e))


@router.patch("/{event_id}/gift-sent", response_model=EventParticipantResponse)
async def mark_gift_sent(
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.mark_gift_sent(current_user.id, event_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{event_id}/gift-sent/cancel", response_model=EventParticipantResponse)
async def unmark_gift_sent(
    event_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_events_db),
):
    service = EventService(db)
    try:
        return await service.unmark_gift_sent(current_user.id, event_id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
