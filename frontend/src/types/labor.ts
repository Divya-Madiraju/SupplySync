export interface WarehouseWorker {
  id: string;
  organization_id: string;
  warehouse_id: string;
  user_id: string | null;
  worker_code: string;
  full_name: string;
  role_specialty: string;
  hourly_capacity_units: number;
  is_active: boolean;
  created_at: string;
}

export interface WarehouseShift {
  id: string;
  organization_id: string;
  warehouse_id: string;
  shift_name: string;
  shift_date: string;
  start_hour: number;
  end_hour: number;
  planned_headcount: number;
  sla_target_minutes: number;
  status: string;
  created_at: string;
}

export interface WorkerShiftAssignment {
  id: string;
  organization_id: string;
  warehouse_id: string;
  shift_id: string;
  worker_id: string;
  warehouse_task_id: string | null;
  task_type: string;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  notes: string | null;
  created_at: string;
}

export interface WorkerProductivityIndicator {
  worker_id: string;
  worker_code: string;
  full_name: string;
  role_specialty: string;
  tasks_completed: number;
  total_units_processed: number;
  avg_completion_minutes: number;
  accuracy_pct: number;
  sla_compliance_pct: number;
  units_per_hour_indicator: number;
}

export interface WarehouseLaborAnalytics {
  total_active_workers: number;
  total_shifts: number;
  tasks_completed: number;
  avg_completion_minutes: number;
  pick_accuracy_pct: number;
  pack_accuracy_pct: number;
  shift_utilization_pct: number;
  sla_compliance_pct: number;
  methodology_note: string;
  workers: WorkerProductivityIndicator[];
}
