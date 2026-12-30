"""Маршрути журналу ручних спостережень і догляду власника."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_current_user, get_locale, normalize_utc_param
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.i18n import SupportedLocale
from Task2.VivariumSync.app.models.observation import CareObservation
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.observation import CareObservationRepository
from Task2.VivariumSync.app.schemas.common import PaginatedResponse
from Task2.VivariumSync.app.schemas.observation import (
    ObservationCreate,
    ObservationEventType,
    ObservationRead,
    ObservationUpdate,
)
from Task2.VivariumSync.app.services.access import get_terrarium_with_access
from Task2.VivariumSync.app.services.observation import ObservationService

router = APIRouter(prefix="/terrariums/{terrarium_id}/observations", tags=["observations"])


@router.get("", response_model=PaginatedResponse[ObservationRead])
def list_observations(
    terrarium_id: uuid.UUID,
    event_type: ObservationEventType | None = Query(default=None),
    date_from: datetime | None = Query(default=None, alias="from"),
    date_to: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ObservationRead]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    items, total = CareObservationRepository(db).list_by_terrarium(
        terrarium_id,
        event_type=event_type,
        date_from=normalize_utc_param(date_from),
        date_to=normalize_utc_param(date_to),
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[ObservationRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.post("", response_model=ObservationRead, status_code=status.HTTP_201_CREATED)
def create_observation(
    terrarium_id: uuid.UUID,
    payload: ObservationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CareObservation:
    return ObservationService(db).create(terrarium_id, payload, current_user)


@router.get("/{obs_id}", response_model=ObservationRead)
def get_observation(
    terrarium_id: uuid.UUID,
    obs_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CareObservation:
    return ObservationService(db).get_one(terrarium_id, obs_id, current_user)


@router.patch("/{obs_id}", response_model=ObservationRead)
def update_observation(
    terrarium_id: uuid.UUID,
    obs_id: uuid.UUID,
    payload: ObservationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CareObservation:
    return ObservationService(db).update(terrarium_id, obs_id, payload, current_user)


@router.delete("/{obs_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_observation(
    terrarium_id: uuid.UUID,
    obs_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    ObservationService(db).delete(terrarium_id, obs_id, current_user)