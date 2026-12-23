import React, { useCallback, useEffect, useState } from "react";
import {
  Bar,
  BarChart,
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
  RouteEmissionMetric,
  SustainabilityReportRecord,
  SustainableSupplierMetric,
  WarehouseEmissionMetric,
} from "../types/enterprise";

interface WarehouseOption {
  id: string;
  code: string;
  name: string;
}

export const SustainabilityPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("analytics:write");

  const [reports, setReports] = useState<SustainabilityReportRecord[]>([]);
  const [activeReport, setActiveReport] = useState<SustainabilityReportRecord | null>(null);
  const [warehouses, setWarehouses] = useState<WarehouseOption[]>([]);

  const [reportName, setReportName] = useState("Supply Chain GHG Footprint Assessment");
  const [warehouseId, setWarehouseId] = useState("");
  const [importedKwh, setImportedKwh] = useState("2400");

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [reps, whRes] = await Promise.all([
        apiRequest<SustainabilityReportRecord[]>("/intelligence/sustainability"),
        apiRequest<{ items: WarehouseOption[] }>("/warehouses?page_size=50").catch(() => ({ items: [] })),
      ]);
      const list = Array.isArray(reps) ? reps : [];
      setReports(list);
      setActiveReport((prev) => prev ?? list[0] ?? null);
      setWarehouses(whRes.items || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sustainability assessments");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleRunAssessment = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const whImports =
        warehouseId && Number(importedKwh) >= 0
          ? [{ warehouse_id: warehouseId, imported_kwh: Number(importedKwh) }]
          : [];
      const created = await apiRequest<SustainabilityReportRecord>("/intelligence/sustainability", {
        method: "POST",
        body: JSON.stringify({
          report_name: reportName.trim() || "Supply Chain Carbon Assessment",
          warehouse_energy_imports: whImports,
        }),
      });
      setActiveReport(created);
      setReports((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run sustainability assessment");
    } finally {
      setBusy(false);
    }
  };

  const routeChartData = (activeReport?.route_comparisons || []).map((r: RouteEmissionMetric) => ({
    route: r.route_code,
    emissions: r.estimated_co2e_kg,
    savings: r.potential_savings_kg,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">
          Carbon Footprint & Sustainability Intelligence
        </h1>
        <p className="text-sm text-slate-500">
          GHG emissions estimation across freight routes and warehouses, fuel efficiency monitoring, and sustainable supplier scoring.
        </p>
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {canWrite && (
        <form
          onSubmit={(e) => void handleRunAssessment(e)}
          className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          <div>
            <label className="block text-xs font-medium text-slate-500">Assessment Title</label>
            <input
              type="text"
              value={reportName}
              onChange={(e) => setReportName(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500">
              Metered Warehouse (Optional)
            </label>
            <select
              aria-label="Metered Warehouse"
              value={warehouseId}
              onChange={(e) => setWarehouseId(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm"
            >
              <option value="">Estimate All Facilities</option>
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.code} — {w.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500">Imported kWh</label>
            <input
              type="number"
              min={0}
              value={importedKwh}
              onChange={(e) => setImportedKwh(e.target.value)}
              disabled={!warehouseId}
              className="mt-1 w-full rounded border border-slate-300 px-2.5 py-1.5 text-sm disabled:bg-slate-50"
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-md bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-60"
            >
              {busy ? "Calculating..." : "Calculate Carbon Footprint"}
            </button>
          </div>
        </form>
      )}

      {activeReport ? (
        <div className="space-y-6">
          <div className="rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-700">
            <strong>Emissions Estimation Methodology:</strong> {activeReport.methodology_disclosure}
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Total CO2e Estimate</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                {activeReport.total_co2e_kg.toLocaleString()} kg
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Transport CO2e</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                {activeReport.transport_co2e_kg.toLocaleString()} kg
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Warehouse Scope 2 CO2e</p>
              <p className="mt-1 text-2xl font-semibold text-slate-900">
                {activeReport.warehouse_co2e_kg.toLocaleString()} kg
              </p>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <p className="text-xs uppercase text-slate-500">Fleet Fuel Efficiency</p>
              <p className="mt-1 text-2xl font-semibold text-emerald-700">
                {activeReport.avg_fuel_efficiency_km_per_l} km/L
              </p>
            </div>
          </div>

          {routeChartData.length > 0 && (
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="mb-3 text-sm font-semibold text-slate-900">
                Route CO2e Emissions & Optimization Savings (kg)
              </h2>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height={220} minWidth={220}>
                  <BarChart data={routeChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="route" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="emissions" name="Estimated CO2e (kg)" fill="#059669" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="savings" name="Potential Savings (kg)" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="space-y-2">
              <h2 className="text-sm font-semibold text-slate-900">
                Warehouse Energy & Scope 2 Breakdown
              </h2>
              <DataTable<WarehouseEmissionMetric>
                rows={activeReport.warehouse_emissions}
                rowKey={(r) => r.warehouse_id}
                emptyMessage="No warehouse emission rows."
                columns={[
                  { key: "wh", header: "Warehouse", render: (r) => `${r.warehouse_code} — ${r.warehouse_name}` },
                  { key: "kwh", header: "Energy (kWh)", render: (r) => r.energy_kwh.toLocaleString() },
                  { key: "src", header: "Basis", render: (r) => r.data_source.replace(/_/g, " ") },
                  { key: "co2", header: "CO2e (kg)", render: (r) => r.estimated_co2e_kg.toLocaleString() },
                ]}
              />
            </div>

            <div className="space-y-2">
              <h2 className="text-sm font-semibold text-slate-900">
                Sustainable Supplier Scorecard
              </h2>
              <DataTable<SustainableSupplierMetric>
                rows={activeReport.supplier_scores}
                rowKey={(r) => r.supplier_id}
                emptyMessage="No suppliers evaluated."
                columns={[
                  { key: "sup", header: "Supplier", render: (r) => r.supplier_name },
                  { key: "score", header: "Green Score", render: (r) => `${r.sustainability_score}/100` },
                  {
                    key: "tier",
                    header: "Rating",
                    render: (r) => (
                      <StatusBadge
                        status={`Tier ${r.rating_tier}`}
                        tone={r.rating_tier === "A" ? "success" : r.rating_tier === "B" ? "info" : "warning"}
                      />
                    ),
                  },
                  { key: "co2", header: "Freight CO2e", render: (r) => `${r.estimated_shipment_co2e_kg} kg` },
                ]}
              />
            </div>
          </div>

          {reports.length > 1 && (
            <p className="text-xs text-slate-500">
              Showing latest report ({activeReport.report_name}). {reports.length} historical assessment(s) archived.
            </p>
          )}
        </div>
      ) : (
        !loading && (
          <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
            No sustainability assessments generated yet. Click Calculate Carbon Footprint above.
          </div>
        )
      )}
    </div>
  );
};
