export type BedStatus =
  | "available"
  | "reserved"
  | "occupied"
  | "cleaning_required"
  | "cleaning_in_progress"
  | "isolation_blocked"
  | "out_of_service";

export type WardType =
  | "general"
  | "semi_private"
  | "private"
  | "icu"
  | "nicu_picu"
  | "maternity"
  | "emergency"
  | "isolation"
  | "day_care";

export type WardGenderPolicy = "any" | "male" | "female" | "pediatric" | "maternity";

export type RoomType =
  | "general_bay"
  | "semi_private"
  | "private_suite"
  | "icu_bay"
  | "isolation_negative"
  | "isolation_standard"
  | "observation_er";

export type BedType =
  | "standard"
  | "electric"
  | "icu_ventilator"
  | "pediatric"
  | "maternity"
  | "er_trolley";

export type AllocationSourceContext =
  | "ipd_admission"
  | "opd_recommendation"
  | "emergency"
  | "direct_transfer";

export type BedTransitionAction =
  | "request_cleaning"
  | "start_cleaning"
  | "complete_cleaning"
  | "set_isolation"
  | "clear_isolation"
  | "set_maintenance"
  | "clear_maintenance";

export interface Ward {
  id: string;
  hospital_id: string;
  department_id: string;
  department_code: string;
  department_name: string;
  code: string;
  name: string;
  ward_type: WardType;
  floor_label: string;
  gender_policy: WardGenderPolicy;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Room {
  id: string;
  hospital_id: string;
  ward_id: string;
  ward_code: string;
  ward_name: string;
  room_number: string;
  room_type: RoomType;
  floor_label: string;
  bed_capacity: number;
  is_isolation_room: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ActiveBedAllocationSummary {
  id: string;
  allocation_number: string;
  patient_id: string;
  patient_uhid: string;
  patient_name: string;
  admission_id: string | null;
  encounter_id: string | null;
  admission_recommendation_id: string | null;
  source_context: AllocationSourceContext;
  allocation_status: "reserved" | "active";
  reserved_at: string | null;
  allocated_at: string | null;
  expected_discharge_at: string | null;
  isolation_precaution: boolean;
  notes: string;
}

export interface Bed {
  id: string;
  hospital_id: string;
  ward_id: string;
  ward_code: string;
  ward_name: string;
  ward_type: WardType;
  department_id: string;
  department_name: string;
  room_id: string;
  room_number: string;
  room_type: RoomType;
  bed_code: string;
  bed_label: string;
  bed_type: BedType;
  status: BedStatus;
  is_clean: boolean;
  is_isolation_bed: boolean;
  status_reason: string;
  last_cleaned_at: string | null;
  last_cleaned_by_name: string | null;
  daily_charge_service_id: string | null;
  daily_charge_service_code: string | null;
  version: number;
  is_active: boolean;
  active_allocation: ActiveBedAllocationSummary | null;
  created_at: string;
  updated_at: string;
}

export interface BedOccupancySummary {
  total_beds: number;
  available: number;
  reserved: number;
  occupied: number;
  cleaning_required: number;
  cleaning_in_progress: number;
  isolation_blocked: number;
  out_of_service: number;
  occupancy_percent: number;
  valid_statuses: BedStatus[];
}

export interface BedOccupancyBoard {
  summary: BedOccupancySummary;
  wards: Ward[];
  rooms: Room[];
  beds: Bed[];
}

export interface BedAllocation {
  id: string;
  allocation_number: string;
  hospital_id: string;
  bed_id: string;
  bed_code: string;
  ward_name: string;
  room_number: string;
  patient_id: string;
  patient_uhid: string;
  patient_name: string;
  admission_id: string | null;
  encounter_id: string | null;
  admission_recommendation_id: string | null;
  source_context: AllocationSourceContext;
  allocation_status: "reserved" | "active" | "transferred_out" | "released" | "cancelled";
  reserved_at: string | null;
  allocated_at: string | null;
  released_at: string | null;
  expected_discharge_at: string | null;
  isolation_precaution: boolean;
  notes: string;
  release_reason: string;
  cancel_reason: string;
  allocated_by_name: string;
  released_by_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface BedTransferHistoryItem {
  id: string;
  transfer_number: string;
  patient_id: string | null;
  patient_uhid: string | null;
  patient_name: string | null;
  admission_id: string | null;
  from_allocation_id: string | null;
  to_allocation_id: string | null;
  from_bed_id: string | null;
  from_bed_code: string | null;
  to_bed_id: string | null;
  to_bed_code: string | null;
  event_type: string;
  from_status: string;
  to_status: string;
  reason: string;
  performed_by_name: string;
  occurred_at: string;
}

export interface PendingAdmissionHandoff {
  id: string;
  recommendation_number: string;
  encounter_id: string;
  patient_id: string;
  patient_uhid: string;
  patient_name: string;
  department_id: string;
  department_code: string;
  department_name: string;
  target_ward_type: string;
  urgency: string;
  clinical_reason: string;
  status: string;
  created_at: string;
}
