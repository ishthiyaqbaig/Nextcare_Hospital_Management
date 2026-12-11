import { listOpdEncountersApi } from "@/features/opd/api";
import { apiRequest, type ApiSuccessEnvelope } from "@/lib/api/client";

import type {
  AllergyStatus,
  ClinicalDiagnosisCreatePayload,
  ClinicalDiagnosisItem,
  ClinicalNoteAmendPayload,
  ClinicalNoteCreatePayload,
  ClinicalNoteItem,
  EmrPatientEncounterTimeline,
  EmrPatientTimelineResponse,
  PatientAllergyCreatePayload,
  PatientAllergyItem,
} from "./types";

function extractCount(res: ApiSuccessEnvelope<unknown>, fallback: number): number {
  const pag = res.meta?.pagination;
  if (pag && typeof pag.count === "number") return pag.count;
  return fallback;
}

export function makeEmrIdempotencyKey(prefix = "emr"): string {
  const suffix =
    typeof globalThis.crypto?.randomUUID === "function"
      ? globalThis.crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  return `${prefix}-${suffix}`;
}

export async function listPatientEncounterHistoryApi(
  patientId: string,
): Promise<EmrPatientEncounterTimeline> {
  const res = await listOpdEncountersApi({
    patient_id: patientId,
    ordering: "-created_at",
    page_size: 20,
  });
  return {
    patient_id: patientId,
    encounters: res.items,
    totalCount: res.totalCount,
  };
}

export async function getEmrPatientTimelineApi(
  patientId: string,
  params: { page?: number; page_size?: number } = {},
): Promise<{
  timeline: EmrPatientTimelineResponse;
  totalCount: number;
  page: number;
  totalPages: number;
}> {
  const qs = new URLSearchParams();
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const query = qs.toString();
  const res = await apiRequest<EmrPatientTimelineResponse>(
    `/emr/patients/${encodeURIComponent(patientId)}/timeline/${query ? `?${query}` : ""}`,
  );
  const pag = res.meta?.pagination;
  return {
    timeline: res.data,
    totalCount: extractCount(res, res.data.encounters.length),
    page: typeof pag?.page === "number" ? pag.page : 1,
    totalPages: typeof pag?.total_pages === "number" ? pag.total_pages : 1,
  };
}

export async function listPatientAllergiesApi(
  patientId: string,
  params: { status?: AllergyStatus; page?: number; page_size?: number } = {},
): Promise<{ items: PatientAllergyItem[]; totalCount: number }> {
  const qs = new URLSearchParams();
  if (params.status) qs.set("status", params.status);
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const query = qs.toString();
  const res = await apiRequest<PatientAllergyItem[]>(
    `/emr/patients/${encodeURIComponent(patientId)}/allergies/${query ? `?${query}` : ""}`,
  );
  return { items: res.data, totalCount: extractCount(res, res.data.length) };
}

export async function createPatientAllergyApi(
  patientId: string,
  payload: PatientAllergyCreatePayload,
  idempotencyKey = makeEmrIdempotencyKey("allergy"),
): Promise<ApiSuccessEnvelope<PatientAllergyItem>> {
  return apiRequest<PatientAllergyItem>(
    `/emr/patients/${encodeURIComponent(patientId)}/allergies/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function listEncounterDiagnosesApi(
  encounterId: string,
  params: { page?: number; page_size?: number } = {},
): Promise<{ items: ClinicalDiagnosisItem[]; totalCount: number }> {
  const qs = new URLSearchParams();
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const query = qs.toString();
  const res = await apiRequest<ClinicalDiagnosisItem[]>(
    `/emr/encounters/${encodeURIComponent(encounterId)}/diagnoses/${query ? `?${query}` : ""}`,
  );
  return { items: res.data, totalCount: extractCount(res, res.data.length) };
}

export async function createEncounterDiagnosisApi(
  encounterId: string,
  payload: ClinicalDiagnosisCreatePayload,
  idempotencyKey = makeEmrIdempotencyKey("diagnosis"),
): Promise<ApiSuccessEnvelope<ClinicalDiagnosisItem>> {
  return apiRequest<ClinicalDiagnosisItem>(
    `/emr/encounters/${encodeURIComponent(encounterId)}/diagnoses/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function listEncounterNotesApi(
  encounterId: string,
  params: { page?: number; page_size?: number } = {},
): Promise<{ items: ClinicalNoteItem[]; totalCount: number }> {
  const qs = new URLSearchParams();
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));
  const query = qs.toString();
  const res = await apiRequest<ClinicalNoteItem[]>(
    `/emr/encounters/${encodeURIComponent(encounterId)}/notes/${query ? `?${query}` : ""}`,
  );
  return { items: res.data, totalCount: extractCount(res, res.data.length) };
}

export async function createEncounterNoteApi(
  encounterId: string,
  payload: ClinicalNoteCreatePayload,
  idempotencyKey = makeEmrIdempotencyKey("note"),
): Promise<ApiSuccessEnvelope<ClinicalNoteItem>> {
  return apiRequest<ClinicalNoteItem>(
    `/emr/encounters/${encodeURIComponent(encounterId)}/notes/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function downloadEmrRadiologyPdf(patientId: string, reportId: string, version: number) {
  const base = import.meta.env.VITE_API_BASE_URL || "/api/v1";
  const path = `/emr/patients/${encodeURIComponent(patientId)}/radiology-reports/${encodeURIComponent(reportId)}/versions/${version}/pdf/`;
  const response = await fetch(base + path, {
    credentials: "include",
    headers: { Accept: "application/pdf, application/json" },
  });
  if (!response.ok || !response.headers.get("Content-Type")?.startsWith("application/pdf")) {
    throw new Error(String(response.status));
  }
  return response.blob();
}

export async function amendClinicalNoteApi(
  noteId: string,
  payload: ClinicalNoteAmendPayload,
  idempotencyKey = makeEmrIdempotencyKey("amend"),
): Promise<ApiSuccessEnvelope<ClinicalNoteItem>> {
  return apiRequest<ClinicalNoteItem>(
    `/emr/notes/${encodeURIComponent(noteId)}/amend/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function finalizeClinicalNoteApi(
  noteId: string,
  expectedVersion?: number | null,
  idempotencyKey = makeEmrIdempotencyKey("finalize"),
): Promise<ApiSuccessEnvelope<ClinicalNoteItem>> {
  return apiRequest<ClinicalNoteItem>(
    `/emr/notes/${encodeURIComponent(noteId)}/finalize/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(
        expectedVersion !== undefined ? { expected_version: expectedVersion } : {},
      ),
    },
  );
}

export async function downloadEmrDischargeSummaryPdf(
  encounterId: string,
  download = true,
): Promise<Blob> {
  const base = import.meta.env.VITE_API_BASE_URL || "/api/v1";
  const path = `/emr/encounters/${encodeURIComponent(encounterId)}/discharge-summary-pdf/${download ? "?download=true" : ""}`;
  const response = await fetch(base + path, {
    credentials: "include",
    headers: { Accept: "application/pdf, application/json" },
  });
  if (!response.ok || !response.headers.get("Content-Type")?.startsWith("application/pdf")) {
    throw new Error(`Unable to download discharge summary PDF (HTTP ${response.status}).`);
  }
  return response.blob();
}

export async function downloadEmrPatientClinicalRecordPdf(
  patientId: string,
  download = true,
): Promise<Blob> {
  const base = import.meta.env.VITE_API_BASE_URL || "/api/v1";
  const path = `/emr/patients/${encodeURIComponent(patientId)}/clinical-record-pdf/${download ? "?download=true" : ""}`;
  const response = await fetch(base + path, {
    credentials: "include",
    headers: { Accept: "application/pdf, application/json" },
  });
  if (!response.ok || !response.headers.get("Content-Type")?.startsWith("application/pdf")) {
    throw new Error(`Unable to download clinical record PDF (HTTP ${response.status}).`);
  }
  return response.blob();
}
