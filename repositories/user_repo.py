import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from models.user import User, UserRole


class UserRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self, username: str, phone: str, password_hash: bytes,
    ) -> User:
        user = User(
            username=username, phone=phone,
            password_hash=password_hash,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        stmt = select(User).where(
            User.id == user_id, User.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            await self.session.refresh(user, ["roles"])
        return user

    async def get_by_phone(self, phone: str) -> User | None:
        stmt = select(User).where(
            User.phone == phone, User.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            await self.session.refresh(user, ["roles"])
        return user

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(
            User.username == username, User.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            await self.session.refresh(user, ["roles"])
        return user

    async def assign_role(self, user_id: uuid.UUID, role_name: str, username: str) -> None:
        existing = await self.session.execute(
            select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.user_roles == role_name,
            )
        )
        if existing.scalar_one_or_none() is None:
            self.session.add(UserRole(id=uuid.uuid4(), user_id=user_id, user_roles=role_name, username=username))

    async def remove_role(self, user_id: uuid.UUID, role_name: str) -> None:
        stmt = UserRole.__table__.delete().where(
            UserRole.user_id == user_id,
            UserRole.user_roles == role_name,
        )
        await self.session.execute(stmt)

    async def get_user_roles(self, user_id: uuid.UUID) -> list[str]:
        stmt = select(UserRole.user_roles).where(
            UserRole.user_id == user_id,
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update(self, user_id: uuid.UUID, **kwargs) -> User | None:
        kwargs["updated_at"] = datetime.now(timezone.utc)
        stmt = (
            update(User)
            .where(User.id == user_id, User.deleted_at.is_(None))
            .values(**kwargs)
            .returning(User)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def soft_delete(self, user_id: uuid.UUID) -> None:
        stmt = (
            update(User)
            .where(User.id == user_id, User.deleted_at.is_(None))
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()
