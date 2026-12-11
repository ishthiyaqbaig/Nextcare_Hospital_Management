export interface AmbulanceDashboardSummary {
  total_ambulances: number;
  available_ambulances: number;
  on_duty_ambulances: number;
  dispatched_ambulances: number;
  on_trip_ambulances: number;
  under_maintenance_ambulances: number;
  unavailable_ambulances: number;
  pending_requests: number;
  active_requests: number;
  completed_trips: number;
  cancelled_trips: number;
  available_drivers: number;
  total_distance_km: number;
  total_fuel_liters: string;
  total_operational_expense: string;
  total_maintenance_cost: string;
  avg_response_minutes: number | null;
  expiring_documents_count: number;
  expiring_licences_count: number;
}

export interface AmbulanceCategory {
  id: string;
  code: string;
  name: string;
  description: string;
  requires_paramedic: boolean;
  min_staff_count: number;
  is_active: boolean;
}

export interface AmbulanceVehicle {
  id: string;
  ambulance_code: string;
  registration_number: string;
  asset: string | null;
  asset_code: string;
  category: string;
  category_name: string;
  make: string;
  model_name: string;
  vehicle_type: string;
  manufacturing_year: number | null;
  capacity: number;
  status: string;
  last_known_location: string;
  last_location_at: string | null;
  current_odometer: number;
  is_active: boolean;
  remarks: string;
}

export interface AmbulanceDriver {
  id: string;
  employee: string;
  employee_code: string;
  driver_name: string;
  phone: string;
  employment_status: string;
  licence_number: string;
  licence_category: string;
  licence_expiry_date: string;
  duty_status: string;
  assigned_ambulance: string | null;
  is_active: boolean;
}

export interface EmergencyTransportRequest {
  id: string;
  request_number: string;
  source: string;
  patient: string | null;
  patient_name: string;
  contact_person: string;
  contact_number: string;
  pickup_location: string;
  destination: string;
  emergency_description: string;
  priority: string;
  required_category: string | null;
  category_name: string;
  required_medical_support: string;
  requested_at: string;
  status: string;
  cancellation_reason: string;
}

export interface AmbulanceTrip {
  id: string;
  trip_number: string;
  dispatch: string;
  dispatch_number: string;
  ambulance: string;
  ambulance_code: string;
  driver: string;
  driver_employee_code: string;
  patient: string | null;
  pickup_location: string;
  destination: string;
  status: string;
  dispatched_at: string;
  pickup_at: string | null;
  arrived_at: string | null;
  completed_at: string | null;
  start_odometer: number | null;
  end_odometer: number | null;
  distance_km: number | null;
  remarks: string;
}

export interface PatientTransportRecord {
  id: string;
  transport_number: string;
  patient: string;
  transport_reason: string;
  admission_reference: string;
  pickup_location: string;
  destination: string;
  receiving_facility: string;
  transport_at: string;
  ambulance: string | null;
  ambulance_code: string;
  handover_confirmed: boolean;
}

export interface FuelExpenseRecord {
  id: string;
  ambulance: string;
  ambulance_code: string;
  expense_type: string;
  expense_date: string;
  fuel_liters: string | null;
  amount: string;
  odometer_reading: number | null;
  remarks: string;
}

export interface AmbulanceMaintenanceLog {
  id: string;
  ambulance: string;
  ambulance_code: string;
  maintenance_type: string;
  status: string;
  service_date: string;
  next_service_date: string | null;
  provider_name: string;
  cost: string;
  downtime_hours: string;
  description: string;
  return_to_service_approved: boolean;
}

export interface AmbulanceComplianceDocument {
  id: string;
  ambulance: string;
  ambulance_code: string;
  document_type: string;
  document_number: string;
  issuing_authority: string;
  expiry_date: string;
  is_mandatory: boolean;
  status: string;
}
