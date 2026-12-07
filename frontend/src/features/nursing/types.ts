export type NursingAssessmentStatus = "draft" | "completed";

export interface NursingWorklistItem {
  encounter_id: string;
  encounter_number: string;
  encounter_status: string;
  visit_type: string;
  reason: string;
  department_id: string;
  department_code: string;
  department_name: string;
  patient_id: string;
  patient_uhid: string;
  patient_name: string;
  patient_date_of_birth: string | null;
  patient_approximate_age: number | null;
  patient_sex: string | null;
  assigned_doctor_id: string | null;
  assigned_doctor_name: string | null;
  queue_token_id: string | null;
  display_token: string | null;
  queue_status: string | null;
  priority: number | null;
  counter_label: string | null;
  latest_assessment_id: string | null;
  latest_assessment_number: string | null;
  latest_assessment_status: NursingAssessmentStatus | null;
  completed_assessment_count: number;
  has_draft: boolean;
  has_completed: boolean;
  encounter_created_at: string;
  started_at: string | null;
}

export interface NursingAssessment {
  id: string;
  assessment_number: string;
  encounter_id: string;
  encounter_number: string;
  encounter_status: string;
  patient_id: string;
  patient_uhid: string;
  patient_name: string;
  patient_date_of_birth: string | null;
  patient_approximate_age: number | null;
  patient_sex: string | null;
  department_id: string;
  department_code: string;
  department_name: string;
  assigned_doctor_id: string | null;
  assigned_doctor_name: string | null;
  recorded_by_id: string;
  recorded_by_name: string;
  completed_by_id: string | null;
  completed_by_name: string | null;
  assessment_type: string;
  status: NursingAssessmentStatus;
  temperature_c: string | null;
  pulse_bpm: number | null;
  respiratory_rate: number | null;
  systolic_bp_mmhg: number | null;
  diastolic_bp_mmhg: number | null;
  spo2_percent: string | null;
  weight_kg: string | null;
  height_cm: string | null;
  pain_score: number | null;
  observations: string;
  escalation_flag: boolean;
  escalation_note: string;
  handoff_confirmed: boolean;
  handoff_note: string;
  recorded_at: string;
  completed_at: string | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface NursingVitalPayload {
  temperature_c?: string | null;
  pulse_bpm?: number | null;
  respiratory_rate?: number | null;
  systolic_bp_mmhg?: number | null;
  diastolic_bp_mmhg?: number | null;
  spo2_percent?: string | null;
  weight_kg?: string | null;
  height_cm?: string | null;
  pain_score?: number | null;
  observations?: string;
  escalation_flag?: boolean;
  escalation_note?: string;
  handoff_note?: string;
}

export interface NursingAssessmentCreatePayload extends NursingVitalPayload {
  encounter_id: string;
  patient_id?: string;
  department_id?: string;
}

export interface NursingAssessmentUpdatePayload extends NursingVitalPayload {
  expected_version?: number;
}

export interface NursingAssessmentCompletePayload {
  handoff_confirmed: boolean;
  handoff_note?: string;
  expected_version?: number;
}
