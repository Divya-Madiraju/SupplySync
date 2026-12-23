# SupplySync

**Enterprise Supply Chain Management, Logistics Intelligence & Intelligent Operations Platform**

SupplySync provides centralized, multi-tenant visibility and operational control across the end-to-end supply chain lifecycle — from supplier onboarding, procurement, and inventory control to warehouse operations, transportation, shipment tracking, delivery management, automation, and AI/ML decision intelligence.

## Architecture Overview

- **Backend**: Python, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, PostgreSQL (primary), Redis (caching & task queuing), structured JSON logging.
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Recharts / Chart.js, open-source map visualization.
- **AI / ML & Analytics**: NumPy, Pandas, Scikit-learn, SciPy, NetworkX (demand forecasting, delay prediction, supplier scoring, route optimization, anomaly detection).
- **Infrastructure & QA**: Docker Compose, GitHub Actions CI, Pytest, Vitest, Playwright.

## Quick Start (Local Development)

### Using Docker Compose (PostgreSQL + Redis + Backend + Frontend)
```bash
docker compose up --build
```

### Backend (Local)
```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
# Optional standalone background worker:
python -m app.worker --interval 2.0
```

### Frontend (Local)
```bash
cd frontend
npm install
npm run dev
```

### Running Tests
```bash
# Backend tests (uses SQLite in-memory/temp fallback if DATABASE_URL is unset, or PostgreSQL when configured)
cd backend
pytest -v

# Frontend unit tests (Vitest)
cd frontend
npm test

# Frontend E2E tests (Playwright)
cd frontend
npm run build
npm run test:e2e
```

### Measuring First-Party Lines of Code
```bash
python scripts/count_loc.py
```

## Implemented Modules (Phases 1–5)

- **Phase 1 (Foundation)**: Multi-tenant Organizations, RBAC Permissions & Roles, JWT Refresh Rotation, Immutable Audit Logs, Docker Compose & CI/CD.
- **Phase 2 (Core Supply Chain)**: Product Catalog, Supplier Management, Procurement & PO Workflows, Warehouse Management (WMS), Inventory Control, Stock Transfers & Lot Tracking.
- **Phase 3 (Logistics & Transportation)**: Shipment Management, Simulated-GPS & Manual Shipment Tracking, Milestones & Exceptions, Transportation Providers & Contracts, Fleet Vehicles, RBAC-Protected Drivers, Offline Route Planning & 2-Opt Optimization, Delivery Management, Proof of Delivery (POD), Freight Tariffs, Variance Invoice Auditing, and Logistics Executive Dashboard.
- **Phase 4 (Enterprise Operations, Quality, Compliance & Finance)**:
  - Contract Lifecycle Management (`contracts`, versions, approvals, SLA monitoring, automated renewals)
  - Quality Control & CAPA (`quality_inspections`, defects, supplier quality scorecards, corrective actions)
  - Supply Chain Compliance (`compliance_rules`, profiles, certifications, expiry alerts, supplier audits & violations)
  - Reverse Logistics (`return_authorizations`, dock inspections with restocking, repair/refurbishment orders, disposal & cost analytics)
  - Import & Export Trade (`trade_shipments`, customs milestones, internal declarations, verifiable trade documents, compliance screening)
  - Supply Chain Finance (`vendor_payments`, payment schedules, invoice settlement, 3-way PO/GRN & freight reconciliation, budget utilization)
  - Product Traceability & Recalls (`batch_origin_records`, chain-of-custody events, recall batch quarantine & notifications)
  - Cold Chain Monitoring (`cold_chain_profiles`, temperature readings flagged `is_simulated`, excursion alerts)
  - Distribution Network Management (`distribution_zones`, DC hub capacity utilization, inter-DC transfer plans)
- **Phase 5 (Business Intelligence, Analytics & AI/ML Intelligence Engines)**:
  - Executive & Domain Business Intelligence (`/analytics/overview`, `/suppliers`, `/procurement`, `/inventory`, `/export` CSV, KPI snapshots, custom filter presets, `/bi` Recharts dashboard)
  - ML Demand Forecasting (`DemandForecastResult` with `GradientBoostingRegressor` / `Ridge` & NumPy fallback, daily/weekly/monthly lag+seasonality features, holdout MAE/RMSE/MAPE evaluation, explicit synthetic baseline disclosure)
  - ML Shipment Delay Prediction (`DelayPredictionRecord` with `RandomForestClassifier` / `LogisticRegression` & NumPy fallback, Accuracy/F1/ROC-AUC metrics, factor explainability)
  - Supplier & Supply Chain Vulnerability Intelligence (`RiskAssessmentRecord`, 5-dimension risk breakdown, single-source concentration & capacity bottlenecks, mitigations)
  - Inventory & Procurement Optimization AI (statistical safety stock, dynamic ROP, EOQ sizing, carrying-cost savings, warehouse rebalancing, supplier price+reliability ranking, PO cost anomaly alerts)
  - Anomaly & Fraud Detection (`AnomalyDetectionAlert` via `IsolationForest`/MAD + rule/z-score detectors + investigation workflow)
  - Carbon & Sustainability Intelligence (`SustainabilityReportRecord`, transport/warehouse GHG emissions with DEFRA/EPA factor methodology disclosure)
- **Phase 6 (Real-Time Monitoring, Notifications & Automation Engine)**:
  - Configurable Multi-Domain Alert Rules (`AlertRule`, `AlertEvaluationEvent`) across inventory, shipments, suppliers, compliance, contracts, quality, finance, and risk with cooldown deduplication
  - Notification Engine (`NotificationMessage`, `NotificationPreference`, `NotificationDeliveryAttempt`) supporting in-app inbox, SSRF-protected HMAC-SHA256 webhooks, SMTP email delivery, and honest delivery outcome tracking
  - Multi-Level PO & Supplier Contract Approval Workflows (`WorkflowDefinition`, `WorkflowInstance`, `WorkflowStepAction`) with RBAC and segregation of duties
  - Redis-Backed Background Worker Queue (`BackgroundJobRecord`, `app.worker`) with idempotency keys, exponential backoff retries, stale lease recovery, and dead-letter queue (DLQ) replay
  - Scheduled Reports (`ScheduledReportConfig`, `ScheduledReportRun`) with live analytics compilation, CSV export, completion notifications, and Prometheus observability (`/automation/observability`, `/metrics`)
  - Enterprise Frontend Consoles (`/notifications` and `/automation`)
- **Enterprise Expansion & Governance (PRs #96–#100)**:
  - Outbound Customer Order Management (`/orders`) with transactional stock allocation, partial/full fulfillment, cancellation release, and shipment generation
  - Tenant-Scoped Permission-Aware Global Search (`GET /api/v1/search`), Notification Badge Polling, and `React.lazy` Frontend Route Splitting
  - Sales & Operations Planning (S&OP) Scenario Simulator (`/sop`) connecting demand forecasts, inventory runway, supplier disruptions, and warehouse capacity
  - Warehouse Labor & Shift Productivity Management (`/warehouse-labor`) integrating shifts, worker task assignments, and SLA compliance indicators
  - Enterprise Audit Explorer (`/audit-logs`) with multi-facet filtering, retention analytics, event inspector, and formula-safe CSV compliance exports

## Documentation

- [System Architecture](docs/architecture.md)
- [Database Schema](docs/database-schema.md)
- [API Reference](docs/api-reference.md)
- [Security & Compliance Architecture](docs/security.md)
- [Deployment Guide](docs/deployment.md)
- [Operations Runbook](docs/operations-runbook.md)
