import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { FreightInvoice, FreightRate } from "../types/logistics";

interface FreightAuditReport {
  total_invoices: number;
  approved_count: number;
  disputed_count: number;
  paid_count: number;
  total_estimated_amount: string;
  total_billed_amount: string;
  total_variance_amount: string;
  total_expenses_amount: string;
}

interface FreightEstimate {
  base_fee: string;
  distance_charge: string;
  weight_charge: string;
  fuel_surcharge: string;
  toll_and_extras: string;
  estimated_total_cost: string;
  cost_per_km: string;
  currency: string;
  rate_applied: string;
}

const invoiceTone = (s: string) => {
  if (s === "approved" || s === "paid") return "success";
  if (s === "disputed") return "danger";
  return "warning";
};

export const FreightManagementPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("freight:write");

  const [rates, setRates] = useState<FreightRate[]>([]);
  const [invoices, setInvoices] = useState<FreightInvoice[]>([]);
  const [auditReport, setAuditReport] = useState<FreightAuditReport | null>(null);
  const [invMeta, setInvMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [estimate, setEstimate] = useState<FreightEstimate | null>(null);
  const [estForm, setEstForm] = useState({
    freight_rate_id: "",
    distance_km: "850",
    weight_kg: "4200",
    toll_amount: "45",
  });

  const [rateForm, setRateForm] = useState({
    rate_name: "",
    origin_region: "US-East",
    destination_region: "US-Midwest",
    transport_mode: "road",
    base_fee: "150",
    rate_per_km: "1.90",
    fuel_surcharge_pct: "12.5",
  });

  const loadData = async (targetPage = page) => {
    setLoading(true);
    setError(null);
    try {
      const [rateRes, invRes, reportRes] = await Promise.all([
        apiRequest<PaginatedResponse<FreightRate>>("/freight/rates?page=1&page_size=25"),
        apiRequest<PaginatedResponse<FreightInvoice>>(`/freight/invoices?page=${targetPage}&page_size=15`),
        apiRequest<FreightAuditReport>("/freight/audit-report"),
      ]);
      setRates(rateRes.items);
      setInvoices(invRes.items);
      setInvMeta(invRes.meta);
      setAuditReport(reportRes);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData(page);
  }, [page]);

  const handleEstimate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await apiRequest<FreightEstimate>("/freight/estimate", {
        method: "POST",
        body: JSON.stringify({
          freight_rate_id: estForm.freight_rate_id || null,
          distance_km: estForm.distance_km,
          weight_kg: estForm.weight_kg,
          toll_amount: estForm.toll_amount,
        }),
      });
      setEstimate(res);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCreateRate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<FreightRate>("/freight/rates", {
        method: "POST",
        body: JSON.stringify({
          rate_name: rateForm.rate_name.trim(),
          origin_region: rateForm.origin_region.trim(),
          destination_region: rateForm.destination_region.trim(),
          transport_mode: rateForm.transport_mode,
          base_fee: rateForm.base_fee,
          rate_per_km: rateForm.rate_per_km,
          fuel_surcharge_pct: rateForm.fuel_surcharge_pct,
        }),
      });
      setRateForm((p) => ({ ...p, rate_name: "" }));
      await loadData(page);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleMarkPaid = async (invoiceId: string) => {
    setError(null);
    try {
      await apiRequest(`/freight/invoices/${invoiceId}/pay`, {
        method: "POST",
        body: JSON.stringify({ payment_reference: `ACH-${Date.now().toString().slice(-6)}` }),
      });
      await loadData(page);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const invoiceColumns: ColumnDef<FreightInvoice>[] = [
    {
      key: "number",
      header: "Invoice #",
      render: (inv) => (
        <div>
          <div className="font-semibold text-slate-900">{inv.invoice_number}</div>
          <div className="text-xs text-slate-500">Due: {inv.due_date}</div>
        </div>
      ),
    },
    {
      key: "estimated",
      header: "Estimated",
      align: "right",
      render: (inv) => `${inv.currency} ${Number(inv.estimated_amount).toFixed(2)}`,
    },
    {
      key: "billed",
      header: "Billed",
      align: "right",
      render: (inv) => `${inv.currency} ${Number(inv.billed_amount).toFixed(2)}`,
    },
    {
      key: "variance",
      header: "Variance",
      align: "right",
      render: (inv) => (
        <span className={Number(inv.variance_amount) > 0 ? "font-semibold text-red-700" : "text-slate-700"}>
          {inv.currency} {Number(inv.variance_amount).toFixed(2)}
        </span>
      ),
    },
    {
      key: "status",
      header: "Audit Status",
      render: (inv) => <StatusBadge status={inv.audit_status} tone={invoiceTone(inv.audit_status)} />,
    },
    {
      key: "pay",
      header: "Settlement",
      align: "right",
      render: (inv) =>
        canWrite && inv.audit_status !== "paid" ? (
          <button
            type="button"
            onClick={() => void handleMarkPaid(inv.id)}
            className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Pay Invoice
          </button>
        ) : (
          <span className="text-xs text-slate-400">{inv.payment_reference ?? "—"}</span>
        ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Freight Cost & Invoice Audit"
        subtitle="Lane freight tariffs, shipment cost calculator, invoice variance auditing, and transport expenses"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiCard label="Total Invoices Audited" value={auditReport?.total_invoices ?? invoices.length} />
        <KpiCard
          label="Total Billed Freight"
          value={auditReport ? `$${Number(auditReport.total_billed_amount).toLocaleString()}` : "—"}
        />
        <KpiCard
          label="Disputed Invoices"
          value={auditReport?.disputed_count ?? 0}
          accent={auditReport && auditReport.disputed_count > 0 ? "danger" : "default"}
        />
        <KpiCard
          label="Logged Transport Expenses"
          value={auditReport ? `$${Number(auditReport.total_expenses_amount).toLocaleString()}` : "—"}
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={invoiceColumns}
            rows={invoices}
            rowKey={(inv) => inv.id}
            loading={loading}
            emptyMessage="No freight invoices logged yet."
            meta={invMeta}
            onPageChange={setPage}
          />

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-3 text-sm font-semibold text-slate-800">
              Active Freight Rate Tariffs ({rates.length})
            </h3>
            {rates.length === 0 ? (
              <p className="text-xs text-slate-500">No freight tariffs configured yet.</p>
            ) : (
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {rates.map((r) => (
                  <div key={r.id} className="rounded border border-slate-200 p-3 text-xs">
                    <div className="font-semibold text-slate-900">{r.rate_name}</div>
                    <div className="text-slate-500">
                      {r.origin_region} → {r.destination_region} ({r.transport_mode})
                    </div>
                    <div className="mt-1 font-medium text-slate-700">
                      Base {r.currency} {r.base_fee} + {r.rate_per_km}/km · Fuel {r.fuel_surcharge_pct}%
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-5">
          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Freight Cost Estimator</h2>
            <form onSubmit={handleEstimate} className="space-y-2.5 text-xs">
              <select
                value={estForm.freight_rate_id}
                onChange={(e) => setEstForm((p) => ({ ...p, freight_rate_id: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                <option value="">Fallback Standard Rate ($1.85/km)</option>
                {rates.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.rate_name} (${r.rate_per_km}/km)
                  </option>
                ))}
              </select>
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="mb-0.5 block text-slate-500">Distance (km)</label>
                  <input
                    type="number"
                    required
                    min={1}
                    value={estForm.distance_km}
                    onChange={(e) => setEstForm((p) => ({ ...p, distance_km: e.target.value }))}
                    className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-0.5 block text-slate-500">Weight (kg)</label>
                  <input
                    type="number"
                    min={0}
                    value={estForm.weight_kg}
                    onChange={(e) => setEstForm((p) => ({ ...p, weight_kg: e.target.value }))}
                    className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-0.5 block text-slate-500">Tolls ($)</label>
                  <input
                    type="number"
                    min={0}
                    value={estForm.toll_amount}
                    onChange={(e) => setEstForm((p) => ({ ...p, toll_amount: e.target.value }))}
                    className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                className="w-full rounded bg-slate-800 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700"
              >
                Calculate Freight Estimate
              </button>
            </form>

            {estimate && (
              <div className="mt-3 rounded border border-brand-200 bg-brand-50 p-3 text-xs text-slate-800">
                <div className="font-semibold text-brand-900">
                  Estimated Total: {estimate.currency} {estimate.estimated_total_cost}
                </div>
                <div className="mt-1 text-slate-600">
                  Rate: {estimate.rate_applied} · Cost/km: ${estimate.cost_per_km} · Fuel Surcharge: $
                  {estimate.fuel_surcharge}
                </div>
              </div>
            )}
          </div>

          {canWrite && (
            <div className="rounded-md border border-slate-200 bg-white p-4">
              <h2 className="mb-3 text-sm font-semibold text-slate-800">Add Freight Tariff Rate</h2>
              <form onSubmit={handleCreateRate} className="space-y-2">
                <input
                  type="text"
                  required
                  placeholder="Tariff Name (e.g. East-Midwest FTL)"
                  value={rateForm.rate_name}
                  onChange={(e) => setRateForm((p) => ({ ...p, rate_name: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    required
                    placeholder="Origin Region"
                    value={rateForm.origin_region}
                    onChange={(e) =>
                      setRateForm((p) => ({ ...p, origin_region: e.target.value }))
                    }
                    className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <input
                    type="text"
                    required
                    placeholder="Destination Region"
                    value={rateForm.destination_region}
                    onChange={(e) =>
                      setRateForm((p) => ({ ...p, destination_region: e.target.value }))
                    }
                    className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="number"
                    step="0.01"
                    required
                    placeholder="Rate / km"
                    value={rateForm.rate_per_km}
                    onChange={(e) => setRateForm((p) => ({ ...p, rate_per_km: e.target.value }))}
                    className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                  <input
                    type="number"
                    step="0.1"
                    required
                    placeholder="Fuel %"
                    value={rateForm.fuel_surcharge_pct}
                    onChange={(e) =>
                      setRateForm((p) => ({ ...p, fuel_surcharge_pct: e.target.value }))
                    }
                    className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
                >
                  Save Tariff
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
