"""Маршрути реєстрації IoT-вузлів і ротації ключів доступу шлюзів."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_client_ip, get_current_user
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.models.terrarium import Device
from Task2.VivariumSync.app.models.user import User
from Task2.VivariumSync.app.repositories.terrarium import DeviceRepository
from Task2.VivariumSync.app.schemas.terrarium import DeviceCreate, DeviceRead, DeviceUpdate, DeviceWithKeyRead
from Task2.VivariumSync.app.services.access import get_device_with_access, get_terrarium_with_access
from Task2.VivariumSync.app.services.terrarium import DeviceService

router = APIRouter(tags=["devices"])


@router.get("/terrariums/{terrarium_id}/devices", response_model=list[DeviceRead])
def list_terrarium_devices(
    terrarium_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Device]:
    get_terrarium_with_access(db, terrarium_id, current_user)
    return DeviceRepository(db).list_by_terrarium(terrarium_id)


@router.post(
    "/terrariums/{terrarium_id}/devices",
    response_model=DeviceWithKeyRead,
    status_code=status.HTTP_201_CREATED,
)
def create_device(
    terrarium_id: uuid.UUID,
    payload: DeviceCreate,
    ip_address: str | None = Depends(get_client_ip),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeviceWithKeyRead:
    return DeviceService(db).create_device(
        terrarium_id,
        payload,
        current_user,
        ip_address=ip_address,
    )


@router.get("/devices/{device_id}", response_model=DeviceRead)
def get_device(
    device_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Device:
    device, _ = get_device_with_access(db, device_id, current_user)
    return device


@router.patch("/devices/{device_id}", response_model=DeviceRead)
def update_device(
    device_id: uuid.UUID,
    payload: DeviceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Device:
    return DeviceService(db).update_device(device_id, payload, current_user)


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(
    device_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    DeviceService(db).delete_device(device_id, current_user)


@router.post("/devices/{device_id}/rotate-key", response_model=DeviceWithKeyRead)
def rotate_device_key(
    device_id: uuid.UUID,
    ip_address: str | None = Depends(get_client_ip),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DeviceWithKeyRead:
    return DeviceService(db).rotate_key(device_id, current_user, ip_address=ip_address)