import { apiRequest } from "@/lib/api/client";
import { isMockMode } from "@/services/mock/provider";
import type { BloodDemoAction, BloodDemoWorkflow } from "./demoWorkflowTypes";

const DEMO_PATH = "/blood-bank/demo-workflow/";

export function isBloodBankDemoWorkflowAvailable() {
  return isMockMode;
}

export async function getBloodBankDemoWorkflow() {
  if (!isMockMode) throw new Error("This scripted scenario is available only in demo mode.");
  return (await apiRequest<BloodDemoWorkflow>(DEMO_PATH)).data;
}

export async function runBloodBankDemoAction(action: BloodDemoAction) {
  if (!isMockMode) throw new Error("This scripted scenario is available only in demo mode.");
  return (await apiRequest<BloodDemoWorkflow>(`${DEMO_PATH}actions/`, {
    method: "POST",
    body: JSON.stringify({ action }),
  })).data;
}
