import uuid
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from event_service.database import get_events_db
from event_service.schemas import (
    EventCreate, EventUpdate, EventResponse,
    EventParticipantResponse, JoinEventRequest, DrawResponse, MessageResponse,
)
from event_service.service import EventService
from event_service.dependencies import get_current_user, require_organizer

router = APIRouter(prefix="/api/events", tags=["events"])


@router.post("", response_model=EventResponse, status_code=201)
async def create_event(data: EventCreate, current_user=Depends(require_organizer), db: AsyncSession = Depends(get_events_db)):
    """Create event — only organizer or superadmin."""
    service = EventService(db)
    try:
        result = await service.create_event(current_user.id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/active", response_model=list[EventResponse])
async def get_active_events(db: AsyncSession = Depends(get_events_db)):
    return await EventService(db).get_active_events()


@router.get("/past", response_model=list[EventResponse])
async def get_past_events(db: AsyncSession = Depends(get_events_db)):
    return await EventService(db).get_past_events()


@router.get("/archived", response_model=list[EventResponse])
async def get_archived_events(db: AsyncSession = Depends(get_events_db)):
    return await EventService(db).get_archived_events()


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(event_id: uuid.UUID, db: AsyncSession = Depends(get_events_db)):
    try:
        return await EventService(db).get_event(event_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.patch("/{event_id}", response_model=EventResponse)
async def update_event(event_id: uuid.UUID, data: EventUpdate, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).update_event(current_user.id, event_id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/start", response_model=EventResponse)
async def start_event(event_id: uuid.UUID, current_user=Depends(require_organizer), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).start_event(current_user.id, event_id)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/complete", response_model=EventResponse)
async def complete_event(event_id: uuid.UUID, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).complete_event(current_user.id, event_id)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/archive", response_model=EventResponse)
async def archive_event(event_id: uuid.UUID, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).archive_event(current_user.id, event_id)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/participants", response_model=EventParticipantResponse, status_code=201)
async def add_participant(event_id: uuid.UUID, user_id: uuid.UUID, current_user=Depends(require_organizer), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).add_participant(current_user.id, event_id, user_id)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/join", response_model=EventParticipantResponse, status_code=201)
async def join_event(event_id: uuid.UUID, data: JoinEventRequest, request: Request, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_events_db)):
    auth = request.headers.get("Authorization", "")
    user_access_token = auth.split(" ", 1)[1] if auth.startswith("Bearer ") else None
    try:
        result = await EventService(db).join_event(current_user.id, event_id, data, user_access_token=user_access_token)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{event_id}/leave", response_model=MessageResponse)
async def leave_event(event_id: uuid.UUID, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).leave_event(current_user.id, event_id)
        await db.commit()
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{event_id}/draw", response_model=DrawResponse)
async def perform_draw(event_id: uuid.UUID, current_user=Depends(require_organizer), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).perform_draw(current_user.id, event_id)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/{event_id}/participants", response_model=list[EventParticipantResponse])
async def get_participants(event_id: uuid.UUID, db: AsyncSession = Depends(get_events_db)):
    return await EventService(db).get_event_participants(event_id)


@router.get("/{event_id}/my-participation", response_model=EventParticipantResponse)
async def get_my(event_id: uuid.UUID, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_events_db)):
    try:
        return await EventService(db).get_my_participation(current_user.id, event_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.patch("/{event_id}/gift-sent", response_model=EventParticipantResponse)
async def mark_gift(event_id: uuid.UUID, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).mark_gift_sent(current_user.id, event_id)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{event_id}/gift-sent/cancel", response_model=EventParticipantResponse)
async def unmark_gift(event_id: uuid.UUID, current_user=Depends(get_current_user), db: AsyncSession = Depends(get_events_db)):
    try:
        result = await EventService(db).unmark_gift_sent(current_user.id, event_id)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
