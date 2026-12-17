import React, { useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { PaginatedResponse, Product } from "../types/api";
import type {
  ColdChainComplianceReport,
  ColdChainProfile,
  TemperatureExcursionAlert,
  TemperatureReading,
} from "../types/enterprise";

export const ColdChainPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("coldchain:write");

  const [report, setReport] = useState<ColdChainComplianceReport | null>(null);
  const [profiles, setProfiles] = useState<ColdChainProfile[]>([]);
  const [readings, setReadings] = useState<TemperatureReading[]>([]);
  const [alerts, setAlerts] = useState<TemperatureExcursionAlert[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [profForm, setProfForm] = useState({
    product_id: "",
    min_temp_c: "2.00",
    max_temp_c: "8.00",
    target_humidity_pct: "45.00",
  });
  const [readingForm, setReadingForm] = useState({
    profile_id: "",
    sensor_id: "SIM-SENSOR-01",
    temperature_c: "4.50",
    is_simulated: true,
  });

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [repRes, profRes, readRes, alertRes] = await Promise.all([
        apiRequest<ColdChainComplianceReport>("/coldchain/compliance-report"),
        apiRequest<ColdChainProfile[]>("/coldchain/profiles"),
        apiRequest<TemperatureReading[]>("/coldchain/readings"),
        apiRequest<TemperatureExcursionAlert[]>("/coldchain/alerts"),
      ]);
      setReport(repRes);
      setProfiles(profRes);
      setReadings(readRes);
      setAlerts(alertRes);
      if (hasPermission("products:read")) {
        const pRes = await apiRequest<PaginatedResponse<Product>>("/products?page=1&page_size=50");
        setProducts(pRes.items);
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

  const handleCreateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profForm.product_id) return;
    setError(null);
    try {
      await apiRequest("/coldchain/profiles", {
        method: "POST",
        body: JSON.stringify(profForm),
      });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleLogReading = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/coldchain/readings", {
        method: "POST",
        body: JSON.stringify({
          profile_id: readingForm.profile_id || null,
          sensor_id: readingForm.sensor_id,
          temperature_c: readingForm.temperature_c,
          is_simulated: readingForm.is_simulated,
        }),
      });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleAck = async (alertId: string) => {
    setError(null);
    try {
      await apiRequest(`/coldchain/alerts/${alertId}/acknowledge`, { method: "POST" });
      await loadData();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const readingCols: ColumnDef<TemperatureReading>[] = [
    { key: "sensor", header: "Sensor", render: (r) => <span className="font-mono text-xs">{r.sensor_id}</span> },
    { key: "temp", header: "Temp (C)", render: (r) => <span className="font-mono text-xs font-semibold">{r.temperature_c}°C</span> },
    {
      key: "source",
      header: "Telemetry Source",
      render: (r) => <StatusBadge status={r.is_simulated ? "simulated" : "sensor"} tone={r.is_simulated ? "warning" : "info"} />,
    },
    {
      key: "excursion",
      header: "Compliance",
      render: (r) => <StatusBadge status={r.is_excursion ? "excursion" : "compliant"} tone={r.is_excursion ? "danger" : "success"} />,
    },
  ];

  const alertCols: ColumnDef<TemperatureExcursionAlert>[] = [
    { key: "severity", header: "Severity", render: (a) => <StatusBadge status={a.severity} tone={a.severity === "critical" ? "danger" : "warning"} /> },
    { key: "deviation", header: "Deviation", render: (a) => <span className="font-mono text-xs">±{a.deviation_c}°C</span> },
    { key: "notes", header: "Details", render: (a) => <span className="text-xs text-slate-600">{a.notes || "—"}</span> },
    {
      key: "actions",
      header: "Action",
      render: (a) =>
        canWrite && a.status === "open" ? (
          <button
            onClick={() => void handleAck(a.id)}
            className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700"
          >
            Acknowledge
          </button>
        ) : (
          <StatusBadge status={a.status} tone="success" />
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Cold Chain Temperature & Excursion Monitoring"
        subtitle="Define thermal profiles, monitor storage/transit readings, and investigate excursion alerts."
      />

      {report?.telemetry_disclosure && (
        <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800">
          {report.telemetry_disclosure}
        </div>
      )}

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          {error}
        </div>
      )}

      {report && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <KpiCard label="Active Profiles" value={report.total_profiles} />
          <KpiCard label="Total Readings" value={report.total_readings} />
          <KpiCard label="Open Excursion Alerts" value={report.open_alerts_count} />
          <KpiCard label="Thermal Compliance" value={`${report.compliance_rate_percent}%`} />
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <div className="space-y-2">
            <h2 className="text-sm font-semibold text-slate-900">Excursion Alerts</h2>
            <DataTable
              columns={alertCols}
              rows={alerts}
              rowKey={(a) => a.id}
              loading={loading}
              emptyMessage="No thermal excursion alerts detected."
            />
          </div>
          <div className="space-y-2">
            <h2 className="text-sm font-semibold text-slate-900">Temperature Observations</h2>
            <DataTable
              columns={readingCols}
              rows={readings}
              rowKey={(r) => r.id}
              loading={loading}
              emptyMessage="No temperature readings logged."
            />
          </div>
        </div>

        {canWrite && (
          <div className="space-y-4">
            <form onSubmit={handleCreateProfile} className="space-y-2.5 rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="text-sm font-semibold text-slate-900">Set Thermal Profile</h2>
              <select
                required
                value={profForm.product_id}
                onChange={(e) => setProfForm({ ...profForm, product_id: e.target.value })}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              >
                <option value="">Select Product...</option>
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.sku} — {p.name}
                  </option>
                ))}
              </select>
              <div className="grid grid-cols-2 gap-2">
                <input
                  value={profForm.min_temp_c}
                  onChange={(e) => setProfForm({ ...profForm, min_temp_c: e.target.value })}
                  placeholder="Min (°C)"
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                />
                <input
                  value={profForm.max_temp_c}
                  onChange={(e) => setProfForm({ ...profForm, max_temp_c: e.target.value })}
                  placeholder="Max (°C)"
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <button type="submit" className="w-full rounded bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white">
                Save Profile
              </button>
            </form>

            <form onSubmit={handleLogReading} className="space-y-2.5 rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="text-sm font-semibold text-slate-900">Log Sensor Observation</h2>
              <select
                value={readingForm.profile_id}
                onChange={(e) => setReadingForm({ ...readingForm, profile_id: e.target.value })}
                className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
              >
                <option value="">Select Profile (Optional)...</option>
                {profiles.map((p) => (
                  <option key={p.id} value={p.id}>
                    [{p.min_temp_c}°C .. {p.max_temp_c}°C]
                  </option>
                ))}
              </select>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  value={readingForm.sensor_id}
                  onChange={(e) => setReadingForm({ ...readingForm, sensor_id: e.target.value })}
                  placeholder="Sensor ID"
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                />
                <input
                  required
                  value={readingForm.temperature_c}
                  onChange={(e) => setReadingForm({ ...readingForm, temperature_c: e.target.value })}
                  placeholder="Temp (°C)"
                  className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-600">
                <input
                  type="checkbox"
                  checked={readingForm.is_simulated}
                  onChange={(e) => setReadingForm({ ...readingForm, is_simulated: e.target.checked })}
                />
                Simulated Telemetry Reading
              </label>
              <button type="submit" className="w-full rounded bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white">
                Record Temperature
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
};
