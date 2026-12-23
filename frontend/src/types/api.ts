export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  meta: PaginationMeta;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  industry?: string | null;
  country: string;
  base_currency: string;
  timezone: string;
  subscription_tier: string;
  is_active: boolean;
  created_at?: string;
}

export interface Permission {
  id: string;
  code: string;
  module: string;
  description: string;
}

export interface Role {
  id: string;
  organization_id: string;
  name: string;
  description?: string | null;
  is_system: boolean;
  permissions: Permission[];
}

export interface User {
  id: string;
  organization_id: string;
  email: string;
  full_name: string;
  job_title?: string | null;
  is_active: boolean;
  is_org_admin: boolean;
  last_login_at?: string | null;
  created_at: string;
  roles: Role[];
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
  organization: Organization;
  permissions: string[];
}

export interface AuditLog {
  id: string;
  organization_id: string;
  actor_user_id?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  details?: Record<string, unknown> | null;
  ip_address?: string | null;
  notes?: string | null;
  created_at: string;
}

export interface AuditCountBreakdown {
  key: string;
  count: number;
}

export interface AuditActorSummary {
  actor_user_id?: string | null;
  event_count: number;
}

export interface AuditRetentionSummary {
  organization_id: string;
  retention_policy_days: number;
  immutability_mode: string;
  oldest_event_at?: string | null;
  newest_event_at?: string | null;
  total_events: number;
  events_within_retention: number;
}

export interface AuditAnalyticsResponse {
  total_events: number;
  events_last_24h: number;
  events_last_7d: number;
  events_last_30d: number;
  retention: AuditRetentionSummary;
  actions_breakdown: AuditCountBreakdown[];
  entity_types_breakdown: AuditCountBreakdown[];
  top_actors: AuditActorSummary[];
}

export interface ReadinessResponse {
  status: string;
  checks: {
    database: string;
    cache: string;
  };
  environment: string;
}

export interface ProductCategory {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  description?: string | null;
  parent_id?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Product {
  id: string;
  organization_id: string;
  category_id?: string | null;
  sku: string;
  name: string;
  description?: string | null;
  unit_of_measure: string;
  unit_cost: string;
  unit_price: string;
  weight_kg?: string | null;
  volume_cbm?: string | null;
  lead_time_days: number;
  reorder_point: number;
  safety_stock: number;
  is_cold_chain: boolean;
  is_hazardous: boolean;
  requires_batch_tracking: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Supplier {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  category: string;
  tier: string;
  country: string;
  city?: string | null;
  payment_terms: string;
  currency: string;
  onboarding_status: string;
  verification_status: string;
  risk_level: string;
  compliance_status: string;
  overall_rating: string;
  is_active: boolean;
  created_at: string;
}

export interface SupplierContact {
  id: string;
  supplier_id: string;
  full_name: string;
  role_title?: string | null;
  email: string;
  phone?: string | null;
  is_primary: boolean;
}

export interface SupplierContract {
  id: string;
  supplier_id: string;
  contract_number: string;
  title: string;
  start_date: string;
  end_date: string;
  contract_value: string;
  currency: string;
  sla_on_time_target_pct: string;
  status: string;
}

export interface SupplierPerformanceRecord {
  id: string;
  supplier_id: string;
  evaluation_period: string;
  on_time_delivery_pct: string;
  defect_rate_pct: string;
  fulfillment_rate_pct: string;
  composite_score: string;
}

export interface SupplierDetail extends Supplier {
  contacts: SupplierContact[];
  contracts: SupplierContract[];
  performance_records: SupplierPerformanceRecord[];
}

export interface PurchaseOrderItem {
  id: string;
  purchase_order_id: string;
  product_id?: string | null;
  sku_snapshot: string;
  description: string;
  quantity_ordered: number;
  quantity_received: number;
  unit_price: string;
  line_total: string;
}

export interface PurchaseOrder {
  id: string;
  organization_id: string;
  po_number: string;
  supplier_id: string;
  order_date: string;
  expected_delivery_date?: string | null;
  currency: string;
  subtotal: string;
  tax_amount: string;
  total_amount: string;
  status: string;
  items: PurchaseOrderItem[];
  created_at: string;
}

export interface PurchaseRequisition {
  id: string;
  requisition_number: string;
  department: string;
  priority: string;
  estimated_total: string;
  currency: string;
  status: string;
  created_at: string;
}

export interface ProcurementSummary {
  total_purchase_orders: number;
  pending_approval_orders: number;
  open_orders: number;
  received_orders: number;
  total_committed_spend: string;
  total_invoiced_amount: string;
  pending_requisitions: number;
}

export interface Warehouse {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  region: string;
  country: string;
  city?: string | null;
  total_capacity_units: number;
  occupied_units: number;
  supports_cold_chain: boolean;
  is_active: boolean;
  utilization_pct: number;
  created_at: string;
}

export interface StorageBin {
  id: string;
  warehouse_id: string;
  bin_code: string;
  zone: string;
  bin_type: string;
  capacity_units: number;
  occupied_units: number;
}

export interface WarehouseTask {
  id: string;
  warehouse_id: string;
  task_type: string;
  reference_code: string;
  priority: string;
  status: string;
  created_at: string;
}

export interface InventoryItem {
  id: string;
  warehouse_id: string;
  bin_id?: string | null;
  product_id: string;
  lot_number?: string | null;
  expiry_date?: string | null;
  quantity_on_hand: number;
  quantity_reserved: number;
  quantity_available: number;
  reorder_point: number;
  safety_stock: number;
  unit_cost: string;
  stock_status: string;
  updated_at: string;
}

export interface InventoryValuationSummary {
  total_skus_stocked: number;
  total_units_on_hand: number;
  total_inventory_value: string;
  low_stock_count: number;
  out_of_stock_count: number;
  overstock_count: number;
}
