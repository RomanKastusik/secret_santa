import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from user_service.database import get_db
from user_service.models import User
from user_service.schemas import (
    RegisterRequest, LoginRequest, VerifyOtpRequest, RefreshRequest,
    EditProfileRequest, ChangePasswordRequest, ChangePhoneRequest, UserResponse, TokenResponse, MessageResponse, RoleRequest,
)
from user_service.service import UserService
from user_service.dependencies import get_current_user, require_admin
from shared.security import decode_access_token

router = APIRouter(prefix="/api/users", tags=["users"])


@router.post("/register", response_model=MessageResponse, status_code=201)
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register user + send OTP. User must verify OTP to activate account."""
    service = UserService(db)
    try:
        result = await service.register(data)
        await db.commit()
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Пользователь уже существует")


@router.post("/request-otp", response_model=MessageResponse)
async def request_otp(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Request OTP for sensitive actions (change password, change phone)."""
    service = UserService(db)
    try:
        result = await service.request_otp_for_action(current_user.id)
        await db.commit()
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/verify-otp", response_model=TokenResponse)
async def verify_otp(data: VerifyOtpRequest, db: AsyncSession = Depends(get_db)):
    """Verify OTP code -> returns access + refresh tokens."""
    service = UserService(db)
    try:
        return await service.verify_otp(data)
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/resend-otp", response_model=MessageResponse)
async def resend_otp(phone: str, db: AsyncSession = Depends(get_db)):
    """Request new OTP code if previous one expired."""
    service = UserService(db)
    try:
        result = await service.resend_otp(phone)
        await db.commit()
        return MessageResponse(message=result["message"])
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
        raise HTTPException(status_code=401, detail="Токен не предоставлен")
    try:
        payload = decode_access_token(auth.split(" ", 1)[1])
        jti = payload.get("jti")
        exp = datetime.fromtimestamp(payload.get("exp"), tz=timezone.utc)
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Невалидный токен: {e}")
    if not jti:
        raise HTTPException(status_code=401, detail="Невалидный токен")
    try:
        return await service.logout(jti, data.refresh_token, exp)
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
async def edit_profile(data: EditProfileRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        result = await service.edit_profile(current_user.id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Username уже занят")


@router.post("/change-password", response_model=MessageResponse)
async def change_password(data: ChangePasswordRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        result = await service.change_password(current_user.id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/change-phone", response_model=MessageResponse)
async def change_phone(data: ChangePhoneRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        result = await service.change_phone(current_user.id, data)
        await db.commit()
        return result
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{user_id}/roles", response_model=MessageResponse)
async def add_role(user_id: uuid.UUID, data: RoleRequest, current_user=Depends(require_admin), db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        result = await service.add_role(user_id, data.role_name)
        await db.commit()
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/{user_id}/roles/{role_name}", response_model=MessageResponse)
async def remove_role(user_id: uuid.UUID, role_name: str, current_user=Depends(require_admin), db: AsyncSession = Depends(get_db)):
    service = UserService(db)
    try:
        result = await service.remove_role(user_id, role_name)
        await db.commit()
        return MessageResponse(message=result["message"])
    except ValueError as e:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
