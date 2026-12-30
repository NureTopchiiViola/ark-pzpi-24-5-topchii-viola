"""Pydantic-схеми журналу аудиту та реєстру метаданих TLS-сертифікатів."""

import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import ORMBaseSchema, UTCDateTimeOut

CertificateStatus = Literal["active", "expiring", "expired", "revoked"]


class AuditLogRead(ORMBaseSchema):
    """Незмінний запис журналу аудиту дій користувачів і адміністраторів."""

    id: int
    actor_user_id: uuid.UUID | None
    action: str
    entity_type: str
    entity_id: str | None
    details_json: dict[str, Any]
    ip_address: str | None
    created_at_utc: UTCDateTimeOut


class CertificateCreate(BaseModel):
    """Реєстрація метаданих TLS-сертифіката (без приватного ключа)."""

    subject: str = Field(min_length=1, max_length=255)
    issuer: str = Field(min_length=1, max_length=255)
    fingerprint_sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    valid_from_utc: datetime
    valid_until_utc: datetime
    status: CertificateStatus = "active"

    @field_validator("fingerprint_sha256")
    @classmethod
    def normalize_fingerprint(cls, value: str) -> str:
        return value.lower()

    @model_validator(mode="after")
    def validate_validity(self) -> "CertificateCreate":
        valid_from = (
            self.valid_from_utc.replace(tzinfo=timezone.utc)
            if self.valid_from_utc.tzinfo is None
            else self.valid_from_utc.astimezone(timezone.utc)
        )
        valid_until = (
            self.valid_until_utc.replace(tzinfo=timezone.utc)
            if self.valid_until_utc.tzinfo is None
            else self.valid_until_utc.astimezone(timezone.utc)
        )
        if valid_from >= valid_until:
            raise ValueError("valid_from_utc must be earlier than valid_until_utc")
        self.valid_from_utc = valid_from
        self.valid_until_utc = valid_until
        return self


class CertificateUpdate(BaseModel):
    """Оновлення статусу або строків метаданих TLS-сертифіката."""

    status: CertificateStatus | None = None
    valid_until_utc: datetime | None = None

    @field_validator("valid_until_utc")
    @classmethod
    def ensure_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class CertificateRead(ORMBaseSchema):
    """Представлення метаданих TLS-сертифіката."""

    id: uuid.UUID
    registered_by_user_id: uuid.UUID | None
    subject: str
    issuer: str
    fingerprint_sha256: str
    valid_from_utc: UTCDateTimeOut
    valid_until_utc: UTCDateTimeOut
    status: CertificateStatus