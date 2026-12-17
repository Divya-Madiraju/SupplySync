"""Supply Chain Financial Management ORM models linking PurchaseInvoice and FreightInvoice."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TenantMixin, TimestampMixin, generate_uuid, utc_now


class VendorPayment(Base, TimestampMixin, TenantMixin):
    """Vendor or carrier payment linked to existing PurchaseInvoice or FreightInvoice records."""

    __tablename__ = "vendor_payments"
    __table_args__ = (
        UniqueConstraint("organization_id", "payment_number", name="uq_vendor_payment_org_num"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    payment_number: Mapped[str] = mapped_column(String(50), nullable=False)
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    purchase_invoice_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_invoices.id", ondelete="SET NULL"), nullable=True, index=True
    )
    freight_invoice_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("freight_invoices.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approved_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    payment_method: Mapped[str] = mapped_column(String(24), nullable=False, default="ach")
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_approval")
    reference_code: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class PaymentSchedule(Base, TimestampMixin, TenantMixin):
    """Installment or recurring payment schedule tied to supplier or freight invoices."""

    __tablename__ = "payment_schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    schedule_name: Mapped[str] = mapped_column(String(120), nullable=False)
    supplier_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    purchase_invoice_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_invoices.id", ondelete="SET NULL"), nullable=True
    )
    freight_invoice_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("freight_invoices.id", ondelete="SET NULL"), nullable=True
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    installment_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    frequency: Mapped[str] = mapped_column(String(24), nullable=False, default="monthly")
    next_due_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class InvoiceReconciliation(Base, TimestampMixin, TenantMixin):
    """3-way PO/GRN/Invoice or freight tariff-vs-billed invoice reconciliation record."""

    __tablename__ = "invoice_reconciliations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    reconciliation_type: Mapped[str] = mapped_column(String(24), nullable=False, default="purchase_3way")
    purchase_invoice_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_invoices.id", ondelete="SET NULL"), nullable=True, index=True
    )
    purchase_order_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("purchase_orders.id", ondelete="SET NULL"), nullable=True
    )
    goods_receipt_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("goods_receipts.id", ondelete="SET NULL"), nullable=True
    )
    freight_invoice_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("freight_invoices.id", ondelete="SET NULL"), nullable=True, index=True
    )
    expected_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    invoiced_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    variance_amount: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False)
    match_status: Mapped[str] = mapped_column(String(24), nullable=False, default="matched")
    reconciled_by_user_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reconciled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
