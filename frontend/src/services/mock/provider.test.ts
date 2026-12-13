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