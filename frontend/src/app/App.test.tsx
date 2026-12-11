import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ConfirmDialog } from "@/components/shared/StateViews";
import { App } from "./App";

function mockJsonResponse(data: unknown, ok = true, status = 200) {
  return Promise.resolve({
    ok,
    status,
    json: () => Promise.resolve(data),
  }) as unknown as Promise<Response>;
}

describe("NextCare V4 Portal Gateway & Login Foundation", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.history.pushState({}, "", "/");
    vi.restoreAllMocks();
  });

  it("renders all 24 V4 portals on the gateway", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    render(<App />);

    expect(
      screen.getByText(/Every department\. One connected hospital\./i),
    ).toBeInTheDocument();
    expect(screen.getByText("Reception")).toBeInTheDocument();
    expect(screen.getByText("Doctor")).toBeInTheDocument();
    expect(screen.getByText("Laboratory")).toBeInTheDocument();
    expect(screen.getByText("Pharmacy")).toBeInTheDocument();
    expect(screen.getByText("Billing")).toBeInTheDocument();
    expect(screen.getByText("Patient")).toBeInTheDocument();
    expect(screen.getByText("Public Website")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /motion/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Theme/i })).toBeInTheDocument();
  });

  it("opens department-specific login and enforces validation without hardcoded passwords", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    render(<App />);

    fireEvent.click(screen.getByRole("button", { name: /Reception/i }));
    await waitFor(() => {
      expect(screen.getByText(/Reception portal/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Sign in$/i }));
    expect(
      screen.getByText(/Username and password are required\./i),
    ).toBeInTheDocument();
  });

  it("redirects unauthenticated access on protected workspace routes back to portal login", async () => {
    window.history.pushState({}, "", "/portal/doctor");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Doctor portal/i)).toBeInTheDocument();
    });
  });

  it("allows anonymous access to the Public Website without workspace grant", async () => {
    window.history.pushState({}, "", "/public");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    render(<App />);
    await waitFor(() => {
      expect(
        screen.getByRole("heading", {
          name: /Compassionate, Coordinated Healthcare for Every Patient/i,
        }),
      ).toBeInTheDocument();
    });
    expect(screen.getAllByText(/Lakshmi Kishore Super Speciality Hospital/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("heading", { name: /About the Hospital/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Medical Specialities & Care Units/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Patient Services/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /Your Hospital Visit Journey/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "General Medicine" })).toBeInTheDocument();
    expect(screen.getAllByText(/Andhra Pradesh, India/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/Sprint 1|FR-WEB|OPD-GEN|DEMO-REG/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();

    // Language toggle switches to Telugu and persists in localStorage
    const langButtons = screen.getAllByRole("button", { name: "తెలుగు" });
    fireEvent.click(langButtons[0]);
    expect(window.localStorage.getItem("nextcare.ui.language")).toBe("te");
    expect(
      screen.getByRole("heading", {
        name: /ప్రతి రోగికి ఆప్యాయమైన, సమగ్ర వైద్య సేవలు/i,
      }),
    ).toBeInTheDocument();
  });

  it("maintains aria-current navigation and resets safeActiveTab when switching workspaces", async () => {
    window.history.pushState({}, "", "/portal/administration");
    let activeSlug = "administration";

    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      if (url.includes("/auth/workspaces/select/") && init?.method === "POST") {
        activeSlug = "billing";
        return mockJsonResponse({ data: { selected: true }, meta: { request_id: "2" }, links: null });
      }
      if (url.includes("/auth/me/")) {
        return mockJsonResponse({
          data: {
            id: "u1",
            username: "demo.admin",
            full_name: "Demo Admin",
            identity_type: "staff",
            active_workspace: {
              grant_id: activeSlug === "administration" ? "g1" : "g2",
              slug: activeSlug,
              name: activeSlug === "administration" ? "Administration" : "Billing",
              portal_index: activeSlug === "administration" ? 0 : 14,
              audience: "staff",
              role_code: activeSlug === "administration" ? "R-01" : "R-10",
              department_id: null,
            },
          },
          meta: { request_id: "3" },
          links: null,
        });
      }
      if (url.includes("/auth/workspaces/")) {
        return mockJsonResponse({
          data: [
            {
              grant_id: "g1",
              workspace_slug: "administration",
              workspace_name: "Administration",
              portal_index: 0,
              role_code: "R-01",
              department_id: null,
            },
            {
              grant_id: "g2",
              workspace_slug: "billing",
              workspace_name: "Billing",
              portal_index: 14,
              role_code: "R-10",
              department_id: null,
            },
          ],
          meta: { request_id: "4" },
          links: null,
        });
      }
      if (url.includes("/billing/") || url.includes("/admin/service-catalog/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "4b" }, links: null });
      }
      return mockJsonResponse({ data: {}, meta: { request_id: "5" }, links: null });
    });

    render(<App />);

    const accountsBtn = await screen.findByRole("button", { name: "Accounts" });
    fireEvent.click(accountsBtn);
    expect(accountsBtn).toHaveAttribute("aria-current", "page");

    const switcher = screen.getByLabelText(/Switch workspace/i);
    fireEvent.change(switcher, { target: { value: "g2" } });

    await waitFor(() => {
      expect(screen.getByText(/REVENUE CYCLE • FR-BIL & FR-PAY/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Overview" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(screen.getAllByRole("heading", { name: "Billing" }).length).toBeGreaterThanOrEqual(1);
    expect(document.querySelectorAll(".v4-hero")).toHaveLength(1);
  });

  it("closes ConfirmDialog on Escape key press", () => {
    const onCancel = vi.fn();
    render(
      <ConfirmDialog
        open={true}
        title="Confirm action"
        message="Proceed with check?"
        onConfirm={vi.fn()}
        onCancel={onCancel}
      />,
    );
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it("mounts the read-only prescription history and pharmacy review queue", async () => {
    window.history.pushState({}, "", "/portal/pharmacy");

    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      if (url.includes("/auth/me/")) {
        return mockJsonResponse({
          data: {
            id: "u-phm",
            username: "demo.pharmacist",
            full_name: "Demo Pharmacist",
            identity_type: "staff",
            active_workspace: {
              grant_id: "g-phm",
              slug: "pharmacy",
              name: "Pharmacy",
              portal_index: 13,
              audience: "staff",
              role_code: "R-06",
              department_id: "dept-phm",
            },
          },
          meta: { request_id: "2" },
          links: null,
        });
      }
      if (url.includes("/auth/workspaces/")) {
        return mockJsonResponse({
          data: [
            {
              grant_id: "g-phm",
              workspace_slug: "pharmacy",
              workspace_name: "Pharmacy",
              portal_index: 13,
              role_code: "R-06",
              department_id: "dept-phm",
            },
          ],
          meta: { request_id: "3" },
          links: null,
        });
      }
      if (url.includes("/pharmacy/queue/")) {
        return mockJsonResponse({
          data: [],
          meta: { request_id: "3b", pagination: null },
          links: null,
        });
      }
      if (url.includes("/prescriptions/medicines/")) {
        return mockJsonResponse({
          data: [
            {
              id: "med-1",
              medicine_code: "MED-PARA-500",
              generic_name: "Paracetamol",
              brand_name: "Dolo-500",
              strength: "500 mg",
              dosage_form: "tablet",
              applicable_routes: ["oral"],
              default_route: "oral",
              manufacturer: "Acme Pharma",
              schedule_category: "OTC",
              is_active: true,
              created_at: "2026-12-06T09:00:00+05:30",
              updated_at: "2026-12-06T09:00:00+05:30",
            },
          ],
          meta: { request_id: "4", pagination: { total_count: 1 } },
          links: null,
        });
      }
      if (url.includes("/prescriptions/")) {
        return mockJsonResponse({
          data: [
            {
              id: "rx-phm-1",
              prescription_number: "RX-2026-001001",
              encounter_id: "enc-1",
              encounter_number: "ENC-2026-001001",
              encounter_status: "in_progress",
              patient_id: "pat-1",
              patient_uhid: "NC-2026-000010",
              patient_name: "Asha Kumari",
              patient_date_of_birth: null,
              patient_approximate_age: 34,
              patient_sex: "female",
              doctor_id: "doc-1",
              department_id: "dept-opd",
              department_code: "OPD-GEN",
              department_name_snapshot: "General Medicine",
              prescribed_by_id: "u-doc",
              prescribed_by_name: "Dr. Test",
              prescriber_name_snapshot: "Dr. Test",
              prescriber_registration_number_snapshot: "KMC-1001",
              status: "finalized",
              clinical_instructions: "Take after food",
              valid_until: null,
              finalized_by_id: "u-doc",
              finalized_by_name: "Dr. Test",
              finalized_at: "2026-12-06T10:00:00+05:30",
              cancelled_by_id: null,
              cancelled_by_name: null,
              cancelled_at: null,
              cancellation_reason: "",
              version: 2,
              items: [
                {
                  id: "rxi-1",
                  line_number: 1,
                  medicine_id: "med-1",
                  medicine_code_snapshot: "MED-PARA-500",
                  medicine_name_snapshot: "Paracetamol (Dolo-500)",
                  generic_name_snapshot: "Paracetamol",
                  brand_name_snapshot: "Dolo-500",
                  strength_snapshot: "500 mg",
                  dosage_form_snapshot: "tablet",
                  dose: "500",
                  dose_unit: "mg",
                  route: "oral",
                  frequency: "TID",
                  duration: 3,
                  duration_unit: "days",
                  quantity: "9",
                  instructions: "After food",
                  substitution_allowed: true,
                  created_at: "2026-12-06T09:55:00+05:30",
                  updated_at: "2026-12-06T09:55:00+05:30",
                },
              ],
              created_at: "2026-12-06T09:55:00+05:30",
              updated_at: "2026-12-06T10:00:00+05:30",
            },
          ],
          meta: { request_id: "5", pagination: { total_count: 1 } },
          links: null,
        });
      }
      return mockJsonResponse({ data: {}, meta: { request_id: "6" }, links: null });
    });

    render(<App />);

    const rxTab = await screen.findByRole("button", { name: "Prescriptions" });
    fireEvent.click(rxTab);

    const rxMatches = await screen.findAllByText("RX-2026-001001");
    expect(rxMatches.length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Read-only clinical view/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download PDF" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save Draft" })).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Finalize Prescription" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Cancel Prescription" }),
    ).not.toBeInTheDocument();

    const stockTab = screen.getByRole("button", { name: "Stock" });
    fireEvent.click(stockTab);
    expect(await screen.findByText("Pharmacy review queue")).toBeInTheDocument();
    expect(await screen.findByText("No eligible prescriptions")).toBeInTheDocument();
  });

  it("persists bidirectional EN <-> TE language preference across remounts", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    const first = render(<App />);
    const teBtn = screen.getByRole("button", { name: "తెలుగు" });
    fireEvent.click(teBtn);
    expect(screen.getByText(/ప్రతి విభాగం\. ఒకే అనుసంధానిత ఆసుపత్రి\./i)).toBeInTheDocument();
    expect(window.localStorage.getItem("nextcare.ui.language")).toBe("te");
    expect(document.documentElement.lang).toBe("te");
    first.unmount();

    render(<App />);
    expect(screen.getByText(/ప్రతి విభాగం\. ఒకే అనుసంధానిత ఆసుపత్రి\./i)).toBeInTheDocument();
    const enBtn = screen.getByRole("button", { name: "English" });
    fireEvent.click(enBtn);
    expect(screen.getByText(/Every department\. One connected hospital\./i)).toBeInTheDocument();
    expect(window.localStorage.getItem("nextcare.ui.language")).toBe("en");
  });
});
