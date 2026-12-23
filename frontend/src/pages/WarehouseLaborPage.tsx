import React, { useCallback, useEffect, useState } from "react";
import { Calendar, CheckCircle2, ClipboardCheck, Plus, RefreshCw, Users } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, Warehouse } from "../types/api";
import type {
  WarehouseLaborAnalytics,
  WarehouseShift,
  WarehouseWorker,
  WorkerProductivityIndicator,
  WorkerShiftAssignment,
} from "../types/labor";

export const WarehouseLaborPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("warehouses:write");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [warehouseId, setWarehouseId] = useState("");
  const [workers, setWorkers] = useState<WarehouseWorker[]>([]);
  const [shifts, setShifts] = useState<WarehouseShift[]>([]);
  const [assignments, setAssignments] = useState<WorkerShiftAssignment[]>([]);
  const [analytics, setAnalytics] = useState<WarehouseLaborAnalytics | null>(null);

  const [workerCode, setWorkerCode] = useState("");
  const [workerName, setWorkerName] = useState("");
  const [workerRole, setWorkerRole] = useState("picker");

  const [shiftName, setShiftName] = useState("");
  const [shiftDate, setShiftDate] = useState(() => new Date().toISOString().slice(0, 10));

  const [assignShiftId, setAssignShiftId] = useState("");
  const [assignWorkerId, setAssignWorkerId] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = warehouseId ? `?warehouse_id=${warehouseId}` : "";
      const [whRes, wData, sData, aData, anData] = await Promise.all([
        apiRequest<PaginatedResponse<Warehouse>>("/warehouses"),
        apiRequest<WarehouseWorker[]>(`/warehouse-labor/workers${qs}`),
        apiRequest<WarehouseShift[]>(`/warehouse-labor/shifts${qs}`),
        apiRequest<WorkerShiftAssignment[]>(`/warehouse-labor/assignments${qs}`),
        apiRequest<WarehouseLaborAnalytics>(`/warehouse-labor/analytics${qs}`),
      ]);
      setWarehouses(whRes.items);
      setWorkers(wData);
      setShifts(sData);
      setAssignments(aData);
      setAnalytics(anData);
      if (sData.length > 0) setAssignShiftId((prev) => prev || sData[0].id);
      if (wData.length > 0) setAssignWorkerId((prev) => prev || wData[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load warehouse labor console.");
    } finally {
      setLoading(false);
    }
  }, [warehouseId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const targetWarehouseId = warehouseId || warehouses[0]?.id || "";

  const handleCreateWorker = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetWarehouseId) return;
    try {
      await apiRequest("/warehouse-labor/workers", {
        method: "POST",
        body: JSON.stringify({
          warehouse_id: targetWarehouseId,
          worker_code: workerCode,
          full_name: workerName,
          role_specialty: workerRole,
        }),
      });
      setWorkerCode("");
      setWorkerName("");
      setStatusMessage("Warehouse worker registered.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create worker.");
    }
  };

  const handleCreateShift = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!targetWarehouseId) return;
    try {
      await apiRequest("/warehouse-labor/shifts", {
        method: "POST",
        body: JSON.stringify({
          warehouse_id: targetWarehouseId,
          shift_name: shiftName,
          shift_date: shiftDate,
        }),
      });
      setShiftName("");
      setStatusMessage("Warehouse shift scheduled.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to schedule shift.");
    }
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignShiftId || !assignWorkerId) return;
    try {
      await apiRequest("/warehouse-labor/assignments", {
        method: "POST",
        body: JSON.stringify({
          shift_id: assignShiftId,
          worker_id: assignWorkerId,
          task_type: "picking",
        }),
      });
      setStatusMessage("Worker assigned to shift.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to assign worker.");
    }
  };

  const handleCompleteAssignment = async (assignmentId: string) => {
    try {
      await apiRequest(`/warehouse-labor/assignments/${assignmentId}/complete`, {
        method: "POST",
        body: JSON.stringify({ units_processed: 50, error_units: 0, completion_minutes: 30 }),
      });
      setStatusMessage("Assignment completed and productivity logged.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to complete assignment.");
    }
  };

  const shiftCols: ColumnDef<WarehouseShift>[] = [
    { key: "name", header: "Shift", render: (r) => <span className="font-medium text-slate-900">{r.shift_name}</span> },
    { key: "date", header: "Date", render: (r) => <span>{r.shift_date}</span> },
    { key: "window", header: "Hours", render: (r) => <span>{r.start_hour}:00 – {r.end_hour}:00</span> },
    { key: "sla", header: "SLA Target", render: (r) => <span>{r.sla_target_minutes} min</span> },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
  ];

  const assignCols: ColumnDef<WorkerShiftAssignment>[] = [
    { key: "task", header: "Task Type", render: (r) => <span className="capitalize text-slate-800">{r.task_type}</span> },
    { key: "worker", header: "Worker ID", render: (r) => <span className="font-mono text-xs text-slate-600">{workers.find((w) => w.id === r.worker_id)?.full_name || r.worker_id.slice(0, 8)}</span> },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
    {
      key: "complete",
      header: "Action",
      align: "right",
      render: (r) =>
        canWrite && r.status !== "completed" ? (
          <button
            type="button"
            onClick={() => void handleCompleteAssignment(r.id)}
            className="inline-flex items-center gap-1 rounded border border-emerald-300 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
          >
            <CheckCircle2 className="h-3 w-3" />
            Complete Task
          </button>
        ) : (
          <span className="text-xs text-slate-400">Logged</span>
        ),
    },
  ];

  const prodCols: ColumnDef<WorkerProductivityIndicator>[] = [
    { key: "worker", header: "Associate", render: (r) => <span className="font-medium text-slate-900">{r.full_name} ({r.worker_code})</span> },
    { key: "role", header: "Specialty", render: (r) => <span className="capitalize text-slate-600">{r.role_specialty}</span> },
    { key: "tasks", header: "Tasks Done", render: (r) => <span>{r.tasks_completed}</span> },
    { key: "units", header: "Units/Hr", render: (r) => <span>{r.units_per_hour_indicator}</span> },
    { key: "acc", header: "Accuracy", render: (r) => <span>{r.accuracy_pct}%</span> },
    { key: "sla", header: "SLA Compliance", align: "right", render: (r) => <span>{r.sla_compliance_pct}%</span> },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Warehouse Labor & Shift Productivity</h1>
          <p className="text-sm text-slate-500">
            Associate roster, shift calendar, task allocation, and SLA throughput metrics across facilities.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            aria-label="Filter by warehouse"
            value={warehouseId}
            onChange={(e) => setWarehouseId(e.target.value)}
            className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm"
          >
            <option value="">All Warehouses</option>
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>{w.code} — {w.name}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Active Associates" value={analytics?.total_active_workers ?? workers.length} sublabel={`${analytics?.total_shifts ?? shifts.length} scheduled shifts`} />
        <KpiCard label="Shift Utilization" value={`${analytics?.shift_utilization_pct ?? 0}%`} sublabel={`${analytics?.tasks_completed ?? 0} tasks completed`} />
        <KpiCard label="Pick / Pack Accuracy" value={`${analytics?.pick_accuracy_pct ?? 100}%`} sublabel={`Pack accuracy: ${analytics?.pack_accuracy_pct ?? 100}%`} />
        <KpiCard label="SLA Compliance" value={`${analytics?.sla_compliance_pct ?? 100}%`} sublabel={`Avg time: ${analytics?.avg_completion_minutes ?? 0} min`} />
      </div>

      {error && <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {statusMessage && <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{statusMessage}</div>}

      {canWrite && (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
          <form onSubmit={(e) => void handleCreateWorker(e)} className="space-y-2 rounded-md border border-slate-200 bg-white p-4">
            <div className="flex items-center gap-1.5 text-sm font-semibold text-slate-900"><Users className="h-4 w-4" />Register Worker</div>
            <input type="text" required value={workerCode} onChange={(e) => setWorkerCode(e.target.value)} placeholder="Worker Code (W-101)" className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm" />
            <input type="text" required value={workerName} onChange={(e) => setWorkerName(e.target.value)} placeholder="Full Name" className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm" />
            <select value={workerRole} onChange={(e) => setWorkerRole(e.target.value)} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm">
              <option value="picker">Picker</option>
              <option value="packer">Packer</option>
              <option value="receiver">Receiver</option>
              <option value="dispatcher">Dispatcher</option>
              <option value="lead">Shift Lead</option>
            </select>
            <button type="submit" className="inline-flex items-center gap-1 rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"><Plus className="h-3.5 w-3.5" />Add Worker</button>
          </form>

          <form onSubmit={(e) => void handleCreateShift(e)} className="space-y-2 rounded-md border border-slate-200 bg-white p-4">
            <div className="flex items-center gap-1.5 text-sm font-semibold text-slate-900"><Calendar className="h-4 w-4" />Schedule Shift</div>
            <input type="text" required value={shiftName} onChange={(e) => setShiftName(e.target.value)} placeholder="Shift Name (Morning Wave)" className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm" />
            <input type="date" required value={shiftDate} onChange={(e) => setShiftDate(e.target.value)} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm" />
            <button type="submit" className="inline-flex items-center gap-1 rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"><Plus className="h-3.5 w-3.5" />Create Shift</button>
          </form>

          <form onSubmit={(e) => void handleAssign(e)} className="space-y-2 rounded-md border border-slate-200 bg-white p-4">
            <div className="flex items-center gap-1.5 text-sm font-semibold text-slate-900"><ClipboardCheck className="h-4 w-4" />Allocate Shift Task</div>
            <select value={assignShiftId} onChange={(e) => setAssignShiftId(e.target.value)} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm">
              {shifts.map((s) => <option key={s.id} value={s.id}>{s.shift_name} ({s.shift_date})</option>)}
            </select>
            <select value={assignWorkerId} onChange={(e) => setAssignWorkerId(e.target.value)} className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm">
              {workers.map((w) => <option key={w.id} value={w.id}>{w.full_name} ({w.worker_code})</option>)}
            </select>
            <button type="submit" className="inline-flex items-center gap-1 rounded bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800">Assign Worker</button>
          </form>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <DataTable columns={shiftCols} rows={shifts} rowKey={(r) => r.id} loading={loading} emptyMessage="No shifts scheduled yet." />
        <DataTable columns={assignCols} rows={assignments} rowKey={(r) => r.id} loading={loading} emptyMessage="No active shift assignments." />
      </div>

      <DataTable
        columns={prodCols}
        rows={analytics?.workers ?? []}
        rowKey={(r) => r.worker_id}
        loading={loading}
        emptyMessage="No associate throughput records logged."
      />
      {analytics?.methodology_note && (
        <p className="text-xs text-slate-500">{analytics.methodology_note}</p>
      )}
    </div>
  );
};
