import logging
import uuid
from datetime import datetime, timezone
import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from event_service.models import Event, EventParticipant, EventStatus
from event_service.config import settings

logger = logging.getLogger(__name__)


async def _verify_user_exists(user_id: uuid.UUID) -> bool:
    """Check if user exists via User Service HTTP call."""
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{settings.USER_SERVICE_URL}/api/users/{user_id}",
                timeout=5.0,
            )
            return resp.status_code == 200
    except Exception as e:
        logger.warning(f"User service unreachable: {e}. Assuming user exists.")
        return True  # fail-open: if service down, allow operation


class EventRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, creator_id, title, description, min_price, max_price, start_date, end_date, registr_deadline):
        event = Event(creator_id=creator_id, title=title, description=description,
                      min_price=min_price, max_price=max_price, start_date=start_date,
                      end_date=end_date, registr_deadline=registr_deadline)
        self.session.add(event)
        await self.session.flush()
        return event

    async def get_by_id(self, event_id):
        stmt = select(Event).where(Event.id == event_id, Event.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_status(self, status):
        stmt = select(Event).where(Event.status == status, Event.deleted_at.is_(None)).order_by(Event.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_active(self):
        stmt = select(Event).where(Event.status.in_([EventStatus.CREATED, EventStatus.ACTIVE]), Event.deleted_at.is_(None)).order_by(Event.start_date.asc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_past(self):
        stmt = select(Event).where(Event.status.in_([EventStatus.COMPLETED, EventStatus.ARCHIVED]), Event.deleted_at.is_(None)).order_by(Event.end_date.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, event_id, **kwargs):
        kwargs["updated_at"] = datetime.now(timezone.utc)
        stmt = update(Event).where(Event.id == event_id, Event.deleted_at.is_(None)).values(**kwargs).returning(Event)
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def soft_delete(self, event_id):
        stmt = update(Event).where(Event.id == event_id, Event.deleted_at.is_(None)).values(deleted_at=datetime.now(timezone.utc))
        await self.session.execute(stmt)
        await self.session.flush()


class EventParticipantRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, event_id, santa_id, recipient_id=None, wishlist_id=None):
        if not await _verify_user_exists(santa_id):
            raise ValueError("User does not exist")
        p = EventParticipant(event_id=event_id, santa_id=santa_id, recipient_id=recipient_id, wishlist_id=wishlist_id)
        self.session.add(p)
        await self.session.flush()
        return p

    async def get_by_event(self, event_id):
        stmt = select(EventParticipant).where(EventParticipant.event_id == event_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_event_and_santa(self, event_id, santa_id):
        stmt = select(EventParticipant).where(EventParticipant.event_id == event_id, EventParticipant.santa_id == santa_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update(self, participant_id, **kwargs):
        stmt = update(EventParticipant).where(EventParticipant.id == participant_id).values(**kwargs).returning(EventParticipant)
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def delete(self, participant_id):
        stmt = EventParticipant.__table__.delete().where(EventParticipant.id == participant_id)
        await self.session.execute(stmt)
        await self.session.flush()
