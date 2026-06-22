from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.security import decode_access_token
from models.user import User
from schemas.user import (
    RegisterRequest, LoginRequest, VerifyOtpRequest, RefreshRequest,
    EditProfileRequest, ChangePasswordRequest, UserResponse, TokenResponse, MessageResponse,
)
from services.user_service import UserService
from API.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/api/users", tags=["users"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        return await service.register(data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Пользователь с таким телефоном или username уже существует")


@router.post("/verify-otp", response_model=MessageResponse)
async def verify_otp(data: VerifyOtpRequest, db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        return await service.verify_otp(data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        return await service.login(data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=401, detail=str(e))


@router.post("/refresh", response_model=TokenResponse)
async def refresh(data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        return await service.refresh(data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=401, detail=str(e))


@router.post("/logout", response_model=MessageResponse)
async def logout(
    data: RefreshRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)

    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Токен не предоставлен",
        )
    access_token = auth.split(" ", 1)[1]

    try:
        payload = decode_access_token(access_token)
        jti = payload.get("jti")
        exp_timestamp = payload.get("exp")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Невалидный токен: {e}",
        )

    if not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невалидный токен: отсутствует jti",
        )

    access_exp = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
    try:
        return await service.logout(
            access_jti=jti or "",
            refresh_token=data.refresh_token,
            access_exp=access_exp,
        )
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/me", response_model=UserResponse)
async def get_profile(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        return await service.get_profile(current_user.id)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/me", response_model=UserResponse)
async def edit_profile(
    data: EditProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    try:
        return await service.edit_profile(current_user.id, data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Username уже занят")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    try:
        return await service.change_password(current_user.id, data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{user_id}/roles", response_model=MessageResponse)
async def add_role(
    user_id: uuid.UUID,
    role_name: str,
    current_user=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    try:
        result = await service.add_role(user_id, role_name)
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{user_id}/roles/{role_name}", response_model=MessageResponse)
async def remove_role(
    user_id: uuid.UUID,
    role_name: str,
    current_user=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    try:
        result = await service.remove_role(user_id, role_name)
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
