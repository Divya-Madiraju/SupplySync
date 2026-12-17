import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { PayablesSummary, PaymentSchedule, VendorPayment } from "../types/enterprise";

const payTone = (status: string) => {
  if (status === "paid") return "success";
  if (status === "approved") return "info";
  if (status === "cancelled") return "danger";
  return "warning";
};

export const VendorPaymentsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("finance:write");
  const canApprove = hasPermission("finance:approve");

  const [payments, setPayments] = useState<VendorPayment[]>([]);
  const [schedules, setSchedules] = useState<PaymentSchedule[]>([]);
  const [summary, setSummary] = useState<PayablesSummary | null>(null);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    amount: "1000.00",
    payment_method: "ach",
    scheduled_date: "2026-12-30",
    notes: "",
  });

  const loadData = async (targetPage = page) => {
    setLoading(true);
    setError(null);
    try {
      const [sRes, pRes, schRes] = await Promise.all([
        apiRequest<PayablesSummary>("/finance/payables"),
        apiRequest<PaginatedResponse<VendorPayment>>(`/finance/payments?page=${targetPage}&page_size=15`),
        apiRequest<PaymentSchedule[]>("/finance/schedules"),
      ]);
      setSummary(sRes);
      setPayments(pRes.items);
      setMeta(pRes.meta);
      setSchedules(schRes);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData(page);
  }, [page]);

  const handleCreatePayment = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/finance/payments", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setForm((prev) => ({ ...prev, notes: "" }));
      await loadData(1);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const runAction = async (id: string, action: "approve" | "execute") => {
    setError(null);
    try {
      await apiRequest(`/finance/payments/${id}/${action}`, {
        method: "POST",
        body: action === "execute" ? JSON.stringify({ notes: "Executed from Finance console" }) : undefined,
      });
      await loadData(page);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const paymentCols: ColumnDef<VendorPayment>[] = [
    {
      key: "payment_number",
      header: "Payment #",
      render: (p) => <span className="font-mono text-xs font-semibold">{p.payment_number}</span>,
    },
    { key: "method", header: "Method", render: (p) => <span className="text-xs uppercase">{p.payment_method}</span> },
    { key: "amount", header: "Amount", render: (p) => <span className="font-mono text-xs">${p.amount}</span> },
    { key: "scheduled_date", header: "Scheduled", render: (p) => <span className="text-xs">{p.scheduled_date}</span> },
    { key: "status", header: "Status", render: (p) => <StatusBadge status={p.status} tone={payTone(p.status)} /> },
    {
      key: "actions",
      header: "Settlement",
      render: (p) =>
        canApprove ? (
          <div className="flex gap-1.5">
            {p.status === "pending_approval" && (
              <button
                onClick={() => void runAction(p.id, "approve")}
                className="rounded border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-700"
              >
                Approve
              </button>
            )}
            {p.status === "approved" && (
              <button
                onClick={() => void runAction(p.id, "execute")}
                className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
              >
                Execute Payment
              </button>
            )}
          </div>
        ) : null,
    },
  ];

  const scheduleCols: ColumnDef<PaymentSchedule>[] = [
    { key: "name", header: "Schedule", render: (s) => <span className="text-xs font-medium">{s.schedule_name}</span> },
    { key: "frequency", header: "Cadence", render: (s) => <span className="text-xs">{s.frequency} ({s.installment_count}x)</span> },
    { key: "total", header: "Total", render: (s) => <span className="font-mono text-xs">${s.total_amount}</span> },
    { key: "next", header: "Next Due", render: (s) => <span className="text-xs">{s.next_due_date}</span> },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Vendor Payments & Disbursement Schedules"
        subtitle="Approve vendor disbursements, settle purchase and freight invoices, and monitor installment schedules."
        actions={
          <Link
            to="/finance"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Finance & Budgets
          </Link>
        }
      />

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      {summary && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="PO Payables" value={`$${summary.outstanding_purchase_amount}`} />
          <KpiCard label="Freight Payables" value={`$${summary.outstanding_freight_amount}`} />
          <KpiCard label="Pending Disbursements" value={`$${summary.pending_payments_amount}`} />
          <KpiCard label="Paid Total" value={`$${summary.paid_payments_total}`} />
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <DataTable
            columns={paymentCols}
            rows={payments}
            rowKey={(p) => p.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No vendor payments queued."
          />
          <div className="space-y-2">
            <h2 className="text-sm font-semibold text-slate-900">Active Payment Schedules</h2>
            <DataTable
              columns={scheduleCols}
              rows={schedules}
              rowKey={(s) => s.id}
              loading={loading}
              emptyMessage="No recurring schedules active."
            />
          </div>
        </div>

        {canWrite && (
          <form onSubmit={handleCreatePayment} className="h-fit space-y-3 rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-slate-900">Schedule Vendor Payment</h2>
            <input
              required
              value={form.amount}
              onChange={(e) => setForm({ ...form, amount: e.target.value })}
              placeholder="Amount ($)"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <select
              value={form.payment_method}
              onChange={(e) => setForm({ ...form, payment_method: e.target.value })}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value="ach">ACH</option>
              <option value="wire">Wire</option>
              <option value="check">Check</option>
              <option value="virtual_card">Virtual Card</option>
            </select>
            <input
              type="date"
              required
              value={form.scheduled_date}
              onChange={(e) => setForm({ ...form, scheduled_date: e.target.value })}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <button type="submit" className="w-full rounded bg-brand-600 px-3 py-2 text-xs font-semibold text-white">
              Queue Payment
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
