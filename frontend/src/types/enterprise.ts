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
