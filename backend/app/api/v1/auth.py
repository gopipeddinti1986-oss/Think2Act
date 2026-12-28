from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.services.auth_service import AuthService
from app.schemas.auth import (
    RegisterRequest, LoginRequest, AuthResponse,
    AuthUserResponse, RefreshTokenRequest
)

from app.services import recovery
from fastapi import BackgroundTasks

router = APIRouter()

@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    data: RegisterRequest,
    db: AsyncSession = Depends(get_db)
):
    service = AuthService(db)
    return await service.register(data)

@router.post("/login", response_model=AuthResponse)
async def login(
    data: LoginRequest,
    db: AsyncSession = Depends(get_db)
):
    service = AuthService(db)
    return await service.login(data)

@router.post("/refresh", response_model=AuthResponse)
async def refresh_token(
    data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db)
):
    service = AuthService(db)
    return await service.refresh_token(data)

@router.get("/me", response_model=AuthUserResponse)
async def get_me(
    current_user: User = Depends(get_current_user)
):
    return AuthUserResponse.model_validate(current_user)

@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    current_user.session_version += 1
    await db.commit()
    return {"message": "Successfully logged out."}

@router.post("/forgot-password")
async def forgot(data: recovery.Forgot, tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)):
    return await recovery.request_link(db, data.email, tasks)


@router.post("/reset-password")
async def reset(data: recovery.Reset, db: AsyncSession = Depends(get_db)):
    return await recovery.replace_password(db, data)


@router.post("/change-password")
async def change(data: recovery.Change, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await recovery.replace_password(db, data, user)
