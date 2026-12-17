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
