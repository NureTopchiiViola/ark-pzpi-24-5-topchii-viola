"""Маршрути власних профілів умов і перегляду системних шаблонів (/api/v1/profiles)."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_current_user, get_locale
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.i18n import SupportedLocale
from Task2.VivariumSync.app.models.terrarium import ConditionProfile
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.terrarium import ConditionProfileRepository
from Task2.VivariumSync.app.schemas.common import PaginatedResponse
from Task2.VivariumSync.app.schemas.terrarium import (
    ConditionProfileCreate,
    ConditionProfileRead,
    ConditionProfileUpdate,
)
from Task2.VivariumSync.app.services.access import get_profile_for_read
from Task2.VivariumSync.app.services.terrarium import ConditionProfileService

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("", response_model=PaginatedResponse[ConditionProfileRead])
def list_profiles(
    is_template: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ConditionProfileRead]:
    items, total = ConditionProfileRepository(db).list_accessible(
        user_id=current_user.id,
        is_admin=(current_user.role == "admin"),
        is_template=is_template,
        limit=limit,
        offset=offset,
        locale=locale,
    )
    return PaginatedResponse(
        items=[ConditionProfileRead.model_validate(p) for p in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.post("", response_model=ConditionProfileRead, status_code=status.HTTP_201_CREATED)
def create_profile(
    payload: ConditionProfileCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConditionProfile:
    return ConditionProfileService(db).create_profile(payload, current_user, is_template=False)


@router.get("/{profile_id}", response_model=ConditionProfileRead)
def get_profile(
    profile_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConditionProfile:
    return get_profile_for_read(db, profile_id, current_user)


@router.patch("/{profile_id}", response_model=ConditionProfileRead)
def update_profile(
    profile_id: uuid.UUID,
    payload: ConditionProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConditionProfile:
    return ConditionProfileService(db).update_profile(profile_id, payload, current_user)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_profile(
    profile_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    ConditionProfileService(db).delete_profile(profile_id, current_user)