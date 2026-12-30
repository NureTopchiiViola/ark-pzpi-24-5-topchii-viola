"""Pydantic-схеми постановки команд керування, ручної зупинки та ACK від шлюзу."""

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMBaseSchema, UTCDateTimeOut

CommandType = Literal["light", "fan", "config", "manual_stop"]
AllowedUserCommandType = Literal["light", "fan", "config"]
CommandStatus = Literal["pending", "sent", "acked", "failed", "cancelled"]


class CommandCreateRequest(BaseModel):
    """Постановка дозволеної команди керування або локального налаштування."""

    device_id: uuid.UUID
    command_type: AllowedUserCommandType
    payload_json: dict[str, Any] = Field(default_factory=dict)


class ManualStopRequest(BaseModel):
    """Запит на негайну ручну зупинку виконавчих механізмів пристрою."""

    device_id: uuid.UUID
    reason: str | None = Field(default=None, max_length=500)


class CommandAckRequest(BaseModel):
    """Підтвердження виконання або помилки команди від IoT-шлюзу."""

    status: Literal["acked", "failed"]
    ack_message: str | None = Field(default=None, max_length=1000)


class CommandRead(ORMBaseSchema):
    """Запис журналу команд керування та підтверджень."""

    id: uuid.UUID
    device_id: uuid.UUID
    issued_by_user_id: uuid.UUID | None
    command_type: CommandType
    payload_json: dict[str, Any]
    status: CommandStatus
    issued_at_utc: UTCDateTimeOut
    acked_at_utc: UTCDateTimeOut | None
    ack_message: str | None