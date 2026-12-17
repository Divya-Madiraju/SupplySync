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
  created_at: string;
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
