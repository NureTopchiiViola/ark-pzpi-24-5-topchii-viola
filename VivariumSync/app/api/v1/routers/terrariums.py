"""Маршрути тераріумів, призначення профілів, сенсорних зон і розкладів (/api/v1/terrariums)."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_current_user, get_locale, resolve_unit_system
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.i18n import SupportedLocale
from Task2.VivariumSync.app.models.terrarium import LightingSchedule, SensorZone, Terrarium
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.terrarium import (
    LightingScheduleRepository,
    SensorZoneRepository,
    TerrariumRepository,
)
from Task2.VivariumSync.app.schemas.common import PaginatedResponse, SortOrder, UnitSystem
from Task2.VivariumSync.app.schemas.terrarium import (
    AssignProfileRequest,
    LightingScheduleCreate,
    LightingScheduleRead,
    LightingScheduleUpdate,
    SensorZoneCreate,
    SensorZoneRead,
    SensorZoneUpdate,
    TerrariumCreate,
    TerrariumDetailRead,
    TerrariumOverviewRead,
    TerrariumRead,
    TerrariumUpdate,
)
from Task2.VivariumSync.app.services.access import get_terrarium_with_access
from Task2.VivariumSync.app.services.telemetry import TelemetryService
from Task2.VivariumSync.app.services.terrarium import TerrariumService

router = APIRouter(prefix="/terrariums", tags=["terrariums"])


@router.get("", response_model=PaginatedResponse[TerrariumRead])
def list_terrariums(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort_by: Literal["name", "species", "created_at_utc", "timezone"] = "created_at_utc",
    order: SortOrder = "desc",
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TerrariumRead]:
    owner_filter = None if current_user.role == "admin" else current_user.id
    items, total = TerrariumRepository(db).list_terrariums(
        owner_id=owner_filter,
        limit=limit,
        offset=offset,
        sort_by=sort_by,
        order=order,
        locale=locale,
    )
    return PaginatedResponse(
        items=[TerrariumRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.post("", response_model=TerrariumRead, status_code=status.HTTP_201_CREATED)
def create_terrarium(
    payload: TerrariumCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Terrarium:
    return TerrariumService(db).create_terrarium(payload, current_user)


@router.get("/{terrarium_id}", response_model=TerrariumDetailRead)
def get_terrarium(
    terrarium_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Terrarium:
    return TerrariumService(db).get_detail(terrarium_id, current_user)


@router.patch("/{terrarium_id}", response_model=TerrariumRead)
def update_terrarium(
    terrarium_id: uuid.UUID,
    payload: TerrariumUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Terrarium:
    return TerrariumService(db).update_terrarium(terrarium_id, payload, current_user)


@router.delete("/{terrarium_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_terrarium(
    terrarium_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    TerrariumService(db).delete_terrarium(terrarium_id, current_user)


@router.get("/{terrarium_id}/overview", response_model=TerrariumOverviewRead)
def get_terrarium_overview(
    terrarium_id: uuid.UUID,
    units: UnitSystem | None = Query(default=None),
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TerrariumOverviewRead:
    resolved_units = resolve_unit_system(units, current_user)
    return TelemetryService(db).build_overview(
        terrarium_id,
        current_user,
        unit_system=resolved_units,
        locale=locale,
    )


@router.put("/{terrarium_id}/profile", response_model=TerrariumRead)
def assign_profile(
    terrarium_id: uuid.UUID,
    payload: AssignProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Terrarium:
    return TerrariumService(db).assign_profile(
        terrarium_id,
        payload.condition_profile_id,
        current_user,
    )


# --- Сенсорні зони ---


@router.get("/{terrarium_id}/zones", response_model=list[SensorZoneRead])
def list_zones(
    terrarium_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SensorZone]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    return SensorZoneRepository(db).list_by_terrarium(terrarium_id)


@router.post(
    "/{terrarium_id}/zones",
    response_model=SensorZoneRead,
    status_code=status.HTTP_201_CREATED,
)
def create_zone(
    terrarium_id: uuid.UUID,
    payload: SensorZoneCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SensorZone:
    return TerrariumService(db).create_zone(terrarium_id, payload, current_user)


@router.patch("/{terrarium_id}/zones/{zone_id}", response_model=SensorZoneRead)
def update_zone(
    terrarium_id: uuid.UUID,
    zone_id: uuid.UUID,
    payload: SensorZoneUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SensorZone:
    return TerrariumService(db).update_zone(terrarium_id, zone_id, payload, current_user)


@router.delete("/{terrarium_id}/zones/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_zone(
    terrarium_id: uuid.UUID,
    zone_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    TerrariumService(db).delete_zone(terrarium_id, zone_id, current_user)


# --- Розклади освітлення ---


@router.get("/{terrarium_id}/schedules", response_model=list[LightingScheduleRead])
def list_schedules(
    terrarium_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[LightingSchedule]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    return LightingScheduleRepository(db).list_by_terrarium(terrarium_id)


@router.post(
    "/{terrarium_id}/schedules",
    response_model=LightingScheduleRead,
    status_code=status.HTTP_201_CREATED,
)
def create_schedule(
    terrarium_id: uuid.UUID,
    payload: LightingScheduleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LightingSchedule:
    return TerrariumService(db).create_schedule(terrarium_id, payload, current_user)


@router.patch("/{terrarium_id}/schedules/{schedule_id}", response_model=LightingScheduleRead)
def update_schedule(
    terrarium_id: uuid.UUID,
    schedule_id: uuid.UUID,
    payload: LightingScheduleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> LightingSchedule:
    return TerrariumService(db).update_schedule(terrarium_id, schedule_id, payload, current_user)


@router.delete("/{terrarium_id}/schedules/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(
    terrarium_id: uuid.UUID,
    schedule_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    TerrariumService(db).delete_schedule(terrarium_id, schedule_id, current_user)