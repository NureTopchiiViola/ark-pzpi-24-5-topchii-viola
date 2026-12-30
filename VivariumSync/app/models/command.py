from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from Task2.VivariumSync.app.core.database import Base
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.models.types import PortableJSON, UTCDateTime

if TYPE_CHECKING:
    from Task2.VivariumSync.app.models.terrarium import Device
    from Task2.VivariumSync.app.models.user import User


class DeviceCommand(Base):

    __tablename__ = "device_commands"
    __table_args__ = (
        CheckConstraint(
            "command_type IN ('light', 'fan', 'config', 'manual_stop')",
            name="ck_device_commands_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'sent', 'acked', 'failed', 'cancelled')",
            name="ck_device_commands_status",
        ),
        Index(
            "ix_commands_device_pending",
            "device_id",
            "issued_at_utc",
            postgresql_where=text("status = 'pending'"),
            sqlite_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", name="fk_commands_device", ondelete="CASCADE"),
        nullable=False,
    )
    issued_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", name="fk_commands_user", ondelete="SET NULL"),
        nullable=True,
    )
    command_type: Mapped[str] = mapped_column(String(16), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    issued_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    acked_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    ack_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    device: Mapped[Device] = relationship("Device", back_populates="commands")
    issued_by: Mapped[User | None] = relationship("User", back_populates="issued_commands")