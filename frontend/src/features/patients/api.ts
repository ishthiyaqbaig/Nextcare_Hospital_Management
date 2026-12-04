import { apiRequest, type ApiSuccessEnvelope } from "@/lib/api/client";

import type { PatientRegistrationPayload, PatientRegistrationResult } from "./types";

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

export function createIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `nc-pat-${Date.now()}-${Math.random().toString(16).slice(2, 12)}`;
}
