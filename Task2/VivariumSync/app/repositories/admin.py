"""Репозиторії журналу аудиту подій та метаданих TLS-сертифікатів."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.admin import AuditLog, CertificateMeta
from app.repositories.base import BaseRepository


class AuditLogRepository(BaseRepository[AuditLog]):
    """Дописування та пагінований перегляд журналу аудиту."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, AuditLog)

    def record(
        self,
        *,
        actor_user_id: uuid.UUID | None,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        details_json: dict[str, Any] | None = None,
        ip_address: str | None = None,
        commit: bool = True,
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details_json=details_json or {},
            ip_address=ip_address,
        )
        return self.save(entry, commit=commit)

    def list_logs(
        self,
        *,
        action: str | None = None,
        actor_user_id: uuid.UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AuditLog], int]:
        stmt = select(AuditLog)
        if action is not None:
            stmt = stmt.where(AuditLog.action == action)
        if actor_user_id is not None:
            stmt = stmt.where(AuditLog.actor_user_id == actor_user_id)
        if date_from is not None:
            stmt = stmt.where(AuditLog.created_at_utc >= date_from)
        if date_to is not None:
            stmt = stmt.where(AuditLog.created_at_utc <= date_to)

        total = self.count_query(stmt)
        stmt = stmt.order_by(desc(AuditLog.created_at_utc), desc(AuditLog.id))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total


class CertificateRepository(BaseRepository[CertificateMeta]):
    """Реєстр метаданих TLS-сертифікатів безпеки."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, CertificateMeta)

    def list_all(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[CertificateMeta], int]:
        stmt = select(CertificateMeta)
        if status is not None:
            stmt = stmt.where(CertificateMeta.status == status)
        total = self.count_query(stmt)
        stmt = stmt.order_by(desc(CertificateMeta.valid_until_utc))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total