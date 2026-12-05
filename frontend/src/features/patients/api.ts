import { apiRequest, type ApiSuccessEnvelope } from "@/lib/api/client";

import type {
  AdvisoryDuplicateCandidate,
  PatientDetail,
  PatientPatchPayload,
  PatientRegistrationPayload,
  PatientRegistrationResult,
  PatientSummary,
} from "./types";

export async function registerPatientApi(
  payload: PatientRegistrationPayload,
  idempotencyKey: string,
): Promise<ApiSuccessEnvelope<PatientRegistrationResult>> {
  return apiRequest<PatientRegistrationResult>("/patients/", {
    method: "POST",
    headers: {
      "Idempotency-Key": idempotencyKey,
    },
    body: JSON.stringify(payload),
  });
}

export async function listPatientsApi(params: {
  search?: string;
  identity_status?: string;
  ordering?: string;
  page?: number;
  page_size?: number;
} = {}): Promise<ApiSuccessEnvelope<PatientSummary[]>> {
  const query = new URLSearchParams();
  if (params.search?.trim()) query.set("search", params.search.trim());
  if (params.identity_status) query.set("identity_status", params.identity_status);
  if (params.ordering) query.set("ordering", params.ordering);
  if (params.page) query.set("page", String(params.page));
  if (params.page_size) query.set("page_size", String(params.page_size));
  const qs = query.toString();
  return apiRequest<PatientSummary[]>(qs ? `/patients/?${qs}` : "/patients/");
}

export async function getPatientDetailApi(
  patientId: string,
): Promise<ApiSuccessEnvelope<PatientDetail>> {
  return apiRequest<PatientDetail>(`/patients/${encodeURIComponent(patientId)}/`);
}

export async function patchPatientApi(
  patientId: string,
  payload: PatientPatchPayload,
): Promise<ApiSuccessEnvelope<PatientDetail>> {
  return apiRequest<PatientDetail>(`/patients/${encodeURIComponent(patientId)}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function getDuplicateCandidatesApi(params: {
  name?: string;
  phone?: string;
  date_of_birth?: string;
}): Promise<ApiSuccessEnvelope<AdvisoryDuplicateCandidate[]>> {
  const query = new URLSearchParams();
  if (params.name?.trim()) query.set("name", params.name.trim());
  if (params.phone?.trim()) query.set("phone", params.phone.trim());
  if (params.date_of_birth?.trim()) query.set("date_of_birth", params.date_of_birth.trim());
  const qs = query.toString();
  return apiRequest<AdvisoryDuplicateCandidate[]>(
    qs ? `/patients/duplicate-candidates/?${qs}` : "/patients/duplicate-candidates/",
  );
}

export function createIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `nc-pat-${Date.now()}-${Math.random().toString(16).slice(2, 12)}`;
}
