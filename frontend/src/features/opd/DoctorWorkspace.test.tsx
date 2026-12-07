import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as emrApi from "@/features/emr/api";
import * as opdApi from "./api";
import { DoctorWorkspace } from "./DoctorWorkspace";
import type { OpdEncounterItem } from "./types";

const sampleDraftEncounter: OpdEncounterItem = {
  id: "enc-1",
  encounter_number: "ENC-2026-000101",
  patient_id: "pat-1",
  uhid: "NC-2026-001001",
  patient_name: "Kiran Rao",
  appointment_id: null,
  appointment_status: null,
  appointment_start_at: null,
  origin_queue_token_id: "tok-1",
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
  status: "draft",
  reason: "Walk-in fever check",
  follow_up: "",
  queue_token_id: "tok-1",
  queue_token_number: "Q-OPD-GEN-001",
  queue_token_status: "waiting",
  started_at: null,
  completed_at: null,
  created_by_id: "u-rec",
  created_at: "2026-12-06T03:00:00Z",
  updated_at: "2026-12-06T03:00:00Z",
};

describe("DoctorWorkspace (FR-OPD)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(opdApi, "listOpdWorklistApi").mockResolvedValue({
      items: [sampleDraftEncounter],
      totalCount: 1,
    });
    vi.spyOn(opdApi, "listOpdEncountersApi").mockResolvedValue({
      items: [sampleDraftEncounter],
      totalCount: 1,
    });
    vi.spyOn(opdApi, "getOpdEncounterDetailApi").mockResolvedValue({
      data: sampleDraftEncounter,
      meta: { request_id: "1", timestamp: "", pagination: null },
      links: null,
    });
    vi.spyOn(emrApi, "listPatientEncounterHistoryApi").mockResolvedValue({
      patient_id: "pat-1",
      encounters: [sampleDraftEncounter],
      totalCount: 1,
    });
    vi.spyOn(emrApi, "getEmrPatientTimelineApi").mockResolvedValue({
      totalCount: 1,
      page: 1,
      totalPages: 1,
      timeline: {
        patient_id: "pat-1",
        uhid: "NC-2026-001001",
        patient_name: "Kiran Rao",
        identity_status: "active",
        has_active_allergies: false,
        allergies: [],
        encounters: [
          {
            ...sampleDraftEncounter,
            diagnoses: [],
            clinical_notes: [],
          },
        ],
        nursing_integration: {
          integration_status: "pending_integration",
          dependency: "PR #19 pending.",
          items: [],
        },
        prescription_integration: {
          integration_status: "pending_integration",
          dependency: "PR #20 pending branch sync.",
          items: [],
        },
      },
    });
    vi.spyOn(emrApi, "listPatientAllergiesApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    vi.spyOn(emrApi, "listEncounterDiagnosesApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    vi.spyOn(emrApi, "listEncounterNotesApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
  });

  it("renders assigned worklist, saves notes, starts & completes consultation with confirmation, and supports Telugu", async () => {
    const patchSpy = vi.spyOn(opdApi, "updateOpdEncounterApi").mockResolvedValue({
      data: { ...sampleDraftEncounter, follow_up: "Hydration and review in 3 days" },
      meta: { request_id: "2", timestamp: "", pagination: null },
      links: null,
    });
    const startSpy = vi.spyOn(opdApi, "startOpdEncounterApi").mockResolvedValue({
      data: { ...sampleDraftEncounter, status: "in_progress", started_at: "2026-12-06T03:10:00Z" },
      meta: { request_id: "3", timestamp: "", pagination: null },
      links: null,
    });
    const completeSpy = vi.spyOn(opdApi, "completeOpdEncounterApi").mockResolvedValue({
      data: {
        ...sampleDraftEncounter,
        status: "completed",
        started_at: "2026-12-06T03:10:00Z",
        completed_at: "2026-12-06T03:20:00Z",
      },
      meta: { request_id: "4", timestamp: "", pagination: null },
      links: null,
    });

    const { rerender } = render(<DoctorWorkspace language="en" />);

    expect(await screen.findByText("Doctor OPD Consultation Workspace")).toBeInTheDocument();
    expect(await screen.findByText("Kiran Rao")).toBeInTheDocument();
    expect(screen.getByText("CONS-OPD-GEN")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Open consultation" }));
    expect(await screen.findByText(/Selected Consultation Context — ENC-2026-000101/i)).toBeInTheDocument();

    // Update operational follow-up notes via PATCH
    fireEvent.change(screen.getByLabelText(/Clinical follow-up instructions/i), {
      target: { value: "Hydration and review in 3 days" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save notes" }));
    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith("enc-1", {
        reason: "Walk-in fever check",
        follow_up: "Hydration and review in 3 days",
      });
    });

    // Start consultation -> transitions to in_progress
    fireEvent.click(screen.getByRole("button", { name: "Start consultation" }));
    await waitFor(() => {
      expect(startSpy).toHaveBeenCalledWith("enc-1");
    });

    // Complete consultation -> requires confirmation dialog
    fireEvent.click(await screen.findByRole("button", { name: "Complete consultation" }));
    expect(await screen.findByText("Complete OPD consultation?")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Confirm completion" }));
    await waitFor(() => {
      expect(completeSpy).toHaveBeenCalledWith("enc-1");
    });

    expect(await screen.findByText(/operational notes are finalized and read-only/i)).toBeInTheDocument();

    rerender(<DoctorWorkspace language="te" />);
    expect(screen.getByText(/డాక్టర్ OPD కన్సల్టేషన్ వర్క్‌స్పేస్/i)).toBeInTheDocument();
  });

  it("shows empty state cleanly when worklist returns no encounters", async () => {
    vi.spyOn(opdApi, "listOpdWorklistApi").mockResolvedValueOnce({
      items: [],
      totalCount: 0,
    });
    render(<DoctorWorkspace language="en" />);
    expect(await screen.findByText("No assigned consultations")).toBeInTheDocument();
  });
});
