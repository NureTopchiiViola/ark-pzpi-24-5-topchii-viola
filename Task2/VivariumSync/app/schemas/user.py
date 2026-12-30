"""Pydantic-схеми профілю користувача, адміністративного оновлення та GDPR-експорту."""

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.core.units import is_valid_timezone
from app.schemas.common import LocaleCode, ORMBaseSchema, UnitSystem, UTCDateTimeOut

UserRole = Literal["owner", "admin"]


class UserRead(ORMBaseSchema):
    """Публічне представлення облікового запису (без password_hash)."""

    id: uuid.UUID
    email: str
    role: UserRole
    locale: LocaleCode
    timezone: str
    unit_system: UnitSystem
    is_active: bool
    created_at_utc: UTCDateTimeOut


class UserUpdate(BaseModel):
    """Часткове оновлення налаштувань власного профілю та i18n."""

    locale: LocaleCode | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    unit_system: UnitSystem | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        tz = value.strip()
        if not is_valid_timezone(tz):
            raise ValueError(f"Unknown IANA timezone: {tz}")
        return tz


class UserAdminUpdate(BaseModel):
    """Оновлення ролі або статусу активності користувача адміністратором."""

    role: UserRole | None = None
    is_active: bool | None = None


class UserExportResponse(BaseModel):
    """Структура вивантаження персональних і доменних даних за запитом GDPR."""

    exported_at_utc: UTCDateTimeOut
    user: UserRead
    terrariums: list[dict[str, Any]]
    condition_profiles: list[dict[str, Any]]
    observations: list[dict[str, Any]]