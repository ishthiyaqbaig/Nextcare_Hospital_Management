import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as insuranceApi from "./api";
import { InsuranceWorkspace } from "./InsuranceWorkspace";
import type { InsuranceClaim } from "./types";

vi.mock("@/services/mock/provider", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/services/mock/provider")>()), isMockMode: true }));

const draft: InsuranceClaim = {
  id: "insurance-demo-test", claim_reference: "CLM-DEMO-TEST", patient_label: "Demo Patient T", insurer_name: "Demo TPA", authorization_reference: "AUTH-DEMO-T", total_amount: "6200.00", currency: "INR", submitted_at: null, status: "draft", document_references: ["DEMO-DOC-T"], services: [{ service: "Day care procedure", service_date: "2026-12-12", amount: "6200.00" }], payer_response: null, resubmission_reason: null, history: [],
};
const auths = [{ reference: "AUTH-DEMO-T", patient_label: "Demo Patient T", insurer_name: "Demo TPA", service_summary: "Day care procedure", requested_amount: "6200.00", requested_at: "2026-12-12T09:10:00+05:30", status: "pending" as const }];

describe("InsuranceWorkspace", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(insuranceApi, "listDemoClaims").mockResolvedValue([{ ...draft, history: [] }]);
    vi.spyOn(insuranceApi, "listDemoAuthorizations").mockResolvedValue(auths);
    vi.spyOn(insuranceApi, "actOnDemoClaim").mockResolvedValue({ ...draft, status: "submitted", submitted_at: "2026-12-13T09:00:00Z", history: [{ action: "Claim submitted", actor: "Demo Insurance Staff", occurred_at: "2026-12-13T09:00:00Z", detail: "Simulated event only." }] });
  });

  it("renders demo claim details and updates only after the adapter succeeds", async () => {
    render(<InsuranceWorkspace activeTab="Claims" language="en" onNavigateTab={() => {}} />);
    expect(await screen.findByText("CLM-DEMO-TEST")).toBeInTheDocument();
    expect(screen.getByText("DEMO-DOC-T")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("combobox", { name: "Actions" }), { target: { value: "submit" } });
    await waitFor(() => expect(insuranceApi.actOnDemoClaim).toHaveBeenCalledWith("insurance-demo-test", "submit", undefined));
    expect(await screen.findByText("Demo claim updated.")).toBeInTheDocument();
    expect(screen.getAllByText("Submitted").length).toBeGreaterThan(0);
    expect(screen.getAllByText("₹6,200.00").length).toBeGreaterThan(0);
  });
});
