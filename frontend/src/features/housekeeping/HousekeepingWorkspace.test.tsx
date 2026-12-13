import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { findPortalBySlug } from "@/features/iam/portals";
import { HousekeepingWorkspace } from "./HousekeepingWorkspace";

const facilitiesPortal = findPortalBySlug("facilities")!;

function mockFetch(url: string, init?: RequestInit) {
  const method = (init?.method || "GET").toUpperCase();

  if (url.includes("/housekeeping/overview/")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          data: {
            housekeeping: {
              total_tasks: 3,
              pending_tasks: 1,
              in_progress_tasks: 1,
              completed_tasks: 1,
              verification_pending: 0,
              overdue_tasks: 0,
              high_priority_tasks: 1,
              inspection_failures: 0,
              department_workload: [],
            },
            laundry: {
              batches_in_process: 1,
              batches_ready: 1,
              clean_linen_available: 40,
              in_laundry_stock: 15,
              damaged_linen: 2,
              total_dispatched: 20,
              total_rejected: 0,
            },
          },
          meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
          links: null,
        }),
        { status: 200 },
      ),
    );
  }

  if (url.includes("/admin/departments/")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          data: [{ id: "dept-1", code: "WARD-A", name: "General Ward A", is_clinical: true, is_active: true }],
          meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
          links: null,
        }),
        { status: 200 },
      ),
    );
  }

  if (url.includes("/housekeeping/categories/")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          data: [{ id: "cat-1", code: "DISCH", name: "Discharge Cleaning", description: "", requires_verification: true, is_active: true }],
          meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
          links: null,
        }),
        { status: 200 },
      ),
    );
  }

  if (url.includes("/housekeeping/tasks/") && method === "POST") {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          data: {
            id: "task-2",
            task_code: "HSK-2026-00002",
            category: "cat-1",
            category_name: "Discharge Cleaning",
            department: "dept-1",
            department_name: "General Ward A",
            area_type: "bed",
            location_label: "Bed 14",
            source: "manual",
            priority: "normal",
            instructions: "",
            assigned_employee: null,
            assigned_employee_name: null,
            scheduled_at: "2026-12-10T10:00:00Z",
            status: "pending",
            bed_readiness_status: "cleaning_requested",
            checklist_snapshot: [],
            completion_remarks: "",
            verification_remarks: "",
            rejection_reason: "",
          },
          meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
          links: null,
        }),
        { status: 201 },
      ),
    );
  }

  if (url.includes("/housekeeping/tasks/")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          data: [
            {
              id: "task-1",
              task_code: "HSK-2026-00001",
              category: "cat-1",
              category_name: "Discharge Cleaning",
              department: "dept-1",
              department_name: "General Ward A",
              area_type: "bed",
              location_label: "Bed 12",
              source: "discharge",
              priority: "high",
              instructions: "",
              assigned_employee: "emp-1",
              assigned_employee_name: "Raju K",
              scheduled_at: "2026-12-10T09:00:00Z",
              status: "assigned",
              bed_readiness_status: "cleaning_pending",
              checklist_snapshot: [],
              completion_remarks: "",
              verification_remarks: "",
              rejection_reason: "",
            },
          ],
          meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
          links: null,
        }),
        { status: 200 },
      ),
    );
  }

  return Promise.resolve(
    new Response(
      JSON.stringify({
        data: [],
        meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
        links: null,
      }),
      { status: 200 },
    ),
  );
}

describe("HousekeepingWorkspace (FR-HSK)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) =>
      mockFetch(String(input), init),
    );
  });

  it("renders housekeeping & laundry overview KPIs", async () => {
    render(<HousekeepingWorkspace portal={facilitiesPortal} />);
    expect(
      await screen.findByText("Housekeeping & Laundry Management (FR-HSK)"),
    ).toBeInTheDocument();
    expect(await screen.findByText("Clean Linen Stock")).toBeInTheDocument();
    expect(screen.getByText("40")).toBeInTheDocument();
  });

  it("creates a cleaning task via backend API", async () => {
    render(<HousekeepingWorkspace portal={facilitiesPortal} />);
    expect(
      await screen.findByText("Housekeeping & Laundry Management (FR-HSK)"),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Cleaning Tasks/i }));
    expect(await screen.findByText(/HSK-2026-00001 — Bed 12/)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Location"), { target: { value: "Bed 14" } });
    fireEvent.click(screen.getByRole("button", { name: /Create Task/i }));

    await waitFor(() => {
      expect(screen.getByText(/Created cleaning task HSK-2026-00002/)).toBeInTheDocument();
    });
  });
});
