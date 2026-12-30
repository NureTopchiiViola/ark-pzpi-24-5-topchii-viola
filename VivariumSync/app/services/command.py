"""Сервіс постановки дозволених команд, ручної зупинки та обробки ACK від шлюзу."""

import uuid

from sqlalchemy.orm import Session

from VivariumSync.app.core.exceptions import BadRequestError, NotFoundError
from VivariumSync.app.core.i18n import translate
from VivariumSync.app.core.security import utc_now
from VivariumSync.app.models.command import DeviceCommand
from VivariumSync.app.models.terrarium import Device
from VivariumSync.app.models.user import User
from VivariumSync.app.repositories.admin import AuditLogRepository
from VivariumSync.app.repositories.command import DeviceCommandRepository
from VivariumSync.app.repositories.terrarium import ConditionProfileRepository, DeviceRepository
from VivariumSync.app.schemas.command import CommandAckRequest, CommandCreateRequest, ManualStopRequest
from VivariumSync.app.services.access import get_terrarium_with_access


class CommandService:
    """Контролює допустимість команд керування та фіксує аудит виконання."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.commands = DeviceCommandRepository(db)
        self.devices = DeviceRepository(db)
        self.profiles = ConditionProfileRepository(db)
        self.audit = AuditLogRepository(db)

    def _get_terrarium_device(
        self,
        terrarium_id: uuid.UUID,
        device_id: uuid.UUID,
    ) -> Device:
        device = self.devices.get_by_id(device_id)
        if device is None or device.terrarium_id != terrarium_id:
            raise NotFoundError("device")
        return device

    def create_command(
        self,
        terrarium_id: uuid.UUID,
        payload: CommandCreateRequest,
        user: User,
        *,
        ip_address: str | None = None,
    ) -> DeviceCommand:
        terrarium = get_terrarium_with_access(self.db, terrarium_id, user)
        device = self._get_terrarium_device(terrarium_id, payload.device_id)

        if payload.command_type == "fan" and terrarium.condition_profile_id is not None:
            profile = self.profiles.get_by_id(terrarium.condition_profile_id)
            requested_mode = payload.payload_json.get("mode")
            if (
                profile is not None
                and profile.allowed_ventilation_modes
                and requested_mode is not None
            ):
                normalized = str(requested_mode).strip().lower()
                if normalized not in profile.allowed_ventilation_modes:
                    raise BadRequestError(
                        "VENTILATION_MODE_FORBIDDEN",
                        {
                            "mode": normalized,
                            "allowed": profile.allowed_ventilation_modes,
                        },
                    )

        command = DeviceCommand(
            device_id=device.id,
            issued_by_user_id=user.id,
            command_type=payload.command_type,
            payload_json=payload.payload_json,
            status="pending",
        )
        self.commands.save(command, commit=False)
        self.audit.record(
            actor_user_id=user.id,
            action="command.create",
            entity_type="device_command",
            entity_id=str(command.id),
            details_json={
                "device_id": str(device.id),
                "command_type": command.command_type,
            },
            ip_address=ip_address,
            commit=True,
        )
        self.db.refresh(command)
        return command

    def manual_stop(
        self,
        terrarium_id: uuid.UUID,
        payload: ManualStopRequest,
        user: User,
        *,
        locale: str = "uk",
        ip_address: str | None = None,
    ) -> DeviceCommand:
        get_terrarium_with_access(self.db, terrarium_id, user)
        device = self._get_terrarium_device(terrarium_id, payload.device_id)

        cancelled_count = self.commands.cancel_pending_for_device(device.id, commit=False)
        reason = payload.reason or translate("MANUAL_STOP_NOTE", locale)
        command = DeviceCommand(
            device_id=device.id,
            issued_by_user_id=user.id,
            command_type="manual_stop",
            payload_json={"reason": reason, "safe_state": "actuators_off"},
            status="pending",
        )
        self.commands.save(command, commit=False)
        self.audit.record(
            actor_user_id=user.id,
            action="command.manual_stop",
            entity_type="device_command",
            entity_id=str(command.id),
            details_json={
                "device_id": str(device.id),
                "cancelled_pending": cancelled_count,
            },
            ip_address=ip_address,
            commit=True,
        )
        self.db.refresh(command)
        return command

    def fetch_pending_for_device(self, device: Device) -> list[DeviceCommand]:
        self.devices.touch_last_seen(device, seen_at_utc=utc_now(), commit=False)
        return self.commands.fetch_and_mark_pending(device.id, commit=True)

    def acknowledge_for_device(
        self,
        device: Device,
        command_id: uuid.UUID,
        payload: CommandAckRequest,
    ) -> DeviceCommand:
        command = self.commands.get_by_id_and_device(command_id, device.id)
        if command is None:
            raise NotFoundError("device_command")
        self.devices.touch_last_seen(device, seen_at_utc=utc_now(), commit=False)
        return self.commands.acknowledge(
            command,
            status=payload.status,
            ack_message=payload.ack_message,
            commit=True,
        )