import React, { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";
import { DataTable } from "../components/ui/DataTable";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type { AnomalyAlertRecord, AnomalyScanSummary } from "../types/enterprise";

export const AnomalyDetectionPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("analytics:write");

  const [alerts, setAlerts] = useState<AnomalyAlertRecord[]>([]);
  const [domainFilter, setDomainFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [notesById, setNotesById] = useState<Record<string, string>>({});

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const loadAlerts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (domainFilter) params.set("domain", domainFilter);
      if (statusFilter) params.set("status", statusFilter);
      const q = params.toString();
      const rows = await apiRequest<AnomalyAlertRecord[]>(
        `/intelligence/anomalies${q ? `?${q}` : ""}`
      );
      setAlerts(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load anomaly alerts");
    } finally {
      setLoading(false);
    }
  }, [domainFilter, statusFilter]);

  useEffect(() => {
    void loadAlerts();
  }, [loadAlerts]);

  const handleRunScan = async () => {
    setBusy(true);
    setError(null);
    setBanner(null);
    try {
      const res = await apiRequest<AnomalyScanSummary>("/intelligence/anomalies/scan", {
        method: "POST",
      });
      setAlerts(res.alerts || []);
      setBanner(
        `Scan complete (${res.runtime_backend}): ${res.newly_detected_count} new anomaly alert(s), ${res.total_open_alerts} open total.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run anomaly detection scan");
    } finally {
      setBusy(false);
    }
  };

  const handleUpdateAlert = async (alertId: string, nextStatus: string) => {
    setBusy(true);
    setError(null);
    try {
      const updated = await apiRequest<AnomalyAlertRecord>(`/intelligence/anomalies/${alertId}`, {
        method: "PATCH",
        body: JSON.stringify({
          status: nextStatus,
          investigation_notes: notesById[alertId] || `Marked ${nextStatus} via audit console`,
        }),
      });
      setAlerts((prev) => prev.map((a) => (a.id === alertId ? updated : a)));
      setBanner(`Alert ${alertId.slice(0, 8)} updated to ${nextStatus}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update alert status");
    } finally {
      setBusy(false);
    }
  };

  const openCount = alerts.filter((a) => a.status === "open" || a.status === "investigating").length;
  const criticalCount = alerts.filter(
    (a) => (a.severity === "high" || a.severity === "critical") && a.status !== "resolved"
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">
            Anomaly & Fraud Detection Center
          </h1>
          <p className="text-sm text-slate-500">
            Explainable Isolation Forest, z-score, and duplicate detection across procurement, invoices, inventory, freight, and shipments.
          </p>
        </div>
        {canWrite && (
          <button
            type="button"
            disabled={busy}
            onClick={() => void handleRunScan()}
            className="rounded-md bg-slate-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
          >
            {busy ? "Scanning..." : "Run Anomaly Scan"}
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {banner && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {banner}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="text-xs uppercase text-slate-500">Total Alerts Loaded</p>
          <p className="mt-1 text-2xl font-semibold text-slate-900">{alerts.length}</p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="text-xs uppercase text-slate-500">Active / Open Investigations</p>
          <p className="mt-1 text-2xl font-semibold text-amber-700">{openCount}</p>
        </div>
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <p className="text-xs uppercase text-slate-500">High / Critical Unresolved</p>
          <p className="mt-1 text-2xl font-semibold text-red-700">{criticalCount}</p>
        </div>
      </div>

      <div className="flex flex-wrap gap-3 rounded-lg border border-slate-200 bg-white p-4">
        <div>
          <label className="block text-xs font-medium text-slate-500">Domain</label>
          <select
            aria-label="Domain"
            value={domainFilter}
            onChange={(e) => setDomainFilter(e.target.value)}
            className="mt-1 rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          >
            <option value="">All Domains</option>
            <option value="procurement">Procurement</option>
            <option value="invoice">Invoice</option>
            <option value="inventory">Inventory</option>
            <option value="freight">Freight</option>
            <option value="shipment">Shipment</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500">Workflow Status</label>
          <select
            aria-label="Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="mt-1 rounded border border-slate-300 px-2.5 py-1.5 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="investigating">Investigating</option>
            <option value="resolved">Resolved</option>
            <option value="dismissed">Dismissed</option>
          </select>
        </div>
      </div>

      <DataTable<AnomalyAlertRecord>
        rows={alerts}
        rowKey={(r) => r.id}
        loading={loading}
        emptyMessage="No anomalies detected. Run a scan above to evaluate recent records."
        columns={[
          { key: "domain", header: "Domain", render: (r) => <span className="capitalize">{r.domain}</span> },
          { key: "type", header: "Anomaly Type", render: (r) => r.anomaly_type.replace(/_/g, " ") },
          {
            key: "sev",
            header: "Severity",
            render: (r) => (
              <StatusBadge
                status={r.severity}
                tone={r.severity === "critical" || r.severity === "high" ? "danger" : "warning"}
              />
            ),
          },
          { key: "method", header: "Detector", render: (r) => r.detection_method },
          { key: "exp", header: "Explanation", render: (r) => r.explanation },
          {
            key: "status",
            header: "Status",
            render: (r) => (
              <StatusBadge
                status={r.status}
                tone={r.status === "resolved" ? "success" : r.status === "dismissed" ? "neutral" : "warning"}
              />
            ),
          },
          {
            key: "actions",
            header: "Investigation",
            render: (r) =>
              canWrite && (r.status === "open" || r.status === "investigating") ? (
                <div className="flex flex-wrap items-center gap-1.5">
                  <input
                    type="text"
                    placeholder="Notes..."
                    value={notesById[r.id] || ""}
                    onChange={(e) => setNotesById((p) => ({ ...p, [r.id]: e.target.value }))}
                    className="w-28 rounded border border-slate-300 px-1.5 py-0.5 text-xs"
                  />
                  {r.status === "open" && (
                    <button
                      type="button"
                      onClick={() => void handleUpdateAlert(r.id, "investigating")}
                      className="rounded border border-slate-300 px-2 py-0.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      Investigate
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => void handleUpdateAlert(r.id, "resolved")}
                    className="rounded bg-emerald-700 px-2 py-0.5 text-xs font-medium text-white hover:bg-emerald-800"
                  >
                    Resolve
                  </button>
                </div>
              ) : (
                <span className="text-xs text-slate-500">{r.investigation_notes || "-"}</span>
              ),
          },
        ]}
      />
    </div>
  );
};
