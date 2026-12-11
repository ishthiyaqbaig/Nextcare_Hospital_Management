import type { OpdEncounterItem } from "@/features/opd/types";

export type AllergyStatus = "active" | "inactive" | "unverified";
export type DiagnosisType = "provisional" | "final";
export type DiagnosisStatus = "active" | "resolved" | "cancelled";
export type NoteType = "consultation" | "progress" | "discharge" | "amendment";
export type NoteStatus = "draft" | "final" | "amended" | "superseded";
export type NoteVersionApprovalStatus = "draft" | "final" | "approved";

export interface EmrPatientEncounterTimeline {
  patient_id: string;
  encounters: OpdEncounterItem[];
  totalCount: number;
}

export interface PatientAllergyItem {
  id: string;
  patient_id: string;
  encounter_id: string | null;
  substance: string;
  reaction: string | null;
  severity: string | null;
  status: AllergyStatus;
  onset_date: string | null;
  recorded_by_id: string;
  recorded_by_name: string;
  verified_by_id: string | null;
  verified_by_name: string | null;
  created_at: string;
  updated_at: string;
}

export interface PatientAllergyCreatePayload {
  encounter_id?: string | null;
  substance: string;
  reaction?: string | null;
  severity?: string | null;
  status?: AllergyStatus;
  onset_date?: string | null;
}

export interface ClinicalDiagnosisItem {
  id: string;
  encounter_id: string;
  patient_id: string;
  code_system: string | null;
  diagnosis_code: string | null;
  diagnosis_text: string;
  diagnosis_type: DiagnosisType;
  is_primary: boolean;
  status: DiagnosisStatus;
  recorded_by_id: string;
  recorded_by_name: string;
  recorded_at: string;
  created_at: string;
  updated_at: string;
}

export interface ClinicalDiagnosisCreatePayload {
  patient_id?: string | null;
  code_system?: string | null;
  diagnosis_code?: string | null;
  diagnosis_text: string;
  diagnosis_type?: DiagnosisType;
  is_primary?: boolean;
  status?: DiagnosisStatus;
}

export interface ClinicalNoteVersionItem {
  id: string;
  clinical_note_id: string;
  version_number: number;
  content: Record<string, unknown>;
  amendment_reason: string | null;
  author_id: string;
  author_name: string;
  recorded_at: string;
  supersedes_version_id: string | null;
  approval_status: NoteVersionApprovalStatus;
  created_at: string;
}

export interface ClinicalNoteItem {
  id: string;
  encounter_id: string;
  patient_id: string;
  note_type: NoteType;
  note_status: NoteStatus;
  current_version: number;
  version: number;
  created_by_id: string;
  created_by_name: string;
  finalized_by_id: string | null;
  finalized_by_name: string | null;
  finalized_at: string | null;
  latest_content: Record<string, unknown> | null;
  versions: ClinicalNoteVersionItem[];
  created_at: string;
  updated_at: string;
}

export interface ClinicalNoteCreatePayload {
  patient_id?: string | null;
  note_type?: "consultation" | "progress" | "discharge";
  note_status?: "draft" | "final";
  content: Record<string, unknown>;
}

export interface ClinicalNoteAmendPayload {
  content: Record<string, unknown>;
  amendment_reason: string;
  expected_version?: number | null;
}

export interface EmrIntegrationFeed<T = Record<string, unknown>> {
  integration_status: "integrated" | "pending_integration" | "permission_restricted";
  dependency: string | null;
  items: T[];
}

import type { NursingAssessment } from "@/features/nursing/types";
import type { PrescriptionRecord } from "@/features/prescriptions/types";

export interface EmrTimelineEncounterItem {
  id: string;
  encounter_number: string;
  patient_id: string;
  uhid: string;
  patient_name: string;
  doctor_id: string | null;
  doctor_name: string | null;
  department_id: string;
  department_code: string;
  department_name: string;
  consultation_service_code: string | null;
  consultation_service_name: string | null;
  consultation_service_snapshot_status: string;
  visit_type: string;
  status: "draft" | "in_progress" | "completed" | "cancelled";
  reason: string;
  follow_up: string;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  diagnoses: ClinicalDiagnosisItem[];
  clinical_notes: ClinicalNoteItem[];
}

export interface EmrFollowUpHistoryItem {
  id: string;
  encounter_id: string;
  encounter_number: string;
  follow_up_date: string;
  follow_up_department_name: string | null;
  instructions: string;
  warning_signs: string;
  status: string;
  updated_at: string;
}

export interface EmrReferralSummaryItem {
  id: string;
  referral_number: string;
  encounter_id: string;
  encounter_number: string;
  referral_type: string;
  target_department_name: string | null;
  target_doctor_name: string | null;
  external_specialist_name: string;
  external_facility_name: string;
  urgency: string;
  reason: string;
  status: string;
  created_at: string;
}

export interface EmrAdmissionAdviceItem {
  id: string;
  recommendation_number: string;
  encounter_id: string;
  encounter_number: string;
  recommended_department_name: string;
  admission_type: string;
  preferred_ward_type: string;
  provisional_diagnosis: string;
  status: string;
  created_at: string;
}

export interface EmrCertificateSummaryItem {
  id: string;
  certificate_number: string;
  encounter_id: string;
  encounter_number: string;
  certificate_type: string;
  valid_from: string;
  valid_to: string | null;
  status: string;
  issued_at: string;
}

export interface EmrPatientTimelineResponse {
  patient_id: string;
  uhid: string;
  patient_name: string;
  identity_status: string;
  has_active_allergies: boolean;
  allergies: PatientAllergyItem[];
  encounters: EmrTimelineEncounterItem[];
  nursing_integration: EmrIntegrationFeed<NursingAssessment>;
  prescription_integration: EmrIntegrationFeed<PrescriptionRecord>;
  radiology_integration?: EmrIntegrationFeed<EmrRadiologyReport>;
  laboratory_integration?: EmrIntegrationFeed<EmrLaboratoryReport>;
  opd_documents_integration?: EmrIntegrationFeed<Record<string, unknown>>;
  follow_up_history?: EmrFollowUpHistoryItem[];
  referrals?: EmrReferralSummaryItem[];
  admission_recommendations?: EmrAdmissionAdviceItem[];
  medical_certificates?: EmrCertificateSummaryItem[];
}

export interface EmrRadiologyReport {
  report_id: string;
  report_number: string;
  encounter_id: string;
  order_number: string;
  procedure: string;
  modality: string;
  findings: string;
  impression: string;
  recommendations: string;
  version: number;
  radiologist: string;
  released_at: string;
  completed_at: string | null;
}

export interface EmrLaboratoryResult {
  result_id: string;
  test_name: string;
  result_value: string;
  unit: string;
  reference_range: Record<string, unknown>;
  abnormal_flag: string;
  is_critical: boolean;
}

export interface EmrLaboratoryReport {
  id: string;
  report_number: string;
  order_number: string;
  encounter_id: string | null;
  status: string;
  released_at: string;
  results: EmrLaboratoryResult[];
}
