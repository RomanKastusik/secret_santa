import logging
import random
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from models.event import Event, EventParticipant, EventStatus
from repositories.event_repo import EventRepository, EventParticipantRepository
from schemas.event import (
    EventCreate, EventUpdate, EventResponse,
    EventParticipantResponse, JoinEventRequest, DrawResponse,
)

logger = logging.getLogger(__name__)


class EventService:
    def __init__(self, session: AsyncSession):
        self.event_repo = EventRepository(session)
        self.participant_repo = EventParticipantRepository(session)

    async def create_event(self, creator_id: uuid.UUID, data: EventCreate) -> EventResponse:
        now = datetime.now(timezone.utc)
        if data.registr_deadline <= now:
            raise ValueError("Дедлайн регистрации должен быть в будущем")
        if data.start_date <= data.registr_deadline:
            raise ValueError("Дата начала должна быть после дедлайна регистрации")
        if data.end_date <= data.start_date:
            raise ValueError("Дата окончания должна быть после даты начала")
        if data.min_price is not None and data.max_price is not None and data.min_price > data.max_price:
            raise ValueError("Минимальная цена не может быть больше максимальной")

        event = await self.event_repo.create(
            creator_id=creator_id, title=data.title, description=data.description,
            min_price=data.min_price, max_price=data.max_price,
            start_date=data.start_date, end_date=data.end_date,
            registr_deadline=data.registr_deadline,
        )
        logger.info(f"Мероприятие создано: {event.id} пользователем {creator_id}")
        return EventResponse.model_validate(event)

    async def get_event(self, event_id: uuid.UUID) -> EventResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        return EventResponse.model_validate(event)

    async def get_active_events(self) -> list[EventResponse]:
        events = await self.event_repo.get_all_active()
        return [EventResponse.model_validate(e) for e in events]

    async def get_past_events(self) -> list[EventResponse]:
        events = await self.event_repo.get_all_past()
        return [EventResponse.model_validate(e) for e in events]

    async def get_archived_events(self) -> list[EventResponse]:
        events = await self.event_repo.get_by_status(EventStatus.ARCHIVED)
        return [EventResponse.model_validate(e) for e in events]

    async def update_event(self, creator_id: uuid.UUID, event_id: uuid.UUID, data: EventUpdate) -> EventResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.creator_id != creator_id:
            raise ValueError("Только создатель может редактировать мероприятие")
        if event.status != EventStatus.CREATED:
            raise ValueError("Редактировать можно только мероприятие со статусом 'created'")

        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("Нет данных для обновления")

        updated = await self.event_repo.update(event_id, **update_data)
        logger.info(f"Мероприятие обновлено: {event_id}")
        return EventResponse.model_validate(updated)

    async def start_event(self, creator_id: uuid.UUID, event_id: uuid.UUID) -> EventResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.creator_id != creator_id:
            raise ValueError("Только создатель может начать мероприятие")
        if event.status != EventStatus.CREATED:
            raise ValueError("Мероприятие должно быть в статусе 'created'")

        participants = await self.participant_repo.get_by_event(event_id)
        if len(participants) < 2:
            raise ValueError("Для начала нужно минимум 2 участника")

        updated = await self.event_repo.update(event_id, status=EventStatus.ACTIVE)
        logger.info(f"Мероприятие начато: {event_id}")
        return EventResponse.model_validate(updated)

    async def complete_event(self, creator_id: uuid.UUID, event_id: uuid.UUID) -> EventResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.creator_id != creator_id:
            raise ValueError("Только создатель может завершить мероприятие")
        if event.status != EventStatus.ACTIVE:
            raise ValueError("Мероприятие должно быть в статусе 'active'")

        updated = await self.event_repo.update(event_id, status=EventStatus.COMPLETED)
        logger.info(f"Мероприятие завершено: {event_id}")
        return EventResponse.model_validate(updated)

    async def archive_event(self, creator_id: uuid.UUID, event_id: uuid.UUID) -> EventResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.creator_id != creator_id:
            raise ValueError("Только создатель может архивировать мероприятие")
        if event.status != EventStatus.COMPLETED:
            raise ValueError("Архивировать можно только завершённое мероприятие")

        updated = await self.event_repo.update(event_id, status=EventStatus.ARCHIVED)
        logger.info(f"Мероприятие архивировано: {event_id}")
        return EventResponse.model_validate(updated)

    async def add_participant(self, creator_id: uuid.UUID, event_id: uuid.UUID, user_id: uuid.UUID) -> EventParticipantResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.creator_id != creator_id:
            raise ValueError("Только создатель может добавлять участников")
        if event.status != EventStatus.CREATED:
            raise ValueError("Добавлять участников можно только до начала мероприятия")

        existing = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if existing:
            raise ValueError("Пользователь уже участвует в мероприятии")

        participant = await self.participant_repo.create(event_id=event_id, santa_id=user_id)
        logger.info(f"Участник {user_id} добавлен в мероприятие {event_id}")
        return EventParticipantResponse.model_validate(participant)

    async def join_event(self, user_id: uuid.UUID, event_id: uuid.UUID, data: JoinEventRequest, wishlist_repo=None) -> EventParticipantResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.status != EventStatus.CREATED:
            raise ValueError("Присоединиться можно только к мероприятию со статусом 'created'")

        now = datetime.now(timezone.utc)
        if now > event.registr_deadline:
            raise ValueError("Дедлайн регистрации истёк")

        existing = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if existing:
            raise ValueError("Вы уже участвуете в этом мероприятии")

        if data.wishlist_id is not None and wishlist_repo is not None:
            wishlist = await wishlist_repo.get_by_id(data.wishlist_id)
            if not wishlist or wishlist.user_id != user_id:
                raise ValueError("Вишлист не найден или не принадлежит вам")

        participant = await self.participant_repo.create(
            event_id=event_id, santa_id=user_id,
            wishlist_id=data.wishlist_id,
        )
        logger.info(f"Пользователь {user_id} присоединился к мероприятию {event_id}")
        return EventParticipantResponse.model_validate(participant)

    async def leave_event(self, user_id: uuid.UUID, event_id: uuid.UUID) -> dict:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.status != EventStatus.CREATED:
            raise ValueError("Покинуть можно только мероприятие со статусом 'created'")

        participant = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if not participant:
            raise ValueError("Вы не участвуете в этом мероприятии")

        await self.participant_repo.delete(participant.id)
        logger.info(f"Пользователь {user_id} покинул мероприятие {event_id}")
        return {"message": "Вы покинули мероприятие"}

    async def perform_draw(self, creator_id: uuid.UUID, event_id: uuid.UUID) -> DrawResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.creator_id != creator_id:
            raise ValueError("Только создатель может провести жеребьёвку")
        if event.status not in (EventStatus.CREATED, EventStatus.ACTIVE):
            raise ValueError("Жеребьёвка возможна только для мероприятий в статусе 'created' или 'active'")

        participants = await self.participant_repo.get_by_event(event_id)
        if len(participants) < 2:
            raise ValueError("Для жеребьёвки нужно минимум 2 участника")

        santa_ids = [p.santa_id for p in participants]
        recipient_ids = santa_ids.copy()

        for i in range(len(recipient_ids) - 1, 0, -1):
            j = random.randint(0, i - 1)
            recipient_ids[i], recipient_ids[j] = recipient_ids[j], recipient_ids[i]

        if any(s == r for s, r in zip(santa_ids, recipient_ids)):
            raise ValueError("Не удалось провести жеребьёвку")

        for participant, recipient_id in zip(participants, recipient_ids):
            await self.participant_repo.update(participant.id, recipient_id=recipient_id)

        updated_participants = await self.participant_repo.get_by_event(event_id)
        logger.info(f"Жеребьёвка проведена для мероприятия {event_id}")
        return DrawResponse(
            message="Жеребьёвка проведена",
            participants=[EventParticipantResponse.model_validate(p) for p in updated_participants],
        )

    async def mark_gift_sent(self, user_id: uuid.UUID, event_id: uuid.UUID) -> EventParticipantResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.status != EventStatus.ACTIVE:
            raise ValueError("Отметить отправку можно только для активного мероприятия")

        participant = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if not participant:
            raise ValueError("Вы не участвуете в этом мероприятии")
        if not participant.recipient_id:
            raise ValueError("Жеребьёвка ещё не проведена")

        updated = await self.participant_repo.update(participant.id, gift_sent=True)
        logger.info(f"Подарок отмечен как отправленный: пользователь {user_id}, мероприятие {event_id}")
        return EventParticipantResponse.model_validate(updated)

    async def unmark_gift_sent(self, user_id: uuid.UUID, event_id: uuid.UUID) -> EventParticipantResponse:
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise ValueError("Мероприятие не найдено")
        if event.status != EventStatus.ACTIVE:
            raise ValueError("Отменить отправку можно только для активного мероприятия")

        participant = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if not participant:
            raise ValueError("Вы не участвуете в этом мероприятии")

        updated = await self.participant_repo.update(participant.id, gift_sent=False)
        logger.info(f"Отправка подарка отменена: пользователь {user_id}, мероприятие {event_id}")
        return EventParticipantResponse.model_validate(updated)

    async def get_my_participation(self, user_id: uuid.UUID, event_id: uuid.UUID) -> EventParticipantResponse:
        participant = await self.participant_repo.get_by_event_and_santa(event_id, user_id)
        if not participant:
            raise ValueError("Вы не участвуете в этом мероприятии")
        return EventParticipantResponse.model_validate(participant)

    async def get_event_participants(self, event_id: uuid.UUID) -> list[EventParticipantResponse]:
        participants = await self.participant_repo.get_by_event(event_id)
        return [EventParticipantResponse.model_validate(p) for p in participants]
