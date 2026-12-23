import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Clock,
  Download,
  Play,
  RefreshCw,
  RotateCcw,
  Trash2,
} from "lucide-react";
import { apiRequest, getStoredTokens } from "../api/client";
import { DataTable, type ColumnDef } from "../components/ui/DataTable";
import { KpiCard } from "../components/ui/KpiCard";
import { StatusBadge } from "../components/ui/StatusBadge";
import { useAuth } from "../contexts/AuthContext";
import type {
  AlertEvaluationEvent,
  AlertRule,
  BackgroundJob,
  JobQueueSummary,
  MonitoringEvaluateResult,
  ObservabilitySummary,
  ScheduledReportConfig,
  ScheduledReportRun,
  WorkerProcessResult,
  WorkflowDefinition,
  WorkflowInstance,
} from "../types/automation";

type TabKey = "rules" | "workflows" | "jobs" | "reports";

const DOMAIN_METRICS: Record<string, string[]> = {
  inventory: ["available_stock_pct", "below_safety_stock", "overstock_ratio"],
  shipment: ["delayed_shipments_count", "exception_shipments_count"],
  supplier: ["on_time_delivery_pct", "quality_score"],
  compliance: ["open_violations_count", "expiring_certifications_30d"],
  contract: ["expiring_contracts_30d", "sla_breach_count"],
  quality: ["defect_rate_pct", "open_car_count"],
  finance: ["pending_payments_count", "invoice_discrepancy_pct"],
  risk: ["critical_risk_suppliers", "high_delay_probability_pct"],
};

export const AutomationConsolePage: React.FC = () => {
  const { hasPermission } = useAuth();
  const canWrite = hasPermission("automation:write");
  const canApprove = hasPermission("workflows:approve");

  const [tab, setTab] = useState<TabKey>("rules");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [obs, setObs] = useState<ObservabilitySummary | null>(null);
  const [rules, setRules] = useState<AlertRule[]>([]);
  const [events, setEvents] = useState<AlertEvaluationEvent[]>([]);
  const [definitions, setDefinitions] = useState<WorkflowDefinition[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowInstance[]>([]);
  const [queueSummary, setQueueSummary] = useState<JobQueueSummary | null>(null);
  const [jobs, setJobs] = useState<BackgroundJob[]>([]);
  const [reports, setReports] = useState<ScheduledReportConfig[]>([]);
  const [reportRuns, setReportRuns] = useState<ScheduledReportRun[]>([]);

  // Alert Rule Form
  const [ruleName, setRuleName] = useState("");
  const [ruleDomain, setRuleDomain] = useState("inventory");
  const [ruleMetric, setRuleMetric] = useState("below_safety_stock");
  const [ruleOperator, setRuleOperator] = useState("gt");
  const [ruleThreshold, setRuleThreshold] = useState("0");
  const [ruleSeverity, setRuleSeverity] = useState("high");

  // Scheduled Report Form
  const [repName, setRepName] = useState("");
  const [repType, setRepType] = useState("executive_kpi");
  const [repCadence, setRepCadence] = useState("daily");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [
        obsData,
        rulesData,
        eventsData,
        defsData,
        wfData,
        summaryData,
        jobsData,
        reportsData,
        runsData,
      ] = await Promise.all([
        apiRequest<ObservabilitySummary>("/automation/observability"),
        apiRequest<AlertRule[]>("/monitoring/rules"),
        apiRequest<AlertEvaluationEvent[]>("/monitoring/events"),
        apiRequest<WorkflowDefinition[]>("/workflows/definitions"),
        apiRequest<WorkflowInstance[]>("/workflows/instances"),
        apiRequest<JobQueueSummary>("/automation/jobs/summary"),
        apiRequest<BackgroundJob[]>("/automation/jobs"),
        apiRequest<ScheduledReportConfig[]>("/automation/reports"),
        apiRequest<ScheduledReportRun[]>("/automation/reports/runs"),
      ]);
      setObs(obsData);
      setRules(rulesData);
      setEvents(eventsData);
      setDefinitions(defsData);
      setWorkflows(wfData);
      setQueueSummary(summaryData);
      setJobs(jobsData);
      setReports(reportsData);
      setReportRuns(runsData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load automation console.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleDomainChange = (nextDomain: string) => {
    setRuleDomain(nextDomain);
    const firstMetric = DOMAIN_METRICS[nextDomain]?.[0] || "";
    setRuleMetric(firstMetric);
  };

  const handleCreateRule = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest<AlertRule>("/monitoring/rules", {
        method: "POST",
        body: JSON.stringify({
          name: ruleName,
          domain: ruleDomain,
          metric_key: ruleMetric,
          operator: ruleOperator,
          threshold_value: Number(ruleThreshold),
          severity: ruleSeverity,
          channels: ["in_app"],
        }),
      });
      setRuleName("");
      setStatusMessage("Monitoring alert rule created.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create alert rule.");
    }
  };

  const handleEvaluateRules = async () => {
    try {
      const res = await apiRequest<MonitoringEvaluateResult>("/monitoring/evaluate", {
        method: "POST",
      });
      setStatusMessage(
        `Evaluated ${res.rules_evaluated} rules: ${res.events_triggered} triggered (${res.suppressed_by_cooldown} suppressed).`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rule evaluation failed.");
    }
  };

  const handleDeleteRule = async (id: string) => {
    try {
      await apiRequest(`/monitoring/rules/${id}`, { method: "DELETE" });
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete rule.");
    }
  };

  const handleWorkflowTransition = async (id: string, action: "approve" | "reject" | "return") => {
    try {
      await apiRequest(`/workflows/instances/${id}/transition`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      setStatusMessage(`Workflow transitioned via action '${action}'.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Workflow ${action} failed.`);
    }
  };

  const handleRunWorkerTick = async () => {
    try {
      const res = await apiRequest<WorkerProcessResult>("/automation/jobs/process?max_jobs=10", {
        method: "POST",
      });
      setStatusMessage(
        `Worker ${res.worker_id} processed ${res.processed_count} jobs (${res.completed_count} completed, ${res.dead_letter_count} DLQ).`
      );
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Worker execution failed.");
    }
  };

  const handleRetryJob = async (jobId: string) => {
    try {
      await apiRequest(`/automation/jobs/${jobId}/retry`, { method: "POST" });
      setStatusMessage("DLQ job re-queued for execution.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to retry job.");
    }
  };

  const handleCreateReport = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/automation/reports", {
        method: "POST",
        body: JSON.stringify({
          name: repName,
          report_type: repType,
          cadence: repCadence,
          delivery_channels: ["in_app"],
        }),
      });
      setRepName("");
      setStatusMessage("Scheduled report created.");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create scheduled report.");
    }
  };

  const handleRunReportNow = async (reportId: string) => {
    try {
      const run = await apiRequest<ScheduledReportRun>(`/automation/reports/${reportId}/run`, {
        method: "POST",
      });
      setStatusMessage(`Report compiled (${run.row_count} CSV rows).`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report execution failed.");
    }
  };

  const handleDownloadCsv = async (runId: string, reportType: string) => {
    try {
      const { accessToken } = getStoredTokens();
      const base = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";
      const res = await fetch(`${base}/automation/reports/runs/${runId}/export`, {
        headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `supplysync_${reportType}_${runId.slice(0, 8)}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV download failed.");
    }
  };

  const ruleColumns: ColumnDef<AlertRule>[] = [
    { key: "name", header: "Rule Name", render: (r) => <span className="font-medium text-slate-900">{r.name}</span> },
    { key: "domain", header: "Domain", render: (r) => <span className="capitalize text-slate-700">{r.domain}</span> },
    {
      key: "cond",
      header: "Condition",
      render: (r) => (
        <span className="font-mono text-xs text-slate-600">
          {r.metric_key} {r.operator} {r.threshold_value}
        </span>
      ),
    },
    { key: "severity", header: "Severity", render: (r) => <StatusBadge status={r.severity} /> },
    { key: "enabled", header: "State", render: (r) => <StatusBadge status={r.is_enabled ? "active" : "draft"} /> },
    {
      key: "delete",
      header: "Actions",
      align: "right",
      render: (r) =>
        canWrite ? (
          <button
            type="button"
            aria-label={`Delete rule ${r.name}`}
            onClick={() => void handleDeleteRule(r.id)}
            className="rounded p-1 text-slate-400 hover:text-rose-600"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        ) : (
          <span>—</span>
        ),
    },
  ];

  const workflowColumns: ColumnDef<WorkflowInstance>[] = [
    {
      key: "entity",
      header: "Entity Reference",
      render: (r) => (
        <div>
          <p className="font-medium text-slate-900">{r.entity_reference}</p>
          <p className="text-xs capitalize text-slate-500">{r.entity_type.replace("_", " ")}</p>
        </div>
      ),
    },
    { key: "amount", header: "Value", render: (r) => <span className="font-mono text-xs">${r.amount_snapshot}</span> },
    { key: "level", header: "Step", render: (r) => <span>L{r.current_level} / {r.required_levels}</span> },
    { key: "state", header: "State", render: (r) => <StatusBadge status={r.current_state} /> },
    {
      key: "actions",
      header: "Decision",
      align: "right",
      render: (r) =>
        canApprove && r.current_state.startsWith("pending_") ? (
          <div className="flex justify-end gap-1.5">
            <button
              type="button"
              onClick={() => void handleWorkflowTransition(r.id, "approve")}
              className="rounded border border-emerald-300 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-100"
            >
              Approve
            </button>
            <button
              type="button"
              onClick={() => void handleWorkflowTransition(r.id, "return")}
              className="rounded border border-slate-300 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Return
            </button>
            <button
              type="button"
              onClick={() => void handleWorkflowTransition(r.id, "reject")}
              className="rounded border border-rose-300 bg-rose-50 px-2 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100"
            >
              Reject
            </button>
          </div>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ];

  const jobColumns: ColumnDef<BackgroundJob>[] = [
    { key: "type", header: "Job Type", render: (r) => <span className="font-mono text-xs font-medium text-slate-800">{r.job_type}</span> },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
    { key: "attempts", header: "Attempts", render: (r) => <span>{r.attempt_count} / {r.max_retries + 1}</span> },
    { key: "corr", header: "Correlation ID", render: (r) => <span className="font-mono text-xs text-slate-500">{r.correlation_id || "—"}</span> },
    { key: "err", header: "Outcome / DLQ Reason", render: (r) => <span className="text-xs text-slate-600">{r.dlq_reason || r.error_message || "OK"}</span> },
    {
      key: "retry",
      header: "Action",
      align: "right",
      render: (r) =>
        canWrite && (r.status === "dead_letter" || r.status === "retrying") ? (
          <button
            type="button"
            onClick={() => void handleRetryJob(r.id)}
            className="inline-flex items-center gap-1 rounded border border-indigo-300 bg-indigo-50 px-2 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
          >
            <RotateCcw className="h-3 w-3" />
            Retry Job
          </button>
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ];

  const reportRunColumns: ColumnDef<ScheduledReportRun>[] = [
    { key: "type", header: "Report Type", render: (r) => <span className="font-medium capitalize text-slate-900">{r.report_type.replace("_", " ")}</span> },
    { key: "trigger", header: "Trigger", render: (r) => <span className="capitalize text-slate-600">{r.triggered_by}</span> },
    { key: "rows", header: "Rows", render: (r) => <span>{r.row_count}</span> },
    { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
    {
      key: "export",
      header: "CSV Export",
      align: "right",
      render: (r) => (
        <button
          type="button"
          onClick={() => void handleDownloadCsv(r.id, r.report_type)}
          className="inline-flex items-center gap-1 rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <Download className="h-3.5 w-3.5" />
          Download CSV
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Automation Console</h1>
          <p className="text-sm text-slate-500">
            Alert rules engine, PO & contract approval queues, Redis/DLQ worker control plane, and scheduled reports.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {canWrite && (
            <>
              <button
                type="button"
                onClick={() => void handleEvaluateRules()}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                <Activity className="h-4 w-4" />
                Evaluate Alert Rules
              </button>
              <button
                type="button"
                onClick={() => void handleRunWorkerTick()}
                className="inline-flex items-center gap-1.5 rounded-md border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-sm font-medium text-indigo-700 hover:bg-indigo-100"
              >
                <Play className="h-4 w-4" />
                Run Worker Tick
              </button>
            </>
          )}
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
        <KpiCard
          label="Active Alert Rules"
          value={obs?.alert_rules_active ?? rules.length}
          sublabel={`${obs?.alert_events_24h ?? 0} events triggered (24h)`}
        />
        <KpiCard
          label="Pending Approvals"
          value={obs?.active_workflows ?? workflows.length}
          sublabel={`${definitions.length} active workflow policies`}
        />
        <KpiCard
          label="DLQ / Queued Jobs"
          value={`${obs?.dlq_jobs_count ?? 0} / ${queueSummary?.queued_count ?? 0}`}
          sublabel={`Queue backend: ${obs?.queue_backend ?? queueSummary?.backend ?? "redis"}`}
        />
        <KpiCard
          label="Scheduled Reports"
          value={obs?.scheduled_reports_active ?? reports.length}
          sublabel={`${obs?.recent_report_runs_completed ?? reportRuns.length} completed runs`}
        />
      </div>

      {error && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}
      {statusMessage && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">
          {statusMessage}
        </div>
      )}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {[
          { key: "rules" as TabKey, label: "Alert Rules & Events", icon: AlertCircle },
          { key: "workflows" as TabKey, label: "Approval Workflows", icon: CheckCircle2 },
          { key: "jobs" as TabKey, label: "Workers & DLQ", icon: Activity },
          { key: "reports" as TabKey, label: "Scheduled Reports", icon: Clock },
        ].map((item) => {
          const Icon = item.icon;
          const active = tab === item.key;
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => setTab(item.key)}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium ${
                active
                  ? "bg-slate-900 text-white"
                  : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </button>
          );
        })}
      </div>

      {tab === "rules" && (
        <div className="space-y-6">
          {canWrite && (
            <form onSubmit={(e) => void handleCreateRule(e)} className="grid grid-cols-1 gap-3 rounded-md border border-slate-200 bg-white p-4 sm:grid-cols-6">
              <input
                type="text"
                required
                value={ruleName}
                onChange={(e) => setRuleName(e.target.value)}
                placeholder="Rule Name"
                className="rounded-md border border-slate-300 px-3 py-1.5 text-sm sm:col-span-2"
              />
              <select
                value={ruleDomain}
                onChange={(e) => handleDomainChange(e.target.value)}
                className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                {Object.keys(DOMAIN_METRICS).map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
              <select
                value={ruleMetric}
                onChange={(e) => setRuleMetric(e.target.value)}
                className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
              >
                {(DOMAIN_METRICS[ruleDomain] || []).map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
              <div className="flex gap-2">
                <select
                  value={ruleOperator}
                  onChange={(e) => setRuleOperator(e.target.value)}
                  className="w-20 rounded-md border border-slate-300 px-2 py-1.5 text-sm"
                >
                  <option value="gt">&gt;</option>
                  <option value="gte">&gt;=</option>
                  <option value="lt">&lt;</option>
                  <option value="lte">&lt;=</option>
                </select>
                <input
                  type="number"
                  step="any"
                  value={ruleThreshold}
                  onChange={(e) => setRuleThreshold(e.target.value)}
                  className="w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm"
                />
              </div>
              <div className="flex gap-2">
                <select
                  value={ruleSeverity}
                  onChange={(e) => setRuleSeverity(e.target.value)}
                  className="rounded-md border border-slate-300 px-2 py-1.5 text-sm"
                >
                  <option value="info">info</option>
                  <option value="warning">warning</option>
                  <option value="high">high</option>
                  <option value="critical">critical</option>
                </select>
                <button
                  type="submit"
                  className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
                >
                  Add Rule
                </button>
              </div>
            </form>
          )}
          <DataTable
            columns={ruleColumns}
            rows={rules}
            rowKey={(r) => r.id}
            loading={loading}
            emptyMessage="No alert rules configured."
          />
          <div className="rounded-md border border-slate-200 bg-white p-4">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">Recent Evaluation Events ({events.length})</h2>
            <div className="space-y-2">
              {events.slice(0, 8).map((ev) => (
                <div key={ev.id} className="flex items-center justify-between border-b border-slate-100 pb-2 text-xs">
                  <div>
                    <span className="font-semibold text-slate-800">{ev.title}</span>
                    <span className="ml-2 text-slate-500">{ev.message}</span>
                  </div>
                  <StatusBadge status={ev.severity} />
                </div>
              ))}
              {events.length === 0 && <p className="text-xs text-slate-500">No alert events triggered yet.</p>}
            </div>
          </div>
        </div>
      )}

      {tab === "workflows" && (
        <DataTable
          columns={workflowColumns}
          rows={workflows}
          rowKey={(r) => r.id}
          loading={loading}
          emptyMessage="No active purchase order or contract workflow instances."
        />
      )}

      {tab === "jobs" && (
        <DataTable
          columns={jobColumns}
          rows={jobs}
          rowKey={(r) => r.id}
          loading={loading}
          emptyMessage="No background jobs recorded."
        />
      )}

      {tab === "reports" && (
        <div className="space-y-6">
          {canWrite && (
            <form onSubmit={(e) => void handleCreateReport(e)} className="grid grid-cols-1 gap-3 rounded-md border border-slate-200 bg-white p-4 sm:grid-cols-4">
              <input
                type="text"
                required
                value={repName}
                onChange={(e) => setRepName(e.target.value)}
                placeholder="Report Name"
                className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              />
              <select
                value={repType}
                onChange={(e) => setRepType(e.target.value)}
                className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="executive_kpi">Executive KPI</option>
                <option value="inventory_health">Inventory Health</option>
                <option value="supplier_performance">Supplier Performance</option>
                <option value="procurement_spend">Procurement Spend</option>
                <option value="finance_payables">Finance Payables</option>
                <option value="delay_risk">Delay Risk</option>
              </select>
              <select
                value={repCadence}
                onChange={(e) => setRepCadence(e.target.value)}
                className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="daily">Daily</option>
                <option value="weekly">Weekly</option>
                <option value="monthly">Monthly</option>
              </select>
              <button
                type="submit"
                className="rounded-md bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800"
              >
                Create Schedule
              </button>
            </form>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {reports.map((rep) => (
              <div key={rep.id} className="flex items-center justify-between rounded-md border border-slate-200 bg-white p-4 text-sm">
                <div>
                  <p className="font-semibold text-slate-900">{rep.name}</p>
                  <p className="text-xs text-slate-500">
                    {rep.report_type} · {rep.cadence}
                  </p>
                </div>
                {canWrite && (
                  <button
                    type="button"
                    onClick={() => void handleRunReportNow(rep.id)}
                    className="rounded border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Run Now
                  </button>
                )}
              </div>
            ))}
          </div>
          <DataTable
            columns={reportRunColumns}
            rows={reportRuns}
            rowKey={(r) => r.id}
            loading={loading}
            emptyMessage="No report snapshots executed yet."
          />
        </div>
      )}
    </div>
  );
};
