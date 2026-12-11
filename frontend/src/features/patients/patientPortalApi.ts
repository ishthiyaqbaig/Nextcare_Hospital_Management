import { apiRequest } from "@/lib/api/client";

export interface PatientPortalProfile {
  id: string;
  uhid: string;
  first_name: string | null;
  middle_name: string | null;
  last_name: string | null;
  full_name: string;
  date_of_birth: string | null;
  approximate_age: number | null;
  sex: string | null;
  blood_group: string | null;
  phone: string | null;
  email: string | null;
  preferred_language: string;
  address_line: string | null;
  village: string | null;
  mandal: string | null;
  district: string | null;
  state: string | null;
  pin_code: string | null;
  identity_status: string;
  registered_at: string;
  registered_at_ist: string;
}

export interface PatientPortalAppointment {
  id: string;
  appointment_number: string;
  appointment_date: string;
  start_at: string;
  end_at: string;
  start_at_ist: string;
  end_at_ist: string;
  visit_type: string;
  booking_source?: string;
  status: string;
  remarks?: string;
  reject_reason?: string;
  cancel_reason?: string;
  department_name: string;
  doctor_name: string;
  consultation_room_label: string;
}

export interface PatientPortalDoctorOption {
  id: string;
  display_name: string;
  department_id: string;
  department_name: string;
  specialization_name: string | null;
  consultation_duration_minutes: number;
  consultation_room_label: string | null;
}

export interface PatientPortalAvailabilitySlot {
  schedule_id: string;
  start_at: string;
  end_at: string;
  start_ist: string;
  end_ist: string;
  status: "available" | "booked" | "blocked";
  remaining_capacity: number;
}

export interface PatientPortalAvailability {
  doctor_id: string;
  doctor_name: string;
  department_id: string;
  department_name: string;
  date_ist: string;
  timezone: string;
  slots: PatientPortalAvailabilitySlot[];
}

export interface PatientPortalQueueToken {
  id: string;
  token_number: string;
  sequence_number: number;
  queue_date: string;
  department_name: string;
  doctor_name: string;
  counter_label: string;
  status: string;
  called_at: string | null;
  called_at_ist: string | null;
  started_at: string | null;
  started_at_ist: string | null;
  completed_at: string | null;
  completed_at_ist: string | null;
}

export interface PatientPortalPrescriptionItem {
  id: string;
  line_number: number;
  is_non_formulary?: boolean;
  non_formulary_reason?: string;
  medicine_name_snapshot: string;
  generic_name_snapshot: string;
  strength_snapshot: string;
  dosage_form_snapshot: string;
  dose: string;
  dose_unit: string;
  route: string;
  frequency: string;
  duration: number;
  duration_unit: string;
  instructions: string;
}

export interface PatientPortalPrescription {
  id: string;
  prescription_number: string;
  status: string;
  prescriber_name_snapshot: string;
  department_name_snapshot: string;
  clinical_instructions: string;
  valid_until: string | null;
  finalized_at: string | null;
  finalized_at_ist: string | null;
  non_formulary_review_confirmed?: boolean;
  items: PatientPortalPrescriptionItem[];
}

export interface PatientPortalLabResult {
  result_id: string;
  test_code: string;
  test_name: string;
  result_value: string;
  numeric_value: string | null;
  unit: string;
  reference_range: Record<string, unknown>;
  abnormal_flag: string;
  is_critical: boolean;
  entered_at: string;
}

export interface PatientPortalLabReport {
  id: string;
  report_number: string;
  order_number: string;
  encounter_id: string | null;
  status: string;
  released_at: string;
  release_date_ist: string | null;
  results: PatientPortalLabResult[];
}

export interface PatientPortalInvoiceItem {
  id: string;
  line_number: number;
  service_code: string;
  description: string;
  quantity: string;
  unit_price: string;
  discount_amount: string;
  tax_amount: string;
  net_amount: string;
}

export interface PatientPortalInvoice {
  id: string;
  invoice_number: string;
  invoice_type: string;
  gross_amount: string;
  discount_amount: string;
  tax_amount: string;
  net_amount: string;
  balance_due: string;
  currency: string;
  status: string;
  finalized_at: string | null;
  finalized_at_ist: string | null;
  items: PatientPortalInvoiceItem[];
}

export interface PatientPortalPayment {
  id: string;
  payment_number: string;
  receipt_number: string;
  invoice_id: string;
  invoice_number: string;
  payment_method: string;
  amount: string;
  currency: string;
  status: string;
  paid_at: string;
  paid_at_ist: string;
  notes: string;
}

export interface PatientPortalOverview {
  profile: PatientPortalProfile;
  upcoming_appointments_count: number;
  active_queue_tokens_count: number;
  finalized_prescriptions_count: number;
  finalized_invoices_count: number;
  outstanding_balance_inr: string;
  payments_count: number;
  total_paid_inr: string;
  latest_appointment: PatientPortalAppointment | null;
  active_queue_token: PatientPortalQueueToken | null;
}

export interface PatientPortalClinicalRecords {
  patient_id: string;
  uhid: string;
  has_active_allergies: boolean;
  allergies: Array<{
    id: string;
    substance: string;
    reaction: string | null;
    severity: string | null;
    status: string;
  }>;
  completed_encounters: Array<{
    id: string;
    encounter_number: string;
    department_name: string;
    doctor_name: string | null;
    visit_type: string;
    reason: string;
    follow_up: string;
    completed_at_ist: string | null;
    diagnoses: Array<{
      id: string;
      diagnosis_code: string | null;
      diagnosis_text: string;
      diagnosis_type: string;
      is_primary: boolean;
    }>;
    clinical_notes: Array<{
      id: string;
      note_type: string;
      note_status: string;
      current_version: number;
      finalized_at_ist: string | null;
      content: Record<string, unknown>;
    }>;
    follow_up_plan: {
      follow_up_date: string;
      follow_up_department_name: string | null;
      instructions: string;
      warning_signs: string;
      status: string;
    } | null;
  }>;
  follow_up_history: Array<{
    id: string;
    encounter_id: string;
    encounter_number: string;
    follow_up_date: string;
    follow_up_department_name: string | null;
    instructions: string;
    warning_signs: string;
    status: string;
  }>;
  referrals: Array<{
    id: string;
    referral_number: string;
    encounter_number: string;
    referral_type: string;
    target_department_name: string | null;
    target_doctor_name: string | null;
    external_facility_name: string;
    urgency: string;
    status: string;
  }>;
  certificates: Array<{
    id: string;
    certificate_number: string;
    encounter_number: string;
    certificate_type: string;
    valid_from: string;
    valid_to: string | null;
    status: string;
    issued_at_ist: string;
  }>;
}

export interface PaginatedResult<T> {
  items: T[];
  totalCount: number;
}

async function listPaginated<T>(path: string, page = 1): Promise<PaginatedResult<T>> {
  const res = await apiRequest<T[]>(`${path}?page=${page}&page_size=25`);
  const pagination = res.meta?.pagination as { count?: unknown } | undefined;
  const rawCount = pagination?.count;
  const totalCount =
    typeof rawCount === "number" ? rawCount : (res.data?.length ?? 0);
  return {
    items: res.data ?? [],
    totalCount,
  };
}

async function downloadProtectedPdf(relativePath: string, download = true): Promise<Blob> {
  const base = import.meta.env.VITE_API_BASE_URL || "/api/v1";
  const qs = download ? "?download=1" : "";
  const response = await fetch(`${base}${relativePath}${qs}`, {
    method: "GET",
    headers: { Accept: "application/pdf" },
    credentials: "include",
  });
  if (!response.ok) {
    const errPayload = await response.json().catch(() => ({
      error: { message: `Unable to download PDF (HTTP ${response.status}).` },
    }));
    throw errPayload;
  }
  return await response.blob();
}

export async function getPatientPortalOverview(): Promise<PatientPortalOverview> {
  const res = await apiRequest<PatientPortalOverview>("/patient/overview/");
  return res.data;
}

export async function getPatientPortalMe(): Promise<PatientPortalProfile> {
  const res = await apiRequest<PatientPortalProfile>("/patient/me/");
  return res.data;
}

export function listPatientPortalAppointments(page = 1) {
  return listPaginated<PatientPortalAppointment>("/patient/appointments/", page);
}

export function listPatientPortalDoctors(page = 1) {
  return listPaginated<PatientPortalDoctorOption>("/patient/doctors/", page);
}

export async function getPatientPortalAvailability(
  doctorId: string,
  dateIst: string,
): Promise<PatientPortalAvailability> {
  const sp = new URLSearchParams({ doctor_id: doctorId, date: dateIst });
  const res = await apiRequest<PatientPortalAvailability>(
    `/patient/availability/?${sp.toString()}`,
  );
  return res.data;
}

export async function requestPatientPortalAppointment(
  payload: {
    doctor_id: string;
    department_id?: string;
    start_at: string;
    end_at?: string;
    visit_type: "new" | "follow_up" | "urgent";
    remarks?: string;
  },
  idempotencyKey: string,
): Promise<PatientPortalAppointment> {
  const res = await apiRequest<PatientPortalAppointment>("/patient/appointments/", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function cancelPatientPortalAppointment(
  appointmentId: string,
  reason: string,
  idempotencyKey: string,
): Promise<PatientPortalAppointment> {
  const res = await apiRequest<PatientPortalAppointment>(
    `/patient/appointments/${encodeURIComponent(appointmentId)}/cancel/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify({ reason }),
    },
  );
  return res.data;
}

export function createPatientAppointmentIdempotencyKey(action: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `pat-${action}-${crypto.randomUUID()}`;
  }
  return `pat-${action}-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

export function listPatientPortalQueueStatus(page = 1) {
  return listPaginated<PatientPortalQueueToken>("/patient/queue-status/", page);
}

export function listPatientPortalPrescriptions(page = 1) {
  return listPaginated<PatientPortalPrescription>("/patient/prescriptions/", page);
}

export function listPatientPortalLabReports(page = 1) {
  return listPaginated<PatientPortalLabReport>("/patient/lab-reports/", page);
}

export function listPatientPortalInvoices(page = 1) {
  return listPaginated<PatientPortalInvoice>("/patient/invoices/", page);
}

export function listPatientPortalPayments(page = 1) {
  return listPaginated<PatientPortalPayment>("/patient/payments/", page);
}

export function downloadPatientPrescriptionPdf(prescriptionId: string, download = true) {
  return downloadProtectedPdf(`/patient/prescriptions/${prescriptionId}/pdf/`, download);
}

export function downloadPatientLabReportPdf(reportId: string, download = true) {
  return downloadProtectedPdf(`/patient/lab-reports/${reportId}/pdf/`, download);
}

export function downloadPatientInvoicePdf(invoiceId: string, download = true) {
  return downloadProtectedPdf(`/patient/invoices/${invoiceId}/pdf/`, download);
}

export function downloadPatientPaymentPdf(paymentId: string, download = true) {
  return downloadProtectedPdf(`/patient/payments/${paymentId}/pdf/`, download);
}

export async function getPatientPortalClinicalRecords(): Promise<PatientPortalClinicalRecords> {
  const res = await apiRequest<PatientPortalClinicalRecords>("/patient/clinical-records/");
  return res.data;
}

export function downloadPatientDischargeSummaryPdf(encounterId: string, download = true) {
  return downloadProtectedPdf(
    `/patient/encounters/${encodeURIComponent(encounterId)}/discharge-summary-pdf/`,
    download,
  );
}

export function downloadPatientCertificatePdf(certificateId: string, download = true) {
  return downloadProtectedPdf(
    `/patient/certificates/${encodeURIComponent(certificateId)}/pdf/`,
    download,
  );
}
