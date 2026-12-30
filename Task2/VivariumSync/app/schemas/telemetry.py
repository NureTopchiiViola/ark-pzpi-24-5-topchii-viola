"""Pydantic-схеми прийому телеметрії від IoT-шлюзу та перегляду архіву/агрегатів."""

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMBaseSchema, UTCDateTimeOut


class TelemetryIngestItem(BaseModel):
    """Одне вимірювання мікроклімату, надіслане IoT-шлюзом."""

    zone_id: uuid.UUID
    recorded_at_utc: datetime
    temperature_c: Decimal | None = Field(default=None, ge=Decimal("-100.00"), le=Decimal("200.00"))
    humidity_pct: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("100.00"))
    illuminance_lux: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("200000.00"))
    lid_is_open: bool = False
    sensor_fault_code: str | None = Field(default=None, max_length=32)
    is_buffered: bool = False

    @field_validator("recorded_at_utc")
    @classmethod
    def ensure_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class TelemetryBatchIngestRequest(BaseModel):
    """Пакет вимірювань (зокрема буферизованих після тимчасової втрати зв'язку)."""

    records: list[TelemetryIngestItem] = Field(min_length=1, max_length=500)


class TelemetryBatchIngestResponse(BaseModel):
    """Підсумок пакетного прийому телеметрії."""

    accepted: int = Field(ge=0)
    skipped_duplicates: int = Field(ge=0)
    alerts_created: int = Field(ge=0)
    server_time_utc: UTCDateTimeOut


class TelemetryRead(BaseModel):
    """Запис телеметрії у вибраній системі одиниць (metric / imperial)."""

    id: int
    device_id: uuid.UUID
    zone_id: uuid.UUID
    recorded_at_utc: UTCDateTimeOut
    received_at_utc: UTCDateTimeOut
    temperature_value: float | None = None
    temperature_unit: Literal["C", "F"] = "C"
    humidity_pct: float | None = None
    illuminance_lux: float | None = None
    lid_is_open: bool
    sensor_fault_code: str | None = None
    is_buffered: bool


class DailyAggregateRead(BaseModel):
    """Добовий статистичний агрегат зони або міжзонний тепловий градієнт."""

    id: uuid.UUID
    terrarium_id: uuid.UUID
    zone_id: uuid.UUID | None = None
    local_date: date
    temp_min_value: float | None = None
    temp_max_value: float | None = None
    temp_avg_value: float | None = None
    temp_std_value: float | None = None
    humidity_avg_pct: float | None = None
    thermal_gradient_avg_value: float | None = None
    dew_point_avg_value: float | None = None
    temperature_unit: Literal["C", "F"] = "C"
    out_of_range_seconds: int = Field(ge=0)


class RecalculateAggregatesRequest(BaseModel):
    """Контракт запиту на перерахунок добових агрегатів (ядро обчислень — у ЛР №3)."""

    local_date: date