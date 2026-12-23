import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AutomationConsolePage } from "../pages/AutomationConsolePage";

vi.mock("../contexts/AuthContext", () => ({
  useAuth: () => ({
    organization: { id: "org-1", name: "Acme", slug: "acme", base_currency: "USD" },
    hasPermission: () => true,
  }),
}));

const mockApiRequest = vi.fn((path: string) => {
  if (path.startsWith("/automation/observability")) {
    return Promise.resolve({
      correlation_id: "corr-ui-1",
      queue_backend: "redis",
      jobs_by_status: { completed: 5, dead_letter: 1 },
      dlq_jobs_count: 1,
      alert_rules_active: 1,
      alert_events_24h: 2,
      notifications_unread: 1,
      delivery_attempts_by_status: { delivered: 4 },
      avg_delivery_latency_ms: 48.5,
      active_workflows: 1,
      scheduled_reports_active: 1,
      recent_report_runs_completed: 1,
      recent_correlation_ids: ["corr-ui-1"],
    });
  }
  if (path.startsWith("/monitoring/rules")) {
    return Promise.resolve([
      {
        id: "rule-1",
        organization_id: "org-1",
        name: "Safety Stock Guard",
        description: null,
        domain: "inventory",
        metric_key: "below_safety_stock",
        operator: "gt",
        threshold_value: 0,
        severity: "high",
        cooldown_minutes: 60,
        channels: ["in_app"],
        is_enabled: true,
        last_triggered_at: null,
        created_at: "2026-12-23T00:00:00Z",
        updated_at: "2026-12-23T00:00:00Z",
      },
    ]);
  }
  if (path.startsWith("/monitoring/events")) {
    return Promise.resolve([]);
  }
  if (path.startsWith("/workflows/definitions")) {
    return Promise.resolve([]);
  }
  if (path.startsWith("/workflows/instances")) {
    return Promise.resolve([
      {
        id: "wf-1",
        organization_id: "org-1",
        definition_id: "def-1",
        entity_type: "purchase_order",
        entity_id: "po-1",
        entity_reference: "PO-2026-900",
        requested_by_user_id: "u-1",
        current_state: "pending_level_1",
        required_levels: 2,
        current_level: 1,
        amount_snapshot: "18500.00",
        last_actor_user_id: "u-1",
        correlation_id: "corr-ui-1",
        created_at: "2026-12-23T00:00:00Z",
        updated_at: "2026-12-23T00:00:00Z",
        actions: [],
      },
    ]);
  }
  if (path.startsWith("/automation/jobs/summary")) {
    return Promise.resolve({
      backend: "redis",
      queued_count: 0,
      running_count: 0,
      retrying_count: 0,
      completed_count: 5,
      dead_letter_count: 1,
    });
  }
  if (path.startsWith("/automation/jobs")) {
    return Promise.resolve([
      {
        id: "job-dlq-1",
        organization_id: "org-1",
        job_type: "dispatch_webhooks",
        idempotency_key: "wh-batch-1",
        payload: {},
        status: "dead_letter",
        attempt_count: 4,
        max_retries: 3,
        next_run_at: "2026-12-23T00:00:00Z",
        started_at: null,
        completed_at: "2026-12-23T00:05:00Z",
        lease_expires_at: null,
        worker_id: "worker-1",
        correlation_id: "corr-job-1",
        result: null,
        error_message: "Timeout",
        dlq_reason: "Exhausted max_retries",
        created_at: "2026-12-23T00:00:00Z",
        updated_at: "2026-12-23T00:05:00Z",
      },
    ]);
  }
  if (path.startsWith("/automation/reports/runs")) {
    return Promise.resolve([
      {
        id: "run-1",
        organization_id: "org-1",
        report_config_id: "rep-1",
        report_type: "executive_kpi",
        status: "completed",
        triggered_by: "manual",
        correlation_id: "corr-rep-1",
        row_count: 14,
        summary: {},
        error_message: null,
        completed_at: "2026-12-23T00:00:00Z",
        created_at: "2026-12-23T00:00:00Z",
      },
    ]);
  }
  if (path.startsWith("/automation/reports")) {
    return Promise.resolve([
      {
        id: "rep-1",
        organization_id: "org-1",
        name: "Daily KPI Report",
        report_type: "executive_kpi",
        cadence: "daily",
        delivery_channels: ["in_app"],
        recipients: [],
        is_active: true,
        next_run_at: "2026-12-24T00:00:00Z",
        last_run_at: null,
        created_at: "2026-12-23T00:00:00Z",
        updated_at: "2026-12-23T00:00:00Z",
      },
    ]);
  }
  return Promise.resolve({});
});

vi.mock("../api/client", async () => {
  const actual = await vi.importActual<typeof import("../api/client")>("../api/client");
  return {
    ...actual,
    apiRequest: (...args: unknown[]) => mockApiRequest(args[0] as string),
  };
});

describe("AutomationConsolePage", () => {
  it("renders alert rules, approval workflows, DLQ retry, and scheduled report CSV export", async () => {
    render(
      <MemoryRouter>
        <AutomationConsolePage />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Safety Stock Guard")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Approval Workflows/i }));
    expect(screen.getByText("PO-2026-900")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Workers & DLQ/i }));
    expect(screen.getByText("dispatch_webhooks")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Retry Job/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Scheduled Reports/i }));
    expect(screen.getByText("Daily KPI Report")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Download CSV/i })).toBeInTheDocument();
  });
});
