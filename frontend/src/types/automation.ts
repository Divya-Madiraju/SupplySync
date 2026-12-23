export interface AlertRule {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  domain: string;
  metric_key: string;
  operator: string;
  threshold_value: number;
  severity: string;
  cooldown_minutes: number;
  channels: string[];
  is_enabled: boolean;
  last_triggered_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AlertEvaluationEvent {
  id: string;
  organization_id: string;
  rule_id: string;
  domain: string;
  entity_type: string;
  entity_id: string;
  metric_value: number;
  severity: string;
  title: string;
  message: string;
  dedup_key: string;
  correlation_id: string | null;
  created_at: string;
}

export interface MonitoringEvaluateResult {
  rules_evaluated: number;
  events_triggered: number;
  suppressed_by_cooldown: number;
  notifications_queued: number;
  correlation_id: string | null;
  events: AlertEvaluationEvent[];
}

export interface NotificationPreference {
  id: string;
  organization_id: string;
  user_id: string | null;
  in_app_enabled: boolean;
  webhook_enabled: boolean;
  email_enabled: boolean;
  email_address: string | null;
  min_severity: string;
  muted_domains: string[];
  updated_at: string;
}

export interface NotificationMessage {
  id: string;
  organization_id: string;
  recipient_user_id: string | null;
  alert_event_id: string | null;
  domain: string;
  severity: string;
  title: string;
  message: string;
  metadata: Record<string, unknown>;
  is_read: boolean;
  read_at: string | null;
  correlation_id: string | null;
  created_at: string;
}

export interface NotificationDeliveryAttempt {
  id: string;
  organization_id: string;
  notification_id: string;
  channel: string;
  target: string;
  status: string;
  attempt_number: number;
  http_status: number | null;
  response_excerpt: string | null;
  error_message: string | null;
  latency_ms: number | null;
  correlation_id: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface WebhookEndpoint {
  id: string;
  organization_id: string;
  name: string;
  url: string;
  secret_preview: string;
  subscribed_domains: string[];
  is_active: boolean;
  failure_count: number;
  last_success_at: string | null;
  last_failure_at: string | null;
  created_at: string;
}

export interface EmailDeliveryConfig {
  id: string;
  organization_id: string;
  smtp_host: string | null;
  smtp_port: number;
  smtp_username: string | null;
  use_tls: boolean;
  from_address: string;
  is_enabled: boolean;
  updated_at: string;
}

export interface WorkflowDefinition {
  id: string;
  organization_id: string;
  entity_type: string;
  name: string;
  min_amount_for_two_step: string;
  level1_permission: string;
  level2_permission: string;
  require_distinct_approvers: boolean;
  is_active: boolean;
  created_at: string;
}

export interface WorkflowStepAction {
  id: string;
  instance_id: string;
  step_level: number;
  action: string;
  from_state: string;
  to_state: string;
  actor_user_id: string | null;
  comment: string | null;
  correlation_id: string | null;
  created_at: string;
}

export interface WorkflowInstance {
  id: string;
  organization_id: string;
  definition_id: string | null;
  entity_type: string;
  entity_id: string;
  entity_reference: string;
  requested_by_user_id: string | null;
  current_state: string;
  required_levels: number;
  current_level: number;
  amount_snapshot: string;
  last_actor_user_id: string | null;
  correlation_id: string | null;
  created_at: string;
  updated_at: string;
  actions: WorkflowStepAction[];
}

export interface BackgroundJob {
  id: string;
  organization_id: string;
  job_type: string;
  idempotency_key: string | null;
  payload: Record<string, unknown>;
  status: string;
  attempt_count: number;
  max_retries: number;
  next_run_at: string;
  started_at: string | null;
  completed_at: string | null;
  lease_expires_at: string | null;
  worker_id: string | null;
  correlation_id: string | null;
  result: Record<string, unknown> | null;
  error_message: string | null;
  dlq_reason: string | null;
  created_at: string;
  updated_at: string;
  deduplicated?: boolean;
}

export interface JobQueueSummary {
  backend: string;
  queued_count: number;
  running_count: number;
  retrying_count: number;
  completed_count: number;
  dead_letter_count: number;
}

export interface WorkerProcessResult {
  worker_id: string;
  processed_count: number;
  completed_count: number;
  retrying_count: number;
  dead_letter_count: number;
  job_ids: string[];
}

export interface ScheduledReportConfig {
  id: string;
  organization_id: string;
  name: string;
  report_type: string;
  cadence: string;
  delivery_channels: string[];
  recipients: string[];
  is_active: boolean;
  next_run_at: string;
  last_run_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ScheduledReportRun {
  id: string;
  organization_id: string;
  report_config_id: string;
  report_type: string;
  status: string;
  triggered_by: string;
  correlation_id: string | null;
  row_count: number;
  summary: Record<string, unknown>;
  error_message: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface ObservabilitySummary {
  correlation_id: string | null;
  queue_backend: string;
  jobs_by_status: Record<string, number>;
  dlq_jobs_count: number;
  alert_rules_active: number;
  alert_events_24h: number;
  notifications_unread: number;
  delivery_attempts_by_status: Record<string, number>;
  avg_delivery_latency_ms: number;
  active_workflows: number;
  scheduled_reports_active: number;
  recent_report_runs_completed: number;
  recent_correlation_ids: string[];
}
