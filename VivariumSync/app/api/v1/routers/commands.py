"""Маршрути журналу команд, постановки дозволених дій та негайної ручної зупинки."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_client_ip, get_current_user, get_locale
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.core.i18n import SupportedLocale
from Task2.VivariumSync.app.models.command import DeviceCommand
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.command import DeviceCommandRepository
from Task2.VivariumSync.app.schemas.command import (
    CommandCreateRequest,
    CommandRead,
    CommandStatus,
    CommandType,
    ManualStopRequest,
)
from Task2.VivariumSync.app.schemas.common import PaginatedResponse
from Task2.VivariumSync.app.services.access import get_terrarium_with_access
from Task2.VivariumSync.app.services.command import CommandService

router = APIRouter(prefix="/terrariums/{terrarium_id}/commands", tags=["commands"])


@router.get("", response_model=PaginatedResponse[CommandRead])
def list_commands(
    terrarium_id: uuid.UUID,
    device_id: uuid.UUID | None = Query(default=None),
    command_status: CommandStatus | None = Query(default=None, alias="status"),
    command_type: CommandType | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    locale: SupportedLocale = Depends(get_locale),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CommandRead]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    items, total = DeviceCommandRepository(db).list_by_terrarium(
        terrarium_id,
        device_id=device_id,
        status=command_status,
        command_type=command_type,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[CommandRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
        lang=locale,
        dir="ltr",
    )


@router.post("", response_model=CommandRead, status_code=status.HTTP_201_CREATED)
def create_command(
    terrarium_id: uuid.UUID,
    payload: CommandCreateRequest,
    ip_address: str | None = Depends(get_client_ip),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeviceCommand:
    return CommandService(db).create_command(
        terrarium_id,
        payload,
        current_user,
        ip_address=ip_address,
    )


@router.post("/manual-stop", response_model=CommandRead, status_code=status.HTTP_201_CREATED)
def trigger_manual_stop(
    terrarium_id: uuid.UUID,
    payload: ManualStopRequest,
    locale: SupportedLocale = Depends(get_locale),
    ip_address: str | None = Depends(get_client_ip),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeviceCommand:
    return CommandService(db).manual_stop(
        terrarium_id,
        payload,
        current_user,
        locale=locale,
        ip_address=ip_address,
    )