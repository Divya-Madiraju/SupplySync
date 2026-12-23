export interface ContractVersion {
  id: string;
  contract_id: string;
  version_number: number;
  change_summary: string;
  terms_text?: string | null;
  created_at: string;
}

export interface ContractDocument {
  id: string;
  contract_id: string;
  document_type: string;
  title: string;
  file_name: string;
  file_url?: string | null;
  created_at: string;
}

export interface ContractAuditEvent {
  id: string;
  contract_id: string;
  event_type: string;
  summary: string;
  occurred_at: string;
}

export interface ContractSLA {
  id: string;
  contract_id: string;
  metric_name: string;
  metric_type: string;
  target_value: string;
  comparator: string;
  unit: string;
  penalty_clause?: string | null;
}

export interface ContractSLAMetric {
  id: string;
  contract_id: string;
  sla_id: string;
  measurement_period: string;
  observed_value: string;
  is_breach: boolean;
  recorded_at: string;
}

export interface SupplierContractItem {
  id: string;
  organization_id: string;
  supplier_id: string;
  contract_number: string;
  title: string;
  category: string;
  version_number: number;
  start_date: string;
  end_date: string;
  contract_value: string;
  currency: string;
  sla_on_time_target_pct: string;
  status: string;
  approval_status: string;
  renewal_notice_days: number;
  auto_renew: boolean;
  risk_level: string;
  parent_contract_id?: string | null;
  terms_summary?: string | null;
  created_at: string;
}

export interface ContractDetail extends SupplierContractItem {
  versions: ContractVersion[];
  documents: ContractDocument[];
  audit_events: ContractAuditEvent[];
  slas: ContractSLA[];
  sla_metrics: ContractSLAMetric[];
}

export interface ContractExpiryAlert {
  contract_id: string;
  contract_number: string;
  title: string;
  supplier_id: string;
  end_date: string;
  days_remaining: number;
  auto_renew: boolean;
  status: string;
}

export interface ContractPerformanceSummary {
  contract_id: string;
  contract_number: string;
  total_slas: number;
  total_measurements: number;
  breach_count: number;
  compliance_rate_pct: number;
  risk_level: string;
}

export interface ChecklistItem {
  id: string;
  inspection_id: string;
  criterion_name: string;
  expected_spec?: string | null;
  observed_value?: string | null;
  passed: boolean;
}

export interface QualityDefect {
  id: string;
  inspection_id: string;
  defect_code: string;
  category: string;
  severity: string;
  affected_quantity: number;
  quarantine_required: boolean;
  non_conformance_status: string;
  description: string;
  root_cause?: string | null;
}

export interface QualityInspection {
  id: string;
  inspection_number: string;
  inspection_type: string;
  supplier_id?: string | null;
  product_id?: string | null;
  lot_number?: string | null;
  inspected_quantity: number;
  accepted_quantity: number;
  rejected_quantity: number;
  quality_score: string;
  disposition: string;
  inspected_at: string;
  checklist_items: ChecklistItem[];
  defects: QualityDefect[];
}

export interface QualityAuditReport {
  total_inspections: number;
  accepted_inspections: number;
  partially_accepted_inspections: number;
  rejected_inspections: number;
  overall_acceptance_rate_pct: string;
  total_defects: number;
  open_defects: number;
  critical_defects: number;
  defects_by_category: Record<string, number>;
}

export interface CorrectiveAction {
  id: string;
  capa_number: string;
  inspection_id?: string | null;
  defect_id?: string | null;
  supplier_id?: string | null;
  title: string;
  priority: string;
  action_plan: string;
  due_date?: string | null;
  status: string;
  verified_at?: string | null;
}

export interface ComplianceRule {
  id: string;
  rule_code: string;
  title: string;
  jurisdiction: string;
  category: string;
  severity: string;
  is_active: boolean;
}

export interface SupplierComplianceProfile {
  id: string;
  supplier_id: string;
  compliance_status: string;
  risk_classification: string;
  approval_status: string;
  checklist_score: string;
  last_reviewed_at?: string | null;
}

export interface ExpiringCertificationAlert {
  certification_id: string;
  supplier_id: string;
  certification_name: string;
  certificate_number: string;
  expiry_date: string;
  days_remaining: number;
}

export interface ComplianceDashboardSummary {
  total_profiles: number;
  compliant_profiles: number;
  non_compliant_profiles: number;
  pending_profiles: number;
  active_rules: number;
  expiring_certifications_60d: number;
  total_audits: number;
  open_violations: number;
  critical_violations: number;
}

export interface SupplierAudit {
  id: string;
  audit_number: string;
  supplier_id: string;
  audit_type: string;
  scheduled_date: string;
  completed_date?: string | null;
  lead_auditor: string;
  score?: string | null;
  status: string;
}

export interface ComplianceViolation {
  id: string;
  audit_id?: string | null;
  supplier_id: string;
  severity: string;
  description: string;
  corrective_action?: string | null;
  status: string;
}

export interface ReturnItem {
  id: string;
  rma_id: string;
  product_id?: string | null;
  sku_snapshot: string;
  lot_number?: string | null;
  quantity_returned: number;
  condition_reported: string;
  disposition: string;
}

export interface ReturnAuthorization {
  id: string;
  organization_id: string;
  rma_number: string;
  shipment_id?: string | null;
  return_shipment_id?: string | null;
  warehouse_id?: string | null;
  supplier_id?: string | null;
  return_type: string;
  reason_code: string;
  status: string;
  estimated_cost: string;
  actual_cost: string;
  currency: string;
  requested_at: string;
  approved_at?: string | null;
  notes?: string | null;
  items: ReturnItem[];
}

export interface ReturnInspection {
  id: string;
  rma_id: string;
  return_item_id?: string | null;
  inspected_condition: string;
  recommended_disposition: string;
  restock_quantity: number;
  notes?: string | null;
  inspected_at: string;
}

export interface RepairRefurbishmentOrder {
  id: string;
  rma_id: string;
  return_item_id?: string | null;
  order_number: string;
  work_type: string;
  status: string;
  quantity: number;
  repair_cost: string;
  restock_on_complete: boolean;
  started_at?: string | null;
  completed_at?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface DisposalRecord {
  id: string;
  rma_id: string;
  return_item_id?: string | null;
  disposal_number: string;
  disposal_method: string;
  quantity: number;
  disposal_cost: string;
  salvage_value: string;
  status: string;
  disposed_at?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface ReverseLogisticsAnalytics {
  total_rmas: number;
  open_rmas: number;
  completed_rmas: number;
  rejected_rmas: number;
  total_estimated_cost: string;
  total_actual_cost: string;
  total_repair_cost: string;
  total_disposal_cost: string;
  total_salvage_value: string;
  net_reverse_cost: string;
  return_rate_by_reason: Record<string, number>;
  dispositions: Record<string, number>;
}

export interface CustomsMilestone {
  id: string;
  trade_shipment_id: string;
  milestone_code: string;
  location?: string | null;
  status: string;
  occurred_at: string;
  notes?: string | null;
}

export interface TradeShipment {
  id: string;
  organization_id: string;
  trade_number: string;
  direction: string;
  origin_country: string;
  destination_country: string;
  port_of_loading?: string | null;
  port_of_discharge?: string | null;
  incoterm: string;
  hs_code?: string | null;
  declared_value: string;
  duty_rate_percent: string;
  estimated_duty_amount: string;
  other_charges_amount: string;
  currency: string;
  customs_status: string;
  broker_name?: string | null;
  milestones: CustomsMilestone[];
  created_at: string;
}

export interface TradeDocument {
  id: string;
  trade_shipment_id: string;
  document_type: string;
  document_number: string;
  issuer_name?: string | null;
  issue_date?: string | null;
  file_uri?: string | null;
  verified: boolean;
  notes?: string | null;
  created_at: string;
}

export interface TradeAnalytics {
  total_shipments: number;
  import_count: number;
  export_count: number;
  cleared_count: number;
  inspection_hold_count: number;
  pending_count: number;
  total_declared_value: string;
  total_estimated_duty: string;
  total_other_charges: string;
  total_landed_charges: string;
  clearance_source_note: string;
  corridors: Record<string, number>;
}

export interface VendorPayment {
  id: string;
  payment_number: string;
  supplier_id?: string | null;
  purchase_invoice_id?: string | null;
  freight_invoice_id?: string | null;
  amount: string;
  currency: string;
  payment_method: string;
  scheduled_date: string;
  paid_at?: string | null;
  status: string;
  reference_code?: string | null;
  notes?: string | null;
}

export interface PaymentSchedule {
  id: string;
  schedule_name: string;
  total_amount: string;
  installment_count: number;
  frequency: string;
  next_due_date: string;
  currency: string;
  status: string;
}

export interface PayablesSummary {
  outstanding_purchase_invoices: number;
  outstanding_purchase_amount: string;
  outstanding_freight_invoices: number;
  outstanding_freight_amount: string;
  pending_payments_count: number;
  pending_payments_amount: string;
  paid_payments_total: string;
  total_outstanding_payables: string;
}

export interface InvoiceReconciliation {
  id: string;
  reconciliation_type: string;
  purchase_invoice_id?: string | null;
  freight_invoice_id?: string | null;
  expected_amount: string;
  invoiced_amount: string;
  variance_amount: string;
  match_status: string;
  reconciled_at: string;
  notes?: string | null;
}

export interface ProcurementBudget {
  id: string;
  fiscal_year: number;
  department: string;
  currency: string;
  allocated_amount: string;
  committed_amount: string;
  spent_amount: string;
  remaining_amount: string;
  utilization_percent: string;
}

export interface FinancialOverviewReport {
  total_budget_allocated: string;
  total_budget_committed: string;
  total_budget_spent: string;
  procurement_spend_total: string;
  transportation_expense_total: string;
  freight_billed_total: string;
  outstanding_payables_total: string;
  paid_vendor_total: string;
  net_invoice_variance: string;
  budgets: ProcurementBudget[];
}

export interface TraceabilityEvent {
  id: string;
  batch_id: string;
  stage: string;
  location_name: string;
  warehouse_id?: string | null;
  shipment_id?: string | null;
  occurred_at: string;
  notes?: string | null;
}

export interface BatchOriginRecord {
  id: string;
  batch_number: string;
  lot_number?: string | null;
  product_id: string;
  supplier_id?: string | null;
  warehouse_id?: string | null;
  origin_country: string;
  origin_facility?: string | null;
  manufactured_date?: string | null;
  expiry_date?: string | null;
  quantity_produced: number;
  status: string;
  events: TraceabilityEvent[];
  created_at: string;
}

export interface BatchLineageReport {
  batch: BatchOriginRecord;
  product_sku: string;
  product_name: string;
  supplier_name?: string | null;
  warehouse_name?: string | null;
  inventory_on_hand?: number | null;
  linked_shipments: string[];
}

export interface RecallBatchImpact {
  id: string;
  recall_id: string;
  batch_id: string;
  affected_quantity: number;
  quarantined: boolean;
  disposition_status: string;
}

export interface RecallNotification {
  id: string;
  recall_id: string;
  recipient_type: string;
  recipient_name: string;
  channel: string;
  acknowledged: boolean;
  sent_at: string;
}

export interface ProductRecall {
  id: string;
  recall_number: string;
  title: string;
  product_id: string;
  severity: string;
  reason: string;
  status: string;
  initiated_at: string;
  resolved_at?: string | null;
  resolution_summary?: string | null;
  affected_batches: RecallBatchImpact[];
  notifications: RecallNotification[];
}

export interface ColdChainProfile {
  id: string;
  product_id: string;
  warehouse_id?: string | null;
  min_temp_c: string;
  max_temp_c: string;
  target_humidity_pct?: string | null;
  monitoring_interval_minutes: number;
  is_active: boolean;
}

export interface TemperatureReading {
  id: string;
  profile_id?: string | null;
  sensor_id: string;
  temperature_c: string;
  humidity_pct?: string | null;
  is_simulated: boolean;
  is_excursion: boolean;
  recorded_at: string;
  notes?: string | null;
}

export interface TemperatureExcursionAlert {
  id: string;
  reading_id: string;
  severity: string;
  deviation_c: string;
  status: string;
  notes?: string | null;
  created_at: string;
}

export interface ColdChainComplianceReport {
  total_profiles: number;
  total_readings: number;
  simulated_readings_count: number;
  excursion_count: number;
  open_alerts_count: number;
  compliance_rate_percent: string;
  telemetry_disclosure: string;
}

export interface DistributionZone {
  id: string;
  zone_code: string;
  name: string;
  region: string;
  countries_csv: string;
  target_sla_hours: number;
  is_active: boolean;
}

export interface DistributionCenter {
  id: string;
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  region: string;
  zone_id?: string | null;
  dc_tier: string;
  daily_throughput_capacity: number;
  operating_cost_per_unit: string;
  total_capacity_units: number;
  occupied_units: number;
  utilization_percent: string;
  status: string;
}

export interface NetworkTransferPlan {
  id: string;
  plan_number: string;
  source_dc_id: string;
  destination_dc_id: string;
  shipment_id?: string | null;
  quantity: number;
  estimated_cost: string;
  status: string;
  notes?: string | null;
  created_at: string;
}

export interface NetworkAnalytics {
  total_zones: number;
  total_centers: number;
  active_centers: number;
  avg_capacity_utilization_percent: string;
  total_transfers: number;
  dispatched_transfers: number;
  total_estimated_transfer_cost: string;
}

export interface RiskIndicatorsSummary {
  delayed_shipments: number;
  open_capa_requests: number;
  open_compliance_violations: number;
  open_cold_chain_excursions: number;
  active_product_recalls: number;
  low_stock_skus: number;
}

export interface ExecutiveBiOverview {
  total_suppliers: number;
  active_suppliers: number;
  total_purchase_orders: number;
  pending_purchase_orders: number;
  total_shipments: number;
  in_transit_shipments: number;
  delayed_shipments: number;
  on_time_delivery_pct: number;
  avg_delivery_hours: number | null;
  warehouse_utilization_pct: number;
  inventory_turnover_ratio: number;
  procurement_expenditure: string;
  logistics_expenditure: string;
  risk_indicators: RiskIndicatorsSummary;
  shipment_status_breakdown: Record<string, number>;
}

export interface SupplierComparisonMetric {
  supplier_id: string;
  code: string;
  name: string;
  category: string;
  country: string;
  risk_level: string;
  compliance_status: string;
  total_orders: number;
  total_spend: string;
  shipment_count: number;
  delayed_shipments: number;
  on_time_delivery_pct: number;
  avg_delivery_delay_hours: number;
  inspected_units: number;
  rejected_units: number;
  defect_rate_pct: number;
  sla_observations: number;
  sla_breaches: number;
  sla_compliance_pct: number;
  composite_reliability_score: number;
}

export interface SupplierAnalyticsComparison {
  total_suppliers: number;
  avg_on_time_pct: number;
  avg_defect_rate_pct: number;
  top_performers: string[];
  delay_risk_suppliers: string[];
  suppliers: SupplierComparisonMetric[];
}

export interface MonthlySpendPoint {
  month: string;
  po_count: number;
  spend_amount: string;
}

export interface SupplierSpendShare {
  supplier_id: string;
  supplier_name: string;
  spend_amount: string;
  share_pct: number;
}

export interface DepartmentBudgetMetric {
  fiscal_year: number;
  department: string;
  allocated_amount: string;
  committed_amount: string;
  spent_amount: string;
  utilization_pct: number;
}

export interface ProcurementBiAnalytics {
  total_po_count: number;
  total_spend: string;
  avg_po_value: string;
  po_approval_avg_hours: number;
  hhi_concentration_index: number;
  invoice_variance_total: string;
  cost_savings_opportunity: string;
  monthly_spend_trend: MonthlySpendPoint[];
  top_supplier_shares: SupplierSpendShare[];
  budget_utilization: DepartmentBudgetMetric[];
}

export interface WarehouseInventoryBiMetric {
  warehouse_id: string;
  warehouse_code: string;
  warehouse_name: string;
  region: string | null;
  total_skus: number;
  total_units_on_hand: string;
  total_units_reserved: string;
  inventory_valuation: string;
  capacity_utilization_pct: number;
  low_stock_skus: number;
  overstock_skus: number;
  turnover_ratio: number;
}

export interface ExpiringLotSummary {
  inventory_item_id: string;
  warehouse_id: string;
  product_id: string;
  lot_number: string | null;
  expiry_date: string;
  days_to_expiry: number;
  quantity_on_hand: string;
  valuation_at_risk: string;
}

export interface InventoryBiAnalytics {
  total_inventory_valuation: string;
  total_units_on_hand: string;
  total_units_reserved: string;
  total_sku_positions: number;
  low_stock_count: number;
  overstock_count: number;
  expiring_within_30d_count: number;
  overall_turnover_ratio: number;
  avg_warehouse_utilization_pct: number;
  stock_health_breakdown: Record<string, number>;
  warehouses: WarehouseInventoryBiMetric[];
  expiring_lots: ExpiringLotSummary[];
}

export interface KpiSnapshotRecord {
  id: string;
  organization_id: string;
  snapshot_name: string;
  period_start: string | null;
  period_end: string | null;
  metrics: Record<string, unknown>;
  captured_at: string;
}

export interface CustomDashboardConfigRecord {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  layout: Record<string, unknown>;
  filters: Record<string, unknown>;
  is_default: boolean;
  created_at: string;
}
