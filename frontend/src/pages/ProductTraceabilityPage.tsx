import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta, Product } from "../types/api";
import type { BatchLineageReport, BatchOriginRecord } from "../types/enterprise";

export const ProductTraceabilityPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("traceability:write");

  const [batches, setBatches] = useState<BatchOriginRecord[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedLineage, setSelectedLineage] = useState<BatchLineageReport | null>(null);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    product_id: "",
    batch_number: "",
    lot_number: "",
    origin_country: "US",
    origin_facility: "",
    quantity_produced: "100",
  });

  const loadData = async (targetPage = page) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (search.trim()) qs.set("search", search.trim());
      const res = await apiRequest<PaginatedResponse<BatchOriginRecord>>(
        `/traceability/batches?${qs.toString()}`
      );
      setBatches(res.items);
      setMeta(res.meta);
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
    void loadData(page);
  }, [page]);

  const handleInspectLineage = async (batchId: string) => {
    setError(null);
    try {
      const rep = await apiRequest<BatchLineageReport>(`/traceability/batches/${batchId}/lineage`);
      setSelectedLineage(rep);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.product_id) return;
    setError(null);
    try {
      await apiRequest("/traceability/batches", {
        method: "POST",
        body: JSON.stringify({
          product_id: form.product_id,
          batch_number: form.batch_number || null,
          lot_number: form.lot_number || null,
          origin_country: form.origin_country,
          origin_facility: form.origin_facility || null,
          quantity_produced: Number(form.quantity_produced || "1"),
        }),
      });
      setForm((prev) => ({ ...prev, batch_number: "", lot_number: "", origin_facility: "" }));
      await loadData(1);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const cols: ColumnDef<BatchOriginRecord>[] = [
    {
      key: "batch_number",
      header: "Batch / Lot",
      render: (b) => (
        <div className="text-xs">
          <div className="font-mono font-semibold text-slate-900">{b.batch_number}</div>
          <div className="text-slate-500">Lot: {b.lot_number || "—"}</div>
        </div>
      ),
    },
    {
      key: "origin",
      header: "Origin",
      render: (b) => (
        <span className="text-xs">
          {b.origin_country} {b.origin_facility ? `— ${b.origin_facility}` : ""}
        </span>
      ),
    },
    { key: "qty", header: "Produced", render: (b) => <span className="font-mono text-xs">{b.quantity_produced}</span> },
    {
      key: "status",
      header: "Status",
      render: (b) => (
        <StatusBadge
          status={b.status}
          tone={b.status === "recalled" ? "danger" : b.status === "quarantined" ? "warning" : "success"}
        />
      ),
    },
    {
      key: "actions",
      header: "Lineage",
      render: (b) => (
        <button
          onClick={() => void handleInspectLineage(b.id)}
          className="rounded border border-brand-200 bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700"
        >
          Trace Lineage
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Product & Batch Traceability"
        subtitle="Trace supplier origin, production lots, warehouse inventory custody, and outbound shipments."
      />

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-4">
          <div className="flex gap-2 rounded-lg border border-slate-200 bg-white p-3">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search batch #, lot #, or facility..."
              className="flex-1 rounded border border-slate-300 px-3 py-1.5 text-xs"
            />
            <button
              onClick={() => void loadData(1)}
              className="rounded bg-slate-800 px-3 py-1.5 text-xs font-medium text-white"
            >
              Search
            </button>
          </div>
          <DataTable
            columns={cols}
            rows={batches}
            rowKey={(b) => b.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No traced production batches found."
          />

          {selectedLineage && (
            <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">
                  Chain of Custody: {selectedLineage.batch.batch_number} ({selectedLineage.product_sku})
                </h3>
                <StatusBadge
                  status={selectedLineage.batch.status}
                  tone={selectedLineage.batch.status === "recalled" ? "danger" : "success"}
                />
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs text-slate-600">
                <div>Supplier: {selectedLineage.supplier_name || "N/A"}</div>
                <div>Warehouse: {selectedLineage.warehouse_name || "N/A"}</div>
                <div>Shipments: {selectedLineage.linked_shipments.join(", ") || "None"}</div>
              </div>
              <ul className="space-y-1.5 border-t border-slate-100 pt-2 text-xs">
                {selectedLineage.batch.events.map((ev) => (
                  <li key={ev.id} className="flex justify-between text-slate-700">
                    <span>
                      <strong className="uppercase">{ev.stage}</strong> @ {ev.location_name}
                    </span>
                    <span className="font-mono text-slate-400">{ev.occurred_at.slice(0, 10)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {canWrite && (
          <form onSubmit={handleCreate} className="h-fit space-y-3 rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-semibold text-slate-900">Register Batch Origin</h2>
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
            <input
              value={form.batch_number}
              onChange={(e) => setForm({ ...form, batch_number: e.target.value })}
              placeholder="Batch # (auto if blank)"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              value={form.lot_number}
              onChange={(e) => setForm({ ...form, lot_number: e.target.value })}
              placeholder="Lot #"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                maxLength={2}
                value={form.origin_country}
                onChange={(e) => setForm({ ...form, origin_country: e.target.value.toUpperCase() })}
                placeholder="Country (US)"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
              <input
                type="number"
                min={1}
                value={form.quantity_produced}
                onChange={(e) => setForm({ ...form, quantity_produced: e.target.value })}
                placeholder="Qty"
                className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <input
              value={form.origin_facility}
              onChange={(e) => setForm({ ...form, origin_facility: e.target.value })}
              placeholder="Origin Facility"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <button type="submit" className="w-full rounded bg-brand-600 px-3 py-2 text-xs font-semibold text-white">
              Register Batch
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
