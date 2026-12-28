from datetime import datetime

from sqlalchemy import String, Text, DateTime, Index
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class Incident(Base):

    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True
    )

    fingerprint: Mapped[str] = mapped_column(
        String(128), nullable=False, index=True
    )

    alertname: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    namespace: Mapped[str] = mapped_column(
        String(63), nullable=False
    )

    pod: Mapped[str] = mapped_column(
        String(253), nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )

    alert_status: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    result: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )

    error: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    __table_args__ = (
        Index("ix_incidents_created_at", "created_at"),
    )


from sqlalchemy import ForeignKey


class Remediation(Base):

    __tablename__ = "remediations"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True
    )

    incident_id: Mapped[str] = mapped_column(
        ForeignKey("incidents.id"),
        nullable=False,
        index=True,
    )

    action: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    namespace: Mapped[str] = mapped_column(
        String(63), nullable=False
    )

    deployment: Mapped[str] = mapped_column(
        String(253), nullable=False
    )

    parameters: Mapped[dict] = mapped_column(
        JSONB, nullable=False
    )

    rationale: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), nullable=False, index=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    approved_by: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    decision_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    decision_reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    execution_result: Mapped[dict | None] = mapped_column(
        JSONB, nullable=True
    )

    recovery_status: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )
