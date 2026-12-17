"""Contract Lifecycle Management ORM models extending SupplierContract."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now

if TYPE_CHECKING:
    from app.models.supplier import SupplierContract


class ContractVersion(Base, TimestampMixin, TenantMixin):
    """Immutable version snapshot of a supplier contract's commercial terms."""

    __tablename__ = "contract_versions"
    __table_args__ = (
        UniqueConstraint("contract_id", "version_number", name="uq_contract_ver_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    contract_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("supplier_contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    change_summary: Mapped[str] = mapped_column(String(240), nullable=False)
    terms_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    contract: Mapped["SupplierContract"] = relationship(back_populates="versions")


class ContractDocument(Base, TimestampMixin, TenantMixin):
    """Supporting legal/MSA/SLA document attached to a supplier contract."""

    __tablename__ = "contract_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    contract_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("supplier_contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_type: Mapped[str] = mapped_column(String(48), nullable=False, default="msa")
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    uploaded_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    contract: Mapped["SupplierContract"] = relationship(back_populates="documents")


class ContractAuditEvent(Base, TenantMixin):
    """Contract-level lifecycle audit trail (creation, amendments, approvals, renewals)."""

    __tablename__ = "contract_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    contract_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("supplier_contracts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    actor_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    summary: Mapped[str] = mapped_column(String(255), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    contract: Mapped["SupplierContract"] = relationship(back_populates="audit_events")
