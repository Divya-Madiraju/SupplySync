import React, { useCallback, useEffect, useState } from "react";
import { apiRequest, ApiError } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { StorageBin, Warehouse, WarehouseTask } from "../types/api";

export const WarehousesPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [selectedWh, setSelectedWh] = useState<Warehouse | null>(null);
  const [bins, setBins] = useState<StorageBin[]>([]);
  const [tasks, setTasks] = useState<WarehouseTask[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [region, setRegion] = useState("North America");
  const [capacity, setCapacity] = useState(10000);
  const [coldChain, setColdChain] = useState(false);

  const loadWarehouses = useCallback(async () => {
    setLoading(true);
    try {
      const list = await apiRequest<Warehouse[]>("/warehouses");
      setWarehouses(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load warehouses");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWarehouses();
  }, [loadWarehouses]);

  const inspectWarehouse = async (wh: Warehouse) => {
    setSelectedWh(wh);
    try {
      const [b, t] = await Promise.all([
        apiRequest<StorageBin[]>(`/warehouses/${wh.id}/bins`),
        apiRequest<WarehouseTask[]>(`/warehouses/${wh.id}/tasks`),
      ]);
      setBins(b);
      setTasks(t);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to inspect warehouse");
    }
  };

  const handleCreateWarehouse = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest<Warehouse>("/warehouses", {
        method: "POST",
        body: JSON.stringify({
          code,
          name,
          region,
          total_capacity_units: Number(capacity),
          supports_cold_chain: coldChain,
        }),
      });
      setCode("");
      setName("");
      await loadWarehouses();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to register warehouse");
    }
  };

  const columns: ColumnDef<Warehouse>[] = [
    {
      key: "code",
      header: "Code",
      render: (w) => (
        <button
          type="button"
          onClick={() => void inspectWarehouse(w)}
          className="font-mono text-xs font-semibold text-brand-700 hover:underline"
        >
          {w.code}
        </button>
      ),
    },
    {
      key: "name",
      header: "Facility",
      render: (w) => (
        <div>
          <div className="font-medium text-slate-900">{w.name}</div>
          <div className="text-xs text-slate-500">
            {w.region} · {w.country}
          </div>
        </div>
      ),
    },
    {
      key: "utilization",
      header: "Utilization",
      align: "right",
      render: (w) => (
        <div className="text-xs">
          <span className="font-medium">{w.utilization_pct.toFixed(1)}%</span>{" "}
          <span className="text-slate-500">
            ({w.occupied_units}/{w.total_capacity_units})
          </span>
        </div>
      ),
    },
    {
      key: "cold_chain",
      header: "Capabilities",
      render: (w) =>
        w.supports_cold_chain ? (
          <StatusBadge status="Cold Chain" tone="info" />
        ) : (
          <StatusBadge status="Ambient" tone="neutral" />
        ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Warehouse Management (WMS)"
        subtitle="Multi-site warehouse capacity, storage bins, and fulfillment task execution"
      />

      {error && (
        <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <DataTable
            columns={columns}
            rows={warehouses}
            rowKey={(w) => w.id}
            loading={loading}
            emptyMessage="No warehouses registered yet."
          />

          {selectedWh && (
            <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
              <h3 className="mb-3 border-b border-slate-200 pb-2 text-sm font-semibold text-slate-900">
                {selectedWh.name} ({selectedWh.code}) — Bins ({bins.length}) & Tasks ({tasks.length})
              </h3>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
                <div>
                  <div className="font-semibold text-slate-700">Storage Bins</div>
                  <ul className="mt-1.5 space-y-1 text-slate-600">
                    {bins.length === 0 ? (
                      <li>No bins configured.</li>
                    ) : (
                      bins.map((b) => (
                        <li key={b.id}>
                          {b.bin_code} (Zone {b.zone} · {b.bin_type})
                        </li>
                      ))
                    )}
                  </ul>
                </div>
                <div>
                  <div className="font-semibold text-slate-700">Active Warehouse Tasks</div>
                  <ul className="mt-1.5 space-y-1 text-slate-600">
                    {tasks.length === 0 ? (
                      <li>No tasks queued.</li>
                    ) : (
                      tasks.map((t) => (
                        <li key={t.id}>
                          {t.task_type.toUpperCase()} · {t.reference_code} ({t.status})
                        </li>
                      ))
                    )}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>

        {hasPermission("warehouses:write") && (
          <div className="h-fit rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-slate-800">Register Warehouse</h2>
            <form onSubmit={handleCreateWarehouse} className="space-y-2.5">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Code</label>
                <input
                  type="text"
                  required
                  value={code}
                  onChange={(e) => setCode(e.target.value.toUpperCase())}
                  placeholder="WH-EU-01"
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Facility Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Region</label>
                <input
                  type="text"
                  required
                  value={region}
                  onChange={(e) => setRegion(e.target.value)}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Capacity (Units)
                </label>
                <input
                  type="number"
                  min="1"
                  required
                  value={capacity}
                  onChange={(e) => setCapacity(Number(e.target.value))}
                  className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <label className="flex items-center gap-2 pt-1 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={coldChain}
                  onChange={(e) => setColdChain(e.target.checked)}
                />
                Cold-chain storage capable
              </label>
              <button
                type="submit"
                className="w-full rounded bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Create Warehouse
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
