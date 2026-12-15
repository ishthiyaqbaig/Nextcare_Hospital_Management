import { apiRequest } from "@/lib/api/client";

export interface IcuFlowsheet {
  id: string;
  recorded_at: string;
  shift_label: string;
  temperature_c: string | null;
  heart_rate_bpm: number | null;
  respiratory_rate: number | null;
  systolic_bp_mmhg: number | null;
  diastolic_bp_mmhg: number | null;
  spo2_percent: string | null;
  nursing_observations: string;
  clinical_alert_raised: boolean;
}

export interface IcuStay {
  id: string;
  stay_number: string;
  admission_number: string;
  patient_uhid: string;
  patient_name: string;
  department_name: string;
  current_bed_code: string | null;
  intensivist_name: string;
  acuity_level: string;
  status: string;
  isolation_required: boolean;
  ventilator_dependent: boolean;
  primary_diagnosis: string;
  admitted_at: string;
  open_escalation_count: number;
  latest_flowsheet: IcuFlowsheet | null;
}

export interface IcuStayDetail extends IcuStay {
  escalations: Array<{ id: string; severity: string; status: string; reason: string; raised_at: string }>;
  clinical_notes: Array<{ id: string; note_type: string; clinical_summary: string; recorded_at: string }>;
  device_readings: Array<{ id: string; device_type: string; device_identifier: string; recorded_at: string; alarm_state: string }>;
}

export interface IcuFlowsheetInput {
  shift_label: string;
  temperature_c: number;
  heart_rate_bpm: number;
  respiratory_rate: number;
  systolic_bp_mmhg: number;
  diastolic_bp_mmhg: number;
  spo2_percent: number;
  nursing_observations: string;
  clinical_alert_raised: boolean;
  sync_to_nursing: true;
}

export async function listIcuStays(): Promise<IcuStay[]> {
  return (await apiRequest<IcuStay[]>("/icu/stays/?page_size=100")).data;
}

export async function getIcuOccupancy(): Promise<Record<string, unknown>> {
  return (await apiRequest<Record<string, unknown>>("/icu/occupancy/")).data;
}

export async function getIcuWorklistSummary(): Promise<Record<string, unknown>> {
  return (await apiRequest<Record<string, unknown>>("/icu/worklist-summary/")).data;
}

export async function getIcuStay(id: string): Promise<IcuStayDetail> {
  return (await apiRequest<IcuStayDetail>(`/icu/stays/${encodeURIComponent(id)}/`)).data;
}

export async function listIcuFlowsheets(stayId: string): Promise<IcuFlowsheet[]> {
  return (await apiRequest<IcuFlowsheet[]>(`/icu/stays/${encodeURIComponent(stayId)}/flowsheets/?page_size=50`)).data;
}

export async function createIcuFlowsheet(stayId: string, payload: IcuFlowsheetInput): Promise<IcuFlowsheet> {
  return (await apiRequest<IcuFlowsheet>(`/icu/stays/${encodeURIComponent(stayId)}/flowsheets/`, {
    method: "POST",
    body: JSON.stringify(payload),
  })).data;
}
