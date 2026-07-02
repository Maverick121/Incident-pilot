from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="SEV-3")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new")
    workflow_stage: Mapped[str] = mapped_column(String(32), nullable=False, default="new")
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="manual")
    service: Mapped[str] = mapped_column(String(128), nullable=False, default="unknown")
    cluster: Mapped[str] = mapped_column(String(128), nullable=False, default="unknown")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    commander: Mapped[str] = mapped_column(String(128), nullable=False, default="Incident Commander")
    slack_channel_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    slack_channel_id: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    zoom_meeting_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    zoom_meeting_id: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    responders: Mapped[str] = mapped_column(Text, nullable=False, default="")
    triage_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    rca_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    rca_recommendation: Mapped[str] = mapped_column(Text, nullable=False, default="")
    postmortem_markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    triaged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rca_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    postmortem_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    evidence_items: Mapped[list["EvidenceItem"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="EvidenceItem.created_at.asc()",
    )
    timeline_events: Mapped[list["TimelineEvent"]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        order_by="TimelineEvent.created_at.asc()",
    )


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(String(36), ForeignKey("incidents.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident: Mapped[Incident] = relationship(back_populates="evidence_items")


class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(String(36), ForeignKey("incidents.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    incident: Mapped[Incident] = relationship(back_populates="timeline_events")