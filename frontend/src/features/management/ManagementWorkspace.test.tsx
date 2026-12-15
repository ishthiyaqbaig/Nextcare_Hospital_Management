import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import * as reportingApi from "@/features/reporting/api";
import { V4_PORTALS } from "@/features/iam/portals";
import { ManagementWorkspace } from "./ManagementWorkspace";

describe("ManagementWorkspace", () => {
  it("loads the overview from role-scoped reporting data instead of preview metrics", async () => {
    vi.restoreAllMocks();
    const request = vi.spyOn(reportingApi, "getReportingDashboard").mockResolvedValue({
      report_key: "dashboard",
      hospital_code: "LKSH",
      department_code: null,
      date_from: "2026-12-15",
      date_to: "2026-12-15",
      source_status: "partial",
      includes_patient_data: false,
      role_scope: {
        role_code: "R-02",
        workspace_slug: "management",
        scope_level: "hospital",
        aggregate_only: true,
        patient_drilldown_authorized: false,
        restricted_sections: ["financial_summary"],
        privacy_note: "Aggregate only.",
      },
      sections: {
        appointments: { source_status: "complete", appointments: { total: 7 } },
        patient_volumes: { source_status: "complete", registrations: { cumulative_active_patients: 21 } },
      },
      unavailable_dependencies: [],
    });

    render(<ManagementWorkspace portal={V4_PORTALS.find((portal) => portal.slug === "management")!} activeTab="Overview" />);

    await waitFor(() => expect(request).toHaveBeenCalled());
    expect(await screen.findByRole("heading", { name: "Hospital overview" })).toBeInTheDocument();
    expect(screen.getByText("Appointments · Total")).toBeInTheDocument();
    expect(screen.getByText("7", { exact: true })).toBeInTheDocument();
    expect(screen.queryByText("42")).not.toBeInTheDocument();
    expect(screen.getByText(/Financial Summary/)).toBeInTheDocument();
  });

  it("limits performance view to department summaries returned for the active role", async () => {
    vi.restoreAllMocks();
    const request = vi.spyOn(reportingApi, "getReportingDashboard").mockResolvedValue({
      report_key: "dashboard",
      hospital_code: "LKSH",
      department_code: null,
      date_from: "2026-12-15",
      date_to: "2026-12-15",
      source_status: "complete",
      includes_patient_data: false,
      role_scope: {
        role_code: "R-02",
        workspace_slug: "management",
        scope_level: "hospital",
        aggregate_only: true,
        patient_drilldown_authorized: false,
        restricted_sections: [],
        privacy_note: "Aggregate only.",
      },
      sections: {
        department_summaries: { source_status: "complete", departments: [{ department_name: "Cardiology", encounter_count: 3 }] },
        appointments: { source_status: "complete", appointments: { total: 7 } },
      },
      unavailable_dependencies: [],
    });

    render(<ManagementWorkspace portal={V4_PORTALS.find((portal) => portal.slug === "management")!} activeTab="Performance" />);

    await waitFor(() => expect(request).toHaveBeenCalled());
    expect(await screen.findByRole("heading", { name: "Department performance" })).toBeInTheDocument();
    expect(screen.getByText("Departments · Cardiology · Encounter Count")).toBeInTheDocument();
    expect(screen.queryByText("Appointments · Total")).not.toBeInTheDocument();
  });
});
