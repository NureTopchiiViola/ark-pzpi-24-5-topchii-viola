"""Репозиторії журналу ручних спостережень, сповіщень і пояснювальних підсумків LLM."""

import uuid
from datetime import datetime

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models.observation import Alert, CareObservation, LLMSummary
from app.repositories.base import BaseRepository


class CareObservationRepository(BaseRepository[CareObservation]):
    """CRUD-операції над записами журналу догляду власника."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, CareObservation)

    def get_by_id_and_terrarium(
        self,
        observation_id: uuid.UUID,
        terrarium_id: uuid.UUID,
    ) -> CareObservation | None:
        stmt = select(CareObservation).where(
            CareObservation.id == observation_id,
            CareObservation.terrarium_id == terrarium_id,
        )
        return self.db.scalar(stmt)

    def list_by_terrarium(
        self,
        terrarium_id: uuid.UUID,
        *,
        event_type: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[CareObservation], int]:
        stmt = select(CareObservation).where(CareObservation.terrarium_id == terrarium_id)
        if event_type is not None:
            stmt = stmt.where(CareObservation.event_type == event_type)
        if date_from is not None:
            stmt = stmt.where(CareObservation.observed_at_utc >= date_from)
        if date_to is not None:
            stmt = stmt.where(CareObservation.observed_at_utc <= date_to)

        total = self.count_query(stmt)
        stmt = stmt.order_by(desc(CareObservation.observed_at_utc))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total


class AlertRepository(BaseRepository[Alert]):
    """Операції читання, підрахунку активних тривог та їхнього закриття."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Alert)

    def get_by_id_and_terrarium(
        self,
        alert_id: uuid.UUID,
        terrarium_id: uuid.UUID,
    ) -> Alert | None:
        stmt = select(Alert).where(
            Alert.id == alert_id,
            Alert.terrarium_id == terrarium_id,
        )
        return self.db.scalar(stmt)

    def count_open_by_terrarium(self, terrarium_id: uuid.UUID) -> int:
        stmt = select(Alert).where(
            Alert.terrarium_id == terrarium_id,
            Alert.is_resolved.is_(False),
        )
        return self.count_query(stmt)

    def list_by_terrarium(
        self,
        terrarium_id: uuid.UUID,
        *,
        is_resolved: bool | None = None,
        severity: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Alert], int]:
        stmt = select(Alert).where(Alert.terrarium_id == terrarium_id)
        if is_resolved is not None:
            stmt = stmt.where(Alert.is_resolved.is_(is_resolved))
        if severity is not None:
            stmt = stmt.where(Alert.severity == severity)

        total = self.count_query(stmt)
        stmt = stmt.order_by(desc(Alert.created_at_utc))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total

    def resolve(self, alert: Alert, *, commit: bool = True) -> Alert:
        if not alert.is_resolved:
            alert.is_resolved = True
            alert.resolved_at_utc = utc_now()
            return self.save(alert, commit=commit)
        return alert


class LLMSummaryRepository(BaseRepository[LLMSummary]):
    """Історія збережених пояснювальних підсумків відхилень."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, LLMSummary)

    def list_by_terrarium(
        self,
        terrarium_id: uuid.UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[LLMSummary], int]:
        stmt = select(LLMSummary).where(LLMSummary.terrarium_id == terrarium_id)
        total = self.count_query(stmt)
        stmt = stmt.order_by(desc(LLMSummary.period_end_utc))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total