import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as opdApi from "@/features/opd/api";
import * as emrApi from "./api";
import { EncounterHistoryPanel } from "./EncounterHistoryPanel";

describe("EncounterHistoryPanel (B5 EMR)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders longitudinal EMR timeline with diagnoses, notes, and honest pending integration banners", async () => {
    vi.spyOn(emrApi, "getEmrPatientTimelineApi").mockResolvedValueOnce({
      totalCount: 1,
      page: 1,
      totalPages: 1,
      timeline: {
        patient_id: "pat-1",
        uhid: "NC-2026-001001",
        patient_name: "Kiran Rao",
        identity_status: "active",
        has_active_allergies: true,
        allergies: [
          {
            id: "alg-1",
            patient_id: "pat-1",
            encounter_id: "enc-1",
            substance: "Penicillin",
            reaction: "Urticaria",
            severity: "high",
            status: "active",
            onset_date: null,
            recorded_by_id: "doc-u1",
            recorded_by_name: "Dr. Arjun Sharma",
            verified_by_id: null,
            verified_by_name: null,
            created_at: "2026-12-06T03:00:00Z",
            updated_at: "2026-12-06T03:00:00Z",
          },
        ],
        encounters: [
          {
            id: "enc-1",
            encounter_number: "ENC-2026-000101",
            patient_id: "pat-1",
            uhid: "NC-2026-001001",
            patient_name: "Kiran Rao",
            doctor_id: "doc-1",
            doctor_name: "Dr. Arjun Sharma",
            department_id: "dept-opd",
            department_code: "OPD-GEN",
            department_name: "General Medicine",
            consultation_service_code: "CONS-OPD-GEN",
            consultation_service_name: "General Medicine OPD Consultation",
            consultation_service_snapshot_status: "captured",
            visit_type: "new",
            status: "completed",
            reason: "Fever check",
            follow_up: "Review in 5 days",
            started_at: "2026-12-06T03:05:00Z",
            completed_at: "2026-12-06T03:20:00Z",
            created_at: "2026-12-06T03:00:00Z",
            diagnoses: [
              {
                id: "dx-1",
                encounter_id: "enc-1",
                patient_id: "pat-1",
                code_system: "ICD-10",
                diagnosis_code: "J06.9",
                diagnosis_text: "Acute URI",
                diagnosis_type: "provisional",
                is_primary: true,
                status: "active",
                recorded_by_id: "doc-u1",
                recorded_by_name: "Dr. Arjun Sharma",
                recorded_at: "2026-12-06T03:10:00Z",
                created_at: "2026-12-06T03:10:00Z",
                updated_at: "2026-12-06T03:10:00Z",
              },
            ],
            clinical_notes: [
              {
                id: "note-1",
                encounter_id: "enc-1",
                patient_id: "pat-1",
                note_type: "consultation",
                note_status: "amended",
                current_version: 2,
                version: 2,
                created_by_id: "doc-u1",
                created_by_name: "Dr. Arjun Sharma",
                finalized_by_id: "doc-u1",
                finalized_by_name: "Dr. Arjun Sharma",
                finalized_at: "2026-12-06T03:15:00Z",
                latest_content: { assessment: "Improving URI" },
                versions: [],
                created_at: "2026-12-06T03:10:00Z",
                updated_at: "2026-12-06T03:18:00Z",
              },
            ],
          },
        ],
        nursing_integration: {
          integration_status: "pending_integration",
          dependency: "PR #19 pending merge.",
          items: [],
        },
        prescription_integration: {
          integration_status: "pending_integration",
          dependency: "PR #20 pending branch sync.",
          items: [],
        },
      },
    });

    render(<EncounterHistoryPanel patientId="pat-1" activeEncounterId="enc-1" language="en" />);
    expect(await screen.findByText("ENC-2026-000101")).toBeInTheDocument();
    expect(screen.getByText(/J06.9 Acute URI/i)).toBeInTheDocument();
    expect(screen.getByText(/consultation \(amended v2\)/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Pending integration/i)).toHaveLength(2);
  });

  it("falls back to canonical OPD encounter history only when EMR routes are unmounted (NOT_FOUND)", async () => {
    vi.spyOn(emrApi, "getEmrPatientTimelineApi").mockRejectedValueOnce({
      error: {
        code: "NOT_FOUND",
        message: "Not found",
        details: null,
        request_id: null,
        retryable: false,
        field_errors: null,
      },
    });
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
    expect(screen.getByText(/full structured EMR timeline feed is unavailable/i)).toBeInTheDocument();
  });

  it("surfaces real authorization failures without masking with fallback", async () => {
    vi.spyOn(emrApi, "getEmrPatientTimelineApi").mockRejectedValueOnce({
      error: {
        code: "PERMISSION_DENIED",
        message: "Assigned doctor required.",
        details: null,
        request_id: null,
        retryable: false,
        field_errors: null,
      },
    });
    render(<EncounterHistoryPanel patientId="pat-1" language="en" />);
    expect(await screen.findByText(/Assigned doctor required/i)).toBeInTheDocument();
  });
});
