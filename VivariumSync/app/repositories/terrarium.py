"""Репозиторії профілів умов, тераріумів, розкладів освітлення, зон і пристроїв."""

import uuid
from datetime import datetime

from sqlalchemy import asc, desc, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.units import localized_sort_key
from app.models.terrarium import (
    ConditionProfile,
    Device,
    LightingSchedule,
    SensorZone,
    Terrarium,
)
from app.repositories.base import BaseRepository


class ConditionProfileRepository(BaseRepository[ConditionProfile]):
    """Доступ до власних профілів умов та системних довідникових шаблонів."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, ConditionProfile)

    def list_accessible(
        self,
        *,
        user_id: uuid.UUID | None,
        is_admin: bool = False,
        is_template: bool | None = None,
        limit: int = 50,
        offset: int = 0,
        locale: str = "uk",
    ) -> tuple[list[ConditionProfile], int]:
        stmt = select(ConditionProfile)
        if not is_admin:
            stmt = stmt.where(
                or_(
                    ConditionProfile.is_template.is_(True),
                    ConditionProfile.created_by_user_id == user_id,
                )
            )
        if is_template is not None:
            stmt = stmt.where(ConditionProfile.is_template.is_(is_template))

        all_items = list(self.db.scalars(stmt).all())
        all_items.sort(key=lambda item: localized_sort_key(item.name, locale))
        total = len(all_items)
        return all_items[offset : offset + limit], total

    def list_templates(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        locale: str = "uk",
    ) -> tuple[list[ConditionProfile], int]:
        stmt = select(ConditionProfile).where(ConditionProfile.is_template.is_(True))
        all_items = list(self.db.scalars(stmt).all())
        all_items.sort(key=lambda item: localized_sort_key(item.name, locale))
        return all_items[offset : offset + limit], len(all_items)


class TerrariumRepository(BaseRepository[Terrarium]):
    """Операції з тераріумами з підтримкою локалізованого сортування назв і видів."""

    _SQL_SORT_COLUMNS = {
        "created_at_utc": Terrarium.created_at_utc,
        "timezone": Terrarium.timezone,
    }

    def __init__(self, db: Session) -> None:
        super().__init__(db, Terrarium)

    def get_detail(self, terrarium_id: uuid.UUID) -> Terrarium | None:
        stmt = (
            select(Terrarium)
            .where(Terrarium.id == terrarium_id)
            .options(
                joinedload(Terrarium.condition_profile),
                joinedload(Terrarium.sensor_zones),
            )
        )
        return self.db.scalars(stmt).unique().first()

    def list_terrariums(
        self,
        *,
        owner_id: uuid.UUID | None = None,
        limit: int = 50,
        offset: int = 0,
        sort_by: str = "created_at_utc",
        order: str = "desc",
        locale: str = "uk",
    ) -> tuple[list[Terrarium], int]:
        stmt = select(Terrarium)
        if owner_id is not None:
            stmt = stmt.where(Terrarium.owner_id == owner_id)

        # Сортування кирилиці/латиниці незалежно від локалі ОС або PostgreSQL (C.UTF-8)
        if sort_by in ("name", "species"):
            all_items = list(self.db.scalars(stmt).all())
            all_items.sort(
                key=lambda item: localized_sort_key(getattr(item, sort_by), locale),
                reverse=(order == "desc"),
            )
            return all_items[offset : offset + limit], len(all_items)

        total = self.count_query(stmt)
        sort_col = self._SQL_SORT_COLUMNS.get(sort_by, Terrarium.created_at_utc)
        stmt = stmt.order_by(asc(sort_col) if order == "asc" else desc(sort_col))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total


class LightingScheduleRepository(BaseRepository[LightingSchedule]):
    """Операції з розкладами освітлення тераріуму."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, LightingSchedule)

    def list_by_terrarium(self, terrarium_id: uuid.UUID) -> list[LightingSchedule]:
        stmt = (
            select(LightingSchedule)
            .where(LightingSchedule.terrarium_id == terrarium_id)
            .order_by(asc(LightingSchedule.start_time_local))
        )
        return list(self.db.scalars(stmt).all())

    def get_by_id_and_terrarium(
        self,
        schedule_id: uuid.UUID,
        terrarium_id: uuid.UUID,
    ) -> LightingSchedule | None:
        stmt = select(LightingSchedule).where(
            LightingSchedule.id == schedule_id,
            LightingSchedule.terrarium_id == terrarium_id,
        )
        return self.db.scalar(stmt)


class SensorZoneRepository(BaseRepository[SensorZone]):
    """Операції із сенсорними зонами (warm / cold / ambient)."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, SensorZone)

    def list_by_terrarium(self, terrarium_id: uuid.UUID) -> list[SensorZone]:
        stmt = (
            select(SensorZone)
            .where(SensorZone.terrarium_id == terrarium_id)
            .order_by(asc(SensorZone.code))
        )
        return list(self.db.scalars(stmt).all())

    def get_by_id_and_terrarium(
        self,
        zone_id: uuid.UUID,
        terrarium_id: uuid.UUID,
    ) -> SensorZone | None:
        stmt = select(SensorZone).where(
            SensorZone.id == zone_id,
            SensorZone.terrarium_id == terrarium_id,
        )
        return self.db.scalar(stmt)

    def get_by_ids_for_terrarium(
        self,
        zone_ids: set[uuid.UUID],
        terrarium_id: uuid.UUID,
    ) -> dict[uuid.UUID, SensorZone]:
        """Повертає словник зон, які гарантовано належать указаному тераріуму."""
        if not zone_ids:
            return {}
        stmt = select(SensorZone).where(
            SensorZone.terrarium_id == terrarium_id,
            SensorZone.id.in_(zone_ids),
        )
        return {zone.id: zone for zone in self.db.scalars(stmt).all()}


class DeviceRepository(BaseRepository[Device]):
    """Операції з IoT-вузлами та автентифікація за гешем ключа доступу."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, Device)

    def list_by_terrarium(self, terrarium_id: uuid.UUID) -> list[Device]:
        stmt = (
            select(Device)
            .where(Device.terrarium_id == terrarium_id)
            .order_by(asc(Device.name))
        )
        return list(self.db.scalars(stmt).all())

    def get_by_api_key_hash(self, api_key_hash: str) -> Device | None:
        stmt = select(Device).where(Device.api_key_hash == api_key_hash)
        return self.db.scalar(stmt)

    def touch_last_seen(
        self,
        device: Device,
        *,
        seen_at_utc: datetime,
        status: str = "online",
        commit: bool = True,
    ) -> Device:
        device.last_seen_at_utc = seen_at_utc
        if device.status != "disabled":
            device.status = status
        return self.save(device, commit=commit)