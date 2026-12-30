"""Маршрути автентифікації та керування сесіями (/api/v1/auth)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_client_ip, get_current_user
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPairResponse,
)
from Task2.VivariumSync.app.schemas.user import UserRead
from Task2.VivariumSync.app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    ip_address: str | None = Depends(get_client_ip),
    db: Session = Depends(get_db),
) -> User:
    return AuthService(db).register(payload, ip_address=ip_address)


@router.post("/login", response_model=TokenPairResponse)
def login(
    payload: LoginRequest,
    ip_address: str | None = Depends(get_client_ip),
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    return AuthService(db).login(payload, ip_address=ip_address)


@router.post("/refresh", response_model=TokenPairResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPairResponse:
    return AuthService(db).refresh(payload.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    payload: LogoutRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    AuthService(db).logout(current_user, payload.refresh_token if payload else None)