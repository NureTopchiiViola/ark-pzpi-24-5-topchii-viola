"""ORM-моделі журналу аудиту та реєстру метаданих TLS-сертифікатів."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    desc,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from Task2.VivariumSync.app.core.database import Base
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.models.types import BigIntPK, PortableINET, PortableJSON, UTCDateTime

if TYPE_CHECKING:
    from Task2.VivariumSync.app.models.user import User


class AuditLog(Base):
    """Незмінний запис журналу аудиту критичних дій користувачів і адміністраторів."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_created", desc("created_at_utc"), "actor_user_id"),
    )

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", name="fk_audit_logs_actor", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    ip_address: Mapped[str | None] = mapped_column(PortableINET, nullable=True)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    actor: Mapped[User | None] = relationship("User", back_populates="audit_logs")


class CertificateMeta(Base):
    __tablename__ = "certificates_meta"
    __table_args__ = (
        UniqueConstraint("fingerprint_sha256", name="uq_certificates_fingerprint"),
        CheckConstraint(
            "status IN ('active', 'expiring', 'expired', 'revoked')",
            name="ck_certificates_status",
        ),
        CheckConstraint(
            "valid_from_utc < valid_until_utc",
            name="ck_certificates_validity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", name="fk_certificates_user", ondelete="SET NULL"),
        nullable=True,
    )
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    issuer: Mapped[str] = mapped_column(String(255), nullable=False)
    fingerprint_sha256: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    valid_from_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    valid_until_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)

    registered_by: Mapped[User | None] = relationship(
        "User", back_populates="registered_certificates"
    )