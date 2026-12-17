import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, PaginationMeta } from "../types/api";
import type { Delivery, Driver } from "../types/logistics";

interface DeliveryPerformance {
  total_deliveries: number;
  delivered_count: number;
  partially_delivered_count: number;
  failed_count: number;
  rescheduled_count: number;
  open_exceptions: number;
  completion_rate_pct: number;
}

const deliveryTone = (s: string) => {
  if (s === "delivered") return "success";
  if (s === "out_for_delivery" || s === "assigned") return "info";
  if (s === "rescheduled" || s === "partially_delivered") return "warning";
  if (s === "failed" || s === "cancelled") return "danger";
  return "neutral";
};

export const DeliveriesPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("deliveries:write");

  const [rows, setRows] = useState<Delivery[]>([]);
  const [drivers, setDrivers] = useState<Driver[]>([]);
  const [perf, setPerf] = useState<DeliveryPerformance | null>(null);
  const [meta, setMeta] = useState<PaginationMeta | undefined>();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activePodId, setActivePodId] = useState<string | null>(null);
  const [podForm, setPodForm] = useState({
    signed_by_name: "",
    condition_status: "intact",
    delivered_units: "",
    notes: "",
  });

  const [activeExId, setActiveExId] = useState<string | null>(null);
  const [exForm, setExForm] = useState({
    exception_type: "recipient_unavailable",
    severity: "medium",
    description: "",
    reschedule_date: "",
  });

  const [assignTargetId, setAssignTargetId] = useState<string | null>(null);
  const [assignDriverId, setAssignDriverId] = useState("");

  const [createForm, setCreateForm] = useState({
    recipient_name: "",
    delivery_address: "",
    city: "",
    scheduled_date: new Date().toISOString().slice(0, 10),
    total_units: "1",
  });

  const loadData = async (targetPage = page, st = statusFilter) => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams({ page: String(targetPage), page_size: "15" });
      if (st) qs.set("status", st);
      const [delRes, perfRes] = await Promise.all([
        apiRequest<PaginatedResponse<Delivery>>(`/deliveries?${qs}`),
        apiRequest<DeliveryPerformance>("/deliveries/performance"),
      ]);
      setRows(delRes.items);
      setMeta(delRes.meta);
      setPerf(perfRes);
      if (hasPermission("fleet:read")) {
        const drvRes = await apiRequest<PaginatedResponse<Driver>>("/fleet/drivers?page=1&page_size=50");
        setDrivers(drvRes.items);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData(page, statusFilter);
  }, [page, statusFilter]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<Delivery>("/deliveries", {
        method: "POST",
        body: JSON.stringify({
          recipient_name: createForm.recipient_name.trim(),
          delivery_address: createForm.delivery_address.trim(),
          city: createForm.city.trim() || null,
          scheduled_date: createForm.scheduled_date,
          total_units: Number(createForm.total_units) || 1,
        }),
      });
      setCreateForm({
        recipient_name: "",
        delivery_address: "",
        city: "",
        scheduled_date: new Date().toISOString().slice(0, 10),
        total_units: "1",
      });
      await loadData(1, statusFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleAssignDriver = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignTargetId || !assignDriverId) return;
    setError(null);
    try {
      await apiRequest(`/deliveries/${assignTargetId}/assign`, {
        method: "POST",
        body: JSON.stringify({ driver_id: assignDriverId }),
      });
      setAssignTargetId(null);
      setAssignDriverId("");
      await loadData(page, statusFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleSubmitPod = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activePodId) return;
    setError(null);
    try {
      await apiRequest(`/deliveries/${activePodId}/pod`, {
        method: "POST",
        body: JSON.stringify({
          signed_by_name: podForm.signed_by_name.trim(),
          condition_status: podForm.condition_status,
          delivered_units: podForm.delivered_units ? Number(podForm.delivered_units) : null,
          notes: podForm.notes.trim() || null,
        }),
      });
      setActivePodId(null);
      setPodForm({ signed_by_name: "", condition_status: "intact", delivered_units: "", notes: "" });
      await loadData(page, statusFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleReportException = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeExId) return;
    setError(null);
    try {
      await apiRequest(`/deliveries/${activeExId}/exceptions`, {
        method: "POST",
        body: JSON.stringify({
          exception_type: exForm.exception_type,
          severity: exForm.severity,
          description: exForm.description.trim(),
          reschedule_date: exForm.reschedule_date || null,
        }),
      });
      setActiveExId(null);
      setExForm({
        exception_type: "recipient_unavailable",
        severity: "medium",
        description: "",
        reschedule_date: "",
      });
      await loadData(page, statusFilter);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const columns: ColumnDef<Delivery>[] = [
    {
      key: "number",
      header: "Delivery #",
      render: (d) => (
        <div>
          <div className="font-semibold text-slate-900">{d.delivery_number}</div>
          <div className="text-xs text-slate-500">Scheduled: {d.scheduled_date}</div>
        </div>
      ),
    },
    {
      key: "recipient",
      header: "Recipient & Address",
      render: (d) => (
        <div className="text-xs">
          <div className="font-medium text-slate-800">{d.recipient_name}</div>
          <div className="text-slate-500">
            {d.delivery_address}
            {d.city ? `, ${d.city}` : ""}
          </div>
        </div>
      ),
    },
    {
      key: "units",
      header: "Units",
      align: "right",
      render: (d) => `${d.delivered_units} / ${d.total_units}`,
    },
    {
      key: "status",
      header: "Status",
      render: (d) => <StatusBadge status={d.status} tone={deliveryTone(d.status)} />,
    },
    {
      key: "actions",
      header: "Operations",
      align: "right",
      render: (d) =>
        canWrite ? (
          <div className="flex flex-wrap justify-end gap-1.5">
            <button
              type="button"
              onClick={() => setAssignTargetId(d.id)}
              className="rounded border border-slate-300 px-2 py-1 text-xs text-slate-700 hover:bg-slate-50"
            >
              Assign
            </button>
            {d.status !== "delivered" && (
              <button
                type="button"
                onClick={() => {
                  setActivePodId(d.id);
                  setPodForm((p) => ({ ...p, delivered_units: String(d.total_units) }));
                }}
                className="rounded border border-emerald-200 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
              >
                Record POD
              </button>
            )}
            <button
              type="button"
              onClick={() => setActiveExId(d.id)}
              className="rounded border border-amber-200 bg-amber-50 px-2 py-1 text-xs font-medium text-amber-800 hover:bg-amber-100"
            >
              Exception
            </button>
          </div>
        ) : null,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Delivery Management"
        subtitle="Last-mile scheduling, driver dispatch, Proof of Delivery (POD), and exception rescheduling"
      />

      {error && (
        <div className="mb-4 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiCard label="Total Deliveries" value={perf?.total_deliveries ?? rows.length} />
        <KpiCard
          label="Completion Rate"
          value={perf ? `${perf.completion_rate_pct.toFixed(1)}%` : "—"}
          accent="success"
        />
        <KpiCard
          label="Rescheduled"
          value={perf?.rescheduled_count ?? 0}
          accent={perf && perf.rescheduled_count > 0 ? "warning" : "default"}
        />
        <KpiCard
          label="Open Exceptions"
          value={perf?.open_exceptions ?? 0}
          accent={perf && perf.open_exceptions > 0 ? "danger" : "default"}
        />
      </div>

      <div className="mb-4 flex items-center gap-3 rounded-md border border-slate-200 bg-white p-3">
        <label className="text-xs font-medium uppercase tracking-wide text-slate-500">Status:</label>
        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="rounded border border-slate-300 px-3 py-1.5 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="scheduled">Scheduled</option>
          <option value="assigned">Assigned</option>
          <option value="out_for_delivery">Out for Delivery</option>
          <option value="partially_delivered">Partially Delivered</option>
          <option value="delivered">Delivered</option>
          <option value="rescheduled">Rescheduled</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={rows}
            rowKey={(d) => d.id}
            loading={loading}
            emptyMessage="No deliveries scheduled yet."
            meta={meta}
            onPageChange={setPage}
          />

          {assignTargetId && (
            <form onSubmit={handleAssignDriver} className="rounded-md border border-slate-200 bg-white p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">Assign Driver to Delivery</h3>
                <button type="button" onClick={() => setAssignTargetId(null)} className="text-xs text-slate-500">
                  Cancel
                </button>
              </div>
              <select
                required
                value={assignDriverId}
                onChange={(e) => setAssignDriverId(e.target.value)}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                <option value="">Select Driver...</option>
                {drivers.map((drv) => (
                  <option key={drv.id} value={drv.id}>
                    {drv.full_name} ({drv.employee_code} · {drv.availability_status})
                  </option>
                ))}
              </select>
              <button type="submit" className="rounded bg-slate-800 px-4 py-1.5 text-xs font-medium text-white">
                Confirm Assignment
              </button>
            </form>
          )}

          {activePodId && (
            <form onSubmit={handleSubmitPod} className="rounded-md border border-emerald-200 bg-white p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">Capture Proof of Delivery (POD)</h3>
                <button type="button" onClick={() => setActivePodId(null)} className="text-xs text-slate-500">
                  Cancel
                </button>
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <input
                  type="text"
                  required
                  placeholder="Signed By (Recipient Name)"
                  value={podForm.signed_by_name}
                  onChange={(e) => setPodForm((p) => ({ ...p, signed_by_name: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <select
                  value={podForm.condition_status}
                  onChange={(e) => setPodForm((p) => ({ ...p, condition_status: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="intact">Intact Condition</option>
                  <option value="minor_damage">Minor Damage</option>
                  <option value="partial_shortage">Partial Shortage</option>
                </select>
                <input
                  type="number"
                  min={0}
                  placeholder="Delivered Units"
                  value={podForm.delivered_units}
                  onChange={(e) => setPodForm((p) => ({ ...p, delivered_units: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <button type="submit" className="rounded bg-emerald-700 px-4 py-1.5 text-xs font-medium text-white">
                Complete Delivery & Sync Shipment
              </button>
            </form>
          )}

          {activeExId && (
            <form onSubmit={handleReportException} className="rounded-md border border-amber-200 bg-white p-4 space-y-2.5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">Report Delivery Exception</h3>
                <button type="button" onClick={() => setActiveExId(null)} className="text-xs text-slate-500">
                  Cancel
                </button>
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <select
                  value={exForm.exception_type}
                  onChange={(e) => setExForm((p) => ({ ...p, exception_type: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="recipient_unavailable">Recipient Unavailable</option>
                  <option value="address_issue">Address Issue</option>
                  <option value="refused">Refused</option>
                  <option value="damaged_in_transit">Damaged in Transit</option>
                  <option value="weather_delay">Weather Delay</option>
                </select>
                <select
                  value={exForm.severity}
                  onChange={(e) => setExForm((p) => ({ ...p, severity: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="critical">Critical</option>
                </select>
                <input
                  type="date"
                  value={exForm.reschedule_date}
                  onChange={(e) => setExForm((p) => ({ ...p, reschedule_date: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <input
                type="text"
                required
                placeholder="Exception details (e.g. dock closed after hours)"
                value={exForm.description}
                onChange={(e) => setExForm((p) => ({ ...p, description: e.target.value }))}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <button type="submit" className="rounded bg-amber-700 px-4 py-1.5 text-xs font-medium text-white">
                Log Exception & Auto-Reschedule
              </button>
            </form>
          )}
        </div>

        <div className="h-fit rounded-md border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">Schedule New Delivery</h2>
          {canWrite ? (
            <form onSubmit={handleCreate} className="space-y-2.5">
              <input
                type="text"
                required
                placeholder="Recipient Name"
                value={createForm.recipient_name}
                onChange={(e) =>
                  setCreateForm((p) => ({ ...p, recipient_name: e.target.value }))
                }
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <input
                type="text"
                required
                placeholder="Delivery Street Address"
                value={createForm.delivery_address}
                onChange={(e) =>
                  setCreateForm((p) => ({ ...p, delivery_address: e.target.value }))
                }
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  placeholder="City"
                  value={createForm.city}
                  onChange={(e) => setCreateForm((p) => ({ ...p, city: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
                <input
                  type="number"
                  min={1}
                  required
                  placeholder="Units"
                  value={createForm.total_units}
                  onChange={(e) => setCreateForm((p) => ({ ...p, total_units: e.target.value }))}
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <input
                type="date"
                required
                value={createForm.scheduled_date}
                onChange={(e) =>
                  setCreateForm((p) => ({ ...p, scheduled_date: e.target.value }))
                }
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              />
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Schedule Delivery
              </button>
            </form>
          ) : (
            <p className="text-xs text-slate-500">
              Requires <code>deliveries:write</code> permission to schedule or update deliveries.
            </p>
          )}
        </div>
      </div>
    </div>
  );
};
