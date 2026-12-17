import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta, Supplier } from "../types/api";
import type { CorrectiveAction, QualityAuditReport, QualityInspection } from "../types/enterprise";

const dispTone = (d: string) => {
  if (d === "accepted") return "success";
  if (d === "partially_accepted") return "warning";
  if (d === "rejected") return "danger";
  return "neutral";
};

export const QualityControlPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("quality:write");

  const [inspections, setInspections] = useState<QualityInspection[]>([]);
  const [report, setReport] = useState<QualityAuditReport | null>(null);
  const [capas, setCapas] = useState<CorrectiveAction[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [dispFilter, setDispFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    supplier_id: "",
    inspection_type: "incoming_goods",
    lot_number: "",
    inspected_quantity: "100",
    accepted_quantity: "98",
    rejected_quantity: "2",
    notes: "",
  });

  const loadData = async (targetPage = page, disp = dispFilter) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (disp) qs.set("disposition", disp);
      const [iRes, rRes, cRes] = await Promise.all([
        apiRequest<PaginatedResponse<QualityInspection>>(`/quality/inspections?${qs}`),
        apiRequest<QualityAuditReport>("/quality/audit-report"),
        apiRequest<CorrectiveAction[]>("/quality/capa"),
      ]);
      setInspections(iRes.items);
      setMeta(iRes.meta);
      setReport(rRes);
      setCapas(cRes);
      if (hasPermission("suppliers:read")) {
        const sRes = await apiRequest<PaginatedResponse<Supplier>>("/suppliers?page=1&page_size=50");
        setSuppliers(sRes.items);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData(page, dispFilter);
  }, [page, dispFilter]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/quality/inspections", {
        method: "POST",
        body: JSON.stringify({
          supplier_id: form.supplier_id || null,
          inspection_type: form.inspection_type,
          lot_number: form.lot_number.trim() || null,
          inspected_quantity: Number(form.inspected_quantity),
          accepted_quantity: Number(form.accepted_quantity),
          rejected_quantity: Number(form.rejected_quantity),
          notes: form.notes.trim() || null,
        }),
      });
      setForm((p) => ({ ...p, lot_number: "", notes: "" }));
      await loadData(1, dispFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCloseCapa = async (capaId: string) => {
    setError(null);
    try {
      await apiRequest(`/quality/capa/${capaId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "closed" }),
      });
      await loadData(page, dispFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<QualityInspection>[] = [
    {
      key: "num",
      header: "Inspection #",
      render: (i) => (
        <div>
          <Link to={`/quality/${i.id}`} className="font-semibold text-brand-700 hover:underline">
            {i.inspection_number}
          </Link>
          <div className="text-xs text-slate-500">
            {i.inspection_type} {i.lot_number ? `· Lot ${i.lot_number}` : ""}
          </div>
        </div>
      ),
    },
    {
      key: "qty",
      header: "Inspected / Acc / Rej",
      align: "right",
      render: (i) => `${i.inspected_quantity} / ${i.accepted_quantity} / ${i.rejected_quantity}`,
    },
    {
      key: "score",
      header: "Quality Score",
      align: "right",
      render: (i) => `${Number(i.quality_score).toFixed(1)}%`,
    },
    {
      key: "disp",
      header: "Disposition",
      render: (i) => <StatusBadge status={i.disposition} tone={dispTone(i.disposition)} />,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Quality Control & CAPA"
        subtitle="Incoming goods inspection, defect tracking, non-conformance quarantine, and supplier CAPA"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiCard label="Total Inspections" value={report?.total_inspections ?? inspections.length} />
        <KpiCard
          label="Acceptance Rate"
          value={report ? `${Number(report.overall_acceptance_rate_pct).toFixed(1)}%` : "—"}
          accent="success"
        />
        <KpiCard
          label="Open Defects"
          value={report?.open_defects ?? 0}
          accent={report && report.open_defects > 0 ? "warning" : "default"}
        />
        <KpiCard
          label="Critical Defects"
          value={report?.critical_defects ?? 0}
          accent={report && report.critical_defects > 0 ? "danger" : "default"}
        />
      </div>

      <div className="mb-4 flex items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <label className="text-xs font-medium uppercase tracking-wide text-slate-500">
          Disposition:
        </label>
        <select
          value={dispFilter}
          onChange={(e) => {
            setPage(1);
            setDispFilter(e.target.value);
          }}
          className="rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">All Dispositions</option>
          <option value="accepted">Accepted</option>
          <option value="partially_accepted">Partially Accepted</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={inspections}
            rowKey={(i) => i.id}
            loading={loading}
            emptyMessage="No quality inspections logged yet."
            meta={meta}
            onPageChange={setPage}
          />

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h3 className="mb-2 text-sm font-semibold text-slate-800">
              Corrective Action Requests (CAPA) ({capas.length})
            </h3>
            {capas.length === 0 ? (
              <p className="text-xs text-slate-500">No corrective actions open.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-xs">
                {capas.map((c) => (
                  <li key={c.id} className="flex items-center justify-between py-2">
                    <div>
                      <span className="font-semibold text-slate-900">{c.capa_number}</span>: {c.title}
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={c.status} tone={c.status === "closed" ? "success" : "warning"} />
                      {canWrite && c.status !== "closed" && (
                        <button
                          type="button"
                          onClick={() => void handleCloseCapa(c.id)}
                          className="rounded border border-slate-300 px-2 py-0.5 text-xs text-slate-700"
                        >
                          Verify & Close
                        </button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        <div className="h-fit rounded-md border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Record Quality Inspection</h2>
          {canWrite ? (
            <form onSubmit={handleCreate} className="space-y-2.5 text-xs">
              <select
                value={form.supplier_id}
                onChange={(e) => setForm((p) => ({ ...p, supplier_id: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                <option value="">Optional Supplier...</option>
                {suppliers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.code})
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="Lot / Batch Number"
                value={form.lot_number}
                onChange={(e) => setForm((p) => ({ ...p, lot_number: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <div className="grid grid-cols-3 gap-2">
                <div>
                  <label className="mb-0.5 block text-slate-500">Inspected</label>
                  <input
                    type="number"
                    min={1}
                    required
                    value={form.inspected_quantity}
                    onChange={(e) => setForm((p) => ({ ...p, inspected_quantity: e.target.value }))}
                    className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-0.5 block text-slate-500">Accepted</label>
                  <input
                    type="number"
                    min={0}
                    required
                    value={form.accepted_quantity}
                    onChange={(e) => setForm((p) => ({ ...p, accepted_quantity: e.target.value }))}
                    className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-0.5 block text-slate-500">Rejected</label>
                  <input
                    type="number"
                    min={0}
                    required
                    value={form.rejected_quantity}
                    onChange={(e) => setForm((p) => ({ ...p, rejected_quantity: e.target.value }))}
                    className="w-full rounded border border-slate-300 px-2 py-1 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Save Inspection
              </button>
            </form>
          ) : (
            <p className="text-xs text-slate-500">
              Requires <code>quality:write</code> permission to record inspections.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
