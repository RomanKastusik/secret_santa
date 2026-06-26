import logging
import secrets
import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from user_service.models import User, UserRole, ALL_ROLES
from user_service.schemas import (
    RegisterRequest,
    LoginRequest,
    VerifyOtpRequest,
    RefreshRequest,
    EditProfileRequest,
    ChangePasswordRequest,
    ChangePhoneRequest,
    UserResponse,
    TokenResponse,
    MessageResponse,
    RoleRequest,
)
from shared.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_access_token,
)
from user_service.cache import RedisRepository
from user_service.config import settings
from user_service.repo import UserRepository

logger = logging.getLogger(__name__)


class UserService:
    """Business logic for user management."""

    MIN_PASSWORD_LENGTH = 6

    def __init__(self, session: AsyncSession, redis_repo: RedisRepository | None = None):
        self.user_repo = UserRepository(session)
        self.redis_repo = redis_repo or RedisRepository()

    # ── Registration (2-step) ────────────────────────────────────

    async def register(self, data: RegisterRequest) -> dict:
        """Step 1: Create user + send OTP. User must verify OTP to get tokens."""
        phone_exists = await self.user_repo.get_by_phone(data.phone)
        if phone_exists:
            raise ValueError("Пользователь с таким телефоном уже существует")

        username = data.username or f"user_{data.phone[-4:]}"
        username_exists = await self.user_repo.get_by_username(username)
        if username_exists:
            raise ValueError("Username уже занят")

        user = await self.user_repo.create(
            username=username,
            phone=data.phone,
            password_hash=hash_password(data.password),
        )
        await self.user_repo.assign_role(user.id, "USER")
        await self.user_repo.session.refresh(user, ["roles"])

        # Generate OTP and store in Redis
        otp = self._generate_otp()
        await self.redis_repo.set_otp(data.phone, otp)

        # Log OTP (for development/testing only)
        logger.info(
            "OTP generated for phone %s... | code: %s",
            data.phone[-4:],
            otp,
        )

        return {
            "message": "OTP отправлен. Подтвердите код для активации.",
            "phone": data.phone[-4:],
        }

    async def verify_otp(self, data: VerifyOtpRequest) -> TokenResponse:
        """Step 2: Verify OTP code -> issue access + refresh tokens."""
        stored_otp = await self.redis_repo.get_otp(data.phone)
        if stored_otp is None:
            raise ValueError("OTP код истёк или не запрашивался")

        is_valid = (data.otp_code == stored_otp) or (
            settings.OTP_CHEAT_CODE is not None
            and data.otp_code == settings.OTP_CHEAT_CODE
        )
        if not is_valid:
            logger.warning("Failed OTP attempt for phone %s...", data.phone[-4:])
            raise ValueError("Неверный OTP код")

        await self.redis_repo.delete_otp(data.phone)

        # Get user by phone to issue tokens
        user = await self.user_repo.get_by_phone(data.phone)
        if not user:
            raise ValueError("Пользователь не найден")

        await self.user_repo.session.refresh(user, ["roles"])

        access_token = self._create_access_token(user.id, [r.user_roles for r in user.roles])
        refresh_token = self._create_refresh_token(user.id)
        logger.info("OTP verified for phone %s... | user activated", data.phone[-4:])
        return TokenResponse(access_token=access_token, refresh_token=refresh_token)

    async def resend_otp(self, phone: str) -> dict:
        """Generate and send new OTP (e.g. user lost first one)."""
        user = await self.user_repo.get_by_phone(phone)
        if not user:
            raise ValueError("Пользователь не найден")

        otp = self._generate_otp()
        await self.redis_repo.set_otp(phone, otp)
        logger.info("OTP re-generated for phone %s... | code: %s", phone[-4:], otp)
        return {"message": "OTP отправлен повторно"}

    # ── Authentication ───────────────────────────────────────────

    async def login(self, data: LoginRequest) -> TokenResponse:
        """Authenticate user with phone and password."""
        user = await self.user_repo.get_by_phone(data.phone)
        if not user:
            raise ValueError("Пользователь не найден")
        if not verify_password(data.password, user.password_hash):
            raise ValueError("Неверный пароль")
        return TokenResponse(
            access_token=self._create_access_token(user.id, [r.user_roles for r in user.roles]),
            refresh_token=self._create_refresh_token(user.id),
        )

    async def refresh(self, data: RefreshRequest) -> TokenResponse:
        """Refresh access token using refresh token."""
        payload = decode_access_token(data.refresh_token)
        if payload.get("type") != "refresh":
            raise ValueError("Неверный тип токена")

        # Check if refresh token is blacklisted
        rjti = payload.get("jti")
        if rjti and await self.redis_repo.is_token_blacklisted(rjti):
            raise ValueError("Токен отозван")

        user = await self.user_repo.get_by_id(uuid.UUID(payload["sub"]))
        if not user:
            raise ValueError("Пользователь не найден")

        # Blacklist old refresh token to prevent reuse
        if rjti:
            await self.redis_repo.blacklist_token(
                rjti, timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
            )

        return TokenResponse(
            access_token=self._create_access_token(user.id, [r.user_roles for r in user.roles]),
            refresh_token=self._create_refresh_token(user.id),
        )

    async def logout(
        self,
        access_jti: str,
        refresh_token: str,
        access_exp: datetime,
    ) -> dict:
        """Logout: blacklist both access and refresh tokens."""
        now = datetime.now(timezone.utc)
        ttl = max(0, (access_exp - now).total_seconds())
        await self.redis_repo.blacklist_token(access_jti, timedelta(seconds=ttl))

        try:
            refresh_payload = decode_access_token(refresh_token)
            if refresh_payload.get("type") == "refresh":
                rjti = refresh_payload.get("jti")
                if rjti:
                    await self.redis_repo.blacklist_token(
                        rjti, timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
                    )
        except Exception:
            pass

        return {"message": "Выход выполнен"}

    # ── Profile ──────────────────────────────────────────────────

    async def get_profile(self, user_id: uuid.UUID) -> UserResponse:
        """Get user profile by ID."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")
        return UserResponse.from_user(user)

    async def edit_profile(
        self,
        user_id: uuid.UUID,
        data: EditProfileRequest,
    ) -> UserResponse:
        """Update user profile fields."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")

        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("Нет данных для обновления")

        if "username" in update_data:
            exists = await self.user_repo.get_by_username(update_data["username"])
            if exists and exists.id != user_id:
                raise ValueError("Username уже занят")

        await self.user_repo.update(user_id, **update_data)
        updated = await self.user_repo.get_by_id(user_id)
        return UserResponse.from_user(updated)

    async def change_password(
        self,
        user_id: uuid.UUID,
        data: ChangePasswordRequest,
    ) -> dict:
        """Change password after OTP verification."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")
        if not verify_password(data.old_password, user.password_hash):
            raise ValueError("Неверный старый пароль")

        stored_otp = await self.redis_repo.get_otp(user.phone)
        if not stored_otp:
            raise ValueError("OTP код не запрашивался")

        is_valid = (data.otp_code == stored_otp) or (
            settings.OTP_CHEAT_CODE is not None
            and data.otp_code == settings.OTP_CHEAT_CODE
        )
        if not is_valid:
            raise ValueError("Неверный OTP код")

        await self.redis_repo.delete_otp(user.phone)
        await self.user_repo.update(user_id, password_hash=hash_password(data.new_password))
        return {"message": "Пароль обновлён"}

    async def change_phone(
        self,
        user_id: uuid.UUID,
        data: ChangePhoneRequest,
    ) -> dict:
        """Change phone number after OTP verification on old phone."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")
        if not verify_password(data.password, user.password_hash):
            raise ValueError("Неверный пароль")

        # Verify OTP on old phone
        stored_otp = await self.redis_repo.get_otp(user.phone)
        if not stored_otp:
            raise ValueError("OTP код не запрашивался")
        is_valid = (data.otp_code == stored_otp) or (
            settings.OTP_CHEAT_CODE is not None
            and data.otp_code == settings.OTP_CHEAT_CODE
        )
        if not is_valid:
            raise ValueError("Неверный OTP код")

        await self.redis_repo.delete_otp(user.phone)

        # Check new phone is not taken
        existing = await self.user_repo.get_by_phone(data.new_phone)
        if existing:
            raise ValueError("Телефон уже используется")

        await self.user_repo.update(user_id, phone=data.new_phone)
        return {"message": "Телефон обновлён"}

    # ── Roles ────────────────────────────────────────────────────

    async def add_role(self, user_id: uuid.UUID, role_name: str) -> dict:
        """Add a role to a user."""
        if role_name not in ALL_ROLES:
            raise ValueError(f"Неизвестная роль: {role_name}")
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")
        await self.user_repo.assign_role(user_id, role_name)
        return {"message": f"Роль {role_name} добавлена"}

    async def remove_role(self, user_id: uuid.UUID, role_name: str) -> dict:
        """Remove a role from a user."""
        if role_name not in ALL_ROLES:
            raise ValueError(f"Неизвестная роль: {role_name}")
        await self.user_repo.remove_role(user_id, role_name)
        return {"message": f"Роль {role_name} удалена"}

    # ── OTP (helper for sensitive actions) ────────────────────────

    async def request_otp_for_action(self, user_id: uuid.UUID) -> dict:
        """Request OTP for sensitive actions (change password, change phone)."""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")

        otp = self._generate_otp()
        await self.redis_repo.set_otp(user.phone, otp)
        logger.info(
            "OTP for action generated for phone %s... | code: %s",
            user.phone[-4:],
            otp,
        )
        return {"message": "OTP отправлен для подтверждения действия"}

    # ── Private Helpers ──────────────────────────────────────────

    @staticmethod
    def _generate_otp() -> str:
        """Generate a 6-digit OTP code."""
        return str(secrets.randbelow(900000) + 100000)

    @staticmethod
    def _create_access_token(user_id: uuid.UUID, roles: list[str] | None = None) -> str:
        payload = {
            "sub": str(user_id),
            "type": "access",
            "jti": str(uuid.uuid4()),
        }
        if roles:
            payload["roles"] = roles
        return create_access_token(payload)

    @staticmethod
    def _create_refresh_token(user_id: uuid.UUID) -> str:
        return create_refresh_token({
            "sub": str(user_id),
            "type": "refresh",
            "jti": str(uuid.uuid4()),
        })
