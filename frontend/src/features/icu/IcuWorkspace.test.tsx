import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { IcuWorkspace } from "./IcuWorkspace";

function envelope(data: unknown, status = 200) {
  return Promise.resolve(Response.json({ data, meta: {}, links: null }, { status }));
}

describe("IcuWorkspace", () => {
  afterEach(() => vi.restoreAllMocks());

  it("loads live ICU data and persists observation through the nursing sync API", async () => {
    let createdFlowsheet: Record<string, unknown> | null = null;
    const stay = {
      id: "icu-stay-1",
      stay_number: "ICU-0001",
      admission_number: "IPD-0001",
      patient_uhid: "NC-2026-000001",
      patient_name: "Demo Patient",
      department_name: "ICU",
      current_bed_code: "ICU-01",
      intensivist_name: "Dr Demo",
      acuity_level: "level_3_critical",
      status: "admitted",
      isolation_required: false,
      ventilator_dependent: false,
      primary_diagnosis: "Pneumonia",
      admitted_at: "2026-12-13T09:00:00Z",
      open_escalation_count: 0,
      latest_flowsheet: null,
    };
    const detail = {
      ...stay,
      escalations: [],
      clinical_notes: [],
      device_readings: [],
    };
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.includes("/icu/occupancy/")) return envelope({ summary: { total_beds: 4, occupied_beds: 1 } });
      if (url.includes("/icu/worklist-summary/")) return envelope({ active: 1 });
      if (url.includes("/icu/stays/icu-stay-1/flowsheets/") && method === "POST") {
        createdFlowsheet = JSON.parse(String(init?.body));
        return envelope({ id: "flow-1", ...createdFlowsheet, recorded_at: "2026-12-14T09:00:00Z" }, 201);
      }
      if (url.includes("/icu/stays/icu-stay-1/flowsheets/")) return envelope(createdFlowsheet ? [{ id: "flow-1", ...createdFlowsheet, recorded_at: "2026-12-14T09:00:00Z" }] : []);
      if (url.includes("/icu/stays/icu-stay-1/")) return envelope(detail);
      if (url.includes("/icu/stays/")) return envelope([stay]);
      throw new Error(`Unexpected API request: ${method} ${url}`);
    });

    render(<IcuWorkspace />);
    expect(await screen.findByText("Demo Patient")).toBeInTheDocument();
    expect(screen.getByText("total beds")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open" }));
    expect(await screen.findByText("Record ICU observation")).toBeInTheDocument();

    for (const [label, value] of [
      ["Temperature °C", "37.1"],
      ["Heart rate / min", "88"],
      ["Respiratory rate / min", "18"],
      ["Systolic BP mmHg", "120"],
      ["Diastolic BP mmHg", "80"],
      ["SpO₂ %", "97"],
    ]) {
      fireEvent.change(screen.getByLabelText(label), { target: { value } });
    }
    fireEvent.change(screen.getByLabelText("Nursing observations"), { target: { value: "Stable on room air." } });
    fireEvent.click(screen.getByRole("button", { name: "Save observation" }));

    await waitFor(() => expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining("/icu/stays/icu-stay-1/flowsheets/"),
      expect.objectContaining({ method: "POST" }),
    ));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("nursing handoff"));
    expect(createdFlowsheet).toMatchObject({ heart_rate_bpm: 88, spo2_percent: 97, sync_to_nursing: true });
  });
});
