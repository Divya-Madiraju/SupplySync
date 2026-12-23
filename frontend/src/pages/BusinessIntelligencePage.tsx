import React, { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest, getStoredTokens } from "../api/client";
import { DataTable } from "../components/ui/DataTable";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  CustomDashboardConfigRecord,
  ExecutiveBiOverview,
  ExpiringLotSummary,
  InventoryBiAnalytics,
  KpiSnapshotRecord,
  ProcurementBiAnalytics,
  SupplierAnalyticsComparison,
  SupplierComparisonMetric,
  WarehouseInventoryBiMetric,
} from "../types/enterprise";

interface SelectOption {
  id: string;
  name: string;
  code?: string;
}

type ActiveTab = "overview" | "suppliers" | "procurement" | "inventory" | "snapshots";

export const BusinessIntelligencePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("analytics:write");

  const [tab, setTab] = useState<ActiveTab>("overview");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [supplierId, setSupplierId] = useState("");

  const [warehouses, setWarehouses] = useState<SelectOption[]>([]);
  const [suppliers, setSuppliers] = useState<SelectOption[]>([]);

  const [overview, setOverview] = useState<ExecutiveBiOverview | null>(null);
  const [supplierBi, setSupplierBi] = useState<SupplierAnalyticsComparison | null>(null);
  const [procurementBi, setProcurementBi] = useState<ProcurementBiAnalytics | null>(null);
  const [inventoryBi, setInventoryBi] = useState<InventoryBiAnalytics | null>(null);
  const [snapshots, setSnapshots] = useState<KpiSnapshotRecord[]>([]);
  const [dashboards, setDashboards] = useState<CustomDashboardConfigRecord[]>([]);

  const [snapshotName, setSnapshotName] = useState("");
  const [presetName, setPresetName] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const buildFilterQuery = useCallback(
    (includeWarehouse = true, includeSupplier = true) => {
      const params = new URLSearchParams();
      if (startDate) params.set("start_date", startDate);
      if (endDate) params.set("end_date", endDate);
      if (includeWarehouse && warehouseId) params.set("warehouse_id", warehouseId);
      if (includeSupplier && supplierId) params.set("supplier_id", supplierId);
      const q = params.toString();
      return q ? `?${q}` : "";
    },
    [startDate, endDate, warehouseId, supplierId]
  );

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, sup, proc, inv, snaps, dash, whRes, supRes] = await Promise.all([
        apiRequest<ExecutiveBiOverview>(`/analytics/overview${buildFilterQuery(true, true)}`),
        apiRequest<SupplierAnalyticsComparison>(`/analytics/suppliers${buildFilterQuery(false, false)}`),
        apiRequest<ProcurementBiAnalytics>(`/analytics/procurement${buildFilterQuery(false, true)}`),
        apiRequest<InventoryBiAnalytics>(`/analytics/inventory${buildFilterQuery(true, false)}`),
        apiRequest<KpiSnapshotRecord[]>("/analytics/snapshots"),
        apiRequest<CustomDashboardConfigRecord[]>("/analytics/dashboards"),
        apiRequest<{ items: SelectOption[] }>("/warehouses?page_size=50").catch(() => ({ items: [] })),
        apiRequest<{ items: SelectOption[] }>("/suppliers?page_size=50").catch(() => ({ items: [] })),
      ]);
      setOverview(ov);
      setSupplierBi(sup);
      setProcurementBi(proc);
      setInventoryBi(inv);
      setSnapshots(Array.isArray(snaps) ? snaps : []);
      setDashboards(Array.isArray(dash) ? dash : []);
      setWarehouses(whRes.items || []);
      setSuppliers(supRes.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Business Intelligence analytics");
    } finally {
      setLoading(false);
    }
  }, [buildFilterQuery]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const handleCaptureSnapshot = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!snapshotName.trim()) return;
    setStatusMessage(null);
    setError(null);
    try {
      await apiRequest<KpiSnapshotRecord>("/analytics/snapshots", {
        method: "POST",
        body: JSON.stringify({
          snapshot_name: snapshotName.trim(),
          period_start: startDate || null,
          period_end: endDate || null,
          warehouse_id: warehouseId || null,
          supplier_id: supplierId || null,
        }),
      });
      setSnapshotName("");
      setStatusMessage("KPI snapshot captured successfully.");
      await loadAnalytics();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to capture KPI snapshot");
    }
  };

  const handleSavePreset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!presetName.trim()) return;
    setStatusMessage(null);
    setError(null);
    try {
      await apiRequest<CustomDashboardConfigRecord>("/analytics/dashboards", {
        method: "POST",
        body: JSON.stringify({
          name: presetName.trim(),
          description: `Saved filter preset (${tab})`,
          layout: { active_tab: tab },
          filters: { startDate, endDate, warehouseId, supplierId },
          is_default: false,
        }),
      });
      setPresetName("");
      setStatusMessage("Dashboard preset saved.");
      await loadAnalytics();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save dashboard preset");
    }
  };

  const handleExportCsv = async () => {
    try {
      const base = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";
      const { accessToken } = getStoredTokens();
      const res = await fetch(`${base}/analytics/export${buildFilterQuery(true, true)}`, {
        headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
      });
      if (!res.ok) throw new Error("Failed to export BI report");
      const csvText = await res.text();
      const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "supplysync-bi-overview.csv";
      a.click();
      URL.revokeObjectURL(url);
      setStatusMessage("CSV report exported.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV export failed");
    }
  };

  const shipmentChartData = overview
    ? Object.entries(overview.shipment_status_breakdown).map(([statusKey, count]) => ({
        status: statusKey.replace(/_/g, " "),
        count,
      }))
    : [];

  const spendTrendData = (procurementBi?.monthly_spend_trend || []).map((pt) => ({
    month: pt.month,
    spend: Number(pt.spend_amount),
    orders: pt.po_count,
  }));

  const warehouseValuationData = (inventoryBi?.warehouses || []).map((w) => ({
    warehouse: w.warehouse_code,
    valuation: Number(w.inventory_valuation),
    utilization: w.capacity_utilization_pct,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Enterprise Business Intelligence
          </h1>
          <p className="text-sm text-slate-500">
            Cross-domain KPIs, supplier reliability comparisons, spend concentration, and warehouse inventory analytics.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleExportCsv()}
          className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          Export Overview CSV
        </button>
      </div>

      {/* Filters bar */}
      <div className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-5">
        <div>
          <label className="block text-xs font-medium text-slate-500">Start Date</label>
          <input
            type="date"
            aria-label="Start Date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500">End Date</label>
          <input
            type="date"
            aria-label="End Date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500">Warehouse Filter</label>
          <select
            aria-label="Warehouse Filter"
            value={warehouseId}
            onChange={(e) => setWarehouseId(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          >
            <option value="">All Warehouses</option>
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.code ? `${w.code} — ${w.name}` : w.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500">Supplier Filter</label>
          <select
            aria-label="Supplier Filter"
            value={supplierId}
            onChange={(e) => setSupplierId(e.target.value)}
            className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          >
            <option value="">All Suppliers</option>
            {suppliers.map((s) => (
              <option key={s.id} value={s.id}>
                {s.code ? `${s.code} — ${s.name}` : s.name}
              </option>
            ))}
          </select>
        </div>
        <div className="flex items-end gap-2">
          <button
            type="button"
            onClick={() => {
              setStartDate("");
              setEndDate("");
              setWarehouseId("");
              setSupplierId("");
            }}
            className="w-full rounded border border-slate-300 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100"
          >
            Reset Filters
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {statusMessage && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {statusMessage}
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ["overview", "Executive Overview"],
            ["suppliers", "Supplier Performance"],
            ["procurement", "Procurement & Spend"],
            ["inventory", "Inventory & Warehouses"],
            ["snapshots", "Snapshots & Presets"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`rounded-md px-3 py-1.5 text-sm font-medium ${
              tab === key
                ? "bg-slate-900 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {loading && !overview ? (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          Loading business intelligence analytics...
        </div>
      ) : (
        <>
          {tab === "overview" && overview && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs font-medium uppercase text-slate-500">On-Time Delivery</p>
                  <p className="mt-1 text-2xl font-semibold text-slate-900">
                    {overview.on_time_delivery_pct}%
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {overview.delayed_shipments} delayed / {overview.total_shipments} shipments
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs font-medium uppercase text-slate-500">Procurement Spend</p>
                  <p className="mt-1 text-2xl font-semibold text-slate-900">
                    ${Number(overview.procurement_expenditure).toLocaleString()}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {overview.total_purchase_orders} POs ({overview.pending_purchase_orders} pending)
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs font-medium uppercase text-slate-500">Warehouse Utilization</p>
                  <p className="mt-1 text-2xl font-semibold text-slate-900">
                    {overview.warehouse_utilization_pct}%
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Turnover ratio: {overview.inventory_turnover_ratio}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs font-medium uppercase text-slate-500">Logistics Spend</p>
                  <p className="mt-1 text-2xl font-semibold text-slate-900">
                    ${Number(overview.logistics_expenditure).toLocaleString()}
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    {overview.active_suppliers} / {overview.total_suppliers} active suppliers
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <h2 className="mb-3 text-sm font-semibold text-slate-900">
                    Shipment Status Distribution
                  </h2>
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height={240} minWidth={220}>
                      <BarChart data={shipmentChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="status" tick={{ fontSize: 12 }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                        <Tooltip />
                        <Bar dataKey="count" fill="#2563eb" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <h2 className="mb-3 text-sm font-semibold text-slate-900">
                    Enterprise Risk Signal Summary
                  </h2>
                  <div className="grid grid-cols-2 gap-3 text-sm">
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Delayed Shipments</p>
                      <p className="text-lg font-semibold text-slate-900">
                        {overview.risk_indicators.delayed_shipments}
                      </p>
                    </div>
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Low-Stock SKUs</p>
                      <p className="text-lg font-semibold text-slate-900">
                        {overview.risk_indicators.low_stock_skus}
                      </p>
                    </div>
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Open CAPA Requests</p>
                      <p className="text-lg font-semibold text-slate-900">
                        {overview.risk_indicators.open_capa_requests}
                      </p>
                    </div>
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Compliance Violations</p>
                      <p className="text-lg font-semibold text-slate-900">
                        {overview.risk_indicators.open_compliance_violations}
                      </p>
                    </div>
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Cold Chain Excursions</p>
                      <p className="text-lg font-semibold text-slate-900">
                        {overview.risk_indicators.open_cold_chain_excursions}
                      </p>
                    </div>
                    <div className="rounded border border-slate-100 bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">Active Product Recalls</p>
                      <p className="text-lg font-semibold text-slate-900">
                        {overview.risk_indicators.active_product_recalls}
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {tab === "suppliers" && supplierBi && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Average OTIF</p>
                  <p className="text-xl font-semibold text-slate-900">{supplierBi.avg_on_time_pct}%</p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Average Defect Rate</p>
                  <p className="text-xl font-semibold text-slate-900">{supplierBi.avg_defect_rate_pct}%</p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Delay-Risk Suppliers</p>
                  <p className="text-xl font-semibold text-slate-900">
                    {supplierBi.delay_risk_suppliers.length}
                  </p>
                </div>
              </div>
              <DataTable<SupplierComparisonMetric>
                rows={supplierBi.suppliers}
                rowKey={(r) => r.supplier_id}
                emptyMessage="No supplier analytics records available."
                columns={[
                  { key: "code", header: "Code", render: (r) => <span className="font-medium">{r.code}</span> },
                  { key: "name", header: "Supplier", render: (r) => r.name },
                  { key: "otif", header: "OTIF %", render: (r) => `${r.on_time_delivery_pct}%` },
                  { key: "defect", header: "Defect %", render: (r) => `${r.defect_rate_pct}%` },
                  { key: "sla", header: "SLA Compliance", render: (r) => `${r.sla_compliance_pct}%` },
                  {
                    key: "score",
                    header: "Reliability Score",
                    render: (r) => (
                      <StatusBadge
                        status={r.composite_reliability_score.toFixed(1)}
                        tone={r.composite_reliability_score >= 80 ? "success" : r.composite_reliability_score >= 60 ? "warning" : "danger"}
                      />
                    ),
                  },
                ]}
              />
            </div>
          )}

          {tab === "procurement" && procurementBi && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Total PO Spend</p>
                  <p className="text-xl font-semibold text-slate-900">
                    ${Number(procurementBi.total_spend).toLocaleString()}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">HHI Concentration</p>
                  <p className="text-xl font-semibold text-slate-900">
                    {procurementBi.hhi_concentration_index}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Avg Approval Cycle</p>
                  <p className="text-xl font-semibold text-slate-900">
                    {procurementBi.po_approval_avg_hours} hrs
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Savings Opportunity</p>
                  <p className="text-xl font-semibold text-slate-900">
                    ${Number(procurementBi.cost_savings_opportunity).toLocaleString()}
                  </p>
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h2 className="mb-3 text-sm font-semibold text-slate-900">Monthly Spend Trend</h2>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height={240} minWidth={220}>
                    <LineChart data={spendTrendData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Line type="monotone" dataKey="spend" stroke="#0f766e" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}

          {tab === "inventory" && inventoryBi && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Inventory Valuation</p>
                  <p className="text-xl font-semibold text-slate-900">
                    ${Number(inventoryBi.total_inventory_valuation).toLocaleString()}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Turnover Ratio</p>
                  <p className="text-xl font-semibold text-slate-900">
                    {inventoryBi.overall_turnover_ratio}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Low Stock / Overstock</p>
                  <p className="text-xl font-semibold text-slate-900">
                    {inventoryBi.low_stock_count} / {inventoryBi.overstock_count}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Expiring (&le;30d)</p>
                  <p className="text-xl font-semibold text-slate-900">
                    {inventoryBi.expiring_within_30d_count}
                  </p>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h2 className="mb-3 text-sm font-semibold text-slate-900">
                  Warehouse Inventory Valuation
                </h2>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height={240} minWidth={220}>
                    <BarChart data={warehouseValuationData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="warehouse" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="valuation" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <DataTable<WarehouseInventoryBiMetric>
                rows={inventoryBi.warehouses}
                rowKey={(r) => r.warehouse_id}
                emptyMessage="No warehouse inventory data available."
                columns={[
                  { key: "code", header: "Warehouse", render: (r) => `${r.warehouse_code} — ${r.warehouse_name}` },
                  { key: "skus", header: "SKUs", render: (r) => r.total_skus },
                  { key: "units", header: "On Hand", render: (r) => r.total_units_on_hand },
                  { key: "val", header: "Valuation", render: (r) => `$${Number(r.inventory_valuation).toLocaleString()}` },
                  { key: "util", header: "Utilization", render: (r) => `${r.capacity_utilization_pct}%` },
                  { key: "turn", header: "Turnover", render: (r) => r.turnover_ratio },
                ]}
              />

              {inventoryBi.expiring_lots.length > 0 && (
                <DataTable<ExpiringLotSummary>
                  rows={inventoryBi.expiring_lots}
                  rowKey={(r) => r.inventory_item_id}
                  emptyMessage="No expiring lots within 30 days."
                  columns={[
                    { key: "lot", header: "Lot", render: (r) => r.lot_number || "N/A" },
                    { key: "expiry", header: "Expiry Date", render: (r) => r.expiry_date },
                    { key: "days", header: "Days Left", render: (r) => r.days_to_expiry },
                    { key: "qty", header: "Qty At Risk", render: (r) => r.quantity_on_hand },
                    { key: "val", header: "Value At Risk", render: (r) => `$${Number(r.valuation_at_risk).toLocaleString()}` },
                  ]}
                />
              )}
            </div>
          )}

          {tab === "snapshots" && (
            <div className="space-y-6">
              {canWrite && (
                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <form
                    onSubmit={(e) => void handleCaptureSnapshot(e)}
                    className="flex items-end gap-3 rounded-lg border border-slate-200 bg-white p-4"
                  >
                    <div className="flex-1">
                      <label className="block text-xs font-medium text-slate-600">
                        Capture KPI Snapshot
                      </label>
                      <input
                        type="text"
                        placeholder="e.g. Q4 Close Baseline"
                        value={snapshotName}
                        onChange={(e) => setSnapshotName(e.target.value)}
                        className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                        required
                      />
                    </div>
                    <button
                      type="submit"
                      className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
                    >
                      Save Snapshot
                    </button>
                  </form>

                  <form
                    onSubmit={(e) => void handleSavePreset(e)}
                    className="flex items-end gap-3 rounded-lg border border-slate-200 bg-white p-4"
                  >
                    <div className="flex-1">
                      <label className="block text-xs font-medium text-slate-600">
                        Save Filter Dashboard Preset
                      </label>
                      <input
                        type="text"
                        placeholder="e.g. East Region Operations"
                        value={presetName}
                        onChange={(e) => setPresetName(e.target.value)}
                        className="mt-1 w-full rounded border border-slate-300 px-3 py-1.5 text-sm"
                        required
                      />
                    </div>
                    <button
                      type="submit"
                      className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                    >
                      Save Preset
                    </button>
                  </form>
                </div>
              )}

              <div className="space-y-2">
                <h2 className="text-sm font-semibold text-slate-900">Captured KPI Snapshots</h2>
                <DataTable<KpiSnapshotRecord>
                  rows={snapshots}
                  rowKey={(r) => r.id}
                  emptyMessage="No KPI snapshots captured yet."
                  columns={[
                    { key: "name", header: "Snapshot", render: (r) => <span className="font-medium">{r.snapshot_name}</span> },
                    { key: "captured", header: "Captured At", render: (r) => new Date(r.captured_at).toLocaleString() },
                    {
                      key: "otif",
                      header: "OTIF %",
                      render: (r) => `${String(r.metrics.on_time_delivery_pct ?? "-")}%`,
                    },
                    {
                      key: "spend",
                      header: "Procurement Spend",
                      render: (r) => `$${String(r.metrics.procurement_expenditure ?? "0")}`,
                    },
                  ]}
                />
              </div>

              <div className="space-y-2">
                <h2 className="text-sm font-semibold text-slate-900">Saved Dashboard Presets</h2>
                <DataTable<CustomDashboardConfigRecord>
                  rows={dashboards}
                  rowKey={(r) => r.id}
                  emptyMessage="No custom dashboard presets saved."
                  columns={[
                    { key: "name", header: "Preset Name", render: (r) => <span className="font-medium">{r.name}</span> },
                    { key: "desc", header: "Description", render: (r) => r.description || "-" },
                    { key: "created", header: "Created", render: (r) => new Date(r.created_at).toLocaleDateString() },
                  ]}
                />
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
