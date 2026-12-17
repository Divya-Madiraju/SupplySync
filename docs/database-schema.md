# SupplySync Database Schema

SupplySync uses PostgreSQL as its primary relational database, managed via SQLAlchemy 2.0 ORM (`backend/app/models/`) and Alembic migrations (`backend/alembic/versions/`).

> **PostgreSQL Constraint Note**: `alembic_version.version_num` uses `VARCHAR(32)` in PostgreSQL, so all Alembic revision IDs must be `<= 32` characters.

## Migration Chain (`0001` – `0018`)

| Revision File | Phase | Domain Coverage |
|---|---|---|
| `0001_initial_auth_and_org.py` | Phase 1 | `organizations`, `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `refresh_tokens`, `audit_logs` |
| `0002_product_catalog.py` | Phase 2 | `product_categories`, `products` |
| `0003_supplier_management.py` | Phase 2 | `suppliers`, `supplier_contacts`, `supplier_contracts` |
| `0004_procurement_management.py` | Phase 2 | `purchase_orders`, `purchase_order_items`, `goods_receipts`, `goods_receipt_items` |
| `0005_warehouse_and_inventory.py` | Phase 2 | `warehouses`, `storage_bins`, `inventory_records`, `stock_movements`, `stock_transfers`, `inventory_lots` |
| `0006_shipment_management.py` | Phase 3 | `shipments`, `shipment_items`, `shipment_documents` |
| `0007_shipment_tracking_events.py` | Phase 3 | `shipment_tracking_events` (includes `is_simulated` & `source` telemetry tags) |
| `0008_shipment_milestones_exceptions.py` | Phase 3 | `shipment_milestones`, `shipment_exceptions` (revision ID `0008_shipment_milestones`) |
| `0009_transporters.py` | Phase 3 | `transporters`, `transport_contracts` |
| `0010_fleet_vehicles.py` | Phase 3 | `vehicle_types`, `vehicles`, `vehicle_maintenance_records`, `fuel_records` |
| `0011_drivers.py` | Phase 3 | `drivers`, `driver_documents` |
| `0012_fleet_assignments.py` | Phase 3 | `fleet_assignments` (vehicle + driver dispatch pairing) |
| `0013_routes.py` | Phase 3 | `routes`, `route_stops` (with `is_estimated_only` non-live-traffic disclosure) |
| `0014_deliveries.py` | Phase 3 | `deliveries`, `delivery_assignments` |
| `0015_proof_of_delivery.py` | Phase 3 | `proof_of_deliveries` |
| `0016_delivery_exceptions.py` | Phase 3 | `delivery_exceptions` |
| `0017_freight_costs.py` | Phase 3 | `freight_rates`, `transportation_expenses` |
| `0018_freight_invoices.py` | Phase 3 | `freight_invoices` (estimated vs. billed variance auditing) |

## Tenant Isolation & Security Model

- All tenant-owned operational tables carry an indexed `organization_id` foreign key referencing `organizations.id`.
- Every service query scopes reads and mutations strictly to `current_user.organization_id`, returning `404` when an ID belongs to another organization.
- Sensitive driver credentials and contact details (`drivers.phone`, `drivers.email`, `drivers.license_number`) are redacted unless the caller holds the `drivers:pii_read` permission.
