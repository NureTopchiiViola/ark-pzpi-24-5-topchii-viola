"""Ідемпотентний скрипт початкового наповнення бази даних VivariumSync."""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from Task2.VivariumSync.app.core.database import SessionLocal
from Task2.VivariumSync.app.core.security import generate_device_api_key, hash_password
from Task2.VivariumSync.app.models import (
    Alert,
    AuditLog,
    CareObservation,
    CertificateMeta,
    ConditionProfile,
    DailyAggregate,
    Device,
    LightingSchedule,
    LLMSummary,
    SensorZone,
    TelemetryRecord,
    Terrarium,
    User,
)
from Task2.VivariumSync.app.repositories.telemetry import TelemetryRepository

REFERENCE_PROFILES = [
    {
        "name": "Еублефар (Leopard Gecko) — базовий шаблон",
        "temp_warm_min": Decimal("30.00"),
        "temp_warm_max": Decimal("34.00"),
        "temp_cold_min": Decimal("22.00"),
        "temp_cold_max": Decimal("25.00"),
        "humidity_min": Decimal("30.00"),
        "humidity_max": Decimal("50.00"),
        "lux_min": Decimal("0.00"),
        "lux_max": Decimal("600.00"),
        "hysteresis_h": Decimal("1.50"),
        "allowed_ventilation_modes": ["off", "auto", "low"],
        "lid_open_max_sec": 120,
        "care_instructions_text": (
            "Забезпечуйте стабільний тепловий градієнт між теплою і холодною зонами "
            "та вологе укриття під час линьки."
        ),
    },
    {
        "name": "Тропічний гекон (Crested Gecko) — базовий шаблон",
        "temp_warm_min": Decimal("24.00"),
        "temp_warm_max": Decimal("27.00"),
        "temp_cold_min": Decimal("20.00"),
        "temp_cold_max": Decimal("23.00"),
        "humidity_min": Decimal("60.00"),
        "humidity_max": Decimal("80.00"),
        "lux_min": Decimal("0.00"),
        "lux_max": Decimal("400.00"),
        "hysteresis_h": Decimal("2.00"),
        "allowed_ventilation_modes": ["off", "auto", "low", "high"],
        "lid_open_max_sec": 90,
        "care_instructions_text": (
            "Підтримуйте підвищену вологість із регулярним провітрюванням для "
            "запобігання застою повітря."
        ),
    },
    {
        "name": "Бородата агама (Bearded Dragon) — базовий шаблон",
        "temp_warm_min": Decimal("35.00"),
        "temp_warm_max": Decimal("40.00"),
        "temp_cold_min": Decimal("24.00"),
        "temp_cold_max": Decimal("27.00"),
        "humidity_min": Decimal("25.00"),
        "humidity_max": Decimal("45.00"),
        "lux_min": Decimal("100.00"),
        "lux_max": Decimal("2500.00"),
        "hysteresis_h": Decimal("1.50"),
        "allowed_ventilation_modes": ["off", "auto", "low", "high"],
        "lid_open_max_sec": 180,
        "care_instructions_text": (
            "Необхідний інтенсивний денний фотоперіод і контроль перегріву в зоні баскінгу."
        ),
    },
]


def _get_or_create_user(
    db: Session,
    *,
    email: str,
    password: str,
    role: str,
) -> tuple[User, bool]:
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        return existing, False

    user = User(
        email=email,
        password_hash=hash_password(password),
        role=role,
        locale="uk",
        timezone="Europe/Kyiv",
        unit_system="metric",
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user, True


def _get_or_create_template_profiles(db: Session) -> dict[str, ConditionProfile]:
    result: dict[str, ConditionProfile] = {}
    for data in REFERENCE_PROFILES:
        existing = db.scalar(
            select(ConditionProfile).where(
                ConditionProfile.name == data["name"],
                ConditionProfile.is_template.is_(True),
            )
        )
        if existing is None:
            existing = ConditionProfile(
                created_by_user_id=None,
                is_template=True,
                **data,
            )
            db.add(existing)
            db.flush()
        result[data["name"]] = existing
    return result


def seed_database(db: Session) -> None:
    """Наповнює базу даних демонстраційним і довідниковим набором записів."""
    admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@vivariumsync.local").lower()
    admin_password = os.getenv("SEED_ADMIN_PASSWORD", "AdminPass123!")
    owner_email = os.getenv("SEED_OWNER_EMAIL", "owner@vivariumsync.local").lower()
    owner_password = os.getenv("SEED_OWNER_PASSWORD", "OwnerPass123!")

    admin, admin_created = _get_or_create_user(
        db,
        email=admin_email,
        password=admin_password,
        role="admin",
    )
    owner, owner_created = _get_or_create_user(
        db,
        email=owner_email,
        password=owner_password,
        role="owner",
    )

    templates = _get_or_create_template_profiles(db)
    gecko_profile = templates[REFERENCE_PROFILES[0]["name"]]

    terrarium = db.scalar(
        select(Terrarium).where(
            Terrarium.owner_id == owner.id,
            Terrarium.name == "Тераріум №1 — Еублефар",
        )
    )
    if terrarium is None:
        terrarium = Terrarium(
            owner_id=owner.id,
            condition_profile_id=gecko_profile.id,
            name="Тераріум №1 — Еублефар",
            species="Eublepharis macularius",
            description="Демонстраційний тераріум із двома основними зонами контролю.",
            timezone="Europe/Kyiv",
        )
        db.add(terrarium)
        db.flush()

    zones_spec = [
        ("warm", "Тепла зона", Decimal("0.00")),
        ("cold", "Холодна зона", Decimal("-0.20")),
        ("ambient", "Загальне середовище", Decimal("0.00")),
    ]
    zones: dict[str, SensorZone] = {}
    for code, name, offset in zones_spec:
        zone = db.scalar(
            select(SensorZone).where(
                SensorZone.terrarium_id == terrarium.id,
                SensorZone.code == code,
            )
        )
        if zone is None:
            zone = SensorZone(
                terrarium_id=terrarium.id,
                code=code,
                name=name,
                calibration_offset=offset,
            )
            db.add(zone)
            db.flush()
        zones[code] = zone

    schedules_spec = [
        (time(8, 0), time(20, 0), "on", 127, True),
        (time(20, 0), time(8, 0), "off", 127, True),
    ]
    for start_t, end_t, mode, days, enabled in schedules_spec:
        existing_sched = db.scalar(
            select(LightingSchedule).where(
                LightingSchedule.terrarium_id == terrarium.id,
                LightingSchedule.start_time_local == start_t,
                LightingSchedule.end_time_local == end_t,
                LightingSchedule.target_mode == mode,
            )
        )
        if existing_sched is None:
            db.add(
                LightingSchedule(
                    terrarium_id=terrarium.id,
                    start_time_local=start_t,
                    end_time_local=end_t,
                    target_mode=mode,
                    days_of_week=days,
                    is_enabled=enabled,
                )
            )

    device_name = "Arduino Uno R3 + локальний шлюз"
    device = db.scalar(
        select(Device).where(
            Device.terrarium_id == terrarium.id,
            Device.name == device_name,
        )
    )
    generated_device_key: str | None = None
    last_demo_ts = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
    if device is None:
        generated_device_key, key_hash = generate_device_api_key()
        device = Device(
            terrarium_id=terrarium.id,
            name=device_name,
            api_key_hash=key_hash,
            firmware_version="1.0.0",
            polling_interval_sec=10,
            status="online",
            last_seen_at_utc=last_demo_ts,
        )
        db.add(device)
        db.flush()

    demo_records = [
        TelemetryRecord(
            device_id=device.id,
            zone_id=zones["warm"].id,
            recorded_at_utc=datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc),
            received_at_utc=datetime(2026, 12, 29, 10, 0, 5, tzinfo=timezone.utc),
            temperature_c=Decimal("31.80"),
            humidity_pct=Decimal("41.50"),
            illuminance_lux=Decimal("380.00"),
            lid_is_open=False,
            is_buffered=False,
        ),
        TelemetryRecord(
            device_id=device.id,
            zone_id=zones["cold"].id,
            recorded_at_utc=datetime(2026, 12, 29, 10, 0, tzinfo=timezone.utc),
            received_at_utc=datetime(2026, 12, 29, 10, 0, 5, tzinfo=timezone.utc),
            temperature_c=Decimal("23.40"),
            humidity_pct=Decimal("46.00"),
            illuminance_lux=Decimal("140.00"),
            lid_is_open=False,
            is_buffered=False,
        ),
        TelemetryRecord(
            device_id=device.id,
            zone_id=zones["warm"].id,
            recorded_at_utc=datetime(2026, 12, 29, 11, 0, tzinfo=timezone.utc),
            received_at_utc=datetime(2026, 12, 29, 11, 1, 12, tzinfo=timezone.utc),
            temperature_c=Decimal("29.50"),
            humidity_pct=Decimal("52.30"),
            illuminance_lux=Decimal("410.00"),
            lid_is_open=False,
            is_buffered=True,
        ),
        TelemetryRecord(
            device_id=device.id,
            zone_id=zones["cold"].id,
            recorded_at_utc=datetime(2026, 12, 29, 11, 0, tzinfo=timezone.utc),
            received_at_utc=datetime(2026, 12, 29, 11, 1, 12, tzinfo=timezone.utc),
            temperature_c=Decimal("23.10"),
            humidity_pct=Decimal("48.20"),
            illuminance_lux=Decimal("150.00"),
            lid_is_open=False,
            is_buffered=True,
        ),
        TelemetryRecord(
            device_id=device.id,
            zone_id=zones["warm"].id,
            recorded_at_utc=last_demo_ts,
            received_at_utc=datetime(2026, 12, 29, 12, 0, 3, tzinfo=timezone.utc),
            temperature_c=Decimal("32.20"),
            humidity_pct=Decimal("40.80"),
            illuminance_lux=Decimal("430.00"),
            lid_is_open=False,
            is_buffered=False,
        ),
        TelemetryRecord(
            device_id=device.id,
            zone_id=zones["cold"].id,
            recorded_at_utc=last_demo_ts,
            received_at_utc=datetime(2026, 12, 29, 12, 0, 3, tzinfo=timezone.utc),
            temperature_c=Decimal("23.60"),
            humidity_pct=Decimal("44.90"),
            illuminance_lux=Decimal("160.00"),
            lid_is_open=False,
            is_buffered=False,
        ),
    ]
    inserted_tel, skipped_tel = TelemetryRepository(db).insert_batch_idempotent(
        demo_records,
        commit=False,
    )

    demo_date = date(2026, 12, 29)
    if (
        db.scalar(
            select(DailyAggregate).where(
                DailyAggregate.terrarium_id == terrarium.id,
                DailyAggregate.zone_id == zones["warm"].id,
                DailyAggregate.local_date == demo_date,
            )
        )
        is None
    ):
        db.add(
            DailyAggregate(
                terrarium_id=terrarium.id,
                zone_id=zones["warm"].id,
                local_date=demo_date,
                temp_min_c=Decimal("29.50"),
                temp_max_c=Decimal("32.20"),
                temp_avg_c=Decimal("31.17"),
                temp_std_c=Decimal("1.19"),
                humidity_avg_pct=Decimal("44.87"),
                dew_point_avg_c=Decimal("17.65"),
                out_of_range_seconds=600,
            )
        )

    if (
        db.scalar(
            select(DailyAggregate).where(
                DailyAggregate.terrarium_id == terrarium.id,
                DailyAggregate.zone_id.is_(None),
                DailyAggregate.local_date == demo_date,
            )
        )
        is None
    ):
        db.add(
            DailyAggregate(
                terrarium_id=terrarium.id,
                zone_id=None,
                local_date=demo_date,
                thermal_gradient_avg_c=Decimal("7.80"),
                out_of_range_seconds=0,
            )
        )

    obs_ts = datetime(2026, 12, 29, 12, 15, tzinfo=timezone.utc)
    if (
        db.scalar(
            select(CareObservation).where(
                CareObservation.terrarium_id == terrarium.id,
                CareObservation.observed_at_utc == obs_ts,
            )
        )
        is None
    ):
        db.add(
            CareObservation(
                terrarium_id=terrarium.id,
                author_id=owner.id,
                event_type="feeding",
                note_text="Згодовано 3 цвіркуни з кальцієвою добавкою.",
                image_url=None,
                observed_at_utc=obs_ts,
            )
        )

    alert_ts = datetime(2026, 12, 29, 11, 0, tzinfo=timezone.utc)
    if (
        db.scalar(
            select(Alert).where(
                Alert.terrarium_id == terrarium.id,
                Alert.created_at_utc == alert_ts,
                Alert.message_key == "TEMP_OUT_OF_RANGE",
            )
        )
        is None
    ):
        db.add(
            Alert(
                terrarium_id=terrarium.id,
                device_id=device.id,
                alert_type="out_of_range",
                severity="warning",
                message_key="TEMP_OUT_OF_RANGE",
                context_json={
                    "zone_code": "warm",
                    "metric": "temperature_c",
                    "value": 29.5,
                    "min": 30.0,
                    "max": 34.0,
                },
                is_resolved=False,
                created_at_utc=alert_ts,
                resolved_at_utc=None,
            )
        )

    summary_start = datetime(2026, 12, 29, 0, 0, tzinfo=timezone.utc)
    summary_end = datetime(2026, 12, 29, 23, 59, 59, tzinfo=timezone.utc)
    if (
        db.scalar(
            select(LLMSummary).where(
                LLMSummary.terrarium_id == terrarium.id,
                LLMSummary.period_start_utc == summary_start,
                LLMSummary.period_end_utc == summary_end,
            )
        )
        is None
    ):
        db.add(
            LLMSummary(
                terrarium_id=terrarium.id,
                period_start_utc=summary_start,
                period_end_utc=summary_end,
                source_mode="template_fallback",
                language="uk",
                input_snapshot_json={
                    "avg_warm_c": 31.17,
                    "avg_cold_c": 23.37,
                    "gradient_c": 7.8,
                    "out_of_range_seconds": 600,
                },
                summary_text=(
                    "За добу 29.12.2026 зафіксовано короткочасне зниження температури "
                    "теплої зони до 29,5 °C о 11:00 UTC. Середній тепловий градієнт "
                    "становив 7,8 °C. Інформація має довідковий характер і не є "
                    "ветеринарним діагнозом."
                ),
                data_references_json=[
                    {"type": "daily_aggregate", "local_date": "2026-12-29", "zone": "warm"}
                ],
                disclaimer_present=True,
                created_at_utc=datetime(2026, 12, 29, 23, 59, 59, tzinfo=timezone.utc),
            )
        )

    demo_fp = "a" * 64
    if (
        db.scalar(
            select(CertificateMeta).where(CertificateMeta.fingerprint_sha256 == demo_fp)
        )
        is None
    ):
        db.add(
            CertificateMeta(
                registered_by_user_id=admin.id,
                subject="CN=localhost,O=VivariumSync Dev",
                issuer="CN=VivariumSync Local CA",
                fingerprint_sha256=demo_fp,
                valid_from_utc=datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc),
                valid_until_utc=datetime(2027, 1, 1, 0, 0, tzinfo=timezone.utc),
                status="active",
            )
        )

    if admin_created or owner_created:
        db.add(
            AuditLog(
                actor_user_id=admin.id,
                action="seed.init",
                entity_type="system",
                entity_id=None,
                details_json={
                    "admin_created": admin_created,
                    "owner_created": owner_created,
                    "templates_count": len(templates),
                },
                ip_address="127.0.0.1",
            )
        )

    db.commit()

    print("Seed completed successfully.")
    print(f"  Admin account: {admin_email} (created={admin_created})")
    print(f"  Owner account: {owner_email} (created={owner_created})")
    print(f"  Reference profiles: {len(templates)}")
    print(f"  Telemetry inserted: {len(inserted_tel)}, skipped duplicates: {skipped_tel}")
    if generated_device_key is not None:
        print(f"  Demo IoT X-Device-Key (save now, shown once): {generated_device_key}")
    else:
        print("  Demo IoT device already existed; existing key preserved.")
    print("  Note: change default seed passwords outside local development.")


def main() -> None:
    with SessionLocal() as db:
        seed_database(db)


if __name__ == "__main__":
    main()