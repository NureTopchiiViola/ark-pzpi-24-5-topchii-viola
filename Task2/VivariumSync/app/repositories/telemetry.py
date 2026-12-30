"""Репозиторії часового ряду телеметрії та добових статистичних агрегатів."""

import uuid
from datetime import date, datetime

from sqlalchemy import asc, desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.telemetry import DailyAggregate, TelemetryRecord
from app.models.terrarium import SensorZone
from app.repositories.base import BaseRepository


class TelemetryRepository(BaseRepository[TelemetryRecord]):
    """Ідемпотентний запис (SAVEPOINT) та швидкі індексовані вибірки телеметрії."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, TelemetryRecord)

    def insert_batch_idempotent(
        self,
        records: list[TelemetryRecord],
        *,
        commit: bool = True,
    ) -> tuple[list[TelemetryRecord], int]:
        """Зберігає пакет телеметрії, пропускаючи дублікати (device_id, zone_id, recorded_at_utc).

        Використовує вкладену транзакцію (SAVEPOINT), щоб дублікат одного пакета
        не скасовував інші коректні вимірювання у тій самій партії.
        """
        inserted: list[TelemetryRecord] = []
        skipped_duplicates = 0

        for record in records:
            try:
                with self.db.begin_nested():
                    self.db.add(record)
                    self.db.flush()
                inserted.append(record)
            except IntegrityError:
                skipped_duplicates += 1

        if commit:
            self._safe_commit()
        return inserted, skipped_duplicates

    def get_latest_by_zone(self, zone_id: uuid.UUID) -> TelemetryRecord | None:
        """Використовує композитний індекс ix_telemetry_zone_recorded."""
        stmt = (
            select(TelemetryRecord)
            .where(TelemetryRecord.zone_id == zone_id)
            .order_by(desc(TelemetryRecord.recorded_at_utc))
            .limit(1)
        )
        return self.db.scalar(stmt)

    def list_by_terrarium(
        self,
        terrarium_id: uuid.UUID,
        *,
        zone_id: uuid.UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        is_buffered: bool | None = None,
        limit: int = 50,
        offset: int = 0,
        order: str = "desc",
    ) -> tuple[list[TelemetryRecord], int]:
        stmt = (
            select(TelemetryRecord)
            .join(SensorZone, TelemetryRecord.zone_id == SensorZone.id)
            .where(SensorZone.terrarium_id == terrarium_id)
        )
        if zone_id is not None:
            stmt = stmt.where(TelemetryRecord.zone_id == zone_id)
        if date_from is not None:
            stmt = stmt.where(TelemetryRecord.recorded_at_utc >= date_from)
        if date_to is not None:
            stmt = stmt.where(TelemetryRecord.recorded_at_utc <= date_to)
        if is_buffered is not None:
            stmt = stmt.where(TelemetryRecord.is_buffered.is_(is_buffered))

        total = self.count_query(stmt)
        stmt = stmt.order_by(
            asc(TelemetryRecord.recorded_at_utc)
            if order == "asc"
            else desc(TelemetryRecord.recorded_at_utc)
        )
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total


class DailyAggregateRepository(BaseRepository[DailyAggregate]):
    """Читання та підготовка збереження добових агрегатів мікроклімату."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, DailyAggregate)

    def list_by_terrarium(
        self,
        terrarium_id: uuid.UUID,
        *,
        zone_id: uuid.UUID | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DailyAggregate], int]:
        stmt = select(DailyAggregate).where(DailyAggregate.terrarium_id == terrarium_id)
        if zone_id is not None:
            stmt = stmt.where(DailyAggregate.zone_id == zone_id)
        if date_from is not None:
            stmt = stmt.where(DailyAggregate.local_date >= date_from)
        if date_to is not None:
            stmt = stmt.where(DailyAggregate.local_date <= date_to)

        total = self.count_query(stmt)
        stmt = stmt.order_by(desc(DailyAggregate.local_date), asc(DailyAggregate.zone_id))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total