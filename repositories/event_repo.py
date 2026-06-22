import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.event import Event, EventParticipant, EventStatus


class EventRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self, creator_id: uuid.UUID, title: str, description: str | None,
        min_price: float | None, max_price: float | None,
        start_date: datetime, end_date: datetime, registr_deadline: datetime,
    ) -> Event:
        event = Event(
            creator_id=creator_id, title=title, description=description,
            min_price=min_price, max_price=max_price,
            start_date=start_date, end_date=end_date,
            registr_deadline=registr_deadline,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def get_by_id(self, event_id: uuid.UUID) -> Event | None:
        stmt = select(Event).where(
            Event.id == event_id, Event.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_status(self, status: str) -> list[Event]:
        stmt = select(Event).where(
            Event.status == status, Event.deleted_at.is_(None),
        ).order_by(Event.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_active(self) -> list[Event]:
        stmt = select(Event).where(
            Event.status.in_([EventStatus.CREATED, EventStatus.ACTIVE]),
            Event.deleted_at.is_(None),
        ).order_by(Event.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_all_past(self) -> list[Event]:
        stmt = select(Event).where(
            Event.status.in_([EventStatus.COMPLETED, EventStatus.ARCHIVED]),
            Event.deleted_at.is_(None),
        ).order_by(Event.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, event_id: uuid.UUID, **kwargs) -> Event | None:
        kwargs["updated_at"] = datetime.now(timezone.utc)
        stmt = (
            update(Event)
            .where(Event.id == event_id, Event.deleted_at.is_(None))
            .values(**kwargs)
            .returning(Event)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def soft_delete(self, event_id: uuid.UUID) -> None:
        stmt = (
            update(Event)
            .where(Event.id == event_id, Event.deleted_at.is_(None))
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()


class EventParticipantRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self, event_id: uuid.UUID, santa_id: uuid.UUID,
        recipient_id: uuid.UUID | None = None,
        wishlist_id: uuid.UUID | None = None,
    ) -> EventParticipant:
        participant = EventParticipant(
            event_id=event_id, santa_id=santa_id,
            recipient_id=recipient_id, wishlist_id=wishlist_id,
        )
        self.session.add(participant)
        await self.session.flush()
        return participant

    async def get_by_event(self, event_id: uuid.UUID) -> list[EventParticipant]:
        stmt = select(EventParticipant).where(
            EventParticipant.event_id == event_id,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_event_and_santa(self, event_id: uuid.UUID, santa_id: uuid.UUID) -> EventParticipant | None:
        stmt = select(EventParticipant).where(
            EventParticipant.event_id == event_id,
            EventParticipant.santa_id == santa_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_participant_event_ids(self, santa_id: uuid.UUID) -> list[uuid.UUID]:
        stmt = select(EventParticipant.event_id).where(
            EventParticipant.santa_id == santa_id,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, participant_id: uuid.UUID, **kwargs) -> EventParticipant | None:
        stmt = (
            update(EventParticipant)
            .where(EventParticipant.id == participant_id)
            .values(**kwargs)
            .returning(EventParticipant)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def delete(self, participant_id: uuid.UUID) -> None:
        stmt = EventParticipant.__table__.delete().where(
            EventParticipant.id == participant_id,
        )
        await self.session.execute(stmt)
        await self.session.flush()
