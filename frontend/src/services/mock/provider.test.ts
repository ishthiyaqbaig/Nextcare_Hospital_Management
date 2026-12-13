import { beforeEach, describe, expect, it } from "vitest";

import { mockApiRequest } from "./provider";

describe("mock dashboard demo logins", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it.each([
    ["bloodbank@gmail.com", "blood-bank"],
    ["insurance@gmail.com", "insurance"],
    ["patient@gmail.com", "patient"],
  ])("routes %s to its own workspace", async (identifier, expectedSlug) => {
    const result = await mockApiRequest<{ active_workspace: { slug: string } }>(
      "/auth/unified-login/",
      {
        method: "POST",
        body: JSON.stringify({ identifier, password: "Demo@123" }),
      },
    );

    expect(result.data.active_workspace.slug).toBe(expectedSlug);
  });
});

describe("mock Blood Bank approval simulation", () => {
  beforeEach(async () => {
    await mockApiRequest("/blood-bank/demo-workflow/actions/", { method: "POST", body: JSON.stringify({ action: "reset" }) });
  });

  it("enforces the sequence and updates only demo inventory through return", async () => {
    const workflowPath = "/blood-bank/demo-workflow/";
    const actionPath = "/blood-bank/demo-workflow/actions/";
    const read = () => mockApiRequest<{ next_action: string | null; unit_status: string; steps: Array<{ complete: boolean }> }>(workflowPath);
    const act = (action: string) => mockApiRequest(actionPath, { method: "POST", body: JSON.stringify({ action }) });

    await expect(act("reserve")).rejects.toMatchObject({ error: { code: "DEMO_STEP_OUT_OF_ORDER" } });
    expect((await read()).data.unit_status).toBe("available");
    for (const action of ["doctor_review", "lab_process", "lab_verify", "doctor_authorize", "reserve"]) await act(action);
    expect((await read()).data.unit_status).toBe("reserved");
    await act("issue");
    expect((await read()).data.unit_status).toBe("issued");
    await act("return");
    expect((await read()).data.unit_status).toBe("returned");
    await act("reset");
    expect((await read()).data.unit_status).toBe("available");
    expect((await read()).data.next_action).toBe("doctor_review");
  });
});
describe("mock Insurance claim lifecycle", () => {
  it("requires billing and pre-authorization approvals and preserves the fixed demo amount", async () => {
    const claimPath = "/insurance/demo/claims/insurance-demo-1002/actions/";
    const act = (action: string, outcome?: string) => mockApiRequest<{ status: string; total_amount: string; billing_review_status: string }>(claimPath, { method: "POST", body: JSON.stringify({ action, outcome }) });
    await expect(act("close")).rejects.toMatchObject({ error: { code: "INVALID_DEMO_CLAIM_TRANSITION" } });
    await expect(act("submit")).rejects.toMatchObject({ error: { code: "BILLING_REVIEW_REQUIRED" } });
    expect((await act("billing_approve")).data.billing_review_status).toBe("approved");
    await expect(act("submit")).rejects.toMatchObject({ error: { code: "PREAUTHORIZATION_REQUIRED" } });
    await mockApiRequest("/insurance/demo/authorizations/AUTH-DEMO-2042/actions/", { method: "POST", body: JSON.stringify({ outcome: "approved" }) });
    expect((await act("submit")).data.status).toBe("submitted");
    expect((await act("record_response", "correction_requested")).data.status).toBe("correction_requested");
    expect((await act("resubmit")).data.status).toBe("resubmitted");
    const approved = await act("record_response", "approved");
    expect(approved.data.status).toBe("approved");
    expect(approved.data.total_amount).toBe("6200.00");
    expect((await act("close")).data.status).toBe("closed");
  });
});

describe("mock patient portal demo access", () => {
  beforeEach(() => localStorage.clear());

  it("limits synthetic radiology records and downloads to the signed-in patient", async () => {
    await expect(mockApiRequest("/patient/radiology-reports/")).rejects.toMatchObject({ error: { code: "PATIENT_PORTAL_FORBIDDEN" } });
    await mockApiRequest("/auth/unified-login/", { method: "POST", body: JSON.stringify({ identifier: "patient@gmail.com", password: "Demo@123" }) });
    const reports = await mockApiRequest<Array<{ id: string; report_number: string }>>("/patient/radiology-reports/");
    expect(reports.data[0].report_number).toBe("RAD-DEMO-1001");
    await expect(mockApiRequest("/patient/radiology-reports/not-this-patient/pdf/")).rejects.toMatchObject({ error: { code: "PATIENT_DOCUMENT_NOT_FOUND" } });
    expect((await mockApiRequest("/patient/radiology-reports/00000000-0000-4000-8000-000000000101/pdf/")).data).toEqual({ allowed: true });
  });
});
