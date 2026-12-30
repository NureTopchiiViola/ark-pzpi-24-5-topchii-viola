"""Маршрути профілю користувача та реалізації прав GDPR (/api/v1/users)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_client_ip, get_current_user
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.schemas.user import UserExportResponse, UserRead, UserUpdate
from Task2.VivariumSync.app.services.user import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
def get_me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.patch("/me", response_model=UserRead)
def update_me(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    return UserService(db).update_me(current_user, payload)


@router.get("/me/export", response_model=UserExportResponse)
def export_my_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserExportResponse:
    return UserService(db).export_my_data(current_user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    current_user: User = Depends(get_current_user),
    ip_address: str | None = Depends(get_client_ip),
    db: Session = Depends(get_db),
) -> None:
    UserService(db).delete_me(current_user, ip_address=ip_address)