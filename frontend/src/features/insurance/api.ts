import { apiRequest } from "@/lib/api/client";
import { isMockMode } from "@/services/mock/provider";
import type { InsuranceAuthorization, InsuranceClaim, InsuranceClaimAction, InsurancePayerOutcome } from "./types";

const BASE = "/insurance/demo/";
function assertDemoMode() {
  if (!isMockMode) throw new Error("Insurance demo workflow is available only in mock preview mode.");
}
export async function listDemoClaims(): Promise<InsuranceClaim[]> {
  assertDemoMode();
  return (await apiRequest<InsuranceClaim[]>(`${BASE}claims/`)).data;
}
export async function listDemoAuthorizations(): Promise<InsuranceAuthorization[]> {
  assertDemoMode();
  return (await apiRequest<InsuranceAuthorization[]>(`${BASE}authorizations/`)).data;
}
export async function createDemoClaim(): Promise<InsuranceClaim> {
  assertDemoMode();
  return (await apiRequest<InsuranceClaim>(`${BASE}claims/`, { method: "POST", body: JSON.stringify({}) })).data;
}
export async function actOnDemoClaim(id: string, action: InsuranceClaimAction, outcome?: InsurancePayerOutcome): Promise<InsuranceClaim> {
  assertDemoMode();
  return (await apiRequest<InsuranceClaim>(`${BASE}claims/${encodeURIComponent(id)}/actions/`, {
    method: "POST",
    body: JSON.stringify({ action, outcome }),
  })).data;
}
export async function recordDemoAuthorizationResponse(reference: string, outcome: InsurancePayerOutcome): Promise<InsuranceAuthorization> {
  assertDemoMode();
  return (await apiRequest<InsuranceAuthorization>(`${BASE}authorizations/${encodeURIComponent(reference)}/actions/`, {
    method: "POST",
    body: JSON.stringify({ outcome }),
  })).data;
}
