from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
    desc,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from Task2.VivariumSync.app.core.database import Base
from Task2.VivariumSync.app.core.security import utc_now
from Task2.VivariumSync.app.models.types import PortableJSON, UTCDateTime

if TYPE_CHECKING:
    from Task2.VivariumSync.app.models.terrarium import Device, Terrarium
    from Task2.VivariumSync.app.models.user import User


class CareObservation(Base):
    """Ручний запис спостереження та догляду власника тераріуму."""

    __tablename__ = "care_observations"
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('feeding', 'molting', 'water_change', 'note')",
            name="ck_care_observations_event_type",
        ),
        Index("ix_observations_terrarium_time", "terrarium_id", desc("observed_at_utc")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    terrarium_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("terrariums.id", name="fk_observations_terrarium", ondelete="CASCADE"),
        nullable=False,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", name="fk_observations_author", ondelete="CASCADE"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(24), nullable=False)
    note_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    observed_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    terrarium: Mapped[Terrarium] = relationship("Terrarium", back_populates="observations")
    author: Mapped[User] = relationship("User", back_populates="observations")


class Alert(Base):
    """про відхилення мікроклімату, відкриту кришку або несправність."""

    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(
            "alert_type IN ('out_of_range', 'lid_open', 'offline', 'sensor_fault')",
            name="ck_alerts_type",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'critical')",
            name="ck_alerts_severity",
        ),
        CheckConstraint(
            "(is_resolved = FALSE AND resolved_at_utc IS NULL) "
            "OR (is_resolved = TRUE AND resolved_at_utc IS NOT NULL)",
            name="ck_alerts_resolved_consistency",
        ),
        Index(
            "ix_alerts_terrarium_open",
            "terrarium_id",
            desc("created_at_utc"),
            postgresql_where=text("is_resolved = FALSE"),
            sqlite_where=text("is_resolved = FALSE"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    terrarium_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("terrariums.id", name="fk_alerts_terrarium", ondelete="CASCADE"),
        nullable=False,
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", name="fk_alerts_device", ondelete="SET NULL"),
        nullable=True,
    )
    alert_type: Mapped[str] = mapped_column(String(24), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    message_key: Mapped[str] = mapped_column(String(100), nullable=False)
    context_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False, default=dict)
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    resolved_at_utc: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    terrarium: Mapped[Terrarium] = relationship("Terrarium", back_populates="alerts")
    device: Mapped[Device | None] = relationship("Device", back_populates="alerts")


class LLMSummary(Base):
    """підсумок відхилень (LLM)."""

    __tablename__ = "llm_summaries"
    __table_args__ = (
        CheckConstraint(
            "source_mode IN ('llm', 'template_fallback')",
            name="ck_llm_summaries_source_mode",
        ),
        CheckConstraint("language IN ('uk', 'en')", name="ck_llm_summaries_language"),
        CheckConstraint("period_start_utc < period_end_utc", name="ck_llm_summaries_period"),
        CheckConstraint("disclaimer_present = TRUE", name="ck_llm_summaries_disclaimer"),
        Index("ix_summaries_terrarium_period", "terrarium_id", desc("period_end_utc")),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    terrarium_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("terrariums.id", name="fk_summaries_terrarium", ondelete="CASCADE"),
        nullable=False,
    )
    period_start_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    period_end_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    source_mode: Mapped[str] = mapped_column(String(24), nullable=False)
    language: Mapped[str] = mapped_column(String(5), nullable=False)
    input_snapshot_json: Mapped[dict[str, Any]] = mapped_column(PortableJSON, nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    data_references_json: Mapped[list[dict[str, Any]]] = mapped_column(
        PortableJSON, nullable=False, default=list
    )
    disclaimer_present: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    terrarium: Mapped[Terrarium] = relationship("Terrarium", back_populates="llm_summaries")