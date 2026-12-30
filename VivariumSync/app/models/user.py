"""ORM-моделі облікових записів користувачів і токенів оновлення сесій."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from Task2.VivariumSync.app.core.database import Base
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.models.types import UTCDateTime

if TYPE_CHECKING:
    from Task2.VivariumSync.app.models.admin import AuditLog, CertificateMeta
    from Task2.VivariumSync.app.models.command import DeviceCommand
    from Task2.VivariumSync.app.models.observation import CareObservation
    from Task2.VivariumSync.app.models.terrarium import ConditionProfile, Terrarium


class User(Base):
    """власник тераріуму або системний адміністратор."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint("role IN ('owner', 'admin')", name="ck_users_role"),
        CheckConstraint("locale IN ('uk', 'en')", name="ck_users_locale"),
        CheckConstraint(
            "unit_system IN ('metric', 'imperial')",
            name="ck_users_unit_system",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="owner")
    locale: Mapped[str] = mapped_column(String(5), nullable=False, default="uk")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    unit_system: Mapped[str] = mapped_column(String(16), nullable=False, default="metric")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    refresh_tokens: Mapped[list[RefreshToken]] = relationship(
        "RefreshToken", back_populates="user", passive_deletes=True
    )
    terrariums: Mapped[list[Terrarium]] = relationship(
        "Terrarium", back_populates="owner", passive_deletes=True
    )
    condition_profiles: Mapped[list[ConditionProfile]] = relationship(
        "ConditionProfile", back_populates="creator", passive_deletes=True
    )
    issued_commands: Mapped[list[DeviceCommand]] = relationship(
        "DeviceCommand", back_populates="issued_by", passive_deletes=True
    )
    observations: Mapped[list[CareObservation]] = relationship(
        "CareObservation", back_populates="author", passive_deletes=True
    )
    audit_logs: Mapped[list[AuditLog]] = relationship(
        "AuditLog", back_populates="actor", passive_deletes=True
    )
    registered_certificates: Mapped[list[CertificateMeta]] = relationship(
        "CertificateMeta", back_populates="registered_by", passive_deletes=True
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
        Index(
            "ix_refresh_tokens_user_active",
            "user_id",
            postgresql_where=text("revoked_at_utc IS NULL"),
            sqlite_where=text("revoked_at_utc IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", name="fk_refresh_tokens_user", ondelete="CASCADE"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    user: Mapped[User] = relationship("User", back_populates="refresh_tokens")