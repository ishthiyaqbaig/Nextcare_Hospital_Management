import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as diagnosticsApi from "@/features/diagnostics/api";
import * as emrApi from "@/features/emr/api";
import * as nursingApi from "@/features/nursing/api";
import type { NursingAssessment } from "@/features/nursing/types";
import * as paymentUtils from "@/features/payments/paymentUtils";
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

const sampleSecondEncounter: OpdEncounterItem = {
  ...sampleDraftEncounter,
  id: "enc-2",
  encounter_number: "ENC-2026-000102",
  patient_id: "pat-2",
  uhid: "NC-2026-001002",
  patient_name: "Meena Devi",
  reason: "Routine BP review",
};

const sampleCompletedAssessment: NursingAssessment = {
  id: "nur-1",
  assessment_number: "NUR-2026-000101",
  encounter_id: "enc-1",
  encounter_number: "ENC-2026-000101",
  encounter_status: "draft",
  patient_id: "pat-1",
  patient_uhid: "NC-2026-001001",
  patient_name: "Kiran Rao",
  patient_date_of_birth: null,
  patient_approximate_age: 34,
  patient_sex: "male",
  department_id: "dept-opd",
  department_code: "OPD-GEN",
  department_name: "General Medicine",
  assigned_doctor_id: "doc-1",
  assigned_doctor_name: "Dr. Arjun Sharma",
  recorded_by_id: "u-nur",
  recorded_by_name: "Nurse Kavya Nair",
  completed_by_id: "u-nur",
  completed_by_name: "Nurse Kavya Nair",
  assessment_type: "outpatient_vitals",
  status: "completed",
  temperature_c: "38.20",
  pulse_bpm: 96,
  respiratory_rate: 20,
  systolic_bp_mmhg: 132,
  diastolic_bp_mmhg: 84,
  spo2_percent: "97.50",
  weight_kg: "68.50",
  height_cm: null,
  pain_score: null,
  observations: "Mild febrile distress, hydrated.",
  escalation_flag: true,
  escalation_note: "Elevated temperature; prioritize consultation.",
  handoff_confirmed: true,
  handoff_note: "Vitals verified at OPD desk.",
  recorded_at: "2026-12-06T03:02:00Z",
  completed_at: "2026-12-06T03:05:00Z",
  version: 2,
  created_at: "2026-12-06T03:02:00Z",
  updated_at: "2026-12-06T03:05:00Z",
};

class MockDoctorWebSocket {
  static instances: MockDoctorWebSocket[] = [];
  url: string;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  close = vi.fn();

  constructor(url: string) {
    this.url = url;
    MockDoctorWebSocket.instances.push(this);
  }
}

describe("DoctorWorkspace (FR-OPD)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    MockDoctorWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockDoctorWebSocket as unknown as typeof WebSocket);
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
    vi.spyOn(nursingApi, "listNursingAssessmentsApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    vi.spyOn(diagnosticsApi, "listLabTests").mockResolvedValue([]);
    vi.spyOn(diagnosticsApi, "listLabTestPackages").mockResolvedValue([]);
    vi.spyOn(diagnosticsApi, "listCriticalLabResults").mockResolvedValue([]);
    vi.spyOn(diagnosticsApi, "listLabReports").mockResolvedValue([]);
    vi.spyOn(opdApi, "listOpdReferralTargetsApi").mockResolvedValue({
      data: {
        departments: [
          { id: "dept-opd", code: "OPD-GEN", name: "General Medicine" },
          { id: "dept-card", code: "CARD", name: "Cardiology" },
        ],
        doctors: [
          {
            id: "doc-2",
            display_name: "Dr. Meera Nair",
            specialization_name: "Cardiology",
            department_id: "dept-card",
            department_code: "CARD",
            department_name: "Cardiology",
          },
        ],
      },
      meta: { request_id: "t1", timestamp: "", pagination: null },
      links: null,
    });
    vi.spyOn(opdApi, "listEncounterReferralsApi").mockResolvedValue({
      data: [],
      meta: { request_id: "r0", timestamp: "", pagination: null },
      links: null,
    });
    vi.spyOn(opdApi, "listEncounterAdmissionRecommendationsApi").mockResolvedValue({
      data: [],
      meta: { request_id: "a0", timestamp: "", pagination: null },
      links: null,
    });
    vi.spyOn(opdApi, "listEncounterCertificatesApi").mockResolvedValue({
      data: [],
      meta: { request_id: "c0", timestamp: "", pagination: null },
      links: null,
    });
    vi.spyOn(opdApi, "getOpdFollowUpPlanApi").mockResolvedValue({
      data: null,
      meta: { request_id: "f1", timestamp: "", pagination: null },
      links: null,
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

  it("fetches and displays completed nursing vitals, escalation, missing fields as unavailable, and Telugu labels", async () => {
    const nurSpy = vi
      .spyOn(nursingApi, "listNursingAssessmentsApi")
      .mockResolvedValue({
        items: [sampleCompletedAssessment],
        totalCount: 1,
      });

    const { rerender } = render(<DoctorWorkspace language="en" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open consultation" }));

    await waitFor(() => {
      expect(nurSpy).toHaveBeenCalledWith({ encounter_id: "enc-1" });
    });

    expect(await screen.findByText("NUR-2026-000101")).toBeInTheDocument();
    expect(screen.getByText("38.20 °C")).toBeInTheDocument();
    expect(screen.getByText("96 bpm")).toBeInTheDocument();
    expect(screen.getByText("20 /min")).toBeInTheDocument();
    expect(screen.getByText("132/84 mmHg")).toBeInTheDocument();
    expect(screen.getByText("97.50%")).toBeInTheDocument();
    expect(screen.getByText("68.50 kg")).toBeInTheDocument();
    expect(screen.getByText("Escalation Flagged")).toBeInTheDocument();
    expect(
      screen.getByText(/Elevated temperature; prioritize consultation\./i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Mild febrile distress, hydrated\./i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Vitals verified at OPD desk\./i)).toBeInTheDocument();
    expect(screen.getAllByText("Nurse Kavya Nair").length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText("Unavailable").length).toBeGreaterThanOrEqual(2);
    expect(screen.queryByText("0/10")).not.toBeInTheDocument();

    rerender(<DoctorWorkspace language="te" />);
    expect(screen.getByText("నర్సింగ్ వైటల్స్ మరియు హ్యాండోవర్")).toBeInTheDocument();
    expect(screen.getByText("వైద్య పరిశీలన అవసరం")).toBeInTheDocument();
    expect(screen.getAllByText("అందుబాటులో లేదు").length).toBeGreaterThanOrEqual(2);
  });

  it("shows honest empty state when no completed nursing handoff exists", async () => {
    render(<DoctorWorkspace language="en" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open consultation" }));

    expect(await screen.findByText("No completed nursing handoff")).toBeInTheDocument();
  });

  it("prevents stale nursing vitals from appearing when switching encounters", async () => {
    vi.spyOn(opdApi, "listOpdWorklistApi").mockResolvedValue({
      items: [sampleDraftEncounter, sampleSecondEncounter],
      totalCount: 2,
    });
    vi.spyOn(opdApi, "getOpdEncounterDetailApi").mockImplementation(
      async (encounterId: string) => ({
        data:
          encounterId === "enc-2" ? sampleSecondEncounter : sampleDraftEncounter,
        meta: { request_id: "1", timestamp: "", pagination: null },
        links: null,
      }),
    );

    let resolveEnc1!: (value: {
      items: NursingAssessment[];
      totalCount: number;
    }) => void;
    const enc1Deferred = new Promise<{
      items: NursingAssessment[];
      totalCount: number;
    }>((resolve) => {
      resolveEnc1 = resolve;
    });

    vi.spyOn(nursingApi, "listNursingAssessmentsApi").mockImplementation(
      async ({ encounter_id } = {}) => {
        if (encounter_id === "enc-1") {
          return enc1Deferred;
        }
        return { items: [], totalCount: 0 };
      },
    );

    render(<DoctorWorkspace language="en" />);
    const openButtons = await screen.findAllByRole("button", {
      name: "Open consultation",
    });
    fireEvent.click(openButtons[0]);
    fireEvent.click(openButtons[1]);

    expect(
      await screen.findByText(/Selected Consultation Context — ENC-2026-000102/i),
    ).toBeInTheDocument();
    expect(await screen.findByText("No completed nursing handoff")).toBeInTheDocument();

    await act(async () => {
      resolveEnc1({ items: [sampleCompletedAssessment], totalCount: 1 });
      await Promise.resolve();
    });

    expect(screen.queryByText("NUR-2026-000101")).not.toBeInTheDocument();
    expect(screen.queryByText("38.20 °C")).not.toBeInTheDocument();
  });

  it("refreshes active consultation vitals and EMR history on nursing.assessment.completed WebSocket event", async () => {
    const nurSpy = vi
      .spyOn(nursingApi, "listNursingAssessmentsApi")
      .mockResolvedValueOnce({ items: [], totalCount: 0 })
      .mockResolvedValueOnce({
        items: [sampleCompletedAssessment],
        totalCount: 1,
      });
    const timelineSpy = vi.spyOn(emrApi, "getEmrPatientTimelineApi");

    render(<DoctorWorkspace language="en" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open consultation" }));

    expect(await screen.findByText("No completed nursing handoff")).toBeInTheDocument();
    const initialTimelineCalls = timelineSpy.mock.calls.length;

    const doctorSocket = MockDoctorWebSocket.instances
      .filter((ws) => ws.url.includes("/workspace/doctor/"))
      .at(-1);
    expect(doctorSocket).toBeDefined();

    await act(async () => {
      doctorSocket?.onmessage?.({
        data: JSON.stringify({
          event_type: "nursing.assessment.completed",
          schema_version: 1,
          resource_type: "nursing_assessment",
          resource_id: "nur-1",
          version: 2,
        }),
      });
    });

    await waitFor(() => {
      expect(nurSpy).toHaveBeenCalledTimes(2);
      expect(timelineSpy.mock.calls.length).toBeGreaterThan(initialTimelineCalls);
    });
    expect(await screen.findByText("38.20 °C")).toBeInTheDocument();
  });

  it("downloads consultation summary PDF and saves structured follow-up plan", async () => {
    const inProgressEncounter: OpdEncounterItem = {
      ...sampleDraftEncounter,
      status: "in_progress",
      started_at: "2026-12-06T03:10:00Z",
    };
    vi.spyOn(opdApi, "listOpdWorklistApi").mockResolvedValue({
      items: [inProgressEncounter],
      totalCount: 1,
    });
    vi.spyOn(opdApi, "getOpdEncounterDetailApi").mockResolvedValue({
      data: inProgressEncounter,
      meta: { request_id: "1", timestamp: "", pagination: null },
      links: null,
    });
    const pdfBlob = new Blob(["%PDF-1.4\n"], { type: "application/pdf" });
    const summarySpy = vi
      .spyOn(opdApi, "downloadOpdSummaryPdfApi")
      .mockResolvedValue(pdfBlob);
    const downloadSpy = vi
      .spyOn(paymentUtils, "triggerBlobDownload")
      .mockImplementation(() => {});
    const fuSpy = vi.spyOn(opdApi, "upsertOpdFollowUpPlanApi").mockResolvedValue({
      data: {
        id: "fu-1",
        encounter_id: "enc-1",
        patient_id: "pat-1",
        doctor_id: "doc-1",
        department_id: "dept-opd",
        follow_up_date: "2026-12-20",
        follow_up_department_id: "dept-opd",
        follow_up_department_name: "General Medicine",
        instructions: "Review CBC and fever chart",
        warning_signs: "High fever > 102F",
        status: "scheduled",
        created_at: "2026-12-06T03:15:00Z",
        updated_at: "2026-12-06T03:15:00Z",
      },
      meta: { request_id: "fu-1", timestamp: "", pagination: null },
      links: null,
    });

    const { container } = render(<DoctorWorkspace language="en" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open consultation" }));

    expect(
      await screen.findByText("Consultation Documents & Structured Follow-Up"),
    ).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Download Consultation Summary PDF/i }),
    );
    await waitFor(() => {
      expect(summarySpy).toHaveBeenCalledWith("enc-1");
      expect(downloadSpy).toHaveBeenCalledWith(pdfBlob, "ENC-2026-000101-summary.pdf");
    });

    fireEvent.change(screen.getByLabelText(/Follow-up Date \(IST\)/i), {
      target: { value: "2026-12-20" },
    });
    fireEvent.change(container.querySelector("#opd-fu-instr")!, {
      target: { value: "Review CBC and fever chart" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save Follow-Up Plan" }));

    await waitFor(() => {
      expect(fuSpy).toHaveBeenCalledWith(
        "enc-1",
        expect.objectContaining({
          follow_up_date: "2026-12-20",
          instructions: "Review CBC and fever chart",
        }),
      );
    });
    expect(
      await screen.findByText(/Follow-up scheduled for 2026-12-20\./i),
    ).toBeInTheDocument();
  });

  it("creates and cancels referrals, recommends admission, issues certificate PDF, and supports Telugu", async () => {
    const inProgressEncounter: OpdEncounterItem = {
      ...sampleDraftEncounter,
      status: "in_progress",
      started_at: "2026-12-06T03:10:00Z",
    };
    vi.spyOn(opdApi, "listOpdWorklistApi").mockResolvedValue({
      items: [inProgressEncounter],
      totalCount: 1,
    });
    vi.spyOn(opdApi, "getOpdEncounterDetailApi").mockResolvedValue({
      data: inProgressEncounter,
      meta: { request_id: "1", timestamp: "", pagination: null },
      links: null,
    });
    const refSpy = vi.spyOn(opdApi, "createOpdReferralApi").mockResolvedValue({
      data: {
        id: "ref-1",
        referral_number: "REF-2026-000001",
        encounter_id: "enc-1",
        encounter_number: "ENC-2026-000101",
        patient_id: "pat-1",
        uhid: "NC-2026-001001",
        patient_name: "Kiran Rao",
        referring_doctor_id: "doc-1",
        referring_doctor_name: "Dr. Arjun Sharma",
        referring_department_id: "dept-opd",
        referring_department_name: "General Medicine",
        referral_type: "internal_department",
        target_department_id: "dept-card",
        target_department_name: "Cardiology",
        target_doctor_id: null,
        target_doctor_name: null,
        external_specialist_name: "",
        external_facility_name: "",
        urgency: "urgent",
        reason: "Evaluate persistent tachycardia",
        clinical_summary: "",
        status: "active",
        acknowledgement_note: "",
        acknowledged_at: null,
        cancel_reason: "",
        cancelled_at: null,
        created_at: "2026-12-06T03:15:00Z",
        updated_at: "2026-12-06T03:15:00Z",
      },
      meta: { request_id: "r1", timestamp: "", pagination: null },
      links: null,
    });
    const cancelRefSpy = vi.spyOn(opdApi, "cancelOpdReferralApi").mockResolvedValue({
      data: {
        id: "ref-1",
        referral_number: "REF-2026-000001",
        encounter_id: "enc-1",
        encounter_number: "ENC-2026-000101",
        patient_id: "pat-1",
        uhid: "NC-2026-001001",
        patient_name: "Kiran Rao",
        referring_doctor_id: "doc-1",
        referring_doctor_name: "Dr. Arjun Sharma",
        referring_department_id: "dept-opd",
        referring_department_name: "General Medicine",
        referral_type: "internal_department",
        target_department_id: "dept-card",
        target_department_name: "Cardiology",
        target_doctor_id: null,
        target_doctor_name: null,
        external_specialist_name: "",
        external_facility_name: "",
        urgency: "urgent",
        reason: "Evaluate persistent tachycardia",
        clinical_summary: "",
        status: "cancelled",
        acknowledgement_note: "",
        acknowledged_at: null,
        cancel_reason: "Entered for wrong department",
        cancelled_at: "2026-12-06T03:18:00Z",
        created_at: "2026-12-06T03:15:00Z",
        updated_at: "2026-12-06T03:18:00Z",
      },
      meta: { request_id: "r2", timestamp: "", pagination: null },
      links: null,
    });
    const admSpy = vi
      .spyOn(opdApi, "createAdmissionRecommendationApi")
      .mockResolvedValue({
        data: {
          id: "adm-1",
          recommendation_number: "ADMREC-2026-000001",
          encounter_id: "enc-1",
          encounter_number: "ENC-2026-000101",
          patient_id: "pat-1",
          uhid: "NC-2026-001001",
          patient_name: "Kiran Rao",
          recommended_by_doctor_id: "doc-1",
          recommended_by_doctor_name: "Dr. Arjun Sharma",
          originating_department_id: "dept-opd",
          originating_department_name: "General Medicine",
          recommended_department_id: "dept-opd",
          recommended_department_name: "General Medicine",
          admission_type: "urgent",
          preferred_ward_type: "general",
          provisional_diagnosis: "Acute dengue fever",
          clinical_indication: "Falling platelets and dehydration",
          estimated_length_of_stay_days: 3,
          isolation_required: false,
          status: "recommended",
          cancel_reason: "",
          cancelled_at: null,
          created_at: "2026-12-06T03:16:00Z",
          updated_at: "2026-12-06T03:16:00Z",
        },
        meta: { request_id: "a1", timestamp: "", pagination: null },
        links: null,
      });
    const certSpy = vi.spyOn(opdApi, "createMedicalCertificateApi").mockResolvedValue({
      data: {
        id: "cert-1",
        certificate_number: "CERT-2026-000001",
        encounter_id: "enc-1",
        encounter_number: "ENC-2026-000101",
        patient_id: "pat-1",
        uhid: "NC-2026-001001",
        patient_name: "Kiran Rao",
        doctor_id: "doc-1",
        department_id: "dept-opd",
        doctor_name_snapshot: "Dr. Arjun Sharma",
        doctor_registration_snapshot: "MED-001",
        department_name_snapshot: "General Medicine",
        certificate_type: "sick_leave",
        valid_from: "2026-12-06",
        valid_to: "2026-12-08",
        rest_days: 3,
        fitness_status: "",
        clinical_remarks: "Needs 3 days home rest",
        status: "issued",
        issued_at: "2026-12-06T03:17:00Z",
        cancel_reason: "",
        cancelled_at: null,
        created_at: "2026-12-06T03:17:00Z",
        updated_at: "2026-12-06T03:17:00Z",
      },
      meta: { request_id: "c1", timestamp: "", pagination: null },
      links: null,
    });
    const certPdfSpy = vi
      .spyOn(opdApi, "downloadMedicalCertificatePdfApi")
      .mockResolvedValue(new Blob(["%PDF-1.4\n"], { type: "application/pdf" }));
    vi.spyOn(paymentUtils, "triggerBlobDownload").mockImplementation(() => {});

    const { container, rerender } = render(<DoctorWorkspace language="en" />);
    fireEvent.click(await screen.findByRole("button", { name: "Open consultation" }));

    // Referral create + inline cancel
    fireEvent.change(await screen.findByLabelText(/Referral Reason/i), {
      target: { value: "Evaluate persistent tachycardia" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Referral" }));
    expect(await screen.findAllByText(/REF-2026-000001/i)).not.toHaveLength(0);
    expect(refSpy).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    fireEvent.change(
      screen.getByPlaceholderText("Mandatory cancellation reason"),
      { target: { value: "Entered for wrong department" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Confirm cancel" }));
    await waitFor(() => {
      expect(cancelRefSpy).toHaveBeenCalledWith(
        "ref-1",
        "Entered for wrong department",
      );
    });

    // Admission recommendation
    fireEvent.change(container.querySelector("#opd-adm-diag")!, {
      target: { value: "Acute dengue fever" },
    });
    fireEvent.change(container.querySelector("#opd-adm-ind")!, {
      target: { value: "Falling platelets and dehydration" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Recommend Admission" }));
    expect(await screen.findAllByText(/ADMREC-2026-000001/i)).not.toHaveLength(0);
    expect(admSpy).toHaveBeenCalledTimes(1);

    // Medical certificate + PDF
    fireEvent.change(container.querySelector("#opd-cert-remarks")!, {
      target: { value: "Needs 3 days home rest" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Issue Certificate" }));
    expect(await screen.findAllByText(/CERT-2026-000001/i)).not.toHaveLength(0);
    expect(certSpy).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Download Certificate PDF" }));
    await waitFor(() => {
      expect(certPdfSpy).toHaveBeenCalledWith("cert-1");
    });

    rerender(<DoctorWorkspace language="te" />);
    expect(
      await screen.findByText("సంప్రదింపు పత్రాలు మరియు తదుపరి ప్లాన్"),
    ).toBeInTheDocument();
  });
});
