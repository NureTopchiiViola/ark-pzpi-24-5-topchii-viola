"""Маршрути перегляду архіву телеметрії та добових статистичних агрегатів."""

import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import (
    get_current_user,
    get_locale,
    normalize_utc_param,
    resolve_unit_system,
)
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.exceptions import NotImplementedFeatureError
from Task2.VivariumSync.app.core.i18n import SupportedLocale
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.telemetry import DailyAggregateRepository, TelemetryRepository
from Task2.VivariumSync.app.schemas.common import PaginatedResponse, SortOrder, UnitSystem
from Task2.VivariumSync.app.schemas.telemetry import (
    DailyAggregateRead,
    RecalculateAggregatesRequest,
    TelemetryRead,
)
from Task2.VivariumSync.app.services.access import get_terrarium_with_access
from Task2.VivariumSync.app.services.telemetry import to_aggregate_read, to_telemetry_read

router = APIRouter(prefix="/terrariums/{terrarium_id}", tags=["telemetry"])


@router.get("/telemetry", response_model=PaginatedResponse[TelemetryRead])
def list_telemetry(
    terrarium_id: uuid.UUID,
    zone_id: uuid.UUID | None = Query(default=None),
    date_from: datetime | None = Query(default=None, alias="from"),
    date_to: datetime | None = Query(default=None, alias="to"),
    is_buffered: bool | None = Query(default=None),
    units: UnitSystem | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    order: SortOrder = "desc",
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TelemetryRead]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    resolved_units = resolve_unit_system(units, current_user)
    items, total = TelemetryRepository(db).list_by_terrarium(
        terrarium_id,
        zone_id=zone_id,
        date_from=normalize_utc_param(date_from),
        date_to=normalize_utc_param(date_to),
        is_buffered=is_buffered,
        limit=limit,
        offset=offset,
        order=order,
    )
    return PaginatedResponse(
        items=[to_telemetry_read(item, resolved_units) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.get("/aggregates/daily", response_model=PaginatedResponse[DailyAggregateRead])
def list_daily_aggregates(
    terrarium_id: uuid.UUID,
    zone_id: uuid.UUID | None = Query(default=None),
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
    units: UnitSystem | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=366),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[DailyAggregateRead]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    resolved_units = resolve_unit_system(units, current_user)
    items, total = DailyAggregateRepository(db).list_by_terrarium(
        terrarium_id,
        zone_id=zone_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[to_aggregate_read(item, resolved_units) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.post("/aggregates/daily/recalculate", status_code=501)
def recalculate_daily_aggregates(
    terrarium_id: uuid.UUID,
    _payload: RecalculateAggregatesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Контракт зарезервовано для математичного оброблення даних у ЛР №3."""
    get_terrarium_with_access(db, terrarium_id, current_user)
    raise NotImplementedFeatureError("daily_aggregates_recalculation")