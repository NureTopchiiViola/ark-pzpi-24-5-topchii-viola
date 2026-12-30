"""Pydantic-схеми журналу догляду, сповіщень і пояснювальних підсумків LLM."""

import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import LocaleCode, ORMBaseSchema, UTCDateTimeOut

ObservationEventType = Literal["feeding", "molting", "water_change", "note"]
AlertType = Literal["out_of_range", "lid_open", "offline", "sensor_fault"]
AlertSeverity = Literal["info", "warning", "critical"]
SummarySourceMode = Literal["llm", "template_fallback"]


class ObservationCreate(BaseModel):
    """Створення ручного спостереження у журналі догляду."""

    event_type: ObservationEventType
    note_text: str | None = Field(default=None, max_length=5000)
    image_url: str | None = Field(default=None, max_length=512)
    observed_at_utc: datetime | None = None

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("image_url must start with http:// or https://")
        return cleaned

    @field_validator("observed_at_utc")
    @classmethod
    def ensure_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class ObservationUpdate(BaseModel):
    """Редагування запису журналу догляду."""

    event_type: ObservationEventType | None = None
    note_text: str | None = Field(default=None, max_length=5000)
    image_url: str | None = Field(default=None, max_length=512)
    observed_at_utc: datetime | None = None

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("image_url must start with http:// or https://")
        return cleaned

    @field_validator("observed_at_utc")
    @classmethod
    def ensure_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class ObservationRead(ORMBaseSchema):
    """Представлення запису журналу догляду."""

    id: uuid.UUID
    terrarium_id: uuid.UUID
    author_id: uuid.UUID
    event_type: ObservationEventType
    note_text: str | None
    image_url: str | None
    observed_at_utc: UTCDateTimeOut


class AlertRead(ORMBaseSchema):
    """Представлення сповіщення про відхилення чи несправність."""

    id: uuid.UUID
    terrarium_id: uuid.UUID
    device_id: uuid.UUID | None
    alert_type: AlertType
    severity: AlertSeverity
    message_key: str
    context_json: dict[str, Any]
    is_resolved: bool
    created_at_utc: UTCDateTimeOut
    resolved_at_utc: UTCDateTimeOut | None


class LLMSummaryGenerateRequest(BaseModel):
    """Контракт запиту на генерацію пояснювального підсумку (повна логіка — у ЛР №3)."""

    period_start_utc: datetime
    period_end_utc: datetime
    language: LocaleCode | None = None

    @model_validator(mode="after")
    def validate_period(self) -> "LLMSummaryGenerateRequest":
        start = (
            self.period_start_utc.replace(tzinfo=timezone.utc)
            if self.period_start_utc.tzinfo is None
            else self.period_start_utc.astimezone(timezone.utc)
        )
        end = (
            self.period_end_utc.replace(tzinfo=timezone.utc)
            if self.period_end_utc.tzinfo is None
            else self.period_end_utc.astimezone(timezone.utc)
        )
        if start >= end:
            raise ValueError("period_start_utc must be earlier than period_end_utc")
        self.period_start_utc = start
        self.period_end_utc = end
        return self


class LLMSummaryRead(ORMBaseSchema):
    """Пояснювальний підсумок відхилень без ветеринарних діагнозів."""

    id: uuid.UUID
    terrarium_id: uuid.UUID
    period_start_utc: UTCDateTimeOut
    period_end_utc: UTCDateTimeOut
    source_mode: SummarySourceMode
    language: LocaleCode
    input_snapshot_json: dict[str, Any]
    summary_text: str
    data_references_json: list[dict[str, Any]]
    disclaimer_present: bool
    created_at_utc: UTCDateTimeOut