"""Pydantic-схеми реєстрації, входу, оновлення та відкликання токенів доступу."""

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.units import is_valid_timezone
from app.schemas.common import LocaleCode, UnitSystem


class RegisterRequest(BaseModel):
    """Запит на реєстрацію нового власника тераріуму."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    locale: LocaleCode = "uk"
    timezone: str = Field(default="Europe/Kyiv", min_length=1, max_length=64)
    unit_system: UnitSystem = "metric"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        tz = value.strip()
        if not is_valid_timezone(tz):
            raise ValueError(f"Unknown IANA timezone: {tz}")
        return tz


class LoginRequest(BaseModel):
    """Запит автентифікації за електронною поштою та паролем."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class RefreshRequest(BaseModel):
    """Запит на ротацію пари токенів за чинним refresh-токеном."""

    refresh_token: str = Field(min_length=20, max_length=512)


class LogoutRequest(BaseModel):
    """Необов'язкове тіло виходу для відкликання конкретного refresh-токена."""

    refresh_token: str | None = Field(default=None, min_length=20, max_length=512)


class TokenPairResponse(BaseModel):
    """Пара токенів доступу JWT та оновлення сесії."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(gt=0)