"""Маршрути взаємодії локального IoT-шлюзу із сервером (/api/v1/iot, X-Device-Key)."""

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from Task2.VivariumSync.app.api.deps import get_current_device
from Task2.VivariumSync.app.core.database import get_db
from Task2.VivariumSync.app.models.command import DeviceCommand
from Task2.VivariumSync.app.models.terrarium import Device
from Task2.VivariumSync.app.schemas.command import CommandAckRequest, CommandRead
from Task2.VivariumSync.app.schemas.telemetry import (
    TelemetryBatchIngestRequest,
    TelemetryBatchIngestResponse,
    TelemetryIngestItem,
    TelemetryRead,
)
from Task2.VivariumSync.app.services.command import CommandService
from Task2.VivariumSync.app.services.telemetry import TelemetryService, to_telemetry_read

router = APIRouter(prefix="/iot", tags=["iot"])


@router.post("/telemetry", response_model=TelemetryRead, status_code=status.HTTP_201_CREATED)
def ingest_single_telemetry(
    payload: TelemetryIngestItem,
    device: Device = Depends(get_current_device),
    db: Session = Depends(get_db),
) -> TelemetryRead:
    record = TelemetryService(db).ingest_single(device, payload)
    return to_telemetry_read(record, unit_system="metric")


@router.post(
    "/telemetry/batch",
    response_model=TelemetryBatchIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
def ingest_batch_telemetry(
    payload: TelemetryBatchIngestRequest,
    device: Device = Depends(get_current_device),
    db: Session = Depends(get_db),
) -> TelemetryBatchIngestResponse:
    return TelemetryService(db).ingest_batch(device, payload.records)


@router.get("/commands/pending", response_model=list[CommandRead])
def get_pending_commands(
    device: Device = Depends(get_current_device),
    db: Session = Depends(get_db),
) -> list[DeviceCommand]:
    return CommandService(db).fetch_pending_for_device(device)


@router.post("/commands/{command_id}/ack", response_model=CommandRead)
def acknowledge_command(
    command_id: uuid.UUID,
    payload: CommandAckRequest,
    device: Device = Depends(get_current_device),
    db: Session = Depends(get_db),
) -> DeviceCommand:
    return CommandService(db).acknowledge_for_device(device, command_id, payload)