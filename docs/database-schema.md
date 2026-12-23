# SupplySync Database Schema

SupplySync uses PostgreSQL as its primary relational database, managed via SQLAlchemy 2.0 ORM (`backend/app/models/`) and Alembic migrations (`backend/alembic/versions/`).

> **PostgreSQL Constraint Note**: `alembic_version.version_num` uses `VARCHAR(32)` in PostgreSQL, so all Alembic revision IDs must be `<= 32` characters.

## Migration Chain (`0001` – `0051`)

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
| `0019_contract_lifecycle.py` | Phase 4 | `supplier_contracts` lifecycle columns, `contract_versions`, `contract_documents`, `contract_audit_events` |
| `0020_contract_sla_monitoring.py` | Phase 4 | `contract_slas`, `contract_sla_metrics` |
| `0021_quality_inspections.py` | Phase 4 | `quality_inspections`, `inspection_checklist_items` |
| `0022_quality_defects.py` | Phase 4 | `quality_defects` |
| `0023_corrective_actions_capa.py` | Phase 4 | `corrective_action_requests` |
| `0024_compliance_management.py` | Phase 4 | `compliance_rules`, `supplier_compliance_profiles`, `compliance_checklist_records` |
| `0025_certification_tracking.py` | Phase 4 | `supplier_certifications`, `regulatory_documents` |
| `0026_supplier_audits.py` | Phase 4 | `supplier_audits`, `compliance_violations` |
| `0027_reverse_logistics.py` | Phase 4 | `return_authorizations`, `return_items` |
| `0028_return_inspections.py` | Phase 4 | `return_inspections` |
| `0029_repair_refurbishment.py` | Phase 4 | `repair_refurbishment_orders` |
| `0030_disposal_and_return_costs.py` | Phase 4 | `disposal_records` |
| `0031_import_export_trade.py` | Phase 4 | `trade_shipments`, `customs_milestones` |
| `0032_customs_documents.py` | Phase 4 | `customs_declarations`, `trade_documents` |
| `0033_trade_compliance.py` | Phase 4 | `trade_compliance_checks` |
| `0034_supply_chain_finance.py` | Phase 4 | `vendor_payments`, `payment_schedules` |
| `0035_finance_reconciliation.py` | Phase 4 | `invoice_reconciliations` |
| `0036_traceability_recalls.py` | Phase 4 | `batch_origin_records`, `traceability_events` |
| `0037_product_recalls.py` | Phase 4 | `product_recalls`, `recall_batch_impacts`, `recall_notifications` |
| `0038_cold_chain_monitoring.py` | Phase 4 | `cold_chain_profiles`, `temperature_readings`, `temperature_excursion_alerts` |
| `0039_distribution_network.py` | Phase 4 | `distribution_zones`, `distribution_center_profiles`, `network_transfer_plans` |
| `0040_bi_analytics_snapshots.py` | Phase 5 | `custom_dashboard_configs`, `kpi_snapshots` |
| `0041_ml_intelligence_models.py` | Phase 5 | `demand_forecast_results` (includes `uses_synthetic_baseline` disclosure & MAE/RMSE/MAPE metrics) |
| `0042_ml_delay_prediction.py` | Phase 5 | `delay_prediction_records` (delay probability, Accuracy/F1/ROC-AUC, factor weights) |
| `0043_ml_risk_assessments.py` | Phase 5 | `risk_assessment_records` (5-dimension supplier & network risk assessments) |
| `0044_ml_anomaly_alerts.py` | Phase 5 | `anomaly_detection_alerts` (multi-domain anomaly & investigation workflow) |
| `0045_ml_sustainability.py` | Phase 5 | `sustainability_reports` (transport/warehouse GHG emissions & methodology disclosure) |
| `0046_alert_rules_foundation.py` | Phase 6 | `alert_rules`, `alert_evaluation_events` |
| `0047_notifications_engine.py` | Phase 6 | `notification_preferences`, `notification_messages`, `notification_delivery_attempts` |
| `0048_webhook_email_channels.py` | Phase 6 | `webhook_endpoints`, `email_delivery_configs` |
| `0049_approval_workflows.py` | Phase 6 | `workflow_definitions`, `workflow_instances`, `workflow_step_actions` |
| `0050_background_jobs_dlq.py` | Phase 6 | `background_job_records` (Redis job queue ledger, retries, leases & DLQ tracking) |
| `0051_scheduled_reports.py` | Phase 6 | `scheduled_report_configs`, `scheduled_report_runs` (scheduled digests & CSV snapshots) |

## Tenant Isolation & Security Model

- All tenant-owned operational tables carry an indexed `organization_id` foreign key referencing `organizations.id`.
- Every service query scopes reads and mutations strictly to `current_user.organization_id`, returning `404` when an ID belongs to another organization.
- Sensitive driver credentials and contact details (`drivers.phone`, `drivers.email`, `drivers.license_number`) are redacted unless the caller holds the `drivers:pii_read` permission.

## 7. PR #96–#99 Domain Schema Extensions (Migrations `0052`–`0054`)

- **`0052_customer_orders`**: `customer_orders` and `customer_order_items` for outbound order lifecycle, transactional `inventory_items.quantity_reserved` locking, partial/full fulfillment ledger sync, and outbound shipment creation.
- **`0053_sop_scenarios`**: `scenario_simulations` and `scenario_simulation_results` for reproducible Sales & Operations Planning scenarios across demand forecasting, inventory runway, supplier lead-time disruptions, and warehouse capacity constraints.
- **`0054_warehouse_labor`**: `warehouse_workers`, `warehouse_shifts`, `worker_shift_assignments`, and `worker_productivity_records` integrating `warehouse_tasks` completion with SLA compliance and shift capacity analytics.
- **Enterprise Audit Index (`audit_logs`)**: Existing append-only `audit_logs` table reused by the Enterprise Audit Explorer without schema duplication.
