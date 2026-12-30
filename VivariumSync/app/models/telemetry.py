"""ORM-моделі часового ряду телеметрії та добових статистичних агрегатів."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    desc,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from Task2.VivariumSync.app.core.database import Base
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.models.types import BigIntPK, UTCDateTime

if TYPE_CHECKING:
    from Task2.VivariumSync.app.models.terrarium import Device, SensorZone, Terrarium


class TelemetryRecord(Base):

    __tablename__ = "telemetry_records"
    __table_args__ = (
        UniqueConstraint(
            "device_id",
            "zone_id",
            "recorded_at_utc",
            name="uq_telemetry_device_zone_time",
        ),
        CheckConstraint(
            "humidity_pct IS NULL OR (humidity_pct BETWEEN 0 AND 100)",
            name="ck_telemetry_humidity",
        ),
        CheckConstraint(
            "illuminance_lux IS NULL OR illuminance_lux >= 0",
            name="ck_telemetry_illuminance",
        ),
        Index("ix_telemetry_zone_recorded", "zone_id", desc("recorded_at_utc")),
        Index("ix_telemetry_device_recorded", "device_id", desc("recorded_at_utc")),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", name="fk_telemetry_device", ondelete="CASCADE"),
        nullable=False,
    )
    zone_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sensor_zones.id", name="fk_telemetry_zone", ondelete="CASCADE"),
        nullable=False,
    )
    recorded_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    received_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    humidity_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    illuminance_lux: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    lid_is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sensor_fault_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_buffered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    device: Mapped[Device] = relationship("Device", back_populates="telemetry_records")
    zone: Mapped[SensorZone] = relationship("SensorZone", back_populates="telemetry_records")


class DailyAggregate(Base):
    """Добові статистичні показники зони або міжзонний тепловий градієнт тераріуму."""

    __tablename__ = "daily_aggregates"
    __table_args__ = (
        CheckConstraint(
            "temp_std_c IS NULL OR temp_std_c >= 0",
            name="ck_daily_aggregates_temp_std",
        ),
        CheckConstraint(
            "humidity_avg_pct IS NULL OR (humidity_avg_pct BETWEEN 0 AND 100)",
            name="ck_daily_aggregates_humidity_avg",
        ),
        CheckConstraint(
            "out_of_range_seconds BETWEEN 0 AND 90000",
            name="ck_daily_aggregates_out_of_range",
        ),
        Index(
            "uq_daily_aggregates_zone_date",
            "terrarium_id",
            "zone_id",
            "local_date",
            unique=True,
            postgresql_where=text("zone_id IS NOT NULL"),
            sqlite_where=text("zone_id IS NOT NULL"),
        ),
        Index(
            "uq_daily_aggregates_gradient_date",
            "terrarium_id",
            "local_date",
            unique=True,
            postgresql_where=text("zone_id IS NULL"),
            sqlite_where=text("zone_id IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    terrarium_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("terrariums.id", name="fk_aggregates_terrarium", ondelete="CASCADE"),
        nullable=False,
    )
    zone_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("sensor_zones.id", name="fk_aggregates_zone", ondelete="CASCADE"),
        nullable=True,
    )
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    temp_min_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    temp_max_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    temp_avg_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    temp_std_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    humidity_avg_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    thermal_gradient_avg_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    dew_point_avg_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    out_of_range_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    terrarium: Mapped[Terrarium] = relationship("Terrarium", back_populates="daily_aggregates")
    zone: Mapped[SensorZone | None] = relationship("SensorZone", back_populates="daily_aggregates")