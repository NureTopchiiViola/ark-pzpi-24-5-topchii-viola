"""ORM-моделі профілів умов, тераріумів, розкладів освітлення, зон і пристроїв."""

from __future__ import annotations

import uuid
from datetime import datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from Task2.VivariumSync.app.core.database import Base
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.models.types import PortableJSON, UTCDateTime

if TYPE_CHECKING:
    from Task2.VivariumSync.app.models.command import DeviceCommand
    from Task2.VivariumSync.app.models.observation import Alert, CareObservation, LLMSummary
    from Task2.VivariumSync.app.models.telemetry import DailyAggregate, TelemetryRecord
    from Task2.VivariumSync.app.models.user import User


class ConditionProfile(Base):
    """Профіль допустимих меж мікроклімату (власний або системний шаблон)."""

    __tablename__ = "condition_profiles"
    __table_args__ = (
        CheckConstraint("temp_warm_min < temp_warm_max", name="ck_profiles_temp_warm"),
        CheckConstraint("temp_cold_min < temp_cold_max", name="ck_profiles_temp_cold"),
        CheckConstraint(
            "humidity_min >= 0 AND humidity_min < humidity_max AND humidity_max <= 100",
            name="ck_profiles_humidity",
        ),
        CheckConstraint("lux_min >= 0 AND lux_min <= lux_max", name="ck_profiles_lux"),
        CheckConstraint("hysteresis_h > 0", name="ck_profiles_hysteresis"),
        CheckConstraint("lid_open_max_sec >= 0", name="ck_profiles_lid_open_max_sec"),
        CheckConstraint(
            "is_template = FALSE OR created_by_user_id IS NULL",
            name="ck_profiles_template_owner",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", name="fk_profiles_creator", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_template: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    temp_warm_min: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    temp_warm_max: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    temp_cold_min: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    temp_cold_max: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    humidity_min: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    humidity_max: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    lux_min: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    lux_max: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    hysteresis_h: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    allowed_ventilation_modes: Mapped[list[str]] = mapped_column(
        PortableJSON, nullable=False, default=list
    )
    lid_open_max_sec: Mapped[int] = mapped_column(Integer, nullable=False)
    care_instructions_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    creator: Mapped[User | None] = relationship("User", back_populates="condition_profiles")
    terrariums: Mapped[list[Terrarium]] = relationship(
        "Terrarium", back_populates="condition_profile", passive_deletes=True
    )


class Terrarium(Base):

    __tablename__ = "terrariums"
    __table_args__ = (Index("ix_terrariums_owner", "owner_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", name="fk_terrariums_owner", ondelete="CASCADE"),
        nullable=False,
    )
    condition_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("condition_profiles.id", name="fk_terrariums_profile", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    species: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    owner: Mapped[User] = relationship("User", back_populates="terrariums")
    condition_profile: Mapped[ConditionProfile | None] = relationship(
        "ConditionProfile", back_populates="terrariums"
    )
    lighting_schedules: Mapped[list[LightingSchedule]] = relationship(
        "LightingSchedule", back_populates="terrarium", passive_deletes=True
    )
    sensor_zones: Mapped[list[SensorZone]] = relationship(
        "SensorZone", back_populates="terrarium", passive_deletes=True
    )
    devices: Mapped[list[Device]] = relationship(
        "Device", back_populates="terrarium", passive_deletes=True
    )
    daily_aggregates: Mapped[list[DailyAggregate]] = relationship(
        "DailyAggregate", back_populates="terrarium", passive_deletes=True
    )
    observations: Mapped[list[CareObservation]] = relationship(
        "CareObservation", back_populates="terrarium", passive_deletes=True
    )
    alerts: Mapped[list[Alert]] = relationship(
        "Alert", back_populates="terrarium", passive_deletes=True
    )
    llm_summaries: Mapped[list[LLMSummary]] = relationship(
        "LLMSummary", back_populates="terrarium", passive_deletes=True
    )


class LightingSchedule(Base):

    __tablename__ = "lighting_schedules"
    __table_args__ = (
        CheckConstraint("target_mode IN ('on', 'off', 'dim')", name="ck_schedules_target_mode"),
        CheckConstraint("days_of_week BETWEEN 1 AND 127", name="ck_schedules_days_of_week"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    terrarium_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("terrariums.id", name="fk_schedules_terrarium", ondelete="CASCADE"),
        nullable=False,
    )
    start_time_local: Mapped[time] = mapped_column(Time, nullable=False)
    end_time_local: Mapped[time] = mapped_column(Time, nullable=False)
    target_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    days_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    terrarium: Mapped[Terrarium] = relationship("Terrarium", back_populates="lighting_schedules")


class SensorZone(Base):

    __tablename__ = "sensor_zones"
    __table_args__ = (
        UniqueConstraint("terrarium_id", "code", name="uq_sensor_zones_terrarium_code"),
        CheckConstraint("code IN ('warm', 'cold', 'ambient')", name="ck_sensor_zones_code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    terrarium_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("terrariums.id", name="fk_zones_terrarium", ondelete="CASCADE"),
        nullable=False,
    )
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    calibration_offset: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), nullable=False, default=Decimal("0.00")
    )

    terrarium: Mapped[Terrarium] = relationship("Terrarium", back_populates="sensor_zones")
    telemetry_records: Mapped[list[TelemetryRecord]] = relationship(
        "TelemetryRecord", back_populates="zone", passive_deletes=True
    )
    daily_aggregates: Mapped[list[DailyAggregate]] = relationship(
        "DailyAggregate", back_populates="zone", passive_deletes=True
    )


class Device(Base):

    __tablename__ = "devices"
    __table_args__ = (
        UniqueConstraint("api_key_hash", name="uq_devices_api_key_hash"),
        CheckConstraint(
            "polling_interval_sec BETWEEN 1 AND 3600",
            name="ck_devices_polling_interval",
        ),
        CheckConstraint(
            "status IN ('online', 'offline', 'fault', 'disabled')",
            name="ck_devices_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    terrarium_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("terrariums.id", name="fk_devices_terrarium", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    api_key_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    firmware_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    polling_interval_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="offline")
    last_seen_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    terrarium: Mapped[Terrarium] = relationship("Terrarium", back_populates="devices")
    telemetry_records: Mapped[list[TelemetryRecord]] = relationship(
        "TelemetryRecord", back_populates="device", passive_deletes=True
    )
    commands: Mapped[list[DeviceCommand]] = relationship(
        "DeviceCommand", back_populates="device", passive_deletes=True
    )
    alerts: Mapped[list[Alert]] = relationship(
        "Alert", back_populates="device", passive_deletes=True
    )