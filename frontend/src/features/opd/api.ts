import { apiRequest, type ApiSuccessEnvelope } from "@/lib/api/client";

import type {
  AdmissionType,
  CertificateType,
  OpdAdmissionRecommendationItem,
  OpdEncounterItem,
  OpdEncounterStatus,
  OpdEncounterUpdatePayload,
  OpdFollowUpPlanItem,
  OpdMedicalCertificateItem,
  OpdReferralItem,
  OpdReferralTargets,
  OpdVisitType,
  PreferredWardType,
  ReferralType,
  ReferralUrgency,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

function extractCount(res: ApiSuccessEnvelope<unknown[]>): number {
  const pag = res.meta?.pagination;
  if (pag && typeof pag.count === "number") return pag.count;
  return res.data.length;
}

export interface OpdEncounterQueryParams {
  status?: OpdEncounterStatus | "";
  visit_type?: OpdVisitType | "";
  patient_id?: string;
  date?: string;
  search?: string;
  ordering?: string;
  include_completed?: boolean;
  page?: number;
  page_size?: number;
}

function buildEncounterQuery(params: OpdEncounterQueryParams): string {
  const query = new URLSearchParams();
  if (params.status) query.set("status", params.status);
  if (params.visit_type) query.set("visit_type", params.visit_type);
  if (params.patient_id) query.set("patient_id", params.patient_id);
  if (params.date) query.set("date", params.date);
  if (params.search) query.set("search", params.search);
  if (params.ordering) query.set("ordering", params.ordering);
  if (params.include_completed) query.set("include_completed", "true");
  if (params.page) query.set("page", String(params.page));
  if (params.page_size) query.set("page_size", String(params.page_size));
  return query.toString();
}

export async function listOpdWorklistApi(
  params: OpdEncounterQueryParams = {},
): Promise<{ items: OpdEncounterItem[]; totalCount: number }> {
  const qs = buildEncounterQuery(params);
  const res = await apiRequest<OpdEncounterItem[]>(
    qs ? `/opd/worklist/?${qs}` : "/opd/worklist/",
  );
  return { items: res.data, totalCount: extractCount(res) };
}

export async function listOpdEncountersApi(
  params: OpdEncounterQueryParams = {},
): Promise<{ items: OpdEncounterItem[]; totalCount: number }> {
  const qs = buildEncounterQuery(params);
  const res = await apiRequest<OpdEncounterItem[]>(
    qs ? `/opd/encounters/?${qs}` : "/opd/encounters/",
  );
  return { items: res.data, totalCount: extractCount(res) };
}

export async function getOpdEncounterDetailApi(
  encounterId: string,
): Promise<ApiSuccessEnvelope<OpdEncounterItem>> {
  return apiRequest<OpdEncounterItem>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/`,
  );
}

export async function updateOpdEncounterApi(
  encounterId: string,
  payload: OpdEncounterUpdatePayload,
): Promise<ApiSuccessEnvelope<OpdEncounterItem>> {
  return apiRequest<OpdEncounterItem>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
}

export async function startOpdEncounterApi(
  encounterId: string,
): Promise<ApiSuccessEnvelope<OpdEncounterItem>> {
  return apiRequest<OpdEncounterItem>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/start/`,
    {
      method: "POST",
      body: JSON.stringify({}),
    },
  );
}

export async function completeOpdEncounterApi(
  encounterId: string,
): Promise<ApiSuccessEnvelope<OpdEncounterItem>> {
  return apiRequest<OpdEncounterItem>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/complete/`,
    {
      method: "POST",
      body: JSON.stringify({}),
    },
  );
}

export function createOpdIdempotencyKey(action: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `opd-${action}-${crypto.randomUUID()}`;
  }
  return `opd-${action}-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

export async function downloadOpdSummaryPdfApi(encounterId: string): Promise<Blob> {
  const response = await fetch(
    `${API_BASE}/opd/encounters/${encodeURIComponent(encounterId)}/summary-pdf/?download=true`,
    { credentials: "include" },
  );
  if (!response.ok) {
    throw new Error("Unable to download consultation summary PDF.");
  }
  return response.blob();
}

export async function listOpdReferralTargetsApi(): Promise<
  ApiSuccessEnvelope<OpdReferralTargets>
> {
  return apiRequest<OpdReferralTargets>("/opd/referral-targets/");
}

export async function listEncounterReferralsApi(
  encounterId: string,
): Promise<ApiSuccessEnvelope<OpdReferralItem[]>> {
  return apiRequest<OpdReferralItem[]>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/referrals/`,
  );
}

export async function createOpdReferralApi(
  encounterId: string,
  payload: {
    referral_type: ReferralType;
    target_department_id?: string | null;
    target_doctor_id?: string | null;
    external_specialist_name?: string;
    external_facility_name?: string;
    urgency: ReferralUrgency;
    reason: string;
    clinical_summary?: string;
  },
  idempotencyKey: string,
): Promise<ApiSuccessEnvelope<OpdReferralItem>> {
  return apiRequest<OpdReferralItem>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/referrals/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function cancelOpdReferralApi(
  referralId: string,
  reason: string,
): Promise<ApiSuccessEnvelope<OpdReferralItem>> {
  return apiRequest<OpdReferralItem>(
    `/opd/referrals/${encodeURIComponent(referralId)}/cancel/`,
    {
      method: "POST",
      body: JSON.stringify({ reason }),
    },
  );
}

export async function listEncounterAdmissionRecommendationsApi(
  encounterId: string,
): Promise<ApiSuccessEnvelope<OpdAdmissionRecommendationItem[]>> {
  return apiRequest<OpdAdmissionRecommendationItem[]>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/admission-recommendation/`,
  );
}

export async function createAdmissionRecommendationApi(
  encounterId: string,
  payload: {
    recommended_department_id?: string | null;
    admission_type: AdmissionType;
    preferred_ward_type: PreferredWardType;
    provisional_diagnosis: string;
    clinical_indication: string;
    estimated_length_of_stay_days?: number | null;
    isolation_required?: boolean;
  },
  idempotencyKey: string,
): Promise<ApiSuccessEnvelope<OpdAdmissionRecommendationItem>> {
  return apiRequest<OpdAdmissionRecommendationItem>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/admission-recommendation/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function cancelAdmissionRecommendationApi(
  recommendationId: string,
  reason: string,
): Promise<ApiSuccessEnvelope<OpdAdmissionRecommendationItem>> {
  return apiRequest<OpdAdmissionRecommendationItem>(
    `/opd/admission-recommendations/${encodeURIComponent(recommendationId)}/cancel/`,
    {
      method: "POST",
      body: JSON.stringify({ reason }),
    },
  );
}

export async function listEncounterCertificatesApi(
  encounterId: string,
): Promise<ApiSuccessEnvelope<OpdMedicalCertificateItem[]>> {
  return apiRequest<OpdMedicalCertificateItem[]>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/certificates/`,
  );
}

export async function createMedicalCertificateApi(
  encounterId: string,
  payload: {
    certificate_type: CertificateType;
    valid_from: string;
    valid_to?: string | null;
    rest_days?: number | null;
    fitness_status?: string;
    clinical_remarks: string;
  },
  idempotencyKey: string,
): Promise<ApiSuccessEnvelope<OpdMedicalCertificateItem>> {
  return apiRequest<OpdMedicalCertificateItem>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/certificates/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function cancelMedicalCertificateApi(
  certificateId: string,
  reason: string,
): Promise<ApiSuccessEnvelope<OpdMedicalCertificateItem>> {
  return apiRequest<OpdMedicalCertificateItem>(
    `/opd/certificates/${encodeURIComponent(certificateId)}/cancel/`,
    {
      method: "POST",
      body: JSON.stringify({ reason }),
    },
  );
}

export async function downloadMedicalCertificatePdfApi(certificateId: string): Promise<Blob> {
  const response = await fetch(
    `${API_BASE}/opd/certificates/${encodeURIComponent(certificateId)}/pdf/?download=true`,
    { credentials: "include" },
  );
  if (!response.ok) {
    throw new Error("Unable to download medical certificate PDF.");
  }
  return response.blob();
}

export async function getOpdFollowUpPlanApi(
  encounterId: string,
): Promise<ApiSuccessEnvelope<OpdFollowUpPlanItem | null>> {
  return apiRequest<OpdFollowUpPlanItem | null>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/follow-up-plan/`,
  );
}

export async function upsertOpdFollowUpPlanApi(
  encounterId: string,
  payload: {
    follow_up_date: string;
    follow_up_department_id?: string | null;
    instructions: string;
    warning_signs?: string;
  },
): Promise<ApiSuccessEnvelope<OpdFollowUpPlanItem>> {
  return apiRequest<OpdFollowUpPlanItem>(
    `/opd/encounters/${encodeURIComponent(encounterId)}/follow-up-plan/`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    },
  );
}
