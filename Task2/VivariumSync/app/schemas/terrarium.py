"""Pydantic-схеми профілів умов, тераріумів, розкладів освітлення, зон і пристроїв."""

import uuid
from decimal import Decimal
from datetime import time
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.units import is_valid_timezone
from app.schemas.common import LocaleCode, ORMBaseSchema, UTCDateTimeOut

ZoneCode = Literal["warm", "cold", "ambient"]
LightTargetMode = Literal["on", "off", "dim"]
DeviceStatus = Literal["online", "offline", "fault", "disabled"]


# --- Профілі умов ---


class ConditionProfileCreate(BaseModel):
    """Створення власного або системного (довідникового) профілю умов."""

    name: str = Field(min_length=1, max_length=120)
    temp_warm_min: Decimal = Field(ge=Decimal("-50.00"), le=Decimal("100.00"))
    temp_warm_max: Decimal = Field(ge=Decimal("-50.00"), le=Decimal("100.00"))
    temp_cold_min: Decimal = Field(ge=Decimal("-50.00"), le=Decimal("100.00"))
    temp_cold_max: Decimal = Field(ge=Decimal("-50.00"), le=Decimal("100.00"))
    humidity_min: Decimal = Field(ge=Decimal("0.00"), le=Decimal("100.00"))
    humidity_max: Decimal = Field(ge=Decimal("0.00"), le=Decimal("100.00"))
    lux_min: Decimal = Field(ge=Decimal("0.00"), le=Decimal("200000.00"))
    lux_max: Decimal = Field(ge=Decimal("0.00"), le=Decimal("200000.00"))
    hysteresis_h: Decimal = Field(gt=Decimal("0.00"), le=Decimal("20.00"))
    allowed_ventilation_modes: list[str] = Field(default_factory=lambda: ["off", "auto"])
    lid_open_max_sec: int = Field(ge=0, le=86400)
    care_instructions_text: str | None = Field(default=None, max_length=10000)

    @model_validator(mode="after")
    def validate_bounds(self) -> "ConditionProfileCreate":
        if self.temp_warm_min >= self.temp_warm_max:
            raise ValueError("temp_warm_min must be less than temp_warm_max")
        if self.temp_cold_min >= self.temp_cold_max:
            raise ValueError("temp_cold_min must be less than temp_cold_max")
        if self.humidity_min >= self.humidity_max:
            raise ValueError("humidity_min must be less than humidity_max")
        if self.lux_min > self.lux_max:
            raise ValueError("lux_min must be less than or equal to lux_max")
        # Уникаємо дублікатів режимів вентиляції зі збереженням порядку
        self.allowed_ventilation_modes = list(
            dict.fromkeys(m.strip().lower() for m in self.allowed_ventilation_modes if m.strip())
        )
        return self


class ConditionProfileUpdate(BaseModel):
    """Часткове оновлення профілю умов (повна перевірка пар меж виконується у сервісі)."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    temp_warm_min: Decimal | None = Field(default=None, ge=Decimal("-50.00"), le=Decimal("100.00"))
    temp_warm_max: Decimal | None = Field(default=None, ge=Decimal("-50.00"), le=Decimal("100.00"))
    temp_cold_min: Decimal | None = Field(default=None, ge=Decimal("-50.00"), le=Decimal("100.00"))
    temp_cold_max: Decimal | None = Field(default=None, ge=Decimal("-50.00"), le=Decimal("100.00"))
    humidity_min: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("100.00"))
    humidity_max: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("100.00"))
    lux_min: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("200000.00"))
    lux_max: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("200000.00"))
    hysteresis_h: Decimal | None = Field(default=None, gt=Decimal("0.00"), le=Decimal("20.00"))
    allowed_ventilation_modes: list[str] | None = None
    lid_open_max_sec: int | None = Field(default=None, ge=0, le=86400)
    care_instructions_text: str | None = Field(default=None, max_length=10000)

    @model_validator(mode="after")
    def validate_provided_pairs(self) -> "ConditionProfileUpdate":
        if (
            self.temp_warm_min is not None
            and self.temp_warm_max is not None
            and self.temp_warm_min >= self.temp_warm_max
        ):
            raise ValueError("temp_warm_min must be less than temp_warm_max")
        if (
            self.temp_cold_min is not None
            and self.temp_cold_max is not None
            and self.temp_cold_min >= self.temp_cold_max
        ):
            raise ValueError("temp_cold_min must be less than temp_cold_max")
        if (
            self.humidity_min is not None
            and self.humidity_max is not None
            and self.humidity_min >= self.humidity_max
        ):
            raise ValueError("humidity_min must be less than humidity_max")
        if self.lux_min is not None and self.lux_max is not None and self.lux_min > self.lux_max:
            raise ValueError("lux_min must be less than or equal to lux_max")
        if self.allowed_ventilation_modes is not None:
            self.allowed_ventilation_modes = list(
                dict.fromkeys(
                    m.strip().lower() for m in self.allowed_ventilation_modes if m.strip()
                )
            )
        return self


class ConditionProfileRead(ORMBaseSchema):
    """Повне представлення профілю умов."""

    id: uuid.UUID
    created_by_user_id: uuid.UUID | None
    name: str
    is_template: bool
    temp_warm_min: Decimal
    temp_warm_max: Decimal
    temp_cold_min: Decimal
    temp_cold_max: Decimal
    humidity_min: Decimal
    humidity_max: Decimal
    lux_min: Decimal
    lux_max: Decimal
    hysteresis_h: Decimal
    allowed_ventilation_modes: list[str]
    lid_open_max_sec: int
    care_instructions_text: str | None


# --- Сенсорні зони ---


class SensorZoneCreate(BaseModel):
    """Додавання сенсорної зони в тераріум."""

    code: ZoneCode
    name: str = Field(min_length=1, max_length=80)
    calibration_offset: Decimal = Field(default=Decimal("0.00"), ge=Decimal("-10.00"), le=Decimal("10.00"))


class SensorZoneUpdate(BaseModel):
    """Оновлення назви або калібрувальної поправки зони."""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    calibration_offset: Decimal | None = Field(default=None, ge=Decimal("-10.00"), le=Decimal("10.00"))


class SensorZoneRead(ORMBaseSchema):
    """Представлення сенсорної зони."""

    id: uuid.UUID
    terrarium_id: uuid.UUID
    code: ZoneCode
    name: str
    calibration_offset: Decimal


# --- Розклади освітлення ---


class LightingScheduleCreate(BaseModel):
    """Створення правила фотоперіоду."""

    start_time_local: time
    end_time_local: time
    target_mode: LightTargetMode
    days_of_week: int = Field(ge=1, le=127, description="Бітова маска днів тижня: Пн=1 ... Нд=64")
    is_enabled: bool = True

    @model_validator(mode="after")
    def validate_times(self) -> "LightingScheduleCreate":
        if self.start_time_local == self.end_time_local:
            raise ValueError("start_time_local and end_time_local cannot be equal")
        return self


class LightingScheduleUpdate(BaseModel):
    """Часткове оновлення розкладу освітлення."""

    start_time_local: time | None = None
    end_time_local: time | None = None
    target_mode: LightTargetMode | None = None
    days_of_week: int | None = Field(default=None, ge=1, le=127)
    is_enabled: bool | None = None


class LightingScheduleRead(ORMBaseSchema):
    """Представлення розкладу освітлення."""

    id: uuid.UUID
    terrarium_id: uuid.UUID
    start_time_local: time
    end_time_local: time
    target_mode: LightTargetMode
    days_of_week: int
    is_enabled: bool


# --- Пристрої / IoT-шлюзи ---


class DeviceCreate(BaseModel):
    """Реєстрація нового апаратного вузла Arduino / шлюзу."""

    name: str = Field(min_length=1, max_length=100)
    firmware_version: str | None = Field(default=None, max_length=32)
    polling_interval_sec: int = Field(default=10, ge=1, le=3600)


class DeviceUpdate(BaseModel):
    """Оновлення метаданих і статусу пристрою."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    firmware_version: str | None = Field(default=None, max_length=32)
    polling_interval_sec: int | None = Field(default=None, ge=1, le=3600)
    status: DeviceStatus | None = None


class DeviceRead(ORMBaseSchema):
    """Метадані пристрою без розкриття ключа доступу."""

    id: uuid.UUID
    terrarium_id: uuid.UUID
    name: str
    firmware_version: str | None
    polling_interval_sec: int
    status: DeviceStatus
    last_seen_at_utc: UTCDateTimeOut | None


class DeviceWithKeyRead(DeviceRead):
    """Відповідь при створенні або ротації ключа (ключ показується одноразово)."""

    api_key: str


# --- Тераріуми та зведений стан ---


class TerrariumCreate(BaseModel):
    """Створення нового тераріуму."""

    name: str = Field(min_length=1, max_length=120)
    species: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=5000)
    timezone: str = Field(default="Europe/Kyiv", min_length=1, max_length=64)
    condition_profile_id: uuid.UUID | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        tz = value.strip()
        if not is_valid_timezone(tz):
            raise ValueError(f"Unknown IANA timezone: {tz}")
        return tz


class TerrariumUpdate(BaseModel):
    """Часткове оновлення параметрів тераріуму."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    species: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=5000)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        tz = value.strip()
        if not is_valid_timezone(tz):
            raise ValueError(f"Unknown IANA timezone: {tz}")
        return tz


class AssignProfileRequest(BaseModel):
    """Запит на призначення або відкріплення активного профілю умов."""

    condition_profile_id: uuid.UUID | None


class TerrariumRead(ORMBaseSchema):
    """Базове представлення тераріуму."""

    id: uuid.UUID
    owner_id: uuid.UUID
    condition_profile_id: uuid.UUID | None
    name: str
    species: str | None
    description: str | None
    timezone: str
    created_at_utc: UTCDateTimeOut


class TerrariumDetailRead(TerrariumRead):
    """Детальна картка тераріуму з активним профілем та списком зон."""

    condition_profile: ConditionProfileRead | None = None
    sensor_zones: list[SensorZoneRead] = Field(default_factory=list)


class ZoneOverviewItem(BaseModel):
    """Останнє відоме показання конкретної сенсорної зони для екрана огляду."""

    zone_id: uuid.UUID
    code: ZoneCode
    name: str
    recorded_at_utc: UTCDateTimeOut | None = None
    temperature_value: float | None = None
    temperature_unit: Literal["C", "F"] = "C"
    humidity_pct: float | None = None
    illuminance_lux: float | None = None
    lid_is_open: bool | None = None
    sensor_fault_code: str | None = None
    is_buffered: bool | None = None


class TerrariumOverviewRead(BaseModel):
    """Зведений актуальний стан тераріуму (цільовий час відгуку <= 500 мс)."""

    terrarium_id: uuid.UUID
    name: str
    species: str | None
    timezone: str
    server_time_utc: UTCDateTimeOut
    zones: list[ZoneOverviewItem]
    active_alerts_count: int = Field(ge=0)
    devices_online: int = Field(ge=0)
    devices_total: int = Field(ge=0)
    lang: LocaleCode = "uk"
    dir: Literal["ltr", "rtl"] = "ltr"