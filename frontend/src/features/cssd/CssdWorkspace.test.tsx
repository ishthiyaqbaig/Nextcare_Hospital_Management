import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { findPortalBySlug } from "@/features/iam/portals";
import { CssdWorkspace } from "./CssdWorkspace";

const facilitiesPortal = findPortalBySlug("facilities")!;

function mockFetch(url: string, init?: RequestInit) {
  const method = (init?.method || "GET").toUpperCase();

  if (url.includes("/cssd/overview/")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          data: {
            dirty_receipts: 2,
            pending_decontamination: 1,
            packaged_awaiting_cycle: 1,
            active_cycles: 1,
            batches_awaiting_release: 1,
            failed_batches: 0,
            available_sterile_packages: 5,
            issued_packages: 3,
            recalled_or_quarantined: 0,
            open_recalls: 0,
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
          data: [{ id: "dept-1", code: "OT-1", name: "Operation Theatre", is_clinical: true, is_active: true }],
          meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
          links: null,
        }),
        { status: 200 },
      ),
    );
  }

  if (url.includes("/cssd/instrument-sets/")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          data: [{ id: "set-1", set_code: "SET-GEN-01", name: "General Surgery Tray", category: "cat-1", category_name: "Surgical", default_sterilization_method: "steam" }],
          meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
          links: null,
        }),
        { status: 200 },
      ),
    );
  }

  if (url.includes("/cssd/receipts/") && method === "POST") {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          data: {
            id: "rec-1",
            receipt_code: "CREC-2026-00001",
            source_department: "dept-1",
            source_department_name: "Operation Theatre",
            source_location: "OT-1",
            instrument_set_name: "General Surgery Tray",
            received_quantity: 1,
            condition_on_receipt: "soiled",
            status: "received",
            received_at: "2026-12-10T10:00:00Z",
          },
          meta: { request_id: null, timestamp: "2026-12-10T00:00:00Z", pagination: null },
          links: null,
        }),
        { status: 201 },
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

describe("CssdWorkspace (FR-CSSD)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) =>
      mockFetch(String(input), init),
    );
  });

  it("renders CSSD dashboard KPIs", async () => {
    render(<CssdWorkspace portal={facilitiesPortal} />);
    expect(
      await screen.findByText("Central Sterile Services Department (FR-CSSD)"),
    ).toBeInTheDocument();
    expect(await screen.findByText("Available Sterile")).toBeInTheDocument();
    expect(screen.getByText("5")).toBeInTheDocument();
  });

  it("logs dirty instrument receipt via API", async () => {
    render(<CssdWorkspace portal={facilitiesPortal} />);
    expect(
      await screen.findByText("Central Sterile Services Department (FR-CSSD)"),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Receipt & Decon/i }));
    fireEvent.change(screen.getByLabelText("Source Location"), { target: { value: "OT-1" } });
    fireEvent.click(screen.getByRole("button", { name: /Log Dirty Receipt/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Dirty receipt CREC-2026-00001 logged/),
      ).toBeInTheDocument();
    });
  });
});
