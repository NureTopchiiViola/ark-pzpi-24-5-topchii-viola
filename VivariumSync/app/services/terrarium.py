"""Сервіси тераріумів, профілів умов, розкладів освітлення, зон і пристроїв."""

import uuid

from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.exceptions import AppError, ForbiddenError, NotFoundError
from Task2.VivariumSync.app.core.security import generate_device_api_key
from Task2.VivariumSync.app.models.terrarium import (
    ConditionProfile,
    Device,
    LightingSchedule,
    SensorZone,
    Terrarium,
)
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.admin import AuditLogRepository
from Task2.VivariumSync.app.repositories.terrarium import (
    ConditionProfileRepository,
    DeviceRepository,
    LightingScheduleRepository,
    SensorZoneRepository,
    TerrariumRepository,
)
from Task2.VivariumSync.app.schemas.terrarium import (
    ConditionProfileCreate,
    ConditionProfileUpdate,
    DeviceCreate,
    DeviceUpdate,
    DeviceWithKeyRead,
    LightingScheduleCreate,
    LightingScheduleUpdate,
    SensorZoneCreate,
    SensorZoneUpdate,
    TerrariumCreate,
    TerrariumUpdate,
)
from Task2.VivariumSync.app.services.access import (
    get_device_with_access,
    get_profile_for_read,
    get_terrarium_with_access,
)


class ConditionProfileService:
    """Управління власними профілями умов та системними шаблонами."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.profiles = ConditionProfileRepository(db)
        self.audit = AuditLogRepository(db)

    @staticmethod
    def _validate_merged_bounds(profile: ConditionProfile) -> None:
        """Перевіряє узгодженість усіх пар меж після часткового оновлення."""
        checks = [
            (profile.temp_warm_min < profile.temp_warm_max, "temp_warm_max", "temp_warm_min < temp_warm_max"),
            (profile.temp_cold_min < profile.temp_cold_max, "temp_cold_max", "temp_cold_min < temp_cold_max"),
            (
                0 <= profile.humidity_min < profile.humidity_max <= 100,
                "humidity_max",
                "0 <= humidity_min < humidity_max <= 100",
            ),
            (0 <= profile.lux_min <= profile.lux_max, "lux_max", "0 <= lux_min <= lux_max"),
            (profile.hysteresis_h > 0, "hysteresis_h", "hysteresis_h > 0"),
        ]
        for valid, field, rule in checks:
            if not valid:
                raise AppError(
                    422,
                    "VALIDATION_ERROR",
                    "VALIDATION_ERROR",
                    {"field": field, "rule": rule},
                )

    def create_profile(
        self,
        payload: ConditionProfileCreate,
        user: User,
        *,
        is_template: bool = False,
    ) -> ConditionProfile:
        if is_template and user.role != "admin":
            raise ForbiddenError("TEMPLATE_ADMIN_ONLY")

        profile = ConditionProfile(
            created_by_user_id=None if is_template else user.id,
            is_template=is_template,
            **payload.model_dump(),
        )
        return self.profiles.save(profile, commit=True)

    def update_profile(
        self,
        profile_id: uuid.UUID,
        payload: ConditionProfileUpdate,
        user: User,
    ) -> ConditionProfile:
        profile = get_profile_for_read(self.db, profile_id, user)
        if profile.is_template and user.role != "admin":
            raise ForbiddenError("TEMPLATE_ADMIN_ONLY")

        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(profile, field, value)
        self._validate_merged_bounds(profile)
        return self.profiles.save(profile, commit=True)

    def delete_profile(self, profile_id: uuid.UUID, user: User) -> None:
        profile = get_profile_for_read(self.db, profile_id, user)
        if profile.is_template and user.role != "admin":
            raise ForbiddenError("TEMPLATE_ADMIN_ONLY")
        self.profiles.delete(profile, commit=True)


class TerrariumService:
    """Управління тераріумами, сенсорними зонами та розкладами освітлення."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.terrariums = TerrariumRepository(db)
        self.zones = SensorZoneRepository(db)
        self.schedules = LightingScheduleRepository(db)

    def create_terrarium(self, payload: TerrariumCreate, user: User) -> Terrarium:
        if payload.condition_profile_id is not None:
            get_profile_for_read(self.db, payload.condition_profile_id, user)

        terrarium = Terrarium(
            owner_id=user.id,
            condition_profile_id=payload.condition_profile_id,
            name=payload.name.strip(),
            species=payload.species.strip() if payload.species else None,
            description=payload.description,
            timezone=payload.timezone,
        )
        return self.terrariums.save(terrarium, commit=True)

    def get_detail(self, terrarium_id: uuid.UUID, user: User) -> Terrarium:
        get_terrarium_with_access(self.db, terrarium_id, user)
        detail = self.terrariums.get_detail(terrarium_id)
        if detail is None:
            raise NotFoundError("terrarium")
        return detail

    def update_terrarium(
        self,
        terrarium_id: uuid.UUID,
        payload: TerrariumUpdate,
        user: User,
    ) -> Terrarium:
        terrarium = get_terrarium_with_access(self.db, terrarium_id, user)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(terrarium, field, value)
        return self.terrariums.save(terrarium, commit=True)

    def assign_profile(
        self,
        terrarium_id: uuid.UUID,
        profile_id: uuid.UUID | None,
        user: User,
    ) -> Terrarium:
        terrarium = get_terrarium_with_access(self.db, terrarium_id, user)
        if profile_id is not None:
            get_profile_for_read(self.db, profile_id, user)
        terrarium.condition_profile_id = profile_id
        return self.terrariums.save(terrarium, commit=True)

    def delete_terrarium(self, terrarium_id: uuid.UUID, user: User) -> None:
        terrarium = get_terrarium_with_access(self.db, terrarium_id, user)
        self.terrariums.delete(terrarium, commit=True)

    # --- Сенсорні зони ---

    def create_zone(
        self,
        terrarium_id: uuid.UUID,
        payload: SensorZoneCreate,
        user: User,
    ) -> SensorZone:
        get_terrarium_with_access(self.db, terrarium_id, user)
        zone = SensorZone(terrarium_id=terrarium_id, **payload.model_dump())
        return self.zones.save(zone, commit=True)

    def update_zone(
        self,
        terrarium_id: uuid.UUID,
        zone_id: uuid.UUID,
        payload: SensorZoneUpdate,
        user: User,
    ) -> SensorZone:
        get_terrarium_with_access(self.db, terrarium_id, user)
        zone = self.zones.get_by_id_and_terrarium(zone_id, terrarium_id)
        if zone is None:
            raise NotFoundError("sensor_zone")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(zone, field, value)
        return self.zones.save(zone, commit=True)

    def delete_zone(self, terrarium_id: uuid.UUID, zone_id: uuid.UUID, user: User) -> None:
        get_terrarium_with_access(self.db, terrarium_id, user)
        zone = self.zones.get_by_id_and_terrarium(zone_id, terrarium_id)
        if zone is None:
            raise NotFoundError("sensor_zone")
        self.zones.delete(zone, commit=True)

    # --- Розклади освітлення ---

    def create_schedule(
        self,
        terrarium_id: uuid.UUID,
        payload: LightingScheduleCreate,
        user: User,
    ) -> LightingSchedule:
        get_terrarium_with_access(self.db, terrarium_id, user)
        schedule = LightingSchedule(terrarium_id=terrarium_id, **payload.model_dump())
        return self.schedules.save(schedule, commit=True)

    def update_schedule(
        self,
        terrarium_id: uuid.UUID,
        schedule_id: uuid.UUID,
        payload: LightingScheduleUpdate,
        user: User,
    ) -> LightingSchedule:
        get_terrarium_with_access(self.db, terrarium_id, user)
        schedule = self.schedules.get_by_id_and_terrarium(schedule_id, terrarium_id)
        if schedule is None:
            raise NotFoundError("lighting_schedule")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(schedule, field, value)
        if schedule.start_time_local == schedule.end_time_local:
            raise AppError(
                422,
                "VALIDATION_ERROR",
                "VALIDATION_ERROR",
                {"field": "end_time_local", "rule": "start_time_local != end_time_local"},
            )
        return self.schedules.save(schedule, commit=True)

    def delete_schedule(
        self,
        terrarium_id: uuid.UUID,
        schedule_id: uuid.UUID,
        user: User,
    ) -> None:
        get_terrarium_with_access(self.db, terrarium_id, user)
        schedule = self.schedules.get_by_id_and_terrarium(schedule_id, terrarium_id)
        if schedule is None:
            raise NotFoundError("lighting_schedule")
        self.schedules.delete(schedule, commit=True)


class DeviceService:
    """Реєстрація IoT-вузлів і керування ключами доступу шлюзів."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.devices = DeviceRepository(db)
        self.audit = AuditLogRepository(db)

    def create_device(
        self,
        terrarium_id: uuid.UUID,
        payload: DeviceCreate,
        user: User,
        *,
        ip_address: str | None = None,
    ) -> DeviceWithKeyRead:
        get_terrarium_with_access(self.db, terrarium_id, user)
        raw_key, key_hash = generate_device_api_key()
        device = Device(
            terrarium_id=terrarium_id,
            name=payload.name.strip(),
            api_key_hash=key_hash,
            firmware_version=payload.firmware_version,
            polling_interval_sec=payload.polling_interval_sec,
            status="offline",
        )
        self.devices.save(device, commit=False)
        self.audit.record(
            actor_user_id=user.id,
            action="device.create",
            entity_type="device",
            entity_id=str(device.id),
            details_json={"terrarium_id": str(terrarium_id), "name": device.name},
            ip_address=ip_address,
            commit=True,
        )
        self.db.refresh(device)
        return DeviceWithKeyRead(
            id=device.id,
            terrarium_id=device.terrarium_id,
            name=device.name,
            firmware_version=device.firmware_version,
            polling_interval_sec=device.polling_interval_sec,
            status=device.status,
            last_seen_at_utc=device.last_seen_at_utc,
            api_key=raw_key,
        )

    def update_device(
        self,
        device_id: uuid.UUID,
        payload: DeviceUpdate,
        user: User,
    ) -> Device:
        device, _ = get_device_with_access(self.db, device_id, user)
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(device, field, value)
        return self.devices.save(device, commit=True)

    def delete_device(self, device_id: uuid.UUID, user: User) -> None:
        device, _ = get_device_with_access(self.db, device_id, user)
        self.devices.delete(device, commit=True)

    def rotate_key(
        self,
        device_id: uuid.UUID,
        user: User,
        *,
        ip_address: str | None = None,
    ) -> DeviceWithKeyRead:
        device, _ = get_device_with_access(self.db, device_id, user)
        raw_key, key_hash = generate_device_api_key()
        device.api_key_hash = key_hash
        self.devices.save(device, commit=False)
        self.audit.record(
            actor_user_id=user.id,
            action="device.rotate_key",
            entity_type="device",
            entity_id=str(device.id),
            ip_address=ip_address,
            commit=True,
        )
        self.db.refresh(device)
        return DeviceWithKeyRead(
            id=device.id,
            terrarium_id=device.terrarium_id,
            name=device.name,
            firmware_version=device.firmware_version,
            polling_interval_sec=device.polling_interval_sec,
            status=device.status,
            last_seen_at_utc=device.last_seen_at_utc,
            api_key=raw_key,
        )