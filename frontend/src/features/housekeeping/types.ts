export const HSK_INPUT_CLASS =
  "w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink";

export interface HskOverviewMetrics {
  housekeeping: {
    total_tasks: number;
    pending_tasks: number;
    in_progress_tasks: number;
    completed_tasks: number;
    verification_pending: number;
    overdue_tasks: number;
    high_priority_tasks: number;
    inspection_failures: number;
    department_workload: Array<{
      department_code: string;
      department_name: string;
      total: number;
      pending: number;
    }>;
  };
  laundry: {
    batches_in_process: number;
    batches_ready: number;
    clean_linen_available: number;
    in_laundry_stock: number;
    damaged_linen: number;
    total_dispatched: number;
    total_rejected: number;
  };
}

export interface HskCategory {
  id: string;
  code: string;
  name: string;
  description: string;
  requires_verification: boolean;
  is_active: boolean;
}

export interface HskChecklist {
  id: string;
  code: string;
  name: string;
  category: string;
  category_name: string;
  area_type: string;
}

export interface HskSchedule {
  id: string;
  title: string;
  category: string;
  category_name: string;
  department: string;
  department_name: string;
  area_type: string;
  location_label: string;
  frequency: string;
  scheduled_time: string;
  next_run_date: string;
  default_assignee_name: string | null;
  is_active: boolean;
}

export interface HskChecklistSnapshotItem {
  item_id: string;
  sequence: number;
  description: string;
  is_mandatory: boolean;
  completed: boolean;
  remarks: string;
}

export interface HskCleaningTask {
  id: string;
  task_code: string;
  category: string;
  category_name: string;
  department: string;
  department_name: string;
  area_type: string;
  location_label: string;
  source: string;
  priority: string;
  instructions: string;
  assigned_employee: string | null;
  assigned_employee_name: string | null;
  scheduled_at: string;
  status: string;
  bed_readiness_status: string;
  checklist_snapshot: HskChecklistSnapshotItem[];
  completion_remarks: string;
  verification_remarks: string;
  rejection_reason: string;
}

export interface HskIncident {
  id: string;
  incident_code: string;
  incident_category: string;
  department: string;
  department_name: string;
  location_label: string;
  priority: string;
  description: string;
  status: string;
  resolution_notes: string;
  created_at: string;
}

export interface HskLinenItem {
  id: string;
  code: string;
  name: string;
  category: string;
  unit_of_measure: string;
  total_stock: number;
  clean_stock: number;
  in_laundry_stock: number;
  damaged_stock: number;
}

export interface HskLaundryBatch {
  id: string;
  batch_code: string;
  linen_item: string;
  linen_item_name: string;
  received_quantity: number;
  clean_quantity: number;
  rejected_quantity: number;
  damaged_quantity: number;
  dispatched_quantity: number;
  status: string;
  created_at: string;
}

export interface HskLinenDistribution {
  id: string;
  distribution_code: string;
  department_name: string;
  linen_item_name: string;
  quantity: number;
  issued_at: string;
}
