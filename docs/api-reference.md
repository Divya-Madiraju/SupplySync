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
