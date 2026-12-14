import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { findPortalBySlug } from "@/features/iam/portals";
import * as apiClient from "@/lib/api/client";
import { ModuleDashboard, ModuleDirectory } from "./ModuleDashboards";
import { MODULE_BY_CODE } from "./moduleRegistry";

const emergency = findPortalBySlug("emergency")!;
const emergencyModule = MODULE_BY_CODE.get("ER")!;
const doctor = findPortalBySlug("doctor")!;
const telemedicineModule = MODULE_BY_CODE.get("TEL")!;

describe("module dashboard access", () => {
  afterEach(() => vi.restoreAllMocks());

  it("uses the canonical API for the ER workspace instead of local demo rows", async () => {
    const apiRequest = vi.spyOn(apiClient, "apiRequestLive").mockResolvedValue({
      data: [],
      meta: { request_id: null, timestamp: "2026-12-14T00:00:00Z", pagination: null },
      links: null,
    });
    render(
      <ModuleDashboard
        module={emergencyModule}
        portal={emergency}
        roleCode="R-03"
        departmentId={null}
        language="en"
        grants={[]}
        effectivePermissions={[{ module_code: "FR-ER", resource_code: "visit", action: "view", scope_type: "hospital" }]}
        onNavigatePath={() => {}}
      />,
    );
    expect(await screen.findByRole("heading", { name: "Emergency visits" })).toBeInTheDocument();
    expect(apiRequest).toHaveBeenCalledWith("/emergency/visits/?page_size=50");
    expect(screen.getByText(/does not replace them with demo rows/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Submit to live API" })).not.toBeInTheDocument();
  });

  it("submits an ER visit through the live API only when its effective create permission exists", async () => {
    const apiRequest = vi.spyOn(apiClient, "apiRequestLive").mockResolvedValue({
      data: { visit_number: "ER-DEMO-001" },
      meta: { request_id: null, timestamp: "2026-12-14T00:00:00Z", pagination: null },
      links: null,
    });
    render(
      <ModuleDashboard
        module={emergencyModule}
        portal={emergency}
        roleCode="R-03"
        departmentId={null}
        language="en"
        grants={[]}
        effectivePermissions={[
          { module_code: "FR-ER", resource_code: "visit", action: "view", scope_type: "hospital" },
          { module_code: "FR-ER", resource_code: "visit", action: "create", scope_type: "hospital" },
        ]}
        onNavigatePath={() => {}}
      />,
    );
    fireEvent.change(screen.getByLabelText(/Patient ID/), { target: { value: "patient-uuid" } });
    fireEvent.change(screen.getByLabelText(/Presenting complaint/), { target: { value: "Chest discomfort" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit to live API" }));
    await screen.findByText("Saved successfully (ER-DEMO-001).");
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith("/emergency/visits/", {
      method: "POST",
      body: JSON.stringify({ patient_id: "patient-uuid", chief_complaint: "Chest discomfort" }),
    }));
  });

  it("requires a backend booking approval grant and confirmation before approving telemedicine", async () => {
    const apiRequest = vi.spyOn(apiClient, "apiRequestLive").mockResolvedValue({
      data: [{ id: "consultation-uuid", consultation_number: "TEL-001" }],
      meta: { request_id: null, timestamp: "2026-12-14T00:00:00Z", pagination: null },
      links: null,
    });
    render(
      <ModuleDashboard
        module={telemedicineModule}
        portal={doctor}
        roleCode="R-03"
        departmentId={null}
        language="en"
        grants={[]}
        effectivePermissions={[
          { module_code: "FR-TEL", resource_code: "session", action: "view", scope_type: "hospital" },
          { module_code: "FR-TEL", resource_code: "booking", action: "approve", scope_type: "hospital" },
        ]}
        onNavigatePath={() => {}}
      />,
    );
    expect(await screen.findByRole("heading", { name: "Sessions" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Approve booking" }));
    expect(screen.getByRole("group", { name: "Confirm workflow action" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Confirm Approve booking" }));
    await screen.findByText("Approve booking completed.");
    await waitFor(() => expect(apiRequest).toHaveBeenCalledWith("/telemedicine/bookings/consultation-uuid/approve/", { method: "POST" }));
  });

  it("uses effective backend view permission for module directory access", () => {
    render(
      <MemoryRouter>
        <ModuleDirectory portal={emergency} effectivePermissions={[{ module_code: "FR-ER", resource_code: "visit", action: "view", scope_type: "hospital" }]} />
      </MemoryRouter>,
    );
    expect(
      screen.getByText("Emergency & Casualty Management"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /open workspace/i }),
    ).toBeEnabled();
  });
});
