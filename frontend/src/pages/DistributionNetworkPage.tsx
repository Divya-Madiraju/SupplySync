import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, Warehouse } from "../types/api";
import type {
  DistributionCenter,
  DistributionZone,
  NetworkAnalytics,
  NetworkTransferPlan,
} from "../types/enterprise";

export const DistributionNetworkPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("network:write");

  const [analytics, setAnalytics] = useState<NetworkAnalytics | null>(null);
  const [zones, setZones] = useState<DistributionZone[]>([]);
  const [centers, setCenters] = useState<DistributionCenter[]>([]);
  const [transfers, setTransfers] = useState<NetworkTransferPlan[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [zoneForm, setZoneForm] = useState({
    zone_code: "",
    name: "",
    region: "North America",
    countries_csv: "US",
    target_sla_hours: "48",
  });
  const [centerForm, setCenterForm] = useState({
    warehouse_id: "",
    zone_id: "",
    dc_tier: "regional_dc",
    daily_throughput_capacity: "2500",
    operating_cost_per_unit: "1.25",
  });
  const [transferForm, setTransferForm] = useState({
    source_dc_id: "",
    destination_dc_id: "",
    quantity: "100",
  });

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [aRes, zRes, cRes, tRes] = await Promise.all([
        apiRequest<NetworkAnalytics>("/network/analytics"),
        apiRequest<DistributionZone[]>("/network/zones"),
        apiRequest<DistributionCenter[]>("/network/centers"),
        apiRequest<NetworkTransferPlan[]>("/network/transfers"),
      ]);
      setAnalytics(aRes);
      setZones(zRes);
      setCenters(cRes);
      setTransfers(tRes);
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
    void loadData();
  }, []);

  const handleAddZone = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/network/zones", {
        method: "POST",
        body: JSON.stringify({
          ...zoneForm,
          target_sla_hours: Number(zoneForm.target_sla_hours || "48"),
        }),
      });
      setZoneForm({ zone_code: "", name: "", region: "North America", countries_csv: "US", target_sla_hours: "48" });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleAddCenter = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!centerForm.warehouse_id) return;
    setError(null);
    try {
      await apiRequest("/network/centers", {
        method: "POST",
        body: JSON.stringify({
          warehouse_id: centerForm.warehouse_id,
          zone_id: centerForm.zone_id || null,
          dc_tier: centerForm.dc_tier,
          daily_throughput_capacity: Number(centerForm.daily_throughput_capacity || "2000"),
          operating_cost_per_unit: centerForm.operating_cost_per_unit || "1.25",
        }),
      });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handlePlanTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!transferForm.source_dc_id || !transferForm.destination_dc_id) return;
    setError(null);
    try {
      await apiRequest("/network/transfers", {
        method: "POST",
        body: JSON.stringify({
          source_dc_id: transferForm.source_dc_id,
          destination_dc_id: transferForm.destination_dc_id,
          quantity: Number(transferForm.quantity || "100"),
        }),
      });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleDispatch = async (planId: string) => {
    setError(null);
    try {
      await apiRequest(`/network/transfers/${planId}/dispatch`, { method: "POST" });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const centerCols: ColumnDef<DistributionCenter>[] = [
    {
      key: "warehouse",
      header: "Distribution Center",
      render: (c) => (
        <div className="text-xs">
          <div className="font-semibold text-slate-900">{c.warehouse_name}</div>
          <div className="font-mono text-slate-500">{c.warehouse_code} ({c.dc_tier})</div>
        </div>
      ),
    },
    { key: "region", header: "Region", render: (c) => <span className="text-xs">{c.region}</span> },
    {
      key: "utilization",
      header: "Capacity Util.",
      render: (c) => (
        <span className="font-mono text-xs">
          {c.occupied_units}/{c.total_capacity_units} ({c.utilization_percent}%)
        </span>
      ),
    },
    { key: "status", header: "Status", render: (c) => <StatusBadge status={c.status} tone="success" /> },
  ];

  const transferCols: ColumnDef<NetworkTransferPlan>[] = [
    { key: "plan_number", header: "Plan #", render: (t) => <span className="font-mono text-xs font-semibold">{t.plan_number}</span> },
    { key: "qty", header: "Quantity", render: (t) => <span className="font-mono text-xs">{t.quantity}</span> },
    { key: "cost", header: "Est. Cost", render: (t) => <span className="font-mono text-xs">${t.estimated_cost}</span> },
    { key: "status", header: "Status", render: (t) => <StatusBadge status={t.status} tone={t.status === "dispatched" ? "success" : "warning"} /> },
    {
      key: "actions",
      header: "Action",
      render: (t) =>
        canWrite && t.status === "planned" ? (
          <button
            onClick={() => void handleDispatch(t.id)}
            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
          >
            Dispatch Transfer
          </button>
        ) : null,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Distribution Network Management"
        subtitle="Configure regional distribution zones, monitor DC hub capacity, and orchestrate inter-center inventory transfers."
      />

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      {analytics && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Distribution Zones" value={analytics.total_zones} />
          <KpiCard label="Active Hubs / DCs" value={analytics.active_centers} />
          <KpiCard label="Avg Hub Utilization" value={`${analytics.avg_capacity_utilization_percent}%`} />
          <KpiCard label="Est. Transfer Cost" value={`$${analytics.total_estimated_transfer_cost}`} />
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <div className="space-y-2">
            <h2 className="text-sm font-semibold text-slate-900">Distribution Center Profiles</h2>
            <DataTable
              columns={centerCols}
              rows={centers}
              rowKey={(c) => c.id}
              loading={loading}
              emptyMessage="No distribution center profiles configured."
            />
          </div>
          <div className="space-y-2">
            <h2 className="text-sm font-semibold text-slate-900">Inter-DC Transfer Plans</h2>
            <DataTable
              columns={transferCols}
              rows={transfers}
              rowKey={(t) => t.id}
              loading={loading}
              emptyMessage="No inter-DC transfers planned."
            />
          </div>
        </div>

        {canWrite && (
          <div className="space-y-4">
            <form onSubmit={handleAddZone} className="space-y-2 rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="text-sm font-semibold text-slate-900">Add Distribution Zone</h2>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  value={zoneForm.zone_code}
                  onChange={(e) => setZoneForm({ ...zoneForm, zone_code: e.target.value })}
                  placeholder="Code (NA-EAST)"
                  className="rounded border border-slate-300 px-2 py-1.5 text-xs"
                />
                <input
                  required
                  value={zoneForm.name}
                  onChange={(e) => setZoneForm({ ...zoneForm, name: e.target.value })}
                  placeholder="Zone Name"
                  className="rounded border border-slate-300 px-2 py-1.5 text-xs"
                />
              </div>
              <button type="submit" className="w-full rounded bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white">
                Save Zone
              </button>
            </form>

            <form onSubmit={handleAddCenter} className="space-y-2 rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="text-sm font-semibold text-slate-900">Register Hub / DC</h2>
              <select
                required
                value={centerForm.warehouse_id}
                onChange={(e) => setCenterForm({ ...centerForm, warehouse_id: e.target.value })}
                className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="">Select Warehouse...</option>
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.code} — {w.name}
                  </option>
                ))}
              </select>
              <select
                value={centerForm.zone_id}
                onChange={(e) => setCenterForm({ ...centerForm, zone_id: e.target.value })}
                className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="">Assign Zone...</option>
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.zone_code} — {z.name}
                  </option>
                ))}
              </select>
              <button type="submit" className="w-full rounded bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white">
                Register Center
              </button>
            </form>

            <form onSubmit={handlePlanTransfer} className="space-y-2 rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="text-sm font-semibold text-slate-900">Plan Inter-DC Transfer</h2>
              <select
                required
                value={transferForm.source_dc_id}
                onChange={(e) => setTransferForm({ ...transferForm, source_dc_id: e.target.value })}
                className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="">Source Center...</option>
                {centers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.warehouse_code} — {c.warehouse_name}
                  </option>
                ))}
              </select>
              <select
                required
                value={transferForm.destination_dc_id}
                onChange={(e) => setTransferForm({ ...transferForm, destination_dc_id: e.target.value })}
                className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
              >
                <option value="">Destination Center...</option>
                {centers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.warehouse_code} — {c.warehouse_name}
                  </option>
                ))}
              </select>
              <input
                type="number"
                min={1}
                value={transferForm.quantity}
                onChange={(e) => setTransferForm({ ...transferForm, quantity: e.target.value })}
                placeholder="Units"
                className="w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
              />
              <button type="submit" className="w-full rounded bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white">
                Plan Transfer
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
