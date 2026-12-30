"""Спільні перевірки прав доступу (RBAC та захист від IDOR)."""

import uuid

from sqlalchemy.orm import Session

from Task2.VivariumSync.app.core.exceptions import ForbiddenError, NotFoundError
from Task2.VivariumSync.app.models.terrarium import ConditionProfile, Device, Terrarium
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.terrarium import (
    ConditionProfileRepository,
    DeviceRepository,
    TerrariumRepository,
)


def get_terrarium_with_access(
    db: Session,
    terrarium_id: uuid.UUID,
    user: User,
) -> Terrarium:
    """Повертає тераріум лише власнику або адміністратору; інакше 404/403."""
    terrarium = TerrariumRepository(db).get_by_id(terrarium_id)
    if terrarium is None:
        raise NotFoundError("terrarium")
    if user.role != "admin" and terrarium.owner_id != user.id:
        raise ForbiddenError(details={"resource": "terrarium"})
    return terrarium


def get_device_with_access(
    db: Session,
    device_id: uuid.UUID,
    user: User,
) -> tuple[Device, Terrarium]:
    """Повертає пристрій і пов'язаний тераріум після перевірки прав доступу."""
    device = DeviceRepository(db).get_by_id(device_id)
    if device is None:
        raise NotFoundError("device")
    terrarium = get_terrarium_with_access(db, device.terrarium_id, user)
    return device, terrarium


def get_profile_for_read(
    db: Session,
    profile_id: uuid.UUID,
    user: User,
) -> ConditionProfile:
    """Дозволяє читати власні профілі та системні шаблони (адміністратору — усі)."""
    profile = ConditionProfileRepository(db).get_by_id(profile_id)
    if profile is None:
        raise NotFoundError("condition_profile")
    if (
        user.role != "admin"
        and not profile.is_template
        and profile.created_by_user_id != user.id
    ):
        raise ForbiddenError(details={"resource": "condition_profile"})
    return profile