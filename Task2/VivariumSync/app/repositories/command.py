"""Репозиторій журналу команд керування та черги опитування для IoT-шлюзу."""

import uuid

from sqlalchemy import asc, desc, select, update
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models.command import DeviceCommand
from app.models.terrarium import Device
from app.repositories.base import BaseRepository


class DeviceCommandRepository(BaseRepository[DeviceCommand]):
    """Керування життєвим циклом команд: pending -> sent -> acked/failed або cancelled."""

    def __init__(self, db: Session) -> None:
        super().__init__(db, DeviceCommand)

    def get_by_id_and_device(
        self,
        command_id: uuid.UUID,
        device_id: uuid.UUID,
    ) -> DeviceCommand | None:
        stmt = select(DeviceCommand).where(
            DeviceCommand.id == command_id,
            DeviceCommand.device_id == device_id,
        )
        return self.db.scalar(stmt)

    def list_by_terrarium(
        self,
        terrarium_id: uuid.UUID,
        *,
        device_id: uuid.UUID | None = None,
        status: str | None = None,
        command_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DeviceCommand], int]:
        stmt = (
            select(DeviceCommand)
            .join(Device, DeviceCommand.device_id == Device.id)
            .where(Device.terrarium_id == terrarium_id)
        )
        if device_id is not None:
            stmt = stmt.where(DeviceCommand.device_id == device_id)
        if status is not None:
            stmt = stmt.where(DeviceCommand.status == status)
        if command_type is not None:
            stmt = stmt.where(DeviceCommand.command_type == command_type)

        total = self.count_query(stmt)
        stmt = stmt.order_by(desc(DeviceCommand.issued_at_utc))
        items = list(self.db.scalars(stmt.limit(limit).offset(offset)).all())
        return items, total

    def fetch_and_mark_pending(
        self,
        device_id: uuid.UUID,
        *,
        limit: int = 20,
        commit: bool = True,
    ) -> list[DeviceCommand]:
        """Атомарно забирає очікувані команди пристрою та переводить їх у статус 'sent'."""
        stmt = (
            select(DeviceCommand)
            .where(
                DeviceCommand.device_id == device_id,
                DeviceCommand.status == "pending",
            )
            .order_by(asc(DeviceCommand.issued_at_utc))
            .limit(limit)
        )
        commands = list(self.db.scalars(stmt).all())
        for command in commands:
            command.status = "sent"
        if commands:
            if commit:
                self._safe_commit()
                for command in commands:
                    self.db.refresh(command)
            else:
                self._safe_flush()
        return commands

    def cancel_pending_for_device(
        self,
        device_id: uuid.UUID,
        *,
        commit: bool = False,
    ) -> int:
        """Скасовує всі ще не відправлені команди перед негайною ручною зупинкою."""
        stmt = (
            update(DeviceCommand)
            .where(
                DeviceCommand.device_id == device_id,
                DeviceCommand.status == "pending",
            )
            .values(status="cancelled")
        )
        result = self.db.execute(stmt)
        if commit:
            self._safe_commit()
        else:
            self._safe_flush()
        return int(result.rowcount or 0)

    def acknowledge(
        self,
        command: DeviceCommand,
        *,
        status: str,
        ack_message: str | None = None,
        commit: bool = True,
    ) -> DeviceCommand:
        command.status = status
        command.acked_at_utc = utc_now()
        command.ack_message = ack_message
        return self.save(command, commit=commit)