import React, { useCallback, useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { DataTable } from "../components/ui/DataTable";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  DemandForecastRecord,
  InventoryOptimizationItem,
  InventoryOptimizationSummary,
  ProcurementIntelligenceSummary,
  PurchaseRecommendationItem,
} from "../types/enterprise";

interface SelectOption {
  id: string;
  name: string;
  code?: string;
  sku?: string;
}

export const DemandForecastingPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("analytics:write");

  const [tab, setTab] = useState<"forecast" | "inventory" | "procurement">("forecast");
  const [products, setProducts] = useState<SelectOption[]>([]);
  const [warehouses, setWarehouses] = useState<SelectOption[]>([]);

  const [productId, setProductId] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [granularity, setGranularity] = useState("weekly");
  const [horizonPeriods, setHorizonPeriods] = useState(8);
  const [algorithm, setAlgorithm] = useState("gradient_boosting_regressor");

  const [forecasts, setForecasts] = useState<DemandForecastRecord[]>([]);
  const [activeForecast, setActiveForecast] = useState<DemandForecastRecord | null>(null);
  const [invOpt, setInvOpt] = useState<InventoryOptimizationSummary | null>(null);
  const [procIntel, setProcIntel] = useState<ProcurementIntelligenceSummary | null>(null);

  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [fcList, invRes, procRes, prodRes, whRes] = await Promise.all([
        apiRequest<DemandForecastRecord[]>("/intelligence/demand-forecast"),
        apiRequest<InventoryOptimizationSummary>("/intelligence/inventory-optimization"),
        apiRequest<ProcurementIntelligenceSummary>("/intelligence/procurement"),
        apiRequest<{ items: SelectOption[] }>("/products?page_size=50").catch(() => ({ items: [] })),
        apiRequest<{ items: SelectOption[] }>("/warehouses?page_size=50").catch(() => ({ items: [] })),
      ]);
      const list = Array.isArray(fcList) ? fcList : [];
      setForecasts(list);
      setActiveForecast((prev) => prev ?? list[0] ?? null);
      setInvOpt(invRes);
      setProcIntel(procRes);
      setProducts(prodRes.items || []);
      setWarehouses(whRes.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI forecasting workspace");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleRunForecast = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setError(null);
    try {
      const created = await apiRequest<DemandForecastRecord>("/intelligence/demand-forecast", {
        method: "POST",
        body: JSON.stringify({
          product_id: productId || null,
          warehouse_id: warehouseId || null,
          granularity,
          horizon_periods: Number(horizonPeriods),
          algorithm,
        }),
      });
      setActiveForecast(created);
      setForecasts((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to execute demand forecast");
    } finally {
      setRunning(false);
    }
  };

  const chartSeries = (activeForecast?.forecast_points || []).map((pt) => ({
    period: pt.period_label,
    predicted: pt.predicted_demand,
    actual: pt.actual_demand,
    lower: pt.lower_bound,
    upper: pt.upper_bound,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">
          AI Demand Forecasting & Optimization
        </h1>
        <p className="text-sm text-slate-500">
          Time-series machine learning forecasts with holdout validation metrics, dynamic safety stock / EOQ, and procurement recommendations.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ["forecast", "Demand Forecasting"],
            ["inventory", "Inventory Optimization (EOQ/ROP)"],
            ["procurement", "Procurement Intelligence"],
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

      {tab === "forecast" && (
        <div className="space-y-6">
          {canWrite && (
            <form
              onSubmit={(e) => void handleRunForecast(e)}
              className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-6"
            >
              <div>
                <label className="block text-xs font-medium text-slate-500">Product</label>
                <select
                  aria-label="Product"
                  value={productId}
                  onChange={(e) => setProductId(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="">All Products</option>
                  {products.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.sku ? `${p.sku} — ${p.name}` : p.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500">Warehouse</label>
                <select
                  aria-label="Warehouse"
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
                <label className="block text-xs font-medium text-slate-500">Granularity</label>
                <select
                  aria-label="Granularity"
                  value={granularity}
                  onChange={(e) => setGranularity(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="daily">Daily</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500">Horizon</label>
                <input
                  type="number"
                  aria-label="Horizon"
                  min={1}
                  max={90}
                  value={horizonPeriods}
                  onChange={(e) => setHorizonPeriods(Number(e.target.value))}
                  className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500">Model</label>
                <select
                  aria-label="Model"
                  value={algorithm}
                  onChange={(e) => setAlgorithm(e.target.value)}
                  className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
                >
                  <option value="gradient_boosting_regressor">Gradient Boosting</option>
                  <option value="ridge_regression">Ridge Regression</option>
                </select>
              </div>
              <div className="flex items-end">
                <button
                  type="submit"
                  disabled={running}
                  className="w-full rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
                >
                  {running ? "Training..." : "Run Forecast"}
                </button>
              </div>
            </form>
          )}

          {activeForecast ? (
            <div className="space-y-4">
              {activeForecast.uses_synthetic_baseline && (
                <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800">
                  <strong>Baseline Notice:</strong> {activeForecast.baseline_disclosure}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Holdout MAE / RMSE</p>
                  <p className="mt-1 text-xl font-semibold text-slate-900">
                    {activeForecast.mae} / {activeForecast.rmse}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Validation MAPE</p>
                  <p className="mt-1 text-xl font-semibold text-slate-900">
                    {activeForecast.mape_pct}%
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Trend Direction</p>
                  <div className="mt-1">
                    <StatusBadge
                      status={activeForecast.trend_direction}
                      tone={
                        activeForecast.trend_direction === "increasing"
                          ? "info"
                          : activeForecast.trend_direction === "decreasing"
                          ? "warning"
                          : "neutral"
                      }
                    />
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 bg-white p-4">
                  <p className="text-xs uppercase text-slate-500">Seasonality Strength</p>
                  <p className="mt-1 text-xl font-semibold text-slate-900">
                    {(activeForecast.seasonality_strength * 100).toFixed(1)}%
                  </p>
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-white p-4">
                <h2 className="mb-3 text-sm font-semibold text-slate-900">
                  Demand Forecast & 90% Prediction Interval ({activeForecast.granularity})
                </h2>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height={240} minWidth={240}>
                    <AreaChart data={chartSeries}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Area
                        type="monotone"
                        dataKey="upper"
                        stroke="none"
                        fill="#dbeafe"
                        fillOpacity={0.6}
                      />
                      <Area
                        type="monotone"
                        dataKey="predicted"
                        stroke="#2563eb"
                        fill="#93c5fd"
                        fillOpacity={0.25}
                        strokeWidth={2}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          ) : (
            !loading && (
              <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                No forecasts generated yet. Run a demand forecast above to train a horizon model.
              </div>
            )
          )}

          {forecasts.length > 0 && (
            <DataTable<DemandForecastRecord>
              rows={forecasts}
              rowKey={(r) => r.id}
              emptyMessage="No saved forecasts."
              columns={[
                { key: "gran", header: "Granularity", render: (r) => r.granularity },
                { key: "algo", header: "Algorithm", render: (r) => r.algorithm },
                { key: "horizon", header: "Horizon", render: (r) => `${r.horizon_periods} periods` },
                { key: "mape", header: "MAPE %", render: (r) => `${r.mape_pct}%` },
                {
                  key: "synth",
                  header: "Data Basis",
                  render: (r) => (
                    <StatusBadge
                      status={r.uses_synthetic_baseline ? "Synthetic Augmented" : "Observed History"}
                      tone={r.uses_synthetic_baseline ? "warning" : "success"}
                    />
                  ),
                },
              ]}
            />
          )}
        </div>
      )}

      {tab === "inventory" && invOpt && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Items Analyzed</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                {invOpt.total_items_analyzed}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Reorder Now Flags</p>
              <p className="mt-1 text-2xl font-semibold text-red-700">
                {invOpt.reorder_now_count}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Annual Carrying Cost</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                ${invOpt.total_annual_carrying_cost.toLocaleString()}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Potential Holding Savings</p>
              <p className="mt-1 text-2xl font-semibold text-emerald-700">
                ${invOpt.estimated_holding_savings.toLocaleString()}
              </p>
            </div>
          </div>

          <DataTable<InventoryOptimizationItem>
            rows={invOpt.items}
            rowKey={(r) => r.inventory_item_id}
            emptyMessage="No inventory positions found for optimization."
            columns={[
              { key: "sku", header: "SKU", render: (r) => `${r.sku} (${r.warehouse_code})` },
              { key: "qoh", header: "On Hand", render: (r) => r.current_on_hand },
              { key: "rop", header: "Rec. ROP", render: (r) => r.recommended_reorder_point },
              { key: "ss", header: "Safety Stock", render: (r) => r.recommended_safety_stock },
              { key: "eoq", header: "Rec. EOQ", render: (r) => r.recommended_eoq },
              {
                key: "action",
                header: "Action",
                render: (r) => (
                  <StatusBadge
                    status={r.stock_status_action}
                    tone={
                      r.stock_status_action === "reorder_now"
                        ? "danger"
                        : r.stock_status_action === "reduce_excess"
                        ? "warning"
                        : "success"
                    }
                  />
                ),
              },
            ]}
          />
        </div>
      )}

      {tab === "procurement" && procIntel && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Reorder Recommendations</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                {procIntel.total_reorder_recommendations}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Projected Order Spend</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                ${procIntel.total_estimated_procurement_spend.toLocaleString()}
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Cost Anomalies Flagged</p>
              <p className="mt-1 text-2xl font-semibold text-amber-700">
                {procIntel.cost_anomalies.length}
              </p>
            </div>
          </div>

          <DataTable<PurchaseRecommendationItem>
            rows={procIntel.purchase_recommendations}
            rowKey={(r) => `${r.warehouse_id}-${r.product_id}`}
            emptyMessage="No immediate reorder recommendations."
            columns={[
              { key: "sku", header: "SKU", render: (r) => `${r.sku} — ${r.product_name}` },
              { key: "qty", header: "Rec. Qty", render: (r) => r.recommended_order_qty },
              { key: "cover", header: "Days Cover", render: (r) => `${r.days_of_cover}d` },
              { key: "supplier", header: "Recommended Supplier", render: (r) => r.recommended_supplier_name || "TBD" },
              { key: "orderBy", header: "Order By", render: (r) => r.suggested_order_by },
              {
                key: "urg",
                header: "Urgency",
                render: (r) => (
                  <StatusBadge
                    status={r.urgency}
                    tone={r.urgency === "critical" ? "danger" : r.urgency === "high" ? "warning" : "info"}
                  />
                ),
              },
            ]}
          />
        </div>
      )}
    </div>
  );
};
