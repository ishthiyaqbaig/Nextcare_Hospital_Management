import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { NursingAssessment } from "@/features/nursing/types";
import * as opdApi from "@/features/opd/api";
import * as paymentUtils from "@/features/payments/paymentUtils";
import * as emrApi from "./api";
import { EncounterHistoryPanel } from "./EncounterHistoryPanel";

const sampleNursingAssessment: NursingAssessment = {
  id: "nur-1",
  assessment_number: "NUR-2026-000101",
  encounter_id: "enc-1",
  encounter_number: "ENC-2026-000101",
  encounter_status: "completed",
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
  temperature_c: "37.80",
  pulse_bpm: 88,
  respiratory_rate: 18,
  systolic_bp_mmhg: 124,
  diastolic_bp_mmhg: 80,
  spo2_percent: "98.00",
  weight_kg: "70.00",
  height_cm: null,
  pain_score: 2,
  observations: "Alert and oriented.",
  escalation_flag: true,
  escalation_note: "Prioritize fever review.",
  handoff_confirmed: true,
  handoff_note: "Handed off to OPD physician.",
  recorded_at: "2026-12-06T03:02:00Z",
  completed_at: "2026-12-06T03:04:00Z",
  version: 2,
  created_at: "2026-12-06T03:02:00Z",
  updated_at: "2026-12-06T03:04:00Z",
};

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

  it("renders integrated nursing vitals summaries, escalation, nurse attribution, and unavailable placeholders", async () => {
    vi.spyOn(emrApi, "getEmrPatientTimelineApi").mockResolvedValueOnce({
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
        encounters: [],
        nursing_integration: {
          integration_status: "integrated",
          dependency: null,
          items: [sampleNursingAssessment],
        },
        prescription_integration: {
          integration_status: "integrated",
          dependency: null,
          items: [],
        },
      },
    });

    render(<EncounterHistoryPanel patientId="pat-1" activeEncounterId="enc-1" language="en" />);

    expect(await screen.findByText("NUR-2026-000101")).toBeInTheDocument();
    expect(screen.getByText("(ENC-2026-000101)")).toBeInTheDocument();
    expect(screen.getByText(/Temp: 37\.80 °C/i)).toBeInTheDocument();
    expect(screen.getByText(/BP: 124\/80 mmHg/i)).toBeInTheDocument();
    expect(screen.getByText(/Ht: Unavailable/i)).toBeInTheDocument();
    expect(screen.getByText(/Pain: 2\/10/i)).toBeInTheDocument();
    expect(screen.getByText(/Prioritize fever review\./i)).toBeInTheDocument();
    expect(screen.getByText(/Alert and oriented\./i)).toBeInTheDocument();
    expect(screen.getByText(/Nurse Kavya Nair/i)).toBeInTheDocument();
  });

  it("shows empty nursing integration state when integrated with zero assessments", async () => {
    vi.spyOn(emrApi, "getEmrPatientTimelineApi").mockResolvedValueOnce({
      totalCount: 0,
      page: 1,
      totalPages: 1,
      timeline: {
        patient_id: "pat-1",
        uhid: "NC-2026-001001",
        patient_name: "Kiran Rao",
        identity_status: "active",
        has_active_allergies: false,
        allergies: [],
        encounters: [],
        nursing_integration: {
          integration_status: "integrated",
          dependency: null,
          items: [],
        },
        prescription_integration: {
          integration_status: "integrated",
          dependency: null,
          items: [],
        },
      },
    });

    render(<EncounterHistoryPanel patientId="pat-1" language="en" />);
    expect(
      await screen.findByText(/No completed nursing assessments recorded for these encounters\./i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/No prescriptions recorded for these encounters\./i),
    ).toBeInTheDocument();
  });

  it("renders integrated prescription summaries including non-formulary identification and reason", async () => {
    vi.spyOn(emrApi, "getEmrPatientTimelineApi").mockResolvedValueOnce({
      totalCount: 0,
      page: 1,
      totalPages: 1,
      timeline: {
        patient_id: "pat-1",
        uhid: "NC-2026-001001",
        patient_name: "Kiran Rao",
        identity_status: "active",
        has_active_allergies: false,
        allergies: [],
        encounters: [],
        nursing_integration: {
          integration_status: "integrated",
          dependency: null,
          items: [],
        },
        prescription_integration: {
          integration_status: "integrated",
          dependency: null,
          items: [
            {
              id: "rx-emr-1",
              prescription_number: "RX-2026-000501",
              encounter_id: "enc-1",
              encounter_number: "ENC-2026-000101",
              encounter_status: "in_progress",
              patient_id: "pat-1",
              patient_uhid: "NC-2026-001001",
              patient_name: "Kiran Rao",
              patient_date_of_birth: null,
              patient_approximate_age: 34,
              patient_sex: "male",
              doctor_id: "doc-1",
              department_id: "dept-opd",
              department_code: "OPD-GEN",
              department_name_snapshot: "General Medicine",
              prescribed_by_id: "u-doc",
              prescribed_by_name: "Dr. Arjun Sharma",
              prescriber_name_snapshot: "Dr. Arjun Sharma",
              prescriber_registration_number_snapshot: "TSMC-1001",
              status: "finalized",
              clinical_instructions: "Follow up in 5 days",
              valid_until: null,
              has_non_formulary: true,
              non_formulary_review_confirmed: true,
              finalized_by_id: "u-doc",
              finalized_by_name: "Dr. Arjun Sharma",
              finalized_at: "2026-12-06T03:20:00Z",
              cancelled_by_id: null,
              cancelled_by_name: null,
              cancelled_at: null,
              cancellation_reason: "",
              version: 2,
              items: [
                {
                  id: "rx-item-nf",
                  line_number: 1,
                  medicine_id: null,
                  is_non_formulary: true,
                  non_formulary_reason: "Special dose unavailable in catalogue",
                  medicine_code_snapshot: "NON-FORMULARY",
                  medicine_name_snapshot: "Montelukast (Montair Demo)",
                  generic_name_snapshot: "Montelukast",
                  brand_name_snapshot: "Montair Demo",
                  strength_snapshot: "10 mg",
                  dosage_form_snapshot: "tablet",
                  dose: "1.000",
                  dose_unit: "tablet",
                  route: "oral",
                  frequency: "0-0-1",
                  duration: 7,
                  duration_unit: "days",
                  quantity: "7.000",
                  instructions: "Bedtime",
                  substitution_allowed: false,
                  created_at: "2026-12-06T03:18:00Z",
                  updated_at: "2026-12-06T03:20:00Z",
                },
              ],
              created_at: "2026-12-06T03:18:00Z",
              updated_at: "2026-12-06T03:20:00Z",
            },
          ],
        },
      },
    });

    render(<EncounterHistoryPanel patientId="pat-1" language="en" />);
    expect(await screen.findByText("RX-2026-000501")).toBeInTheDocument();
    expect(screen.getByText(/Montelukast \(Montair Demo\) \(10 mg\)/i)).toBeInTheDocument();
    expect(screen.getByText("Non-Formulary")).toBeInTheDocument();
    expect(screen.getByText(/NF Reason: Special dose unavailable in catalogue/i)).toBeInTheDocument();
  });

  it("renders follow-up history, referrals, admission advice, PDF downloads, and Telugu labels", async () => {
    const recPdfBlob = new Blob(["%PDF-1.4\n"], { type: "application/pdf" });
    const discPdfBlob = new Blob(["%PDF-1.4\n"], { type: "application/pdf" });
    const recPdfSpy = vi
      .spyOn(emrApi, "downloadEmrPatientClinicalRecordPdf")
      .mockResolvedValue(recPdfBlob);
    const discPdfSpy = vi
      .spyOn(emrApi, "downloadEmrDischargeSummaryPdf")
      .mockResolvedValue(discPdfBlob);
    const dlSpy = vi
      .spyOn(paymentUtils, "triggerBlobDownload")
      .mockImplementation(() => {});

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
            consultation_service_name: "General Medicine OPD",
            consultation_service_snapshot_status: "captured",
            visit_type: "new",
            status: "completed",
            reason: "Viral fever",
            follow_up: "2026-12-20: Review",
            started_at: "2026-12-06T03:05:00Z",
            completed_at: "2026-12-06T03:30:00Z",
            created_at: "2026-12-06T03:00:00Z",
            diagnoses: [],
            clinical_notes: [],
          },
        ],
        nursing_integration: { integration_status: "integrated", dependency: null, items: [] },
        prescription_integration: { integration_status: "integrated", dependency: null, items: [] },
        follow_up_history: [
          {
            id: "fu-1",
            encounter_id: "enc-1",
            encounter_number: "ENC-2026-000101",
            follow_up_date: "2026-12-20",
            follow_up_department_name: "General Medicine",
            instructions: "Repeat CBC after 5 days",
            warning_signs: "High fever > 102F",
            status: "scheduled",
            updated_at: "2026-12-06T03:25:00Z",
          },
        ],
        referrals: [
          {
            id: "ref-1",
            referral_number: "REF-2026-000011",
            encounter_id: "enc-1",
            encounter_number: "ENC-2026-000101",
            referral_type: "internal_department",
            target_department_name: "Cardiology",
            target_doctor_name: null,
            external_specialist_name: "",
            external_facility_name: "",
            urgency: "routine",
            reason: "Cardiac screening",
            status: "active",
            created_at: "2026-12-06T03:20:00Z",
          },
        ],
        admission_recommendations: [
          {
            id: "adm-1",
            recommendation_number: "ADMREC-2026-000009",
            encounter_id: "enc-1",
            encounter_number: "ENC-2026-000101",
            recommended_department_name: "General Medicine",
            admission_type: "elective",
            preferred_ward_type: "general",
            provisional_diagnosis: "Observation",
            status: "recommended",
            created_at: "2026-12-06T03:22:00Z",
          },
        ],
      },
    });

    const { rerender } = render(<EncounterHistoryPanel patientId="pat-1" language="en" />);
    expect(await screen.findByText(/Repeat CBC after 5 days/i)).toBeInTheDocument();
    expect(screen.getByText(/High fever > 102F/i)).toBeInTheDocument();
    expect(screen.getByText(/REF-2026-000011/i)).toBeInTheDocument();
    expect(screen.getByText(/ADMREC-2026-000009/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Clinical Record PDF" }));
    await waitFor(() => {
      expect(recPdfSpy).toHaveBeenCalledWith("pat-1", true);
      expect(dlSpy).toHaveBeenCalledWith(recPdfBlob, "NC-2026-001001-clinical-record.pdf");
    });

    fireEvent.click(screen.getByRole("button", { name: "Discharge Summary PDF" }));
    await waitFor(() => {
      expect(discPdfSpy).toHaveBeenCalledWith("enc-1", true);
      expect(dlSpy).toHaveBeenCalledWith(discPdfBlob, "ENC-2026-000101-discharge-summary.pdf");
    });

    rerender(<EncounterHistoryPanel patientId="pat-1" language="te" />);
    expect(await screen.findByText("తదుపరి సందర్శన చరిత్ర")).toBeInTheDocument();
  });
});
