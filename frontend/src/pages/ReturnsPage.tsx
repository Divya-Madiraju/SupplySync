import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta, Warehouse } from "../types/api";
import type { ReturnAuthorization, ReverseLogisticsAnalytics } from "../types/enterprise";

const rmaTone = (status: string) => {
  if (status === "completed") return "success";
  if (status === "rejected") return "danger";
  if (status === "inspected" || status === "received") return "info";
  return "warning";
};

export const ReturnsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("returns:write");

  const [rmas, setRmas] = useState<ReturnAuthorization[]>([]);
  const [analytics, setAnalytics] = useState<ReverseLogisticsAnalytics | null>(null);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [form, setForm] = useState({
    warehouse_id: "",
    return_type: "customer_return",
    reason_code: "defective",
    sku_snapshot: "",
    quantity_returned: "1",
    condition_reported: "damaged",
    estimated_cost: "0.00",
    notes: "",
  });

  const loadData = async (targetPage = page) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({
        page: String(targetPage),
        page_size: "15",
      });
      if (statusFilter) qs.set("status", statusFilter);
      if (search.trim()) qs.set("search", search.trim());

      const [rRes, aRes] = await Promise.all([
        apiRequest<PaginatedResponse<ReturnAuthorization>>(`/returns/rmas?${qs.toString()}`),
        apiRequest<ReverseLogisticsAnalytics>("/returns/analytics"),
      ]);
      setRmas(rRes.items);
      setMeta(rRes.meta);
      setAnalytics(aRes);

      if (hasPermission("warehouses:read")) {
        const wRes = await apiRequest<PaginatedResponse<Warehouse>>("/warehouses?page=1&page_size=50");
        setWarehouses(wRes.items);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData(page);
  }, [page, statusFilter]);

  const handleCreateRma = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/returns/rmas", {
        method: "POST",
        body: JSON.stringify({
          warehouse_id: form.warehouse_id || null,
          return_type: form.return_type,
          reason_code: form.reason_code,
          estimated_cost: form.estimated_cost || "0.00",
          notes: form.notes || null,
          items: [
            {
              sku_snapshot: form.sku_snapshot,
              quantity_returned: Number(form.quantity_returned || "1"),
              condition_reported: form.condition_reported,
            },
          ],
        }),
      });
      setForm((prev) => ({ ...prev, sku_snapshot: "", quantity_returned: "1", notes: "" }));
      await loadData(1);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const runAction = async (rmaId: string, action: "approve" | "receive" | "inspect-restock" | "reject") => {
    setError(null);
    try {
      if (action === "approve") {
        await apiRequest(`/returns/rmas/${rmaId}/approve`, {
          method: "POST",
          body: JSON.stringify({ create_return_shipment: true }),
        });
      } else if (action === "receive") {
        await apiRequest(`/returns/rmas/${rmaId}/receive`, { method: "POST" });
      } else if (action === "inspect-restock") {
        await apiRequest(`/returns/rmas/${rmaId}/inspect`, {
          method: "POST",
          body: JSON.stringify({
            inspected_condition: "resalable",
            recommended_disposition: "restock",
            restock_quantity: 1,
            notes: "Verified intact on dock inspection",
          }),
        });
      } else if (action === "reject") {
        await apiRequest(`/returns/rmas/${rmaId}/reject`, {
          method: "POST",
          body: JSON.stringify({ reason: "Outside return policy window" }),
        });
      }
      await loadData(page);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<ReturnAuthorization>[] = [
    {
      key: "rma_number",
      header: "RMA #",
      render: (r) => <span className="font-mono text-xs font-semibold text-slate-900">{r.rma_number}</span>,
    },
    {
      key: "return_type",
      header: "Type / Reason",
      render: (r) => (
        <div className="text-xs">
          <div className="font-medium text-slate-800">{r.return_type}</div>
          <div className="text-slate-500">{r.reason_code}</div>
        </div>
      ),
    },
    {
      key: "items",
      header: "Items",
      render: (r) => (
        <span className="text-xs text-slate-700">
          {r.items.map((i) => `${i.sku_snapshot} x${i.quantity_returned}`).join(", ") || "—"}
        </span>
      ),
    },
    {
      key: "cost",
      header: "Est / Actual",
      render: (r) => (
        <span className="font-mono text-xs text-slate-700">
          ${r.estimated_cost} / ${r.actual_cost}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (r) => <StatusBadge status={r.status} tone={rmaTone(r.status)} />,
    },
    {
      key: "actions",
      header: "Workflow",
      render: (r) =>
        canWrite ? (
          <div className="flex flex-wrap gap-1.5">
            {r.status === "requested" && (
              <>
                <button
                  onClick={() => void runAction(r.id, "approve")}
                  className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 hover:bg-emerald-100"
                >
                  Approve
                </button>
                <button
                  onClick={() => void runAction(r.id, "reject")}
                  className="rounded border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700 hover:bg-rose-100"
                >
                  Reject
                </button>
              </>
            )}
            {(r.status === "approved" || r.status === "in_transit") && (
              <button
                onClick={() => void runAction(r.id, "receive")}
                className="rounded border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-700 hover:bg-sky-100"
              >
                Receive
              </button>
            )}
            {r.status === "received" && (
              <button
                onClick={() => void runAction(r.id, "inspect-restock")}
                className="rounded border border-brand-200 bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700 hover:bg-brand-100"
              >
                Inspect & Restock
              </button>
            )}
          </div>
        ) : null,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Return Merchandise Authorizations (RMA)"
        subtitle="Manage customer returns, supplier RMAs, dock receipts, and initial restocking inspections."
        actions={
          <Link
            to="/reverse-logistics"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Reverse Logistics Hub
          </Link>
        }
      />

      {error && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      {analytics && (
        <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Total RMAs" value={analytics.total_rmas} />
          <KpiCard label="Open RMAs" value={analytics.open_rmas} />
          <KpiCard label="Completed RMAs" value={analytics.completed_rmas} />
          <KpiCard label="Net Reverse Cost" value={`$${analytics.net_reverse_cost}`} />
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-4">
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white p-3">
            <input
              type="text"
              placeholder="Search RMA number..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="rounded border border-slate-300 px-3 py-1.5 text-xs focus:border-brand-500 focus:outline-none"
            />
            <select
              value={statusFilter}
              onChange={(e) => {
                setPage(1);
                setStatusFilter(e.target.value);
              }}
              className="rounded border border-slate-300 px-3 py-1.5 text-xs"
            >
              <option value="">All statuses</option>
              <option value="requested">Requested</option>
              <option value="approved">Approved</option>
              <option value="received">Received</option>
              <option value="inspected">Inspected</option>
              <option value="completed">Completed</option>
              <option value="rejected">Rejected</option>
            </select>
            <button
              onClick={() => void loadData(1)}
              className="rounded bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700"
            >
              Filter
            </button>
          </div>

          <DataTable
            columns={columns}
            rows={rmas}
            rowKey={(r) => r.id}
            loading={loading}
            meta={meta}
            onPageChange={setPage}
            emptyMessage="No return authorizations found."
          />
        </div>

        {canWrite && (
          <form
            onSubmit={handleCreateRma}
            className="h-fit space-y-3 rounded-lg border border-slate-200 bg-white p-4"
          >
            <h2 className="text-sm font-semibold text-slate-900">Create Return Authorization</h2>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Warehouse</label>
              <select
                value={form.warehouse_id}
                onChange={(e) => setForm({ ...form, warehouse_id: e.target.value })}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              >
                <option value="">Optional destination warehouse</option>
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.code} — {w.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Return Type</label>
                <select
                  value={form.return_type}
                  onChange={(e) => setForm({ ...form, return_type: e.target.value })}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="customer_return">Customer Return</option>
                  <option value="supplier_rma">Supplier RMA</option>
                  <option value="warranty_claim">Warranty Claim</option>
                  <option value="recall_return">Recall Return</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Reason</label>
                <select
                  value={form.reason_code}
                  onChange={(e) => setForm({ ...form, reason_code: e.target.value })}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="defective">Defective</option>
                  <option value="damaged_in_transit">Damaged in Transit</option>
                  <option value="wrong_item">Wrong Item</option>
                  <option value="excess_stock">Excess Stock</option>
                  <option value="expired">Expired</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">SKU *</label>
                <input
                  required
                  value={form.sku_snapshot}
                  onChange={(e) => setForm({ ...form, sku_snapshot: e.target.value })}
                  placeholder="SKU-1001"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Qty *</label>
                <input
                  type="number"
                  min={1}
                  required
                  value={form.quantity_returned}
                  onChange={(e) => setForm({ ...form, quantity_returned: e.target.value })}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Condition</label>
                <select
                  value={form.condition_reported}
                  onChange={(e) => setForm({ ...form, condition_reported: e.target.value })}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                >
                  <option value="damaged">Damaged</option>
                  <option value="defective">Defective</option>
                  <option value="intact">Intact</option>
                  <option value="unusable">Unusable</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-600">Est. Cost ($)</label>
                <input
                  value={form.estimated_cost}
                  onChange={(e) => setForm({ ...form, estimated_cost: e.target.value })}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
            </div>
            <button
              type="submit"
              className="w-full rounded bg-brand-600 px-3 py-2 text-xs font-semibold text-white hover:bg-brand-700"
            >
              Register RMA
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
