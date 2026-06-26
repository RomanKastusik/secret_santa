import logging
import secrets
import uuid
from datetime import datetime, timezone
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from event_service.models import Event, EventParticipant, EventStatus
from event_service.repo import EventRepository, EventParticipantRepository
from event_service.schemas import (
    EventCreate, EventUpdate, EventResponse,
    EventParticipantResponse, JoinEventRequest, DrawResponse,
)
from event_service.config import settings
from shared.security import create_access_token

logger = logging.getLogger(__name__)


class EventService:
    def __init__(self, session: AsyncSession):
        self.event_repo = EventRepository(session)
        self.participant_repo = EventParticipantRepository(session)

    async def _verify_wishlist_ownership(self, wishlist_id, user_id, user_access_token: str | None = None):
        if not user_access_token:
            # No token provided — cannot verify
            return False
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{settings.WISHLIST_SERVICE_URL}/api/wishlists/{wishlist_id}",
                    headers={"Authorization": f"Bearer {user_access_token}"},
                    timeout=5.0,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return str(data.get("user_id")) == str(user_id)
                return False
        except Exception as e:
            logger.error(f"Wishlists error: {e}")
            return False

    async def create_event(self, creator_id, data):
        now = datetime.now(timezone.utc)
        if data.registr_deadline <= now:
            raise ValueError("Deadline must be future")
        if data.start_date <= data.registr_deadline:
            raise ValueError("Start must be after deadline")
        if data.end_date <= data.start_date:
            raise ValueError("End must be after start")
        if data.min_price is not None and data.max_price is not None and data.min_price > data.max_price:
            raise ValueError("min_price > max_price")
        event = await self.event_repo.create(
            creator_id=creator_id, title=data.title, description=data.description,
            min_price=data.min_price, max_price=data.max_price,
            start_date=data.start_date, end_date=data.end_date, registr_deadline=data.registr_deadline,
        )
        return EventResponse.model_validate(event)

    async def get_event(self, event_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Event not found")
        return EventResponse.model_validate(event)

    async def get_active_events(self):
        return [EventResponse.model_validate(e) for e in await self.event_repo.get_all_active()]

    async def get_past_events(self):
        return [EventResponse.model_validate(e) for e in await self.event_repo.get_all_past()]

    async def get_archived_events(self):
        return [EventResponse.model_validate(e) for e in await self.event_repo.get_by_status(EventStatus.ARCHIVED)]

    async def update_event(self, creator_id, event_id, data):
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Event not found")
        if event.creator_id != creator_id:
            raise ValueError("Only creator can edit")
        if event.status != EventStatus.CREATED:
            raise ValueError("Can only edit created")
        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("No data")
        # Cross-field date validation
        new_start = update_data.get("start_date", event.start_date)
        new_end = update_data.get("end_date", event.end_date)
        new_deadline = update_data.get("registr_deadline", event.registr_deadline)
        if new_end <= new_start:
            raise ValueError("end_date must be after start_date")
        if new_deadline > new_start:
            raise ValueError("registr_deadline must be before or equal to start_date")
        if data.min_price is not None and data.max_price is not None and data.min_price > data.max_price:
            raise ValueError("min_price cannot be greater than max_price")
        updated = await self.event_repo.update(event_id, **update_data)
        return EventResponse.model_validate(updated)

    async def start_event(self, creator_id, event_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Event not found")
        if event.creator_id != creator_id:
            raise ValueError("Only creator")
        if event.status != EventStatus.CREATED:
            raise ValueError("Must be created")
        parts = await self.participant_repo.get_by_event(event_id)
        if len(parts) < 2:
            raise ValueError("Min 2 participants")
        updated = await self.event_repo.update(event_id, status=EventStatus.ACTIVE)
        return EventResponse.model_validate(updated)

    async def complete_event(self, creator_id, event_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Event not found")
        if event.creator_id != creator_id:
            raise ValueError("Only creator")
        if event.status != EventStatus.ACTIVE:
            raise ValueError("Must be active")
        updated = await self.event_repo.update(event_id, status=EventStatus.COMPLETED)
        return EventResponse.model_validate(updated)

    async def archive_event(self, creator_id, event_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Event not found")
        if event.creator_id != creator_id:
            raise ValueError("Only creator")
        if event.status != EventStatus.COMPLETED:
            raise ValueError("Must be completed")
        updated = await self.event_repo.update(event_id, status=EventStatus.ARCHIVED)
        return EventResponse.model_validate(updated)

    async def add_participant(self, creator_id, event_id, user_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event or event.creator_id != creator_id or event.status != EventStatus.CREATED:
            raise ValueError("Cannot add")
        existing = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if existing:
            raise ValueError("Already participant")
        p = await self.participant_repo.create(event_id=event_id, santa_id=user_id)
        return EventParticipantResponse.model_validate(p)

    async def join_event(self, user_id, event_id, data, user_access_token: str | None = None):
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Event not found")
        if event.status != EventStatus.CREATED:
            raise ValueError("Must be created")
        if datetime.now(timezone.utc) > event.registr_deadline:
            raise ValueError("Deadline passed")
        existing = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if existing:
            raise ValueError("Already joined")
        if data.wishlist_id and not await self._verify_wishlist_ownership(data.wishlist_id, user_id, user_access_token):
            raise ValueError("Wishlist not owned")
        p = await self.participant_repo.create(event_id=event_id, santa_id=user_id, wishlist_id=data.wishlist_id)
        return EventParticipantResponse.model_validate(p)

    async def leave_event(self, user_id, event_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event or event.status != EventStatus.CREATED:
            raise ValueError("Cannot leave")
        p = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if not p:
            raise ValueError("Not participant")
        await self.participant_repo.delete(p.id)
        return {"message": "Left event"}

    async def perform_draw(self, creator_id, event_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event or event.creator_id != creator_id:
            raise ValueError("Only creator")
        if event.status not in (EventStatus.CREATED, EventStatus.ACTIVE):
            raise ValueError("Wrong status")
        now = datetime.now(timezone.utc)
        if now <= event.registr_deadline:
            raise ValueError("Draw only after registration deadline")
        parts = await self.participant_repo.get_by_event(event_id)
        if len(parts) < 2:
            raise ValueError("Min 2 participants")
        s_ids = [p.santa_id for p in parts]
        r_ids = s_ids.copy()
        rng = secrets.SystemRandom()
        for i in range(len(r_ids) - 1, 0, -1):
            j = rng.randint(0, i - 1)
            r_ids[i], r_ids[j] = r_ids[j], r_ids[i]
        for p, rid in zip(parts, r_ids):
            await self.participant_repo.update(p.id, recipient_id=rid)
        updated = await self.participant_repo.get_by_event(event_id)
        return DrawResponse(message="Draw done", participants=[EventParticipantResponse.model_validate(p) for p in updated])

    async def mark_gift_sent(self, user_id, event_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event or event.status != EventStatus.ACTIVE:
            raise ValueError("Must be active")
        p = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if not p or not p.recipient_id:
            raise ValueError("No draw yet")
        updated = await self.participant_repo.update(p.id, gift_sent=True)
        return EventParticipantResponse.model_validate(updated)

    async def unmark_gift_sent(self, user_id, event_id):
        event = await self.event_repo.get_by_id(event_id)
        if not event or event.status != EventStatus.ACTIVE:
            raise ValueError("Must be active")
        p = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if not p:
            raise ValueError("Not participant")
        updated = await self.participant_repo.update(p.id, gift_sent=False)
        return EventParticipantResponse.model_validate(updated)

    async def get_my_participation(self, user_id, event_id):
        p = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if not p:
            raise ValueError("Not participant")
        return EventParticipantResponse.model_validate(p)

    async def get_event_participants(self, event_id):
        parts = await self.participant_repo.get_by_event(event_id)
        return [EventParticipantResponse.model_validate(p) for p in parts]
