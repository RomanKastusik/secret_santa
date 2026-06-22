import logging
import secrets
import uuid
from datetime import datetime, timezone, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.security import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, decode_access_token,
)
from repositories.redis_repo import RedisRepository
from repositories.user_repo import UserRepository
from schemas.user import (
    RegisterRequest, LoginRequest, VerifyOtpRequest, RefreshRequest,
    EditProfileRequest, ChangePasswordRequest, UserResponse, TokenResponse,
)

logger = logging.getLogger(__name__)

OTP_CHEAT_CODE = settings.OTP_CHEAT_CODE

DEFAULT_ROLE = "USER"

ALL_ROLES = {"SUPERADMIN", "ORGANIZER", "USER", "SANTA", "DEVELOPER"}


class UserService:
    def __init__(self, session: AsyncSession):
        self.user_repo = UserRepository(session)
        self.redis_repo = RedisRepository()
        self.session = session

    async def _assign_default_role(self, user_id: uuid.UUID) -> None:
        user = await self.user_repo.get_by_id(user_id)
        await self.user_repo.assign_role(user_id, DEFAULT_ROLE, user.username if user else str(user_id))
        await self.user_repo.session.flush()

    async def _generate_unique_username(self, phone: str, desired: str | None = None) -> str:
        if desired:
            existing = await self.user_repo.get_by_username(desired)
            if not existing:
                return desired

        base = f"user_{phone[-4:]}"
        candidate = base
        counter = 1
        counter_max = 100
        while counter <= counter_max:
            existing = await self.user_repo.get_by_username(candidate)
            if not existing:
                return candidate
            candidate = f"{base}_{counter}"
            counter += 1
        return f"{base}_{uuid.uuid4().hex[:8]}"

    async def register(self, data: RegisterRequest) -> TokenResponse:
        existing = await self.user_repo.get_by_phone(data.phone)
        if existing:
            raise ValueError("Пользователь с этим телефоном уже существует")

        username = await self._generate_unique_username(data.phone, data.username)
        password_hash = hash_password(data.password)

        user = await self.user_repo.create(
            username=username, phone=data.phone,
            password_hash=password_hash,
        )

        await self._assign_default_role(user.id)

        try:
            otp = self._generate_otp()
            await self.redis_repo.set_otp(data.phone, otp)
            logger.info(f"OTP отправлен для {data.phone[:4]}***")
        except Exception:
            await self.session.rollback()
            raise

        access_token = self._create_access_token(user.id)
        refresh_token = self._create_refresh_token(user.id)
        await self.redis_repo.set_refresh_token(str(user.id), refresh_token)

        await self.session.commit()

        logger.info(f"Регистрация: {user.username} ({user.phone[:4]}***)")
        return TokenResponse(access_token=access_token, refresh_token=refresh_token)

    async def verify_otp(self, data: VerifyOtpRequest) -> dict:
        stored_otp = await self.redis_repo.get_otp(data.phone)
        if stored_otp is None:
            raise ValueError("OTP код истёк или не запрашивался")

        valid = (data.otp_code == stored_otp) or (
            OTP_CHEAT_CODE is not None and data.otp_code == OTP_CHEAT_CODE
        )
        if not valid:
            raise ValueError("Неверный OTP код")

        await self.redis_repo.delete_otp(data.phone)
        logger.info(f"OTP подтверждён для {data.phone[:4]}***")
        return {"message": "Телефон подтверждён"}

    async def login(self, data: LoginRequest) -> TokenResponse:
        user = await self.user_repo.get_by_phone(data.phone)
        if not user:
            raise ValueError("Неверный телефон или пароль")
        if not verify_password(data.password, user.password_hash):
            raise ValueError("Неверный телефон или пароль")

        access_token = self._create_access_token(user.id)
        refresh_token = self._create_refresh_token(user.id)
        await self.redis_repo.set_refresh_token(str(user.id), refresh_token)

        logger.info(f"Логин: {user.username}")
        return TokenResponse(access_token=access_token, refresh_token=refresh_token)

    async def refresh(self, data: RefreshRequest) -> TokenResponse:
        payload = decode_access_token(data.refresh_token)
        user_id = payload.get("sub")
        token_type = payload.get("type")

        if token_type != "refresh":
            raise ValueError("Неверный тип токена")

        stored = await self.redis_repo.get_refresh_token(user_id)
        if stored != data.refresh_token:
            raise ValueError("Refresh token отозван")

        user = await self.user_repo.get_by_id(uuid.UUID(user_id))
        if not user:
            raise ValueError("Пользователь не найден")

        await self.redis_repo.delete_refresh_token(user_id)
        access_token = self._create_access_token(user.id)
        refresh_token = self._create_refresh_token(user.id)
        await self.redis_repo.set_refresh_token(str(user.id), refresh_token)

        return TokenResponse(access_token=access_token, refresh_token=refresh_token)

    async def logout(self, access_jti: str, refresh_token: str, access_exp: datetime) -> dict:
        now = datetime.now(timezone.utc)
        remaining = (access_exp - now).total_seconds()
        if remaining > 0:
            await self.redis_repo.blacklist_token(access_jti, timedelta(seconds=remaining))

        try:
            payload = decode_access_token(refresh_token)
            user_id = payload.get("sub")
            if user_id:
                await self.redis_repo.delete_refresh_token(user_id)
        except Exception:
            logger.warning("Refresh token невалиден при логауте")

        logger.info("Логаут выполнен")
        return {"message": "Выход выполнен"}

    async def get_profile(self, user_id: uuid.UUID) -> UserResponse:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")
        return UserResponse.from_user(user)

    async def edit_profile(self, user_id: uuid.UUID, data: EditProfileRequest) -> UserResponse:
        update_data = data.model_dump(exclude_unset=True)
        if not update_data:
            raise ValueError("Нет данных для обновления")

        if "username" in update_data:
            existing = await self.user_repo.get_by_username(update_data["username"])
            if existing and existing.id != user_id:
                raise ValueError("Username уже занят")

        user = await self.user_repo.update(user_id, **update_data)
        if not user:
            raise ValueError("Пользователь не найден")
        return UserResponse.from_user(user)

    async def change_password(self, user_id: uuid.UUID, data: ChangePasswordRequest) -> dict:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise ValueError("Пользователь не найден")
        if not verify_password(data.old_password, user.password_hash):
            raise ValueError("Неверный старый пароль")

        stored_otp = await self.redis_repo.get_otp(user.phone)
        if stored_otp:
            valid = (data.otp_code == stored_otp) or (
                OTP_CHEAT_CODE is not None and data.otp_code == OTP_CHEAT_CODE
            )
            if not valid:
                raise ValueError("Неверный OTP код")
            await self.redis_repo.delete_otp(user.phone)

        new_hash = hash_password(data.new_password)
        await self.user_repo.update(user_id, password_hash=new_hash)
        logger.info(f"Пароль изменён: {user.username}")
        return {"message": "Пароль обновлён"}

    async def add_role(self, user_id: uuid.UUID, role_name: str) -> dict:
        if role_name not in ALL_ROLES:
            raise ValueError(f"Неизвестная роль: {role_name}. Доступные: {', '.join(sorted(ALL_ROLES))}")
        user = await self.user_repo.get_by_id(user_id)
        await self.user_repo.assign_role(user_id, role_name, user.username if user else str(user_id))
        await self.user_repo.session.flush()
        logger.info(f"Роль {role_name} добавлена для user_id={user_id}")
        return {"message": f"Роль {role_name} добавлена"}

    async def remove_role(self, user_id: uuid.UUID, role_name: str) -> dict:
        await self.user_repo.remove_role(user_id, role_name)
        await self.user_repo.session.flush()
        logger.info(f"Роль {role_name} удалена для user_id={user_id}")
        return {"message": f"Роль {role_name} удалена"}

    def _generate_otp(self) -> str:
        return str(secrets.randbelow(900000) + 100000)

    def _create_access_token(self, user_id: uuid.UUID) -> str:
        return create_access_token({
            "sub": str(user_id), "type": "access", "jti": str(uuid.uuid4()),
        })

    def _create_refresh_token(self, user_id: uuid.UUID) -> str:
        return create_refresh_token({
            "sub": str(user_id), "type": "refresh", "jti": str(uuid.uuid4()),
        })
