# SupplySync REST API Reference

Base prefix: `/api/v1` (except `/api/v1/health` and `/api/v1/ready` health probes). Interactive OpenAPI documentation is available at `/docs` when running the FastAPI server.

## Phase 1 & Phase 2 Core Modules

- **Authentication (`auth.py`)**: `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/me`
- **Organizations & RBAC (`organizations.py`)**: `GET /organizations/current`, `GET/POST /organizations/roles`, `GET/POST/PATCH /organizations/users`, `GET /organizations/audit-logs`
- **Products (`products.py`)**: Categories and SKU master catalog (`/products`, `/products/categories`)
- **Suppliers (`suppliers.py`)**: Supplier registry, contacts, risk ratings, and contracts (`/suppliers`)
- **Procurement (`procurement.py`)**: Purchase orders, approvals, and goods receipts (`/procurement/purchase-orders`, `/procurement/goods-receipts`)
- **Warehouses & Inventory (`warehouses.py`, `inventory.py`)**: Warehouses, bins, stock levels, adjustments, transfers, lots (`/warehouses`, `/inventory`)

## Phase 3 Logistics & Transportation Modules

### Shipments & Tracking (`shipments.py`)
- `GET /shipments` · `POST /shipments` · `GET /shipments/{id}` · `PATCH /shipments/{id}` · `POST /shipments/{id}/cancel`
- `POST /shipments/from-purchase-order/{po_id}` · `POST /shipments/from-goods-receipt/{receipt_id}`
- `POST /shipments/{id}/documents` · `GET /shipments/{id}/tracking` · `POST /shipments/{id}/tracking-events`
- `POST /shipments/{id}/simulate-gps` *(explicitly tags `is_simulated = true` and `source = "simulated_gps"`)*
- `GET/POST /shipments/{id}/milestones` · `PATCH /shipments/milestones/{milestone_id}`
- `GET/POST /shipments/{id}/exceptions` · `POST /shipments/exceptions/{exception_id}/resolve`

### Transportation Providers (`transportation.py`)
- `GET/POST /transportation/transporters` · `GET/PATCH /transportation/transporters/{id}`
- `POST /transportation/transporters/{id}/contracts` · `GET /transportation/transporters/{id}/performance`

### Fleet & Drivers (`fleet.py`)
- `GET/POST /fleet/vehicle-types` · `GET/POST /fleet/vehicles` · `GET/PATCH /fleet/vehicles/{id}`
- `POST /fleet/vehicles/{id}/maintenance` · `POST /fleet/vehicles/{id}/fuel` · `GET /fleet/vehicles/{id}/costs`
- `GET/POST /fleet/drivers` · `GET/PATCH /fleet/drivers/{id}` · `POST /fleet/drivers/{id}/documents` · `GET /fleet/drivers/compliance-alerts`
- `GET /fleet/utilization` · `GET/POST /fleet/assignments` · `POST /fleet/assignments/{id}/complete`

### Route Planning & Optimization (`routes.py`)
- `GET/POST /routes` · `GET /routes/{id}` · `GET /routes/compare?ids=...`
- `POST /routes/{id}/optimize` *(offline Haversine Nearest-Neighbor + 2-opt optimizer; sets `is_estimated_only = true`)*

### Delivery Management & POD (`deliveries.py`)
- `GET/POST /deliveries` · `GET /deliveries/{id}` · `GET /deliveries/performance`
- `POST /deliveries/{id}/assign` · `PATCH /deliveries/{id}/status` · `POST /deliveries/{id}/reschedule` · `POST /deliveries/{id}/notify`
- `GET/POST /deliveries/{id}/pod` *(records Proof of Delivery and syncs linked shipment status)*
- `GET/POST /deliveries/{id}/exceptions` · `POST /deliveries/exceptions/{exception_id}/resolve`

### Freight Cost & Invoice Auditing (`freight.py`)
- `GET/POST /freight/rates` · `POST /freight/estimate`
- `GET/POST /freight/expenses` · `GET/POST /freight/invoices` · `POST /freight/invoices/{id}/pay`
- `GET /freight/audit-report`

### Logistics Analytics & Dashboard (`logistics.py`)
- `GET /logistics/analytics` · `GET /logistics/dashboard`

## Phase 4 Enterprise Operations, Quality, Compliance & Finance Modules

- **Contracts (`contracts.py`)**: `GET/POST /contracts`, `GET /contracts/{id}`, `/submit`, `/approve`, `/reject`, `/versions`, `/documents`, `/slas`, `/sla-metrics`, `/performance`, `/expiring`, `/renew`
- **Quality Control (`quality.py`)**: `GET/POST /quality/inspections`, `GET /quality/inspections/{id}`, `/defects`, `GET /quality/suppliers/{id}/scorecard`, `/sync-scorecard`, `GET/POST /quality/capa`, `GET /quality/audit-report`
- **Compliance & Audits (`compliance.py`)**: `GET/POST /compliance/rules`, `GET/POST /compliance/profiles`, `/checklist`, `GET/POST /compliance/certifications`, `/certifications/expiring`, `/documents`, `/audits`, `/violations`, `GET /compliance/dashboard`
- **Reverse Logistics (`returns.py`)**: `GET/POST /returns/rmas`, `/approve`, `/reject`, `/receive`, `/replace`, `/inspect`, `GET/POST /returns/repairs`, `GET/POST /returns/disposals`, `GET /returns/analytics`
- **Import & Export Trade (`trade.py`)**: `GET/POST /trade/shipments`, `/imports`, `/exports`, `/milestones`, `/declarations`, `/documents`, `/documents/{id}/verify`, `/compliance-check`, `/international-suppliers`, `/analytics` *(internal records; no direct customs government API connection)*
- **Supply Chain Finance (`finance.py`)**: `GET /finance/payables`, `GET/POST /finance/payments`, `/approve`, `/execute`, `/cancel`, `GET/POST /finance/schedules`, `GET /finance/reconciliations`, `POST /finance/reconciliations/purchase-invoice/{id}`, `/freight-invoice/{id}`, `GET/POST /finance/budgets`, `GET /finance/report`
- **Traceability & Recalls (`traceability.py`)**: `GET/POST /traceability/batches`, `/batches/{id}/lineage`, `/events`, `GET/POST /traceability/recalls`, `/notifications`, `/resolve`
- **Cold Chain (`coldchain.py`)**: `GET/POST /coldchain/profiles`, `GET/POST /coldchain/readings` *(simulated telemetry explicitly flagged `is_simulated = true`)*, `GET /coldchain/alerts`, `/acknowledge`, `GET /coldchain/compliance-report`
- **Distribution Network (`network.py`)**: `GET/POST /network/zones`, `GET/POST /network/centers`, `GET/POST /network/transfers`, `/dispatch`, `GET /network/analytics`

## Phase 5 Business Intelligence & AI/ML Intelligence Modules

- **Enterprise BI Analytics (`analytics.py`)**: `GET /analytics/overview`, `GET /analytics/export` (CSV), `GET /analytics/suppliers`, `GET /analytics/procurement`, `GET /analytics/inventory`, `GET/POST /analytics/snapshots`, `GET/POST /analytics/dashboards`
- **AI/ML Intelligence (`intelligence.py`)**:
  - `POST/GET /intelligence/demand-forecast` *(lag + cyclical seasonality time-series forecasting with holdout MAE/RMSE/MAPE & `uses_synthetic_baseline` disclosure)*
  - `POST/GET /intelligence/delay-prediction`, `POST /intelligence/delay-prediction/shipment/{shipment_id}` *(RandomForest/Logistic classifier with Accuracy/F1/ROC-AUC & factor weights)*
  - `POST/GET /intelligence/supplier-risk`, `GET /intelligence/supply-chain-risk` *(5-dimension risk scoring, concentration alerts & mitigations)*
  - `GET /intelligence/inventory-optimization` *(statistical safety stock, dynamic ROP, EOQ, carrying cost & warehouse rebalancing)*
  - `GET /intelligence/procurement` *(reorder timing/quantities, composite supplier ranking & PO cost anomaly detection)*
  - `POST /intelligence/anomalies/scan`, `GET /intelligence/anomalies`, `PATCH /intelligence/anomalies/{alert_id}` *(IsolationForest + rule/z-score detectors & investigation workflow)*
  - `POST/GET /intelligence/sustainability` *(transport & Scope 2 warehouse GHG emissions with DEFRA/EPA factor disclosure)*

## Phase 6 Monitoring, Notifications, Workflows & Automation Engine

- **Monitoring & Alert Rules (`monitoring.py`)**:
  - `GET/POST /monitoring/rules`, `PATCH/DELETE /monitoring/rules/{rule_id}`
  - `POST /monitoring/evaluate` *(evaluates enabled domain rules with cooldown deduplication & notification emission)*
  - `GET /monitoring/events`
- **Notifications, Webhooks & Email (`notifications.py`)**:
  - `GET/POST /notifications`, `GET /notifications/unread-count`, `POST /notifications/{id}/read`, `POST /notifications/read-all`
  - `GET/PUT /notifications/preferences`
  - `GET/POST /notifications/webhooks`, `PATCH/DELETE /notifications/webhooks/{id}`, `POST /notifications/webhooks/{id}/test`, `POST /notifications/webhooks/dispatch`
  - `GET/PUT /notifications/email-config`, `POST /notifications/email/dispatch`
  - `GET /notifications/deliveries`, `POST /notifications/deliveries/{attempt_id}/retry`
- **Approval Workflows (`workflows.py`)**:
  - `GET/POST /workflows/definitions`, `GET/POST /workflows/instances`, `GET /workflows/instances/{id}`, `POST /workflows/instances/{id}/transition`
  - `GET /workflows/purchase-orders/{po_id}`, `POST /workflows/purchase-orders/{po_id}/submit|approve|reject|return|cancel`
  - `GET /workflows/contracts/{contract_id}`, `POST /workflows/contracts/{contract_id}/submit|approve|reject|return|cancel`
- **Automation Jobs, Scheduled Reports & Observability (`automation.py`)**:
  - `GET/POST /automation/jobs`, `GET /automation/jobs/summary`, `GET /automation/jobs/{job_id}`, `POST /automation/jobs/{job_id}/retry`, `POST /automation/jobs/process`, `POST /automation/jobs/recover-stale`
  - `GET/POST /automation/reports`, `PATCH/DELETE /automation/reports/{report_id}`, `POST /automation/reports/{report_id}/run`, `POST /automation/reports/run-due`, `GET /automation/reports/runs`, `GET /automation/reports/runs/{run_id}/export`
  - `GET /automation/observability`, `GET /metrics` *(Prometheus exposition requiring `automation:read`)*

- **Enterprise Expansion APIs (PRs #96–#100)**:
  - `GET/POST /orders`, `GET /orders/{id}`, `POST /orders/{id}/confirm`, `POST /orders/{id}/allocate`, `POST /orders/{id}/fulfill`, `POST /orders/{id}/cancel`, `POST /orders/{id}/create-shipment`, `GET /orders/analytics` *(requires `orders:read` / `orders:write` / `orders:fulfill`)*
  - `GET /search?q=...&resource_types=...&page=1&page_size=20` *(tenant-scoped, permission-aware grouped global search across products, suppliers, purchase orders, customer orders, shipments, contracts, and RMAs)*
  - `GET/POST /sop/scenarios`, `GET/DELETE /sop/scenarios/{id}`, `POST /sop/scenarios/{id}/execute`, `POST /sop/scenarios/compare` *(requires `planning:read` / `planning:write`)*
  - `GET/POST /warehouse-labor/workers`, `GET/POST /warehouse-labor/shifts`, `GET/POST /warehouse-labor/assignments`, `POST /warehouse-labor/assignments/{id}/complete`, `GET /warehouse-labor/productivity`, `GET /warehouse-labor/analytics` *(requires `warehouses:read` / `warehouses:write`)*
  - `GET /organizations/audit-logs` *(supports `action`, `actor_user_id`, `entity_type`, `start_date`, `end_date`, `q` filters)*, `GET /organizations/audit-logs/analytics` *(retention summary + activity breakdown)*, `GET /organizations/audit-logs/export` *(formula-safe CSV export with audit logging)*, `GET /organizations/audit-logs/{audit_id}` *(requires `audit:read`)*
