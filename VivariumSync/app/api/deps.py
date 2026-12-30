"""Залежності FastAPI: автентифікація користувача/шлюзу, RBAC, локаль та одиниці виміру."""

import uuid
from datetime import datetime, timezone

from fastapi import Depends, Header, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.config import get_settings
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.exceptions import ForbiddenError, UnauthorizedError
from Task2.VivariumSync.app.core.i18n import SupportedLocale, resolve_locale
from Task2.VivariumSync.app.core.security import decode_access_token, hash_token
from Task2.VivariumSync.app.models.terrarium import Device
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.terrarium import DeviceRepository
from Task2.VivariumSync.app.repositories.user import UserRepository
from Task2.VivariumSync.app.schemas.common import UnitSystem

_bearer_scheme = HTTPBearer(auto_error=False)
_device_key_scheme = APIKeyHeader(name="X-Device-Key", auto_error=False)


def get_locale(
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
) -> SupportedLocale:
    """Визначає мову відповіді API із заголовка Accept-Language."""
    return resolve_locale(accept_language, fallback=get_settings().default_locale)


def get_client_ip(request: Request) -> str | None:
    """Безпечно отримує IP-адресу клієнта для журналу аудиту."""
    return request.client.host if request.client else None


def normalize_utc_param(value: datetime | None) -> datetime | None:
    """Приводить параметр дати з рядка запиту до UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def resolve_unit_system(query_units: UnitSystem | None, user: User) -> UnitSystem:
    """Повертає систему мір із параметра ?units= або з профілю користувача."""
    if query_units is not None:
        return query_units
    return "imperial" if user.unit_system == "imperial" else "metric"


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Перевіряє Bearer JWT та повертає активного користувача з БД."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError()

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(str(payload["sub"]))
    except (ValueError, KeyError) as exc:
        raise UnauthorizedError() from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise UnauthorizedError()
    if not user.is_active:
        raise UnauthorizedError("USER_INACTIVE")
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Обмежує доступ до адміністративних маршрутів виключно роллю 'admin'."""
    if current_user.role != "admin":
        raise ForbiddenError()
    return current_user


def get_current_device(
    api_key: str | None = Depends(_device_key_scheme),
    db: Session = Depends(get_db),
) -> Device:
    """Автентифікує локальний IoT-шлюз за заголовком X-Device-Key."""
    if not api_key:
        raise UnauthorizedError("INVALID_DEVICE_KEY")

    device = DeviceRepository(db).get_by_api_key_hash(hash_token(api_key.strip()))
    if device is None or device.status == "disabled":
        raise UnauthorizedError("INVALID_DEVICE_KEY")
    return device