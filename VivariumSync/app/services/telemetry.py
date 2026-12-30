"""Сервіси прийому телеметрії, генерації тривог, перегляду огляду та агрегатів."""

import uuid

from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.exceptions import ConflictError, NotFoundError
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.core.units import ensure_utc_iso, format_temperature
from Task2.VivariumSync.app.models.observation import Alert
from Task2.VivariumSync.app.models.telemetry import DailyAggregate, TelemetryRecord
from Task2.VivariumSync.app.models.terrarium import ConditionProfile, Device, SensorZone, Terrarium
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.observation import AlertRepository
from Task2.VivariumSync.app.repositories.telemetry import TelemetryRepository
from Task2.VivariumSync.app.repositories.terrarium import (
    ConditionProfileRepository,
    DeviceRepository,
    SensorZoneRepository,
    TerrariumRepository,
)
from Task2.VivariumSync.app.schemas.telemetry import (
    DailyAggregateRead,
    TelemetryBatchIngestResponse,
    TelemetryIngestItem,
    TelemetryRead,
)
from Task2.VivariumSync.app.schemas.terrarium import TerrariumOverviewRead, ZoneOverviewItem
from Task2.VivariumSync.app.services.access import get_terrarium_with_access


def to_telemetry_read(record: TelemetryRecord, unit_system: str) -> TelemetryRead:
    """Перетворює ORM-запис телеметрії у схему API з конвертацією температури."""
    temp_val, temp_unit = format_temperature(record.temperature_c, unit_system)
    return TelemetryRead(
        id=record.id,
        device_id=record.device_id,
        zone_id=record.zone_id,
        recorded_at_utc=record.recorded_at_utc,
        received_at_utc=record.received_at_utc,
        temperature_value=temp_val,
        temperature_unit=temp_unit,  # type: ignore[arg-type]
        humidity_pct=float(record.humidity_pct) if record.humidity_pct is not None else None,
        illuminance_lux=(
            float(record.illuminance_lux) if record.illuminance_lux is not None else None
        ),
        lid_is_open=record.lid_is_open,
        sensor_fault_code=record.sensor_fault_code,
        is_buffered=record.is_buffered,
    )


def to_aggregate_read(agg: DailyAggregate, unit_system: str) -> DailyAggregateRead:
    """Перетворює добовий агрегат у схему API з урахуванням одиниць °C/°F."""
    temp_min, unit = format_temperature(agg.temp_min_c, unit_system)
    temp_max, _ = format_temperature(agg.temp_max_c, unit_system)
    temp_avg, _ = format_temperature(agg.temp_avg_c, unit_system)
    dew_avg, _ = format_temperature(agg.dew_point_avg_c, unit_system)
    # Масштабування різниць температур (ΔT і σ) не містить зсуву +32
    scale = 9.0 / 5.0 if unit_system == "imperial" else 1.0
    temp_std = round(float(agg.temp_std_c) * scale, 2) if agg.temp_std_c is not None else None
    gradient = (
        round(float(agg.thermal_gradient_avg_c) * scale, 2)
        if agg.thermal_gradient_avg_c is not None
        else None
    )
    return DailyAggregateRead(
        id=agg.id,
        terrarium_id=agg.terrarium_id,
        zone_id=agg.zone_id,
        local_date=agg.local_date,
        temp_min_value=temp_min,
        temp_max_value=temp_max,
        temp_avg_value=temp_avg,
        temp_std_value=temp_std,
        humidity_avg_pct=(
            float(agg.humidity_avg_pct) if agg.humidity_avg_pct is not None else None
        ),
        thermal_gradient_avg_value=gradient,
        dew_point_avg_value=dew_avg,
        temperature_unit=unit,  # type: ignore[arg-type]
        out_of_range_seconds=agg.out_of_range_seconds,
    )


class TelemetryService:
    """Обробка потоків телеметрії від IoT-шлюзу та зведеного стану тераріуму."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.terrariums = TerrariumRepository(db)
        self.profiles = ConditionProfileRepository(db)
        self.zones = SensorZoneRepository(db)
        self.devices = DeviceRepository(db)
        self.telemetry = TelemetryRepository(db)
        self.alerts = AlertRepository(db)

    def _create_alerts_for_record(
        self,
        *,
        terrarium: Terrarium,
        profile: ConditionProfile | None,
        device: Device,
        zone: SensorZone,
        record: TelemetryRecord,
    ) -> int:
        created = 0
        base_ctx = {
            "zone_id": str(zone.id),
            "zone_code": zone.code,
            "recorded_at_utc": ensure_utc_iso(record.recorded_at_utc),
        }

        if record.sensor_fault_code:
            self.alerts.save(
                Alert(
                    terrarium_id=terrarium.id,
                    device_id=device.id,
                    alert_type="sensor_fault",
                    severity="critical",
                    message_key="SENSOR_FAULT",
                    context_json={**base_ctx, "fault_code": record.sensor_fault_code},
                ),
                commit=False,
            )
            created += 1

        if record.lid_is_open:
            self.alerts.save(
                Alert(
                    terrarium_id=terrarium.id,
                    device_id=device.id,
                    alert_type="lid_open",
                    severity="warning",
                    message_key="LID_OPEN",
                    context_json=base_ctx,
                ),
                commit=False,
            )
            created += 1

        if profile is not None and record.temperature_c is not None:
            limits = (
                (profile.temp_warm_min, profile.temp_warm_max)
                if zone.code == "warm"
                else (profile.temp_cold_min, profile.temp_cold_max)
                if zone.code == "cold"
                else None
            )
            if limits is not None and not (limits[0] <= record.temperature_c <= limits[1]):
                self.alerts.save(
                    Alert(
                        terrarium_id=terrarium.id,
                        device_id=device.id,
                        alert_type="out_of_range",
                        severity="warning",
                        message_key="TEMP_OUT_OF_RANGE",
                        context_json={
                            **base_ctx,
                            "metric": "temperature_c",
                            "value": float(record.temperature_c),
                            "min": float(limits[0]),
                            "max": float(limits[1]),
                        },
                    ),
                    commit=False,
                )
                created += 1

        if (
            profile is not None
            and record.humidity_pct is not None
            and not (profile.humidity_min <= record.humidity_pct <= profile.humidity_max)
        ):
            self.alerts.save(
                Alert(
                    terrarium_id=terrarium.id,
                    device_id=device.id,
                    alert_type="out_of_range",
                    severity="warning",
                    message_key="HUMIDITY_OUT_OF_RANGE",
                    context_json={
                        **base_ctx,
                        "metric": "humidity_pct",
                        "value": float(record.humidity_pct),
                        "min": float(profile.humidity_min),
                        "max": float(profile.humidity_max),
                    },
                ),
                commit=False,
            )
            created += 1

        return created

    def ingest_single(self, device: Device, item: TelemetryIngestItem) -> TelemetryRecord:
        zone = self.zones.get_by_id_and_terrarium(item.zone_id, device.terrarium_id)
        if zone is None:
            raise NotFoundError("sensor_zone", {"zone_id": str(item.zone_id)})

        terrarium = self.terrariums.get_by_id(device.terrarium_id)
        if terrarium is None:
            raise NotFoundError("terrarium")
        profile = (
            self.profiles.get_by_id(terrarium.condition_profile_id)
            if terrarium.condition_profile_id
            else None
        )

        now = utc_now()
        record = TelemetryRecord(
            device_id=device.id,
            zone_id=zone.id,
            recorded_at_utc=item.recorded_at_utc,
            received_at_utc=now,
            temperature_c=item.temperature_c,
            humidity_pct=item.humidity_pct,
            illuminance_lux=item.illuminance_lux,
            lid_is_open=item.lid_is_open,
            sensor_fault_code=item.sensor_fault_code,
            is_buffered=item.is_buffered,
        )
        inserted, skipped = self.telemetry.insert_batch_idempotent([record], commit=False)
        if skipped > 0:
            self.db.rollback()
            raise ConflictError("CONFLICT", {"reason": "duplicate_telemetry_record"})

        self._create_alerts_for_record(
            terrarium=terrarium,
            profile=profile,
            device=device,
            zone=zone,
            record=inserted[0],
        )
        self.devices.touch_last_seen(device, seen_at_utc=now, commit=True)
        self.db.refresh(inserted[0])
        return inserted[0]

    def ingest_batch(
        self,
        device: Device,
        items: list[TelemetryIngestItem],
    ) -> TelemetryBatchIngestResponse:
        zone_ids = {item.zone_id for item in items}
        zones_map = self.zones.get_by_ids_for_terrarium(zone_ids, device.terrarium_id)
        missing = [str(zid) for zid in zone_ids if zid not in zones_map]
        if missing:
            raise NotFoundError("sensor_zone", {"missing_zone_ids": missing})

        terrarium = self.terrariums.get_by_id(device.terrarium_id)
        if terrarium is None:
            raise NotFoundError("terrarium")
        profile = (
            self.profiles.get_by_id(terrarium.condition_profile_id)
            if terrarium.condition_profile_id
            else None
        )

        now = utc_now()
        models = [
            TelemetryRecord(
                device_id=device.id,
                zone_id=item.zone_id,
                recorded_at_utc=item.recorded_at_utc,
                received_at_utc=now,
                temperature_c=item.temperature_c,
                humidity_pct=item.humidity_pct,
                illuminance_lux=item.illuminance_lux,
                lid_is_open=item.lid_is_open,
                sensor_fault_code=item.sensor_fault_code,
                is_buffered=item.is_buffered,
            )
            for item in items
        ]

        inserted, skipped = self.telemetry.insert_batch_idempotent(models, commit=False)
        alerts_created = 0
        for rec in inserted:
            alerts_created += self._create_alerts_for_record(
                terrarium=terrarium,
                profile=profile,
                device=device,
                zone=zones_map[rec.zone_id],
                record=rec,
            )

        self.devices.touch_last_seen(device, seen_at_utc=now, commit=True)
        return TelemetryBatchIngestResponse(
            accepted=len(inserted),
            skipped_duplicates=skipped,
            alerts_created=alerts_created,
            server_time_utc=now,
        )

    def build_overview(
        self,
        terrarium_id: uuid.UUID,
        user: User,
        *,
        unit_system: str,
        locale: str,
    ) -> TerrariumOverviewRead:
        terrarium = get_terrarium_with_access(self.db, terrarium_id, user)
        zones = self.zones.list_by_terrarium(terrarium_id)
        devices = self.devices.list_by_terrarium(terrarium_id)
        open_alerts = self.alerts.count_open_by_terrarium(terrarium_id)

        zone_items: list[ZoneOverviewItem] = []
        for zone in zones:
            latest = self.telemetry.get_latest_by_zone(zone.id)
            if latest is None:
                _, unit = format_temperature(None, unit_system)
                zone_items.append(
                    ZoneOverviewItem(
                        zone_id=zone.id,
                        code=zone.code,  # type: ignore[arg-type]
                        name=zone.name,
                        temperature_unit=unit,  # type: ignore[arg-type]
                    )
                )
            else:
                temp_val, unit = format_temperature(latest.temperature_c, unit_system)
                zone_items.append(
                    ZoneOverviewItem(
                        zone_id=zone.id,
                        code=zone.code,  # type: ignore[arg-type]
                        name=zone.name,
                        recorded_at_utc=latest.recorded_at_utc,
                        temperature_value=temp_val,
                        temperature_unit=unit,  # type: ignore[arg-type]
                        humidity_pct=(
                            float(latest.humidity_pct)
                            if latest.humidity_pct is not None
                            else None
                        ),
                        illuminance_lux=(
                            float(latest.illuminance_lux)
                            if latest.illuminance_lux is not None
                            else None
                        ),
                        lid_is_open=latest.lid_is_open,
                        sensor_fault_code=latest.sensor_fault_code,
                        is_buffered=latest.is_buffered,
                    )
                )

        devices_online = sum(1 for d in devices if d.status == "online")
        return TerrariumOverviewRead(
            terrarium_id=terrarium.id,
            name=terrarium.name,
            species=terrarium.species,
            timezone=terrarium.timezone,
            server_time_utc=utc_now(),
            zones=zone_items,
            active_alerts_count=open_alerts,
            devices_online=devices_online,
            devices_total=len(devices),
            lang=locale,  # type: ignore[arg-type]
            dir="ltr",
        )