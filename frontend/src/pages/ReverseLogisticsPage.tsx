import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse } from "../types/api";
import type {
  DisposalRecord,
  RepairRefurbishmentOrder,
  ReturnAuthorization,
  ReverseLogisticsAnalytics,
} from "../types/enterprise";

const repairTone = (status: string) => {
  if (status === "completed") return "success";
  if (status === "scrapped") return "danger";
  if (status === "in_progress") return "info";
  return "warning";
};

export const ReverseLogisticsPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("returns:write");

  const [analytics, setAnalytics] = useState<ReverseLogisticsAnalytics | null>(null);
  const [repairs, setRepairs] = useState<RepairRefurbishmentOrder[]>([]);
  const [disposals, setDisposals] = useState<DisposalRecord[]>([]);
  const [rmas, setRmas] = useState<ReturnAuthorization[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [repairForm, setRepairForm] = useState({
    rma_id: "",
    work_type: "refurbish",
    quantity: "1",
    repair_cost: "45.00",
    notes: "",
  });
  const [disposalForm, setDisposalForm] = useState({
    rma_id: "",
    disposal_method: "recycle",
    quantity: "1",
    disposal_cost: "25.00",
    salvage_value: "5.00",
  });

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [aRes, repRes, dispRes, rmaRes] = await Promise.all([
        apiRequest<ReverseLogisticsAnalytics>("/returns/analytics"),
        apiRequest<RepairRefurbishmentOrder[]>("/returns/repairs"),
        apiRequest<DisposalRecord[]>("/returns/disposals"),
        apiRequest<PaginatedResponse<ReturnAuthorization>>("/returns/rmas?page=1&page_size=50"),
      ]);
      setAnalytics(aRes);
      setRepairs(repRes);
      setDisposals(dispRes);
      setRmas(rmaRes.items);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleCreateRepair = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!repairForm.rma_id) return;
    setError(null);
    try {
      await apiRequest("/returns/repairs", {
        method: "POST",
        body: JSON.stringify({
          rma_id: repairForm.rma_id,
          work_type: repairForm.work_type,
          quantity: Number(repairForm.quantity || "1"),
          repair_cost: repairForm.repair_cost || "0.00",
          restock_on_complete: true,
          notes: repairForm.notes || null,
        }),
      });
      setRepairForm((prev) => ({ ...prev, notes: "" }));
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCreateDisposal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!disposalForm.rma_id) return;
    setError(null);
    try {
      await apiRequest("/returns/disposals", {
        method: "POST",
        body: JSON.stringify({
          rma_id: disposalForm.rma_id,
          disposal_method: disposalForm.disposal_method,
          quantity: Number(disposalForm.quantity || "1"),
          disposal_cost: disposalForm.disposal_cost || "0.00",
          salvage_value: disposalForm.salvage_value || "0.00",
        }),
      });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleRepairTransition = async (id: string, action: "start" | "complete") => {
    setError(null);
    try {
      if (action === "start") {
        await apiRequest(`/returns/repairs/${id}/start`, { method: "POST" });
      } else {
        await apiRequest(`/returns/repairs/${id}/complete`, {
          method: "POST",
          body: JSON.stringify({ outcome: "refurbished" }),
        });
      }
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleCompleteDisposal = async (id: string) => {
    setError(null);
    try {
      await apiRequest(`/returns/disposals/${id}/complete`, { method: "POST" });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const repairCols: ColumnDef<RepairRefurbishmentOrder>[] = [
    {
      key: "order_number",
      header: "Order #",
      render: (o) => <span className="font-mono text-xs font-semibold">{o.order_number}</span>,
    },
    { key: "work_type", header: "Work Type", render: (o) => <span className="text-xs">{o.work_type}</span> },
    { key: "quantity", header: "Qty", render: (o) => <span className="text-xs">{o.quantity}</span> },
    { key: "repair_cost", header: "Cost", render: (o) => <span className="font-mono text-xs">${o.repair_cost}</span> },
    { key: "status", header: "Status", render: (o) => <StatusBadge status={o.status} tone={repairTone(o.status)} /> },
    {
      key: "actions",
      header: "Actions",
      render: (o) =>
        canWrite ? (
          <div className="flex gap-1.5">
            {o.status === "queued" && (
              <button
                onClick={() => void handleRepairTransition(o.id, "start")}
                className="rounded border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-700"
              >
                Start
              </button>
            )}
            {(o.status === "queued" || o.status === "in_progress") && (
              <button
                onClick={() => void handleRepairTransition(o.id, "complete")}
                className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
              >
                Complete & Restock
              </button>
            )}
          </div>
        ) : null,
    },
  ];

  const disposalCols: ColumnDef<DisposalRecord>[] = [
    {
      key: "disposal_number",
      header: "Disposal #",
      render: (d) => <span className="font-mono text-xs font-semibold">{d.disposal_number}</span>,
    },
    { key: "disposal_method", header: "Method", render: (d) => <span className="text-xs">{d.disposal_method}</span> },
    { key: "quantity", header: "Qty", render: (d) => <span className="text-xs">{d.quantity}</span> },
    {
      key: "cost_salvage",
      header: "Cost / Salvage",
      render: (d) => (
        <span className="font-mono text-xs">
          ${d.disposal_cost} / ${d.salvage_value}
        </span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (d) => <StatusBadge status={d.status} tone={d.status === "completed" ? "success" : "warning"} />,
    },
    {
      key: "actions",
      header: "Action",
      render: (d) =>
        canWrite && d.status === "pending" ? (
          <button
            onClick={() => void handleCompleteDisposal(d.id)}
            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
          >
            Finalize
          </button>
        ) : null,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reverse Logistics, Repair & Disposal"
        subtitle="Orchestrate repair/refurbishment queues, certified disposal recovery, and reverse logistics cost analytics."
        actions={
          <Link
            to="/returns"
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Manage RMAs
          </Link>
        }
      />

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      {analytics && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Total Repair Cost" value={`$${analytics.total_repair_cost}`} />
          <KpiCard label="Total Disposal Cost" value={`$${analytics.total_disposal_cost}`} />
          <KpiCard label="Salvage Recovered" value={`$${analytics.total_salvage_value}`} />
          <KpiCard label="Net Reverse Cost" value={`$${analytics.net_reverse_cost}`} />
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Repair & Refurbishment Orders</h2>
          {canWrite && (
            <form onSubmit={handleCreateRepair} className="grid grid-cols-2 gap-2 rounded-lg border border-slate-200 bg-white p-3">
              <select
                required
                value={repairForm.rma_id}
                onChange={(e) => setRepairForm({ ...repairForm, rma_id: e.target.value })}
                className="col-span-2 rounded border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="">Select RMA...</option>
                {rmas.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.rma_number} ({r.status})
                  </option>
                ))}
              </select>
              <select
                value={repairForm.work_type}
                onChange={(e) => setRepairForm({ ...repairForm, work_type: e.target.value })}
                className="rounded border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="refurbish">Refurbish</option>
                <option value="repair">Repair</option>
              </select>
              <input
                type="number"
                min={1}
                value={repairForm.quantity}
                onChange={(e) => setRepairForm({ ...repairForm, quantity: e.target.value })}
                placeholder="Qty"
                className="rounded border border-slate-300 px-2 py-1.5 text-xs"
              />
              <input
                value={repairForm.repair_cost}
                onChange={(e) => setRepairForm({ ...repairForm, repair_cost: e.target.value })}
                placeholder="Estimated repair cost"
                className="rounded border border-slate-300 px-2 py-1.5 text-xs"
              />
              <button type="submit" className="rounded bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white">
                Queue Repair
              </button>
            </form>
          )}
          <DataTable columns={repairCols} rows={repairs} rowKey={(o) => o.id} loading={loading} emptyMessage="No repair orders queued." />
        </div>

        <div className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Disposal & Salvage Workflows</h2>
          {canWrite && (
            <form onSubmit={handleCreateDisposal} className="grid grid-cols-2 gap-2 rounded-lg border border-slate-200 bg-white p-3">
              <select
                required
                value={disposalForm.rma_id}
                onChange={(e) => setDisposalForm({ ...disposalForm, rma_id: e.target.value })}
                className="col-span-2 rounded border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="">Select RMA...</option>
                {rmas.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.rma_number} ({r.status})
                  </option>
                ))}
              </select>
              <select
                value={disposalForm.disposal_method}
                onChange={(e) => setDisposalForm({ ...disposalForm, disposal_method: e.target.value })}
                className="rounded border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="recycle">Recycle</option>
                <option value="scrap">Scrap</option>
                <option value="hazmat_disposal">Hazmat Disposal</option>
                <option value="donate">Donate</option>
              </select>
              <input
                type="number"
                min={1}
                value={disposalForm.quantity}
                onChange={(e) => setDisposalForm({ ...disposalForm, quantity: e.target.value })}
                placeholder="Qty"
                className="rounded border border-slate-300 px-2 py-1.5 text-xs"
              />
              <input
                value={disposalForm.disposal_cost}
                onChange={(e) => setDisposalForm({ ...disposalForm, disposal_cost: e.target.value })}
                placeholder="Cost"
                className="rounded border border-slate-300 px-2 py-1.5 text-xs"
              />
              <input
                value={disposalForm.salvage_value}
                onChange={(e) => setDisposalForm({ ...disposalForm, salvage_value: e.target.value })}
                placeholder="Salvage"
                className="rounded border border-slate-300 px-2 py-1.5 text-xs"
              />
              <button type="submit" className="col-span-2 rounded bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white">
                Register Disposal
              </button>
            </form>
          )}
          <DataTable columns={disposalCols} rows={disposals} rowKey={(d) => d.id} loading={loading} emptyMessage="No disposal records logged." />
        </div>
      </div>
    </div>
  );
};
