export interface AssetDashboardSummary {
  total_assets: number;
  operational_assets: number;
  under_maintenance_assets: number;
  quarantined_assets: number;
  disposed_assets: number;
  total_net_book_value: string;
  open_work_orders: number;
  open_breakdowns: number;
  overdue_pm_plans: number;
  overdue_calibrations: number;
  expiring_contracts_30d: number;
}

export interface AssetCategory {
  id: string;
  code: string;
  name: string;
  requires_calibration: boolean;
  default_useful_life_years: number;
  default_depreciation_method: string;
}

export interface HospitalAsset {
  id: string;
  asset_code: string;
  asset_tag_number: string;
  serial_number: string | null;
  barcode_value: string;
  qr_code_payload: string;
  name: string;
  category: string;
  category_name: string;
  manufacturer: string;
  model_number: string;
  acquisition_source: string;
  acquisition_cost: string;
  net_book_value: string;
  current_department: string | null;
  department_name: string;
  location_label: string;
  responsible_employee_name: string;
  operational_status: string;
  condition: string;
}

export interface AssetTransfer {
  id: string;
  transfer_number: string;
  asset: string;
  asset_code: string;
  asset_name: string;
  source_department_name: string;
  destination_department_name: string;
  destination_location: string;
  reason: string;
  status: string;
}

export interface MaintenancePlan {
  id: string;
  plan_code: string;
  asset: string;
  asset_code: string;
  asset_name: string;
  title: string;
  frequency: string;
  priority: string;
  next_due_date: string;
}

export interface MaintenanceWorkOrder {
  id: string;
  work_order_number: string;
  asset: string;
  asset_code: string;
  asset_name: string;
  maintenance_type: string;
  priority: string;
  description: string;
  status: string;
  planned_date: string | null;
  total_cost: string;
}

export interface BreakdownRecord {
  id: string;
  breakdown_number: string;
  asset: string;
  asset_code: string;
  asset_name: string;
  problem_description: string;
  severity: string;
  status: string;
}

export interface CalibrationRecord {
  id: string;
  calibration_number: string;
  asset: string;
  asset_code: string;
  asset_name: string;
  calibration_type: string;
  calibration_date: string;
  due_date: string;
  provider_name: string;
  result: string;
}

export interface WarrantyAmcContract {
  id: string;
  contract_number: string;
  asset: string;
  asset_code: string;
  asset_name: string;
  contract_type: string;
  provider_name: string;
  start_date: string;
  end_date: string;
  contract_value: string;
  status: string;
}

export interface AssetVerification {
  id: string;
  verification_code: string;
  audit_period: string;
  verification_date: string;
  results: Array<{
    id: string;
    asset_code: string;
    outcome: string;
    observed_location: string;
  }>;
}

export interface AssetDisposalRecord {
  id: string;
  disposal_number: string;
  asset: string;
  asset_code: string;
  asset_name: string;
  disposal_method: string;
  reason: string;
  book_value_at_disposal: string;
  status: string;
  finance_posting_reference: string;
}
