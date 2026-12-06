import {
  apiRequest,
  type ApiErrorEnvelope,
  type ApiSuccessEnvelope,
} from "@/lib/api/client";

import type {
  NursingAssessment,
  NursingAssessmentCompletePayload,
  NursingAssessmentCreatePayload,
  NursingAssessmentUpdatePayload,
  NursingWorklistItem,
} from "./types";

export function createNursingIdempotencyKey(prefix = "nur"): string {
  const rand =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
  return `${prefix}-${rand}`;
}

export function extractNursingApiError(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const apiErr = err as ApiErrorEnvelope;
    if (apiErr.error?.field_errors) {
      const firstField = Object.entries(apiErr.error.field_errors)[0];
      if (firstField && Array.isArray(firstField[1]) && firstField[1][0]) {
        return firstField[1][0];
      }
    }
    if (apiErr.error?.message) {
      return apiErr.error.message;
    }
  }
  return "Unable to complete Nursing request.";
}

export async function listNursingWorklistApi(
  params: {
    search?: string;
    status?: string;
    assessment_status?: string;
    date?: string;
  } = {},
): Promise<NursingWorklistItem[]> {
  const query = new URLSearchParams();
  if (params.search?.trim()) query.set("search", params.search.trim());
  if (params.status) query.set("status", params.status);
  if (params.assessment_status) {
    query.set("assessment_status", params.assessment_status);
  }
  if (params.date) query.set("date", params.date);
  const qs = query.toString();
  const res = await apiRequest<NursingWorklistItem[]>(
    qs ? `/nursing/worklist/?${qs}` : "/nursing/worklist/",
  );
  return res.data;
}

export async function listNursingAssessmentsApi(
  params: {
    encounter_id?: string;
    status?: string;
    date?: string;
    search?: string;
    page?: number;
    page_size?: number;
  } = {},
): Promise<{ items: NursingAssessment[]; totalCount: number }> {
  const query = new URLSearchParams();
  if (params.encounter_id) query.set("encounter_id", params.encounter_id);
  if (params.status) query.set("status", params.status);
  if (params.date) query.set("date", params.date);
  if (params.search?.trim()) query.set("search", params.search.trim());
  if (params.page) query.set("page", String(params.page));
  if (params.page_size) query.set("page_size", String(params.page_size));
  const qs = query.toString();
  const res: ApiSuccessEnvelope<NursingAssessment[]> = await apiRequest<
    NursingAssessment[]
  >(qs ? `/nursing/assessments/?${qs}` : "/nursing/assessments/");
  const pag = res.meta?.pagination as { count?: unknown } | null | undefined;
  const totalCount =
    pag && typeof pag.count === "number" ? pag.count : res.data.length;
  return { items: res.data, totalCount };
}

export async function getNursingAssessmentDetailApi(
  assessmentId: string,
): Promise<NursingAssessment> {
  const res = await apiRequest<NursingAssessment>(
    `/nursing/assessments/${assessmentId}/`,
  );
  return res.data;
}

export async function createNursingAssessmentApi(
  payload: NursingAssessmentCreatePayload,
  idempotencyKey: string,
): Promise<NursingAssessment> {
  const res = await apiRequest<NursingAssessment>("/nursing/assessments/", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function updateNursingAssessmentApi(
  assessmentId: string,
  payload: NursingAssessmentUpdatePayload,
  idempotencyKey: string,
): Promise<NursingAssessment> {
  const res = await apiRequest<NursingAssessment>(
    `/nursing/assessments/${assessmentId}/`,
    {
      method: "PATCH",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
  return res.data;
}

export async function completeNursingAssessmentApi(
  assessmentId: string,
  payload: NursingAssessmentCompletePayload,
  idempotencyKey: string,
): Promise<NursingAssessment> {
  const res = await apiRequest<NursingAssessment>(
    `/nursing/assessments/${assessmentId}/complete/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
  return res.data;
}
