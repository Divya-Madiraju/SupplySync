import React, { useCallback, useEffect, useState } from "react";
import { Download, Eye, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { apiRequest, ApiError, getStoredTokens } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { PageHeader } from "../components/ui/PageHeader";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  AuditAnalyticsResponse,
  AuditLog,
  PaginatedResponse,
  PaginationMeta,
} from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export const AuditExplorerPage: React.FC = () => {
  const { organization, hasPermission } = useAuth();

  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [meta, setMeta] = useState<PaginationMeta>({
    page: 1,
    page_size: 20,
    total_items: 0,
    total_pages: 1,
  });
  const [analytics, setAnalytics] = useState<AuditAnalyticsResponse | null>(null);
  const [selectedLog, setSelectedLog] = useState<AuditLog | null>(null);

  const [searchInput, setSearchInput] = useState("");
  const [actionFilter, setActionFilter] = useState("");
  const [entityFilter, setEntityFilter] = useState("");
  const [actorFilter, setActorFilter] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [page, setPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const buildQueryString = useCallback(
    (includePagination: boolean) => {
      const params = new URLSearchParams();
      if (includePagination) {
        params.set("page", String(page));
        params.set("page_size", "20");
      }
      if (searchInput.trim()) params.set("q", searchInput.trim());
      if (actionFilter.trim()) params.set("action", actionFilter.trim());
      if (entityFilter.trim()) params.set("entity_type", entityFilter.trim());
      if (actorFilter.trim()) params.set("actor_user_id", actorFilter.trim());
      if (startDate) params.set("start_date", startDate);
      if (endDate) params.set("end_date", endDate);
      return params.toString();
    },
    [page, searchInput, actionFilter, entityFilter, actorFilter, startDate, endDate]
  );

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildQueryString(true);
      const [logsRes, analyticsRes] = await Promise.all([
        apiRequest<PaginatedResponse<AuditLog>>(`/organizations/audit-logs?${qs}`),
        apiRequest<AuditAnalyticsResponse>("/organizations/audit-logs/analytics"),
      ]);
      setLogs(logsRes.items);
      setMeta(logsRes.meta);
      setAnalytics(analyticsRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load audit investigation data");
    } finally {
      setLoading(false);
    }
  }, [buildQueryString]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleInspect = async (auditId: string) => {
    try {
      const detail = await apiRequest<AuditLog>(`/organizations/audit-logs/${auditId}`);
      setSelectedLog(detail);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to retrieve audit record detail");
    }
  };

  const handleExportCsv = async () => {
    setExporting(true);
    setError(null);
    setNotice(null);
    try {
      const qs = buildQueryString(false);
      const { accessToken } = getStoredTokens();
      const response = await fetch(`${API_BASE}/organizations/audit-logs/export${qs ? `?${qs}` : ""}`, {
        method: "GET",
        headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
      });
      if (!response.ok) {
        throw new Error(`Export failed with HTTP ${response.status}`);
      }
      const csvText = await response.text();
      const generatedAt = response.headers.get("X-Export-Generated-At") || new Date().toISOString();
      const blob = new Blob([csvText], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `supplysync-audit-${organization?.slug || "org"}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setNotice(`CSV compliance export generated (${generatedAt}) and recorded in the audit log.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export audit logs");
    } finally {
      setExporting(false);
    }
  };

  const handleResetFilters = () => {
    setSearchInput("");
    setActionFilter("");
    setEntityFilter("");
    setActorFilter("");
    setStartDate("");
    setEndDate("");
    setPage(1);
  };

  const columns: ColumnDef<AuditLog>[] = [
    {
      key: "timestamp",
      header: "Timestamp (UTC)",
      render: (row) => (
        <span className="font-mono text-xs text-slate-700">
          {new Date(row.created_at).toISOString().replace("T", " ").slice(0, 19)}
        </span>
      ),
    },
    {
      key: "action",
      header: "Action",
      render: (row) => <StatusBadge status={row.action} />,
    },
    {
      key: "resource",
      header: "Resource",
      render: (row) => (
        <div>
          <span className="font-medium text-slate-800">{row.entity_type}</span>
          {row.entity_id && (
            <div className="font-mono text-xs text-slate-500">{row.entity_id}</div>
          )}
        </div>
      ),
    },
    {
      key: "actor",
      header: "Actor / IP",
      render: (row) => (
        <div className="text-xs">
          <div className="font-mono text-slate-700">{row.actor_user_id || "system"}</div>
          <div className="text-slate-500">{row.ip_address || "internal"}</div>
        </div>
      ),
    },
    {
      key: "inspect",
      header: "Detail",
      render: (row) => (
        <button
          type="button"
          onClick={() => void handleInspect(row.id)}
          className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <Eye className="h-3.5 w-3.5" />
          Inspect
        </button>
      ),
    },
  ];

  if (!hasPermission("audit:read")) {
    return (
      <div className="rounded border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
        Your role does not grant access to the Enterprise Audit Explorer (`audit:read`).
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Enterprise Audit Explorer"
        subtitle={`Tenant-isolated compliance investigation, retention posture, and formula-safe exports for ${organization?.name ?? "Organization"}`}
        actions={
          <>
            <button
              type="button"
              onClick={() => void loadData()}
              className="inline-flex items-center gap-1.5 rounded border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </button>
            <button
              type="button"
              disabled={exporting}
              onClick={() => void handleExportCsv()}
              className="inline-flex items-center gap-1.5 rounded bg-brand-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-brand-700 disabled:opacity-60"
            >
              <Download className="h-3.5 w-3.5" />
              {exporting ? "Exporting..." : "Export CSV"}
            </button>
          </>
        }
      />

      {error && (
        <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
          {notice}
        </div>
      )}

      {analytics && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Total Audit Events</div>
            <div className="mt-1 text-2xl font-semibold text-slate-900">{analytics.total_events}</div>
            <div className="mt-1 text-xs text-slate-500">
              {analytics.retention.events_within_retention} within retention window
            </div>
          </div>
          <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Activity (24h / 7d / 30d)</div>
            <div className="mt-1 text-lg font-semibold text-slate-900">
              {analytics.events_last_24h} / {analytics.events_last_7d} / {analytics.events_last_30d}
            </div>
            <div className="mt-1 text-xs text-slate-500">Recent operational cadence</div>
          </div>
          <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Retention & Immutability</div>
            <div className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-slate-900">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              {analytics.retention.retention_policy_days} days
            </div>
            <div className="mt-1 font-mono text-[11px] text-slate-500">
              {analytics.retention.immutability_mode}
            </div>
          </div>
          <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Top Resource Types</div>
            <div className="mt-1 flex flex-wrap gap-1.5">
              {analytics.entity_types_breakdown.slice(0, 4).map((b) => (
                <button
                  key={b.key}
                  type="button"
                  onClick={() => {
                    setEntityFilter(b.key);
                    setPage(1);
                  }}
                  className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-700 hover:bg-slate-200"
                >
                  {b.key}: {b.count}
                </button>
              ))}
              {analytics.entity_types_breakdown.length === 0 && (
                <span className="text-xs text-slate-400">No events yet</span>
              )}
            </div>
          </div>
        </div>
      )}

      <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-3 lg:grid-cols-6">
          <div className="lg:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">Search Query</label>
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => {
                  setSearchInput(e.target.value);
                  setPage(1);
                }}
                placeholder="Action, entity ID, IP, notes, details..."
                className="w-full rounded border border-slate-300 py-1.5 pl-8 pr-2.5 text-xs"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Action</label>
            <input
              type="text"
              value={actionFilter}
              onChange={(e) => {
                setActionFilter(e.target.value);
                setPage(1);
              }}
              placeholder="e.g. supplier.created"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Resource Type</label>
            <input
              type="text"
              value={entityFilter}
              onChange={(e) => {
                setEntityFilter(e.target.value);
                setPage(1);
              }}
              placeholder="e.g. supplier, order"
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Start Date</label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => {
                setStartDate(e.target.value);
                setPage(1);
              }}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">End Date</label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => {
                setEndDate(e.target.value);
                setPage(1);
              }}
              className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <label className="text-xs font-medium text-slate-700">Actor ID:</label>
            <input
              type="text"
              value={actorFilter}
              onChange={(e) => {
                setActorFilter(e.target.value);
                setPage(1);
              }}
              placeholder="Filter by actor UUID..."
              className="w-60 rounded border border-slate-300 px-2.5 py-1 text-xs"
            />
          </div>
          <button
            type="button"
            onClick={handleResetFilters}
            className="rounded border border-slate-300 px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-50"
          >
            Reset Filters
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-3">
          <DataTable
            columns={columns}
            rows={logs}
            rowKey={(r) => r.id}
            loading={loading}
          />
          <div className="flex items-center justify-between rounded border border-slate-200 bg-white px-3 py-2 text-xs text-slate-600">
            <span>
              Page {meta.page} of {Math.max(1, meta.total_pages)} ({meta.total_items} matching events)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded border border-slate-300 px-2.5 py-1 disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= meta.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded border border-slate-300 px-2.5 py-1 disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        </div>

        <div className="space-y-4">
          <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="mb-2 text-sm font-semibold text-slate-800">Event Detail Inspector</h2>
            {selectedLog ? (
              <div className="space-y-2 text-xs">
                <div>
                  <span className="font-medium text-slate-600">Event ID:</span>{" "}
                  <span className="font-mono text-slate-800">{selectedLog.id}</span>
                </div>
                <div>
                  <span className="font-medium text-slate-600">Action:</span>{" "}
                  <span className="font-semibold text-slate-900">{selectedLog.action}</span>
                </div>
                <div>
                  <span className="font-medium text-slate-600">Resource:</span>{" "}
                  <span>
                    {selectedLog.entity_type} ({selectedLog.entity_id || "—"})
                  </span>
                </div>
                <div>
                  <span className="font-medium text-slate-600">Actor / IP:</span>{" "}
                  <span className="font-mono">
                    {selectedLog.actor_user_id || "system"} / {selectedLog.ip_address || "internal"}
                  </span>
                </div>
                {selectedLog.notes && (
                  <div>
                    <span className="font-medium text-slate-600">Notes:</span> {selectedLog.notes}
                  </div>
                )}
                <div>
                  <span className="mb-1 block font-medium text-slate-600">Structured Payload:</span>
                  <pre className="max-h-56 overflow-auto rounded bg-slate-50 p-2 font-mono text-[11px] text-slate-800">
                    {JSON.stringify(selectedLog.details ?? {}, null, 2)}
                  </pre>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                Select any row via Inspect to examine full metadata, IP context, and structured audit payload.
              </p>
            )}
          </div>

          {analytics && analytics.actions_breakdown.length > 0 && (
            <div className="rounded-md border border-slate-200 bg-white p-4 shadow-sm">
              <h2 className="mb-2 text-sm font-semibold text-slate-800">Activity Breakdown</h2>
              <div className="space-y-1.5 text-xs">
                {analytics.actions_breakdown.slice(0, 6).map((item) => (
                  <div key={item.key} className="flex items-center justify-between">
                    <button
                      type="button"
                      onClick={() => {
                        setActionFilter(item.key);
                        setPage(1);
                      }}
                      className="truncate text-left font-mono text-slate-700 hover:text-brand-600"
                    >
                      {item.key}
                    </button>
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                      {item.count}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
