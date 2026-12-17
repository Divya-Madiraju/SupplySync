import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { TradeAnalytics, TradeShipment } from "../types/enterprise";

const customsTone = (status: string) => {
  if (status === "cleared" || status === "released") return "success";
  if (status === "inspection_hold") return "danger";
  if (status === "submitted") return "info";
  return "warning";
};

export const ImportExportPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("trade:write");

  const [shipments, setShipments] = useState<TradeShipment[]>([]);
  const [analytics, setAnalytics] = useState<TradeAnalytics | null>(null);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [direction, setDirection] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    direction: "import",
    origin_country: "CN",
    destination_country: "US",
    port_of_loading: "",
    port_of_discharge: "",
    incoterm: "CIF",
    hs_code: "",
    declared_value: "25000.00",
    duty_rate_percent: "5.00",
    other_charges_amount: "450.00",
    broker_name: "",
  });

  const loadData = async (targetPage = page) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (direction) qs.set("direction", direction);
      const [sRes, aRes] = await Promise.all([
        apiRequest<PaginatedResponse<TradeShipment>>(`/trade/shipments?${qs.toString()}`),
        apiRequest<TradeAnalytics>("/trade/analytics"),
      ]);
      setShipments(sRes.items);
      setMeta(sRes.meta);
      setAnalytics(aRes);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData(page);
  }, [page, direction]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/trade/shipments", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setForm((prev) => ({ ...prev, hs_code: "", port_of_loading: "", port_of_discharge: "" }));
      await loadData(1);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleClear = async (id: string) => {
    setError(null);
    try {
      await apiRequest(`/trade/shipments/${id}/milestones`, {
        method: "POST",
        body: JSON.stringify({
          milestone_code: "CLEARANCE_RELEASED",
          location: "Customs Port Desk",
          notes: "Marked cleared in SupplySync trade ledger",
        }),
      });
      await loadData(page);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<TradeShipment>[] = [
    {
      key: "trade_number",
      header: "Trade #",
      render: (t) => <span className="font-mono text-xs font-semibold text-slate-900">{t.trade_number}</span>,
    },
    {
      key: "corridor",
      header: "Corridor / Incoterm",
      render: (t) => (
        <div className="text-xs">
          <div className="font-medium text-slate-800">
            {t.origin_country} {"->"} {t.destination_country} ({t.direction})
          </div>
          <div className="text-slate-500">
            {t.incoterm} {t.hs_code ? `| HS ${t.hs_code}` : ""}
          </div>
        </div>
      ),
    },
    {
      key: "value",
      header: "Declared / Est. Duty",
      render: (t) => (
        <span className="font-mono text-xs text-slate-700">
          ${t.declared_value} / ${t.estimated_duty_amount}
        </span>
      ),
    },
    {
      key: "customs_status",
      header: "Customs Status",
      render: (t) => <StatusBadge status={t.customs_status} tone={customsTone(t.customs_status)} />,
    },
    {
      key: "actions",
      header: "Action",
      render: (t) =>
        canWrite && t.customs_status !== "cleared" && t.customs_status !== "released" ? (
          <button
            onClick={() => void handleClear(t.id)}
            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100"
          >
            Record Clearance
          </button>
        ) : null,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Import & Export Management"
        subtitle="Track international trade dossiers, HS tariffs, landed duties, and internal customs clearance milestones."
        actions={
          <Link
            to="/trade-documents"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Trade Documents
          </Link>
        }
      />

      {analytics?.clearance_source_note && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800">
          {analytics.clearance_source_note}
        </div>
      )}

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      {analytics && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Total Dossiers" value={analytics.total_shipments} />
          <KpiCard label="Imports / Exports" value={`${analytics.import_count} / ${analytics.export_count}`} />
          <KpiCard label="Cleared Customs" value={analytics.cleared_count} />
          <KpiCard label="Total Landed Charges" value={`$${analytics.total_landed_charges}`} />
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white p-3">
            <select
              value={direction}
              onChange={(e) => {
                setPage(1);
                setDirection(e.target.value);
              }}
              className="rounded border border-slate-300 px-3 py-1.5 text-xs"
            >
              <option value="">All Directions</option>
              <option value="import">Imports</option>
              <option value="export">Exports</option>
            </select>
          </div>
          <DataTable
            columns={columns}
            rows={shipments}
            rowKey={(t) => t.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No international trade dossiers registered."
          />
        </div>

        {canWrite && (
          <form onSubmit={handleCreate} className="h-fit space-y-3 rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-slate-900">Register Trade Dossier</h2>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={form.direction}
                onChange={(e) => setForm({ ...form, direction: e.target.value })}
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              >
                <option value="import">Import</option>
                <option value="export">Export</option>
              </select>
              <select
                value={form.incoterm}
                onChange={(e) => setForm({ ...form, incoterm: e.target.value })}
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              >
                <option value="CIF">CIF</option>
                <option value="FOB">FOB</option>
                <option value="DDP">DDP</option>
                <option value="EXW">EXW</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                required
                maxLength={2}
                value={form.origin_country}
                onChange={(e) => setForm({ ...form, origin_country: e.target.value.toUpperCase() })}
                placeholder="Origin (e.g. CN)"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <input
                required
                maxLength={2}
                value={form.destination_country}
                onChange={(e) => setForm({ ...form, destination_country: e.target.value.toUpperCase() })}
                placeholder="Dest (e.g. US)"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <input
              value={form.hs_code}
              onChange={(e) => setForm({ ...form, hs_code: e.target.value })}
              placeholder="HS Code (e.g. 8542.31.00)"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                value={form.declared_value}
                onChange={(e) => setForm({ ...form, declared_value: e.target.value })}
                placeholder="Declared Value"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <input
                value={form.duty_rate_percent}
                onChange={(e) => setForm({ ...form, duty_rate_percent: e.target.value })}
                placeholder="Duty Rate (%)"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <button type="submit" className="w-full rounded bg-brand-600 px-3 py-2 text-xs font-semibold text-white">
              Create Dossier
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
