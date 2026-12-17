import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { Transporter } from "../types/logistics";

interface TransporterPerformance {
  transporter_id: string;
  code: string;
  name: string;
  active_contracts: number;
  matched_shipments: number;
  delivered_shipments: number;
  delayed_shipments: number;
  calculated_on_time_pct: string;
  base_rate_per_km: string;
  currency: string;
}

const statusTone = (s: string) => {
  if (s === "active") return "success";
  if (s === "suspended") return "warning";
  return "danger";
};

export const TransportationPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("fleet:write");

  const [rows, setRows] = useState<Transporter[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedPerf, setSelectedPerf] = useState<TransporterPerformance | null>(null);
  const [contractOpen, setContractOpen] = useState<string | null>(null);
  const [contractForm, setContractForm] = useState({
    contract_number: "",
    title: "",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date(Date.now() + 365 * 86400000).toISOString().slice(0, 10),
    committed_capacity_shipments: "120",
    rate_per_km: "1.85",
  });

  const [form, setForm] = useState({
    code: "",
    name: "",
    service_modes: "road,ltl",
    country: "United States",
    city: "",
    base_rate_per_km: "1.75",
    contact_email: "",
  });
  const [submitting, setSubmitting] = useState(false);

  const loadTransporters = async (targetPage = page, q = search) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (q.trim()) qs.set("search", q.trim());
      const res = await apiRequest<PaginatedResponse<Transporter>>(`/transportation/transporters?${qs}`);
      setRows(res.items);
      setMeta(res.meta);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadTransporters(page, search);
  }, [page]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.code.trim() || !form.name.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      await apiRequest<Transporter>("/transportation/transporters", {
        method: "POST",
        body: JSON.stringify({
          code: form.code.trim(),
          name: form.name.trim(),
          service_modes: form.service_modes.trim() || "road",
          country: form.country.trim() || "United States",
          city: form.city.trim() || null,
          base_rate_per_km: form.base_rate_per_km || "1.75",
          contact_email: form.contact_email.trim() || null,
        }),
      });
      setForm({
        code: "",
        name: "",
        service_modes: "road,ltl",
        country: "United States",
        city: "",
        base_rate_per_km: "1.75",
        contact_email: "",
      });
      await loadTransporters(1, search);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  const inspectPerformance = async (transporterId: string) => {
    setError(null);
    try {
      const perf = await apiRequest<TransporterPerformance>(
        `/transportation/transporters/${transporterId}/performance`
      );
      setSelectedPerf(perf);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleAddContract = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!contractOpen) return;
    setError(null);
    try {
      await apiRequest(`/transportation/transporters/${contractOpen}/contracts`, {
        method: "POST",
        body: JSON.stringify({
          contract_number: contractForm.contract_number.trim(),
          title: contractForm.title.trim(),
          start_date: contractForm.start_date,
          end_date: contractForm.end_date,
          committed_capacity_shipments: Number(contractForm.committed_capacity_shipments) || 100,
          rate_per_km: contractForm.rate_per_km,
        }),
      });
      setContractOpen(null);
      setContractForm((prev) => ({ ...prev, contract_number: "", title: "" }));
      await loadTransporters(page, search);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<Transporter>[] = [
    {
      key: "name",
      header: "Carrier Code / Name",
      render: (t) => (
        <div>
          <div className="font-semibold text-slate-900">{t.name}</div>
          <div className="text-xs text-slate-500">
            {t.code} · {t.city ? `${t.city}, ` : ""}
            {t.country}
          </div>
        </div>
      ),
    },
    { key: "modes", header: "Service Modes", render: (t) => t.service_modes },
    {
      key: "rate",
      header: "Base Rate / km",
      align: "right",
      render: (t) => `${t.currency} ${Number(t.base_rate_per_km).toFixed(2)}`,
    },
    {
      key: "ontime",
      header: "On-Time SLA",
      align: "right",
      render: (t) => `${Number(t.on_time_pct).toFixed(1)}%`,
    },
    {
      key: "status",
      header: "Status",
      render: (t) => <StatusBadge status={t.status} tone={statusTone(t.status)} />,
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (t) => (
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={() => void inspectPerformance(t.id)}
            className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Performance
          </button>
          {canWrite && (
            <button
              type="button"
              onClick={() => setContractOpen(t.id)}
              className="rounded border border-brand-200 bg-brand-50 px-2 py-1 text-xs font-medium text-brand-700 hover:bg-brand-100"
            >
              + Contract
            </button>
          )}
        </div>
      ),
    },
  ];

  const activeCount = rows.filter((r) => r.status === "active").length;

  return (
    <div>
      <PageHeader
        title="Transportation Management"
        subtitle="Logistics service providers, carrier SLAs, transport contracts, and carrier performance"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard label="Registered Transporters" value={meta?.total_items ?? rows.length} />
        <KpiCard label="Active Providers (Page)" value={activeCount} accent="success" />
        <KpiCard
          label="Avg On-Time SLA"
          value={
            rows.length
              ? `${(
                  rows.reduce((sum, r) => sum + Number(r.on_time_pct || 0), 0) / rows.length
                ).toFixed(1)}%`
              : "—"
          }
        />
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search carrier code or name..."
          className="w-64 rounded border border-slate-300 px-3 py-1.5 text-sm"
        />
        <button
          type="button"
          onClick={() => {
            setPage(1);
            void loadTransporters(1, search);
          }}
          className="rounded bg-slate-800 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700"
        >
          Search
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={rows}
            rowKey={(t) => t.id}
            loading={loading}
            emptyMessage="No transporters registered yet."
            meta={meta}
            onPageChange={setPage}
          />

          {selectedPerf && (
            <div className="rounded-md border border-slate-200 bg-white p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">
                  Carrier Performance: {selectedPerf.name} ({selectedPerf.code})
                </h3>
                <button
                  type="button"
                  onClick={() => setSelectedPerf(null)}
                  className="text-xs text-slate-500 hover:text-slate-700"
                >
                  Close
                </button>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-5">
                <div>
                  <div className="text-slate-500">Active Contracts</div>
                  <div className="font-semibold text-slate-900">{selectedPerf.active_contracts}</div>
                </div>
                <div>
                  <div className="text-slate-500">Matched Shipments</div>
                  <div className="font-semibold text-slate-900">{selectedPerf.matched_shipments}</div>
                </div>
                <div>
                  <div className="text-slate-500">Delivered</div>
                  <div className="font-semibold text-emerald-700">{selectedPerf.delivered_shipments}</div>
                </div>
                <div>
                  <div className="text-slate-500">Delayed</div>
                  <div className="font-semibold text-amber-700">{selectedPerf.delayed_shipments}</div>
                </div>
                <div>
                  <div className="text-slate-500">Observed On-Time</div>
                  <div className="font-semibold text-slate-900">
                    {Number(selectedPerf.calculated_on_time_pct).toFixed(1)}%
                  </div>
                </div>
              </div>
            </div>
          )}

          {contractOpen && (
            <form
              onSubmit={handleAddContract}
              className="rounded-md border border-slate-200 bg-white p-4 space-y-3"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">Add Carrier SLA Contract</h3>
                <button
                  type="button"
                  onClick={() => setContractOpen(null)}
                  className="text-xs text-slate-500 hover:text-slate-700"
                >
                  Cancel
                </button>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <input
                  type="text"
                  required
                  placeholder="Contract Number (e.g. CTR-2026-01)"
                  value={contractForm.contract_number}
                  onChange={(e) =>
                    setContractForm((prev) => ({ ...prev, contract_number: e.target.value }))
                  }
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="text"
                  required
                  placeholder="Contract Title"
                  value={contractForm.title}
                  onChange={(e) => setContractForm((prev) => ({ ...prev, title: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="date"
                  required
                  value={contractForm.start_date}
                  onChange={(e) =>
                    setContractForm((prev) => ({ ...prev, start_date: e.target.value }))
                  }
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="date"
                  required
                  value={contractForm.end_date}
                  onChange={(e) =>
                    setContractForm((prev) => ({ ...prev, end_date: e.target.value }))
                  }
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="number"
                  min={1}
                  required
                  placeholder="Committed Shipments"
                  value={contractForm.committed_capacity_shipments}
                  onChange={(e) =>
                    setContractForm((prev) => ({
                      ...prev,
                      committed_capacity_shipments: e.target.value,
                    }))
                  }
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="number"
                  step="0.01"
                  min={0.01}
                  required
                  placeholder="Rate / km"
                  value={contractForm.rate_per_km}
                  onChange={(e) =>
                    setContractForm((prev) => ({ ...prev, rate_per_km: e.target.value }))
                  }
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                className="rounded bg-brand-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-brand-700"
              >
                Create Contract
              </button>
            </form>
          )}
        </div>

        <div className="h-fit rounded-md border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Register Transporter</h2>
          {canWrite ? (
            <form onSubmit={handleCreate} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Carrier Code *</label>
                <input
                  type="text"
                  required
                  placeholder="TRN-ATLAS"
                  value={form.code}
                  onChange={(e) => setForm((prev) => ({ ...prev, code: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Provider Name *</label>
                <input
                  type="text"
                  required
                  placeholder="Atlas Freight Lines"
                  value={form.name}
                  onChange={(e) => setForm((prev) => ({ ...prev, name: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Service Modes</label>
                <input
                  type="text"
                  value={form.service_modes}
                  onChange={(e) => setForm((prev) => ({ ...prev, service_modes: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">City</label>
                  <input
                    type="text"
                    value={form.city}
                    onChange={(e) => setForm((prev) => ({ ...prev, city: e.target.value }))}
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">Base Rate / km</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={form.base_rate_per_km}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, base_rate_per_km: e.target.value }))
                    }
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Dispatch Email</label>
                <input
                  type="email"
                  value={form.contact_email}
                  onChange={(e) => setForm((prev) => ({ ...prev, contact_email: e.target.value }))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
              >
                {submitting ? "Saving..." : "Register Transporter"}
              </button>
            </form>
          ) : (
            <p className="text-xs text-slate-500">
              Read-only access. Requires <code>fleet:write</code> permission to register carriers.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
