import React, { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Play, Plus, RefreshCw, Sliders, Trash2 } from "lucide-react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { ScenarioComparisonItem, ScenarioSimulation, ScenarioSkuImpact } from "../types/sop";

export const SopScenariosPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("analytics:write");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [scenarios, setScenarios] = useState<ScenarioSimulation[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [comparison, setComparison] = useState<ScenarioComparisonItem[]>([]);

  const [name, setName] = useState("");
  const [scenarioType, setScenarioType] = useState("demand_increase");
  const [demandDeltaPct, setDemandDeltaPct] = useState("20");
  const [leadTimeDeltaDays, setLeadTimeDeltaDays] = useState("7");
  const [supplierCapPct, setSupplierCapPct] = useState("80");
  const [warehouseCapPct, setWarehouseCapPct] = useState("100");
  const [invShockPct, setInvShockPct] = useState("0");
  const [safetyMult, setSafetyMult] = useState("1.2");
  const [costDeltaPct, setCostDeltaPct] = useState("5");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await apiRequest<ScenarioSimulation[]>("/sop/scenarios");
      setScenarios(list);
      if (list.length > 0 && !selectedId) {
        setSelectedId(list[0].id);
      }
      const executed = list.filter((s) => s.latest_result !== null).slice(0, 4);
      if (executed.length >= 1) {
        const cmp = await apiRequest<{ scenarios: ScenarioComparisonItem[] }>(
          `/sop/scenarios/compare?ids=${executed.map((s) => s.id).join(",")}`
        );
        setComparison(cmp.scenarios);
      } else {
        setComparison([]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load S&OP scenarios.");
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreateAndRun = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const created = await apiRequest<ScenarioSimulation>("/sop/scenarios", {
        method: "POST",
        body: JSON.stringify({
          name,
          scenario_type: scenarioType,
          demand_delta_pct: Number(demandDeltaPct),
          lead_time_delta_days: Number(leadTimeDeltaDays),
          supplier_capacity_pct: Number(supplierCapPct),
          warehouse_capacity_pct: Number(warehouseCapPct),
          inventory_shock_pct: Number(invShockPct),
          safety_stock_multiplier: Number(safetyMult),
          procurement_cost_delta_pct: Number(costDeltaPct),
          auto_execute: true,
        }),
      });
      setName("");
      setSelectedId(created.id);
      setStatusMessage(`Scenario '${created.name}' simulated.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run scenario simulation.");
    }
  };

  const handleExecute = async (id: string) => {
    try {
      await apiRequest(`/sop/scenarios/${id}/execute`, { method: "POST" });
      setStatusMessage("Scenario re-executed against current inventory and forecasts.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scenario execution failed.");
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiRequest(`/sop/scenarios/${id}`, { method: "DELETE" });
      if (selectedId === id) setSelectedId(null);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete scenario.");
    }
  };

  const activeScenario = scenarios.find((s) => s.id === selectedId) || scenarios[0] || null;
  const activeRes = activeScenario?.latest_result || null;

  const scenarioCols: ColumnDef<ScenarioSimulation>[] = [
    {
      key: "name",
      header: "Scenario",
      render: (r) => (
        <button
          type="button"
          onClick={() => setSelectedId(r.id)}
          className="text-left font-medium text-slate-900 hover:underline"
        >
          {r.name}
        </button>
      ),
    },
    { key: "type", header: "Type", render: (r) => <span className="capitalize text-slate-700">{r.scenario_type.replace(/_/g, " ")}</span> },
    {
      key: "runway",
      header: "Runway",
      render: (r) => <span>{r.latest_result ? `${r.latest_result.projected_inventory_runway_days}d` : "—"}</span>,
    },
    {
      key: "risk",
      header: "Stockout Risk",
      render: (r) => (r.latest_result ? <StatusBadge status={r.latest_result.stockout_risk_tier} /> : <StatusBadge status={r.status} />),
    },
    {
      key: "cost",
      header: "Mitigation Est.",
      align: "right",
      render: (r) => <span className="font-mono text-xs">${r.latest_result?.estimated_mitigation_cost ?? "0.00"}</span>,
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (r) =>
        canWrite ? (
          <div className="flex justify-end gap-1.5">
            <button
              type="button"
              onClick={() => void handleExecute(r.id)}
              className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Play className="h-3 w-3" />
              Execute
            </button>
            <button
              type="button"
              aria-label={`Delete ${r.name}`}
              onClick={() => void handleDelete(r.id)}
              className="rounded p-1 text-slate-400 hover:text-rose-600"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <span>—</span>
        ),
    },
  ];

  const skuCols: ColumnDef<ScenarioSkuImpact>[] = [
    { key: "sku", header: "SKU", render: (r) => <span className="font-mono text-xs font-semibold text-slate-800">{r.sku}</span> },
    { key: "avail", header: "Effective Stock", render: (r) => <span>{r.available_units}</span> },
    { key: "demand", header: "Projected Demand", render: (r) => <span>{r.projected_demand_units}</span> },
    { key: "runway", header: "Runway (Days)", render: (r) => <span>{r.runway_days}</span> },
    { key: "shortfall", header: "Shortfall Units", align: "right", render: (r) => <span className="font-semibold text-rose-700">{r.shortfall_units}</span> },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">S&OP & Disruption Scenario Simulator</h1>
          <p className="text-sm text-slate-500">
            Stress-test demand spikes, supplier lead-time delays, capacity drops, and safety-stock buffers.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadData()}
          className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
        >
          <RefreshCw className="h-4 w-4" />
          Refresh
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Inventory Runway"
          value={activeRes ? `${activeRes.projected_inventory_runway_days} days` : "—"}
          sublabel={activeScenario ? activeScenario.name : "Select scenario"}
        />
        <KpiCard
          label="Replenishment Needed"
          value={activeRes ? `${activeRes.recommended_procurement_units} units` : "—"}
          sublabel={`Risk tier: ${activeRes?.stockout_risk_tier ?? "—"}`}
        />
        <KpiCard
          label="Warehouse Utilization"
          value={activeRes ? `${activeRes.projected_warehouse_utilization_pct}%` : "—"}
          sublabel="Projected capacity load"
        />
        <KpiCard
          label="Est. Mitigation Cost"
          value={activeRes ? `$${activeRes.estimated_mitigation_cost}` : "—"}
          sublabel="Scenario planning estimate"
        />
      </div>

      {error && <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {statusMessage && <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{statusMessage}</div>}

      {canWrite && (
        <form onSubmit={(e) => void handleCreateAndRun(e)} className="space-y-3 rounded-md border border-slate-200 bg-white p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Sliders className="h-4 w-4" />
            Configure & Run New Scenario
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Scenario Name"
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm sm:col-span-2"
            />
            <select
              value={scenarioType}
              onChange={(e) => setScenarioType(e.target.value)}
              className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            >
              <option value="demand_increase">Demand Increase</option>
              <option value="demand_decrease">Demand Decrease</option>
              <option value="supplier_lead_time_disruption">Supplier Lead-Time Disruption</option>
              <option value="supplier_capacity_reduction">Supplier Capacity Reduction</option>
              <option value="warehouse_capacity_constraint">Warehouse Capacity Constraint</option>
              <option value="inventory_shortage">Inventory Shortage Shock</option>
              <option value="safety_stock_adjustment">Safety Stock Multiplier</option>
              <option value="procurement_cost_change">Procurement Cost Shift</option>
            </select>
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
            >
              <Plus className="h-4 w-4" />
              Run Simulation
            </button>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-7">
            <label className="text-xs text-slate-600">
              Demand %
              <input type="number" step="any" value={demandDeltaPct} onChange={(e) => setDemandDeltaPct(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </label>
            <label className="text-xs text-slate-600">
              Lead +Days
              <input type="number" value={leadTimeDeltaDays} onChange={(e) => setLeadTimeDeltaDays(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </label>
            <label className="text-xs text-slate-600">
              Supplier Cap %
              <input type="number" step="any" value={supplierCapPct} onChange={(e) => setSupplierCapPct(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </label>
            <label className="text-xs text-slate-600">
              WH Cap %
              <input type="number" step="any" value={warehouseCapPct} onChange={(e) => setWarehouseCapPct(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </label>
            <label className="text-xs text-slate-600">
              Inv Shock %
              <input type="number" step="any" value={invShockPct} onChange={(e) => setInvShockPct(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </label>
            <label className="text-xs text-slate-600">
              Safety Mult
              <input type="number" step="0.1" value={safetyMult} onChange={(e) => setSafetyMult(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </label>
            <label className="text-xs text-slate-600">
              Cost Delta %
              <input type="number" step="any" value={costDeltaPct} onChange={(e) => setCostDeltaPct(e.target.value)} className="mt-1 w-full rounded border border-slate-300 px-2 py-1 text-sm" />
            </label>
          </div>
        </form>
      )}

      {comparison.length > 0 && (
        <div className="rounded-md border border-slate-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">Scenario Runway & Demand Comparison</h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparison}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="projected_inventory_runway_days" name="Runway (Days)" fill="#0f172a" />
                <Bar dataKey="recommended_procurement_units" name="Shortfall Units" fill="#d97706" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <DataTable
        columns={scenarioCols}
        rows={scenarios}
        rowKey={(r) => r.id}
        loading={loading}
        emptyMessage="No S&OP scenario simulations created yet."
      />

      {activeRes && (
        <div className="space-y-4">
          <div className="rounded-md border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
            <p className="font-semibold">Methodology Disclosure</p>
            <p className="mt-1">{activeRes.methodology_note}</p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {activeRes.recommendations.map((rec) => (
                <li key={rec}>{rec}</li>
              ))}
            </ul>
          </div>
          <DataTable
            columns={skuCols}
            rows={activeRes.sku_impacts}
            rowKey={(r) => r.product_id}
            emptyMessage="No SKU-level impacts calculated."
          />
        </div>
      )}
    </div>
  );
};
