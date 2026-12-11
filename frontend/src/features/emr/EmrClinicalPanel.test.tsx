import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { OpdEncounterItem } from "@/features/opd/types";
import * as emrApi from "./api";
import { EmrClinicalPanel } from "./EmrClinicalPanel";
import type { ClinicalNoteItem } from "./types";

const activeEncounter: OpdEncounterItem = {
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
  status: "in_progress",
  reason: "Fever check",
  follow_up: "",
  queue_token_id: null,
  queue_token_number: null,
  queue_token_status: null,
  started_at: "2026-12-06T03:05:00Z",
  completed_at: null,
  created_by_id: "u-rec",
  created_at: "2026-12-06T03:00:00Z",
  updated_at: "2026-12-06T03:05:00Z",
};

const finalizedNote: ClinicalNoteItem = {
  id: "note-1",
  encounter_id: "enc-1",
  patient_id: "pat-1",
  note_type: "consultation",
  note_status: "final",
  current_version: 1,
  version: 1,
  created_by_id: "u-doc1",
  created_by_name: "Dr. Arjun Sharma",
  finalized_by_id: "u-doc1",
  finalized_by_name: "Dr. Arjun Sharma",
  finalized_at: "2026-12-06T03:15:00Z",
  latest_content: {
    subjective: "Fever x 2 days",
    assessment: "Viral URI",
    plan: "Rest & hydration",
  },
  versions: [
    {
      id: "ver-1",
      clinical_note_id: "note-1",
      version_number: 1,
      content: {
        subjective: "Fever x 2 days",
        assessment: "Viral URI",
        plan: "Rest & hydration",
      },
      amendment_reason: null,
      author_id: "u-doc1",
      author_name: "Dr. Arjun Sharma",
      recorded_at: "2026-12-06T03:15:00Z",
      supersedes_version_id: null,
      approval_status: "final",
      created_at: "2026-12-06T03:15:00Z",
    },
  ],
  created_at: "2026-12-06T03:10:00Z",
  updated_at: "2026-12-06T03:15:00Z",
};

describe("EmrClinicalPanel (B5 EMR)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("records allergies, diagnoses, and clinical notes on active encounter and triggers callback", async () => {
    const onUpdated = vi.fn();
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

    const allergySpy = vi.spyOn(emrApi, "createPatientAllergyApi").mockResolvedValueOnce({
      data: {
        id: "alg-1",
        patient_id: "pat-1",
        encounter_id: "enc-1",
        substance: "Penicillin",
        reaction: "Rash",
        severity: "high",
        status: "active",
        onset_date: null,
        recorded_by_id: "u-doc1",
        recorded_by_name: "Dr. Arjun Sharma",
        verified_by_id: null,
        verified_by_name: null,
        created_at: "2026-12-06T03:12:00Z",
        updated_at: "2026-12-06T03:12:00Z",
      },
      meta: { request_id: "1", timestamp: "", pagination: null },
      links: null,
    });

    const diagSpy = vi.spyOn(emrApi, "createEncounterDiagnosisApi").mockResolvedValueOnce({
      data: {
        id: "dx-1",
        encounter_id: "enc-1",
        patient_id: "pat-1",
        code_system: "ICD-10",
        diagnosis_code: "J06.9",
        diagnosis_text: "Acute URI",
        diagnosis_type: "provisional",
        is_primary: true,
        status: "active",
        recorded_by_id: "u-doc1",
        recorded_by_name: "Dr. Arjun Sharma",
        recorded_at: "2026-12-06T03:13:00Z",
        created_at: "2026-12-06T03:13:00Z",
        updated_at: "2026-12-06T03:13:00Z",
      },
      meta: { request_id: "2", timestamp: "", pagination: null },
      links: null,
    });

    const noteSpy = vi.spyOn(emrApi, "createEncounterNoteApi").mockResolvedValueOnce({
      data: finalizedNote,
      meta: { request_id: "3", timestamp: "", pagination: null },
      links: null,
    });

    render(<EmrClinicalPanel encounter={activeEncounter} onClinicalUpdated={onUpdated} />);
    expect(await screen.findByText("Clinical EMR Documentation")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Allergen \/ Substance/i), {
      target: { value: "Penicillin" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Record allergy" }));
    await waitFor(() => expect(allergySpy).toHaveBeenCalledTimes(1));

    fireEvent.change(screen.getByLabelText(/Diagnosis Description/i), {
      target: { value: "Acute URI" },
    });
    fireEvent.change(screen.getByLabelText(/Diagnosis Code/i), {
      target: { value: "J06.9" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add diagnosis" }));
    await waitFor(() => expect(diagSpy).toHaveBeenCalledTimes(1));

    fireEvent.change(screen.getByLabelText(/Assessment/i), {
      target: { value: "Viral URI" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save clinical note" }));
    await waitFor(() => expect(noteSpy).toHaveBeenCalledTimes(1));
    expect(onUpdated).toHaveBeenCalledTimes(3);
  });

  it("locks new diagnoses/notes on completed encounter while allowing controlled note amendment with mandatory reason", async () => {
    const completedEncounter: OpdEncounterItem = {
      ...activeEncounter,
      status: "completed",
      completed_at: "2026-12-06T03:20:00Z",
    };
    vi.spyOn(emrApi, "listPatientAllergiesApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    vi.spyOn(emrApi, "listEncounterDiagnosesApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    vi.spyOn(emrApi, "listEncounterNotesApi").mockResolvedValue({
      items: [finalizedNote],
      totalCount: 1,
    });
    const amendSpy = vi.spyOn(emrApi, "amendClinicalNoteApi").mockResolvedValueOnce({
      data: {
        ...finalizedNote,
        note_status: "amended",
        current_version: 2,
        version: 2,
        versions: [
          ...finalizedNote.versions,
          {
            id: "ver-2",
            clinical_note_id: "note-1",
            version_number: 2,
            content: {
              subjective: "Fever x 2 days",
              assessment: "Viral URI, afebrile on callback",
              plan: "Rest & hydration",
            },
            amendment_reason: "Phone follow-up correction",
            author_id: "u-doc1",
            author_name: "Dr. Arjun Sharma",
            recorded_at: "2026-12-06T03:25:00Z",
            supersedes_version_id: "ver-1",
            approval_status: "final",
            created_at: "2026-12-06T03:25:00Z",
          },
        ],
      },
      meta: { request_id: "4", timestamp: "", pagination: null },
      links: null,
    });

    render(<EmrClinicalPanel encounter={completedEncounter} />);
    expect(await screen.findByText(/Viral URI/i)).toBeInTheDocument();
    expect(screen.getByText(/This encounter is closed/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add diagnosis" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save clinical note" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Append amendment/i }));
    fireEvent.click(screen.getByRole("button", { name: "Submit amendment" }));
    expect(screen.getByText(/amendment reason is mandatory/i)).toBeInTheDocument();
    expect(amendSpy).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Amendment Reason/i), {
      target: { value: "Phone follow-up correction" },
    });
    fireEvent.change(screen.getByLabelText(/Assessment/i), {
      target: { value: "Viral URI, afebrile on callback" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit amendment" }));
    await waitFor(() =>
      expect(amendSpy).toHaveBeenCalledWith("note-1", {
        content: {
          subjective: "Fever x 2 days",
          assessment: "Viral URI, afebrile on callback",
          plan: "Rest & hydration",
        },
        amendment_reason: "Phone follow-up correction",
        expected_version: 1,
      }),
    );
  });

  it("shows auto-finalization hint and allows explicit finalization of draft clinical notes", async () => {
    vi.spyOn(emrApi, "listPatientAllergiesApi").mockResolvedValueOnce({
      items: [],
      totalCount: 0,
    });
    vi.spyOn(emrApi, "listEncounterDiagnosesApi").mockResolvedValueOnce({
      items: [],
      totalCount: 0,
    });
    vi.spyOn(emrApi, "listEncounterNotesApi")
      .mockResolvedValueOnce({
        items: [
          {
            ...finalizedNote,
            id: "note-draft-1",
            note_status: "draft",
            finalized_by_id: null,
            finalized_by_name: null,
            finalized_at: null,
          },
        ],
        totalCount: 1,
      })
      .mockResolvedValue({
        items: [{ ...finalizedNote, id: "note-draft-1" }],
        totalCount: 1,
      });
    vi.spyOn(emrApi, "listPatientAllergiesApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    vi.spyOn(emrApi, "listEncounterDiagnosesApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    const finSpy = vi.spyOn(emrApi, "finalizeClinicalNoteApi").mockResolvedValue({
      data: { ...finalizedNote, id: "note-draft-1", current_version: 1 },
      meta: { request_id: "fin-1", timestamp: "", pagination: null },
      links: null,
    });

    render(<EmrClinicalPanel encounter={activeEncounter} />);
    expect(
      await screen.findByText(/Draft — finalizes automatically when consultation is completed/i),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Finalize draft note" }));
    await waitFor(() => {
      expect(finSpy).toHaveBeenCalledWith("note-draft-1", 1);
    });
    expect(
      await screen.findByText(/Finalized clinical note v1 cleanly\./i),
    ).toBeInTheDocument();
  });
});
