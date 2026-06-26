import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from user_service.models import User, UserRole


class UserRepository:
    """Database operations for users table."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        username: str,
        phone: str,
        password_hash: bytes,
    ) -> User:
        """Create a new user."""
        user = User(
            username=username,
            phone=phone,
            password_hash=password_hash,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Get user by ID (excluding soft-deleted)."""
        stmt = select(User).where(
            User.id == user_id,
            User.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            await self.session.refresh(user, ["roles"])
        return user

    async def get_by_phone(self, phone: str) -> User | None:
        """Get user by phone (excluding soft-deleted)."""
        stmt = select(User).where(
            User.phone == phone,
            User.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            await self.session.refresh(user, ["roles"])
        return user

    async def get_by_username(self, username: str) -> User | None:
        """Get user by username (excluding soft-deleted)."""
        stmt = select(User).where(
            User.username == username,
            User.deleted_at.is_(None),
        )
        result = await self.session.execute(stmt)
        user = result.scalar_one_or_none()
        if user:
            await self.session.refresh(user, ["roles"])
        return user

    async def assign_role(self, user_id: uuid.UUID, role_name: str) -> None:
        """Assign a role to a user (idempotent — skips if already exists)."""
        existing = await self.session.execute(
            select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.user_roles == role_name,
            )
        )
        if existing.scalar_one_or_none() is None:
            user = await self.get_by_id(user_id)
            self.session.add(UserRole(
                id=uuid.uuid4(),
                user_id=user_id,
                user_roles=role_name,
                username=user.username if user else str(user_id),
            ))

    async def remove_role(self, user_id: uuid.UUID, role_name: str) -> None:
        """Remove a role from a user."""
        stmt = UserRole.__table__.delete().where(
            UserRole.user_id == user_id,
            UserRole.user_roles == role_name,
        )
        await self.session.execute(stmt)

    async def update(self, user_id: uuid.UUID, **kwargs) -> User | None:
        """Update user fields (excluding soft-deleted)."""
        kwargs["updated_at"] = datetime.now(timezone.utc)
        stmt = (
            update(User)
            .where(
                User.id == user_id,
                User.deleted_at.is_(None),
            )
            .values(**kwargs)
            .returning(User)
        )
        result = await self.session.execute(stmt)
        await self.session.flush()
        return result.scalar_one_or_none()

    async def soft_delete(self, user_id: uuid.UUID) -> None:
        """Soft-delete a user."""
        stmt = (
            update(User)
            .where(
                User.id == user_id,
                User.deleted_at.is_(None),
            )
            .values(deleted_at=datetime.now(timezone.utc))
        )
        await self.session.execute(stmt)
        await self.session.flush()
