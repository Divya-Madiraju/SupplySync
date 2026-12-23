"""ORM models for Background Jobs, Dead-Letter Tracking, and Scheduled Reports."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class BackgroundJobRecord(Base, TimestampMixin, TenantMixin):
    """Persistent execution ledger paired with the Redis background job queue & DLQ."""

    __tablename__ = "background_job_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key", name="uq_jobs_org_idempotency"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="queued", index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retries: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    next_run_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    worker_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    correlation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    requested_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    result_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dlq_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class ScheduledReportConfig(Base, TimestampMixin, TenantMixin):
    """Configurable recurring report schedule definition per organization."""

    __tablename__ = "scheduled_report_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    report_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    cadence: Mapped[str] = mapped_column(String(24), nullable=False, default="daily")
    delivery_channels_json: Mapped[str] = mapped_column(Text, nullable=False, default='["in_app"]')
    recipients_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    next_run_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    runs: Mapped[list["ScheduledReportRun"]] = relationship(
        back_populates="config",
        cascade="all, delete-orphan",
        order_by="ScheduledReportRun.created_at.desc()",
    )


class ScheduledReportRun(Base, TimestampMixin, TenantMixin):
    """Immutable execution snapshot & CSV output for scheduled/manual report runs."""

    __tablename__ = "scheduled_report_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_config_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scheduled_report_configs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_type: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed", index=True)
    triggered_by: Mapped[str] = mapped_column(String(24), nullable=False, default="manual")
    correlation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    csv_content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    config: Mapped[ScheduledReportConfig] = relationship(back_populates="runs")
