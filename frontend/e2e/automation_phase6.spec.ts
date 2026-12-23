import { expect, test } from "@playwright/test";

test.describe("SupplySync Phase 6 Monitoring, Notifications & Automation Consoles", () => {
  test("navigates Notification Console and Automation Console tabs and actions", async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem("supplysync_access_token", "e2e-p6-token");
    });

    await page.route("**/api/v1/auth/me", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          user: { id: "u-1", email: "ops@acme.com", full_name: "Ops Director" },
          organization: { id: "org-1", name: "Acme Enterprise", slug: "acme", base_currency: "USD" },
          permissions: [
            "notifications:read",
            "notifications:write",
            "automation:read",
            "automation:write",
            "workflows:approve",
          ],
        }),
      });
    });

    await page.route("**/api/v1/analytics/overview**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          total_suppliers: 8,
          active_suppliers: 8,
          total_purchase_orders: 12,
          pending_purchase_orders: 2,
          total_shipments: 10,
          in_transit_shipments: 3,
          delayed_shipments: 1,
          on_time_delivery_pct: 92.0,
          avg_delivery_hours: 24.0,
          warehouse_utilization_pct: 55.0,
          inventory_turnover_ratio: 0.4,
          procurement_expenditure: "45000.00",
          logistics_expenditure: "8200.00",
          risk_indicators: {
            delayed_shipments: 1,
            open_capa_requests: 0,
            open_compliance_violations: 0,
            open_cold_chain_excursions: 0,
            active_product_recalls: 0,
            low_stock_skus: 1,
          },
          shipment_status_breakdown: { delivered: 7, in_transit: 2, delayed: 1 },
        }),
      });
    });

    await page.route("**/api/v1/notifications/unread-count", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ unread_count: 1 }) });
    });
    await page.route("**/api/v1/notifications/preferences", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "pref-1",
          organization_id: "org-1",
          user_id: "u-1",
          in_app_enabled: true,
          webhook_enabled: true,
          email_enabled: false,
          email_address: "ops@acme.com",
          min_severity: "warning",
          muted_domains: [],
          updated_at: "2026-12-23T00:00:00Z",
        }),
      });
    });
    await page.route("**/api/v1/notifications/webhooks", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "wh-1",
            organization_id: "org-1",
            name: "Ops PagerDuty Bridge",
            url: "https://hooks.acme.test/alerts",
            secret_preview: "hmac****",
            subscribed_domains: ["*"],
            is_active: true,
            failure_count: 0,
            last_success_at: null,
            last_failure_at: null,
            created_at: "2026-12-23T00:00:00Z",
          },
        ]),
      });
    });
    await page.route("**/api/v1/notifications/deliveries**", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "del-1",
            organization_id: "org-1",
            notification_id: "n-1",
            channel: "webhook",
            target: "https://hooks.acme.test/alerts",
            status: "failed",
            attempt_number: 1,
            http_status: 502,
            response_excerpt: "Bad Gateway",
            error_message: "HTTP 502",
            latency_ms: 85,
            correlation_id: "corr-p6",
            created_at: "2026-12-23T00:00:00Z",
            completed_at: "2026-12-23T00:00:01Z",
          },
        ]),
      });
    });
    await page.route("**/api/v1/notifications/email-config", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "em-1",
          organization_id: "org-1",
          smtp_host: null,
          smtp_port: 587,
          smtp_username: null,
          use_tls: true,
          from_address: "alerts@supplysync.local",
          is_enabled: false,
          updated_at: "2026-12-23T00:00:00Z",
        }),
      });
    });
    await page.route("**/api/v1/notifications", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "n-1",
            organization_id: "org-1",
            recipient_user_id: null,
            alert_event_id: "ae-1",
            domain: "inventory",
            severity: "critical",
            title: "Safety Stock Breach: P6-VALVE-01",
            message: "Warehouse WH-P6-1 fell below safety stock.",
            metadata: {},
            is_read: false,
            read_at: null,
            correlation_id: "corr-p6",
            created_at: "2026-12-23T00:00:00Z",
          },
        ]),
      });
    });

    await page.route("**/api/v1/automation/observability", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          correlation_id: "corr-p6",
          queue_backend: "redis",
          jobs_by_status: { completed: 3, dead_letter: 1 },
          dlq_jobs_count: 1,
          alert_rules_active: 1,
          alert_events_24h: 1,
          notifications_unread: 1,
          delivery_attempts_by_status: { failed: 1 },
          avg_delivery_latency_ms: 85,
          active_workflows: 1,
          scheduled_reports_active: 1,
          recent_report_runs_completed: 1,
          recent_correlation_ids: ["corr-p6"],
        }),
      });
    });
    await page.route("**/api/v1/monitoring/rules", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "rule-1",
            organization_id: "org-1",
            name: "Safety Stock Alert",
            description: null,
            domain: "inventory",
            metric_key: "low_stock_gap",
            operator: "gt",
            threshold_value: 0,
            severity: "critical",
            cooldown_minutes: 60,
            channels: ["in_app"],
            is_enabled: true,
            last_triggered_at: null,
            created_at: "2026-12-23T00:00:00Z",
            updated_at: "2026-12-23T00:00:00Z",
          },
        ]),
      });
    });
    await page.route("**/api/v1/monitoring/events", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify([]) });
    });
    await page.route("**/api/v1/workflows/definitions", async (route) => {
      await route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify([]) });
    });
    await page.route("**/api/v1/workflows/instances", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "wf-1",
            organization_id: "org-1",
            definition_id: "def-1",
            entity_type: "purchase_order",
            entity_id: "po-1",
            entity_reference: "PO-P6-E2E-1",
            requested_by_user_id: "u-2",
            current_state: "pending_level_1",
            required_levels: 1,
            current_level: 1,
            amount_snapshot: "6000.00",
            last_actor_user_id: "u-2",
            correlation_id: "corr-p6",
            created_at: "2026-12-23T00:00:00Z",
            updated_at: "2026-12-23T00:00:00Z",
            actions: [],
          },
        ]),
      });
    });
    await page.route("**/api/v1/automation/jobs/summary", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          backend: "redis",
          queued_count: 0,
          running_count: 0,
          retrying_count: 0,
          completed_count: 3,
          dead_letter_count: 1,
        }),
      });
    });
    await page.route("**/api/v1/automation/jobs", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "job-1",
            organization_id: "org-1",
            job_type: "dispatch_webhooks",
            idempotency_key: "wh-1",
            payload: {},
            status: "dead_letter",
            attempt_count: 4,
            max_retries: 3,
            next_run_at: "2026-12-23T00:00:00Z",
            started_at: null,
            completed_at: "2026-12-23T00:01:00Z",
            lease_expires_at: null,
            worker_id: "worker-1",
            correlation_id: "corr-p6",
            result: null,
            error_message: "Timeout",
            dlq_reason: "Exhausted max_retries",
            created_at: "2026-12-23T00:00:00Z",
            updated_at: "2026-12-23T00:01:00Z",
          },
        ]),
      });
    });
    await page.route("**/api/v1/automation/reports/runs", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "run-1",
            organization_id: "org-1",
            report_config_id: "rep-1",
            report_type: "inventory_health",
            status: "completed",
            triggered_by: "manual",
            correlation_id: "corr-p6",
            row_count: 5,
            summary: {},
            error_message: null,
            completed_at: "2026-12-23T00:00:00Z",
            created_at: "2026-12-23T00:00:00Z",
          },
        ]),
      });
    });
    await page.route("**/api/v1/automation/reports", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify([
          {
            id: "rep-1",
            organization_id: "org-1",
            name: "Daily Inventory Snapshot",
            report_type: "inventory_health",
            cadence: "daily",
            delivery_channels: ["in_app"],
            recipients: [],
            is_active: true,
            next_run_at: "2026-12-24T00:00:00Z",
            last_run_at: null,
            created_at: "2026-12-23T00:00:00Z",
            updated_at: "2026-12-23T00:00:00Z",
          },
        ]),
      });
    });

    await page.goto("/");
    await expect(page.getByText("Notification Console")).toBeVisible();

    await page.getByRole("link", { name: "Notification Console" }).click();
    await expect(page.getByText("Safety Stock Breach: P6-VALVE-01")).toBeVisible();
    await page.getByRole("button", { name: /Webhooks & SMTP/i }).click();
    await expect(page.getByText("Ops PagerDuty Bridge")).toBeVisible();
    await page.getByRole("button", { name: /Delivery History/i }).click();
    await expect(page.getByRole("button", { name: "Retry" })).toBeVisible();

    await page.getByRole("link", { name: "Automation Console" }).click();
    await expect(page.getByText("Safety Stock Alert")).toBeVisible();
    await page.getByRole("button", { name: /Approval Workflows/i }).click();
    await expect(page.getByText("PO-P6-E2E-1")).toBeVisible();
    await page.getByRole("button", { name: /Workers & DLQ/i }).click();
    await expect(page.getByRole("button", { name: /Retry Job/i })).toBeVisible();
    await page.getByRole("button", { name: /Scheduled Reports/i }).click();
    await expect(page.getByRole("button", { name: /Download CSV/i })).toBeVisible();
  });
});
