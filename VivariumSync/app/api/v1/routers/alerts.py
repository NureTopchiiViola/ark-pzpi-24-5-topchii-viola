"""Маршрути перегляду та опрацювання сповіщень про відхилення й несправності."""

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_current_user, get_locale
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.i18n import SupportedLocale
from Task2.VivariumSync.app.models.observation import Alert
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.observation import AlertRepository
from Task2.VivariumSync.app.schemas.common import PaginatedResponse
from Task2.VivariumSync.app.schemas.observation import AlertRead, AlertSeverity
from Task2.VivariumSync.app.services.access import get_terrarium_with_access
from Task2.VivariumSync.app.services.observation import AlertService

router = APIRouter(prefix="/terrariums/{terrarium_id}/alerts", tags=["alerts"])


@router.get("", response_model=PaginatedResponse[AlertRead])
def list_alerts(
    terrarium_id: uuid.UUID,
    is_resolved: bool | None = Query(default=None),
    severity: AlertSeverity | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AlertRead]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    items, total = AlertRepository(db).list_by_terrarium(
        terrarium_id,
        is_resolved=is_resolved,
        severity=severity,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[AlertRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.patch("/{alert_id}/resolve", response_model=AlertRead)
def resolve_alert(
    terrarium_id: uuid.UUID,
    alert_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Alert:
    return AlertService(db).resolve(terrarium_id, alert_id, current_user)