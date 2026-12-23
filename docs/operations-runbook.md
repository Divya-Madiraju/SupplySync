# SupplySync Operations & Automation Runbook

## 1. Running Background Workers

SupplySync executes alert rule evaluation, webhook delivery, SMTP dispatch, and scheduled report compilation via Redis-backed background workers (`backend/app/worker.py`).

```bash
# Single bounded tick (useful in cron or smoke checks)
cd backend && python -m app.worker --once

# Continuous worker daemon
cd backend && python -m app.worker --interval 2.0
```

In Docker Compose, the dedicated `worker` service starts automatically after `postgres` and `redis` pass health checks.

## 2. Redis Queue, Leases & Dead-Letter Queue (DLQ) Recovery

- **Idempotency**: Supply an `idempotency_key` when calling `POST /api/v1/automation/jobs`. Duplicate submissions within the same organization return the existing `BackgroundJobRecord` with `deduplicated=true`.
- **Retries & Backoff**: Transient job failures transition to `retrying` with exponential backoff (`2^attempt * 5s`, capped at `300s`). Once `attempt_count > max_retries`, jobs move to `dead_letter` with `dlq_reason` populated and the job ID pushed to Redis `supplysync:jobs:dlq`.
- **Stale Lease Recovery**: Crashed workers leave leases expired (`lease_expires_at < now`). Every worker tick calls `recover_stale_jobs()`, or operators can trigger `POST /api/v1/automation/jobs/recover-stale`.
- **Manual Replay**: Inspect DLQ records in `/automation` -> **Workers & DLQ** (or `GET /api/v1/automation/jobs?status=dead_letter`) and click **Retry Job** (`POST /api/v1/automation/jobs/{job_id}/retry`).

## 3. Webhook Security & Honest External Delivery

- **SSRF Protection**: `webhook_dispatch_service.py` rejects `localhost`, loopback (`127.0.0.1`), link-local (`169.254.x.x`), and private RFC-1918 CIDRs when registering endpoints.
- **HMAC Signatures**: Payloads include `X-SupplySync-Timestamp` and `X-SupplySync-Signature: t=<unix>,v1=<hex_hmac_sha256>`.
- **SMTP Email**: SMTP delivery stays dormant until an admin configures and enables SMTP settings via `/notifications` -> **Webhooks & SMTP**. Attempts made while disabled are accurately recorded as `skipped_unconfigured` and never marked `delivered`.

## 4. Telemetry, Correlation IDs & Prometheus Scraping

- **Correlation Tracing**: Every HTTP request accepts or generates `X-Correlation-ID` (`correlation_id_ctx`). Background jobs, alert evaluations, notifications, and workflow actions persist `correlation_id` for cross-service incident triage.
- **JSON Summary**: `GET /api/v1/automation/observability` returns tenant-scoped queue depth, DLQ counts, unread notifications, average delivery latency, active workflows, and recent correlation IDs.
- **Prometheus Metrics**: Scrape `GET /api/v1/metrics` with a bearer token holding `automation:read` to collect `supplysync_background_jobs_total`, `supplysync_notification_deliveries_total`, `supplysync_alert_events_24h_total`, and `supplysync_active_workflows_total`.

## 5. Audit Retention, Exports & Frontend Code-Splitting

- **Audit Investigation**: Admins with `audit:read` can investigate events in `/audit-logs` or via `GET /api/v1/organizations/audit-logs`, filter by actor/action/resource/date/query, and inspect JSON details.
- **Safe CSV Compliance Exports**: `GET /api/v1/organizations/audit-logs/export` caps synchronous downloads at `10,000` rows per request, prefixes spreadsheet formula characters (`=`, `+`, `-`, `@`, `\t`, `\r`) with `'`, emits `X-Export-Generated-At` and `X-Organization-Id` headers, and records an `audit.exported` trail entry.
- **Frontend Lazy Bundles**: All 41 workspace routes use `React.lazy` code-splitting (`RouteFallback` Suspense boundary), reducing initial shell JS payload under the 500 kB threshold.
