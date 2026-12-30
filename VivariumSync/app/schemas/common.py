"""Спільні схеми відповідей API: UTC-серіалізація, пагінація, помилки та healthcheck."""

from datetime import datetime
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

from app.core.units import ensure_utc_iso

ItemT = TypeVar("ItemT")
SortOrder = Literal["asc", "desc"]
UnitSystem = Literal["metric", "imperial"]
LocaleCode = Literal["uk", "en"]

# Гарантує виведення усіх часових міток строго у форматі ISO 8601 (UTC) із суфіксом Z
UTCDateTimeOut = Annotated[
    datetime,
    PlainSerializer(lambda dt: ensure_utc_iso(dt), return_type=str, when_used="json"),
]


class ORMBaseSchema(BaseModel):
    """Базова схема для моделей читання з автоматичним мапінгом із SQLAlchemy ORM."""

    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel, Generic[ItemT]):
    """Уніфікована обгортка спискових відповідей із метаданими i18n."""

    items: list[ItemT]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)
    lang: LocaleCode = "uk"
    dir: Literal["ltr", "rtl"] = "ltr"


class ErrorResponse(BaseModel):
    """Єдиний формат JSON-відповідей про помилки (4xx / 5xx)."""

    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: UTCDateTimeOut


class HealthResponse(BaseModel):
    """Статус працездатності API та з'єднання з базою даних."""

    status: Literal["ok", "degraded"]
    database: Literal["connected", "error"]
    server_time_utc: UTCDateTimeOut