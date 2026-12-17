import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, Product } from "../types/api";
import type { BatchOriginRecord, ProductRecall } from "../types/enterprise";

const recallTone = (status: string) => {
  if (status === "resolved" || status === "closed") return "success";
  if (status === "quarantine_active") return "danger";
  return "warning";
};

export const ProductRecallPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("traceability:write");

  const [recalls, setRecalls] = useState<ProductRecall[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [batches, setBatches] = useState<BatchOriginRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    title: "",
    product_id: "",
    severity: "class_ii",
    reason: "",
    batch_id: "",
  });

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [recRes, batRes] = await Promise.all([
        apiRequest<ProductRecall[]>("/traceability/recalls"),
        apiRequest<PaginatedResponse<BatchOriginRecord>>("/traceability/batches?page=1&page_size=50"),
      ]);
      setRecalls(recRes);
      setBatches(batRes.items);
      if (hasPermission("products:read")) {
        const pRes = await apiRequest<PaginatedResponse<Product>>("/products?page=1&page_size=50");
        setProducts(pRes.items);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleInitiate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.product_id) return;
    setError(null);
    try {
      await apiRequest("/traceability/recalls", {
        method: "POST",
        body: JSON.stringify({
          title: form.title,
          product_id: form.product_id,
          severity: form.severity,
          reason: form.reason,
          batch_ids: form.batch_id ? [form.batch_id] : [],
        }),
      });
      setForm({ title: "", product_id: "", severity: "class_ii", reason: "", batch_id: "" });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleResolve = async (recallId: string) => {
    setError(null);
    try {
      await apiRequest(`/traceability/recalls/${recallId}/resolve`, {
        method: "POST",
        body: JSON.stringify({ resolution_summary: "All affected batches isolated and cleared." }),
      });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const cols: ColumnDef<ProductRecall>[] = [
    {
      key: "recall_number",
      header: "Recall #",
      render: (r) => <span className="font-mono text-xs font-semibold">{r.recall_number}</span>,
    },
    {
      key: "title",
      header: "Advisory / Severity",
      render: (r) => (
        <div className="text-xs">
          <div className="font-medium text-slate-900">{r.title}</div>
          <div className="text-slate-500 uppercase">{r.severity}</div>
        </div>
      ),
    },
    {
      key: "impact",
      header: "Affected Lots / Alerts",
      render: (r) => (
        <span className="text-xs text-slate-700">
          {r.affected_batches.length} lots | {r.notifications.length} notifications
        </span>
      ),
    },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} tone={recallTone(r.status)} /> },
    {
      key: "actions",
      header: "Resolution",
      render: (r) =>
        canWrite && r.status !== "resolved" && r.status !== "closed" ? (
          <button
            onClick={() => void handleResolve(r.id)}
            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
          >
            Resolve Recall
          </button>
        ) : null,
    },
  ];

  const activeCount = recalls.filter((r) => r.status !== "resolved" && r.status !== "closed").length;
  const impactedBatches = recalls.reduce((acc, r) => acc + r.affected_batches.length, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Product Recall Management"
        subtitle="Coordinate safety recalls, quarantine affected lots, dispatch warehouse/customer alerts, and track closure."
        actions={
          <Link
            to="/traceability"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Batch Lineage
          </Link>
        }
      />

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard label="Total Recalls" value={recalls.length} />
        <KpiCard label="Active Quarantines" value={activeCount} />
        <KpiCard label="Impacted Batches" value={impactedBatches} />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <DataTable
            columns={cols}
            rows={recalls}
            rowKey={(r) => r.id}
            loading={loading}
            emptyMessage="No product recalls recorded."
          />
        </div>

        {canWrite && (
          <form onSubmit={handleInitiate} className="h-fit space-y-3 rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-slate-900">Initiate Product Recall</h2>
            <input
              required
              minLength={3}
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Recall Title"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <select
              required
              value={form.product_id}
              onChange={(e) => setForm({ ...form, product_id: e.target.value })}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value="">Select Product...</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.sku} — {p.name}
                </option>
              ))}
            </select>
            <select
              value={form.batch_id}
              onChange={(e) => setForm({ ...form, batch_id: e.target.value })}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value="">Optional Affected Batch...</option>
              {batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.batch_number} ({b.quantity_produced} units)
                </option>
              ))}
            </select>
            <select
              value={form.severity}
              onChange={(e) => setForm({ ...form, severity: e.target.value })}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value="class_i">Class I (High Hazard)</option>
              <option value="class_ii">Class II (Moderate)</option>
              <option value="class_iii">Class III (Minor)</option>
              <option value="voluntary">Voluntary Advisory</option>
            </select>
            <textarea
              required
              minLength={5}
              rows={3}
              value={form.reason}
              onChange={(e) => setForm({ ...form, reason: e.target.value })}
              placeholder="Reason and corrective scope..."
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <button type="submit" className="w-full rounded bg-rose-600 px-3 py-2 text-xs font-semibold text-white">
              Trigger Quarantine & Recall
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
