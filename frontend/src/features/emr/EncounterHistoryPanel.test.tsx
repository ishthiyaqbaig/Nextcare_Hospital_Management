import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import * as opdApi from "@/features/opd/api";
import { EncounterHistoryPanel } from "./EncounterHistoryPanel";

describe("EncounterHistoryPanel (B5 EMR Prep)", () => {
  it("renders longitudinal encounters anchored to canonical OPD Encounter without fake clinical records", async () => {
    vi.spyOn(opdApi, "listOpdEncountersApi").mockResolvedValueOnce({
      items: [
        {
          id: "enc-1",
          encounter_number: "ENC-2026-000101",
          patient_id: "pat-1",
          uhid: "NC-2026-001001",
          patient_name: "Kiran Rao",
          appointment_id: null,
          appointment_status: null,
          appointment_start_at: null,
          origin_queue_token_id: null,
          doctor_id: "doc-1",
          doctor_name: "Dr. Arjun Sharma",
          department_id: "dept-opd",
          department_code: "OPD-GEN",
          department_name: "General Medicine",
          consultation_service_code: "CONS-OPD-GEN",
          consultation_service_name: "General Medicine OPD Consultation",
          consultation_service_snapshot_status: "captured",
          consultation_service_snapshot_at: "2026-12-06T03:00:00Z",
          visit_type: "new",
          status: "completed",
          reason: "Fever check",
          follow_up: "Review in 5 days",
          queue_token_id: null,
          queue_token_number: null,
          queue_token_status: null,
          started_at: "2026-12-06T03:05:00Z",
          completed_at: "2026-12-06T03:20:00Z",
          created_by_id: "u-rec",
          created_at: "2026-12-06T03:00:00Z",
          updated_at: "2026-12-06T03:20:00Z",
        },
      ],
      totalCount: 1,
    });

    render(<EncounterHistoryPanel patientId="pat-1" activeEncounterId="enc-1" language="en" />);
    expect(await screen.findByText("ENC-2026-000101")).toBeInTheDocument();
    expect(screen.getByText(/pending Developer A app registration/i)).toBeInTheDocument();
    expect(screen.getByText(/Review in 5 days/i)).toBeInTheDocument();
  });
});
