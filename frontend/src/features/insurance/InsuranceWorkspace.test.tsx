import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as insuranceApi from "./api";
import { InsuranceWorkspace } from "./InsuranceWorkspace";
import type { InsuranceClaim } from "./types";

vi.mock("@/services/mock/provider", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/services/mock/provider")>()), isMockMode: true }));

const draft: InsuranceClaim = {
  id: "insurance-demo-test", claim_reference: "CLM-DEMO-TEST", patient_label: "Demo Patient T", insurer_name: "Demo TPA", authorization_reference: "AUTH-DEMO-T", billing_review_status: "pending", billing_review_note: null, billing_reviewed_at: null, total_amount: "6200.00", currency: "INR", submitted_at: null, status: "draft", document_references: ["DEMO-DOC-T"], services: [{ service: "Day care procedure", service_date: "2026-12-12", amount: "6200.00", treatment_summary: "Demo treatment details.", charge_breakdown: [{ item: "Demo service", amount: "6200.00" }] }], payer_response: null, resubmission_reason: null, history: [],
};
const auths = [{ reference: "AUTH-DEMO-T", patient_label: "Demo Patient T", insurer_name: "Demo TPA", service_summary: "Day care procedure", requested_amount: "6200.00", requested_at: "2026-12-12T09:10:00+05:30", status: "pending" as const }];

describe("InsuranceWorkspace", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(insuranceApi, "listDemoClaims").mockResolvedValue([{ ...draft, history: [] }]);
    vi.spyOn(insuranceApi, "listDemoAuthorizations").mockResolvedValue(auths);
    vi.spyOn(insuranceApi, "actOnDemoClaim").mockImplementation(async (_id, action) => action === "billing_approve"
      ? { ...draft, billing_review_status: "approved", billing_review_note: "Demo billing review cleared the service lines and total.", billing_reviewed_at: "2026-12-13T09:00:00Z" }
      : { ...draft, status: "submitted", submitted_at: "2026-12-13T09:00:00Z", history: [{ action: "Claim submitted", actor: "Demo Insurance Staff", occurred_at: "2026-12-13T09:00:00Z", detail: "Simulated event only." }] });
    vi.spyOn(insuranceApi, "recordDemoAuthorizationResponse").mockResolvedValue({ ...auths[0], status: "approved" });
  });

  it("requires billing and payer authorization before submitting a demo claim", async () => {
    render(<InsuranceWorkspace activeTab="Claims" language="en" onNavigateTab={() => {}} />);
    expect(await screen.findByText("CLM-DEMO-TEST")).toBeInTheDocument();
    expect(screen.getByText("DEMO-DOC-T")).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Submit demo claim" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Simulate billing approval" }));
    await waitFor(() => expect(insuranceApi.actOnDemoClaim).toHaveBeenCalledWith("insurance-demo-test", "billing_approve", undefined));
    fireEvent.click(screen.getByRole("button", { name: "Record payer response" }));
    await waitFor(() => expect(insuranceApi.recordDemoAuthorizationResponse).toHaveBeenCalledWith("AUTH-DEMO-T", "approved"));
    fireEvent.change(screen.getByRole("combobox", { name: "Actions" }), { target: { value: "submit" } });
    await waitFor(() => expect(insuranceApi.actOnDemoClaim).toHaveBeenCalledWith("insurance-demo-test", "submit", undefined));
    expect(await screen.findByText("Demo claim updated.")).toBeInTheDocument();
    expect(screen.getAllByText("Submitted").length).toBeGreaterThan(0);
    expect(screen.getAllByText("₹6,200.00").length).toBeGreaterThan(0);
  });
});
