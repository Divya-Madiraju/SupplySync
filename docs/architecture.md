# SupplySync System Architecture

## 1. Architectural Principles

1. **Multi-Tenant Isolation**: Every operational entity belongs to an `organization_id` tenant boundary enforced at the service and API dependency layers.
2. **Modular Service Layer**: FastAPI routers stay thin (HTTP validation, dependency injection, response serialization), delegating business rules, transactions, and audit logging to dedicated service classes.
3. **Database Integrity**: Normalized PostgreSQL schema managed via SQLAlchemy 2.0 ORM and Alembic migrations, with explicit foreign keys, constraints, and composite indexes. A SQLite fallback engine is supported exclusively for fast local unit/integration testing when a live PostgreSQL instance is not attached.
4. **Honest Telemetry & AI**: Simulated shipment GPS events and ML predictions are explicitly tagged (`is_simulated`, `confidence_score`, `feature_contributions`) and never misrepresented as live hardware telemetry.
5. **Enterprise Security**: Argon2/PBKDF2/bcrypt password hashing, short-lived JWT access tokens + refresh tokens, role-based permissions (RBAC), rate limiting, and immutable audit logs.

## 2. Layered Backend Structure

```
backend/app/
├── api/v1/          # Versioned REST endpoints
├── core/            # Config, DB, security, caching, logging, pagination, exceptions
├── models/          # SQLAlchemy ORM models
├── schemas/         # Pydantic v2 DTOs
├── services/        # Transactional business logic & audit logging
├── ml/              # Forecasting, anomaly detection, optimization engines
└── tasks/           # Background jobs & alert evaluators
```

## 3. Frontend Workspace Design

The React + TypeScript frontend follows a high-density, low-noise enterprise workspace model:
- Persistent left module navigation rail grouped by domain (Command Center, Monitoring & Automation, Supply & Procurement, Warehouse & Stock, Logistics & Fleet, Administration).
- Dedicated `/notifications` Notification Console (inbox, preferences, signed webhooks, SMTP settings, delivery retries) and `/automation` Automation Console (alert rule builder, PO/contract workflow approvals, background worker DLQ telemetry, scheduled reports & CSV downloads).
- Top organization context switcher, global search, and live notification bell.
- Purpose-built operational tables, detail drawers, and analytical views connected directly to `/api/v1` endpoints.

## 4. Phase 6 Monitoring, Approval State Machines & Worker Queue

- **Monitoring Evaluators**: Rules query live operational state across 8 domains, enforce `cooldown_minutes` deduplication windows, attach `X-Correlation-ID` traces, and emit notifications.
- **External Channel Integrity**: Webhooks validate URLs against SSRF private/loopback/metadata IP ranges and sign payloads with `X-SupplySync-Signature` (HMAC-SHA256). Unconfigured SMTP or disabled relays explicitly record `skipped_unconfigured` rather than reporting false delivery success.
- **Redis Queue & DLQ**: `job_queue_service.py` pairs Redis Lists (`supplysync:jobs:queue`), `SET NX` per-job leases, and `supplysync:workers:heartbeat:*` keys (falling back cleanly to a thread-safe in-memory queue in local dev without Redis) with PostgreSQL `background_job_records` durability, lease-expiration recovery, and DLQ promotion after retry exhaustion.
- **Outbound Orders, S&OP, Labor & Audit Explorer (PRs #96–#100)**:
  - **Customer Orders**: `order_service.py` links order allocation directly to `InventoryItem.quantity_reserved`, `StockMovement`, and outbound `Shipment` generation.
  - **Global Search & Code-Split Frontend**: `global_search_service.py` fans out across 7 tenant-scoped domain tables gated by caller permissions, while `App.tsx` lazy-loads all 41 route modules via `React.lazy` + `<Suspense>`.
  - **S&OP Scenario Engine**: `sop_scenario_service.py` integrates live demand forecasts, supplier reliability, open POs, inventory on-hand/reserved, and warehouse utilization into reproducible stress-test scenarios.
  - **Warehouse Labor Management**: `warehouse_labor_service.py` coordinates worker shifts and task allocations synced with `WarehouseTask` completion.
  - **Audit Explorer**: `audit_explorer_service.py` provides filtered investigation queries, 7-year retention posture analytics, and CSV formula-injection neutralization over the existing `audit_logs` table.
