import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { V4_PORTALS } from "@/features/iam/portals";

import { NursingWorkspace } from "./NursingWorkspace";
import * as api from "./api";
import type { NursingAssessment, NursingWorklistItem } from "./types";

const NURSING_PORTAL = V4_PORTALS.find((p) => p.slug === "nursing")!;

const SAMPLE_WORKLIST: NursingWorklistItem[] = [
  {
    encounter_id: "enc-1",
    encounter_number: "ENC-2026-001001",
    encounter_status: "draft",
    visit_type: "new",
    reason: "Fever and headache",
    department_id: "dept-opd",
    department_code: "OPD-GEN",
    department_name: "General Medicine",
    patient_id: "pat-1",
    patient_uhid: "NC-2026-001001",
    patient_name: "Sita Devi",
    patient_date_of_birth: null,
    patient_approximate_age: 34,
    patient_sex: "female",
    assigned_doctor_id: "doc-1",
    assigned_doctor_name: "Dr. Demo Clinician",
    queue_token_id: "tok-1",
    display_token: "Q-OPD-001",
    queue_status: "waiting",
    priority: 3,
    counter_label: "OPD Room 1",
    latest_assessment_id: null,
    latest_assessment_number: null,
    latest_assessment_status: null,
    completed_assessment_count: 0,
    has_draft: false,
    has_completed: false,
    encounter_created_at: "2026-12-06T09:00:00Z",
    started_at: null,
  },
];

function makeAssessment(
  overrides: Partial<NursingAssessment> = {},
): NursingAssessment {
  return {
    id: "assmt-1",
    assessment_number: "NUR-2026-001001",
    encounter_id: "enc-1",
    encounter_number: "ENC-2026-001001",
    encounter_status: "draft",
    patient_id: "pat-1",
    patient_uhid: "NC-2026-001001",
    patient_name: "Sita Devi",
    patient_date_of_birth: null,
    patient_approximate_age: 34,
    patient_sex: "female",
    department_id: "dept-opd",
    department_code: "OPD-GEN",
    department_name: "General Medicine",
    assigned_doctor_id: "doc-1",
    assigned_doctor_name: "Dr. Demo Clinician",
    recorded_by_id: "nur-1",
    recorded_by_name: "Demo Nurse",
    completed_by_id: null,
    completed_by_name: null,
    assessment_type: "outpatient_vitals",
    status: "draft",
    temperature_c: "37.8",
    pulse_bpm: 84,
    respiratory_rate: null,
    systolic_bp_mmhg: 118,
    diastolic_bp_mmhg: 76,
    spo2_percent: null,
    weight_kg: null,
    height_cm: null,
    pain_score: null,
    observations: "Mild fever noted on triage.",
    escalation_flag: false,
    escalation_note: "",
    handoff_confirmed: false,
    handoff_note: "",
    recorded_at: "2026-12-06T09:05:00Z",
    completed_at: null,
    version: 1,
    created_at: "2026-12-06T09:05:00Z",
    updated_at: "2026-12-06T09:05:00Z",
    ...overrides,
  };
}

describe("NursingWorkspace (Portal 5 — A5)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders worklist, validates measurements/nulls, saves draft, completes handoff, and becomes read-only", async () => {
    vi.spyOn(api, "listNursingWorklistApi").mockResolvedValue(SAMPLE_WORKLIST);
    const listAssmtsSpy = vi
      .spyOn(api, "listNursingAssessmentsApi")
      .mockResolvedValue({ items: [], totalCount: 0 });
    const createSpy = vi
      .spyOn(api, "createNursingAssessmentApi")
      .mockResolvedValue(makeAssessment());
    const completeSpy = vi.spyOn(api, "completeNursingAssessmentApi").mockResolvedValue(
      makeAssessment({
        status: "completed",
        completed_by_id: "nur-1",
        completed_by_name: "Demo Nurse",
        completed_at: "2026-12-06T09:10:00Z",
        handoff_confirmed: true,
        handoff_note: "Ready for Dr. Demo review",
        version: 2,
      }),
    );

    render(
      <NursingWorkspace
        portal={NURSING_PORTAL}
        activeTab="Overview"
        language="en"
        roleCode="R-04"
      />,
    );

    expect(await screen.findByText("Sita Devi")).toBeInTheDocument();
    expect(screen.getByText(/ENC-2026-001001/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Record Vitals" }));
    expect(await screen.findByText("Patient Identity Verification")).toBeInTheDocument();

    // Attempting save before patient identity checkbox fails inline
    fireEvent.click(screen.getByRole("button", { name: "Save Draft Assessment" }));
    expect(
      await screen.findByText(
        "Confirm patient identity verification before saving or completing.",
      ),
    ).toBeInTheDocument();

    // Verify patient identity and check invalid temperature validation
    fireEvent.click(screen.getByLabelText(/Verified patient name/i));
    fireEvent.change(screen.getByLabelText("Temperature (°C)"), {
      target: { value: "99.9" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save Draft Assessment" }));
    expect(
      await screen.findByText("Temperature (°C) must be between 25 and 45."),
    ).toBeInTheDocument();

    // Enter valid vitals leaving optional SpO2/Weight/Height/RR/Pain blank -> sent as null
    fireEvent.change(screen.getByLabelText("Temperature (°C)"), {
      target: { value: "37.8" },
    });
    fireEvent.change(screen.getByLabelText("Pulse (beats/min)"), {
      target: { value: "84" },
    });
    fireEvent.change(screen.getByLabelText("Systolic BP (mmHg)"), {
      target: { value: "118" },
    });
    fireEvent.change(screen.getByLabelText("Diastolic BP (mmHg)"), {
      target: { value: "76" },
    });
    fireEvent.change(screen.getByLabelText("Nursing Observations"), {
      target: { value: "Mild fever noted on triage." },
    });

    fireEvent.click(screen.getByRole("button", { name: "Save Draft Assessment" }));
    await waitFor(() => expect(createSpy).toHaveBeenCalledTimes(1));
    const [payload, idemKey] = createSpy.mock.calls[0];
    expect(idemKey).toMatch(/^nur-save-/);
    expect(payload.spo2_percent).toBeNull();
    expect(payload.weight_kg).toBeNull();
    expect(payload.pain_score).toBeNull();
    expect(payload.temperature_c).toBe("37.8");
    expect(payload.pulse_bpm).toBe(84);

    // Trigger completion & confirm handoff dialog
    const updateSpy = vi
      .spyOn(api, "updateNursingAssessmentApi")
      .mockResolvedValue(makeAssessment({ version: 2 }));
    listAssmtsSpy.mockResolvedValue({
      items: [makeAssessment({ status: "completed" })],
      totalCount: 1,
    });

    fireEvent.change(screen.getByLabelText(/Doctor Handoff Note/i), {
      target: { value: "Ready for Dr. Demo review" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Complete & Hand Over" }));
    expect(
      await screen.findByText(/Confirm Nursing Assessment & Doctor Handoff/i),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Confirm & Complete" }));

    await waitFor(() => expect(completeSpy).toHaveBeenCalledTimes(1));
    expect(updateSpy).toHaveBeenCalledTimes(1);
    expect(
      await screen.findByText(/Completed Assessment \(Read-Only Immutable Record\)/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Update Draft Assessment" }),
    ).not.toBeInTheDocument();
  });

  it("handles API 403/network failures and hides nurse mutation controls for read-only non-R04 role", async () => {
    vi.spyOn(api, "listNursingWorklistApi").mockRejectedValue({
      error: { message: "Cross-department nursing access is not permitted." },
    });
    vi.spyOn(api, "listNursingAssessmentsApi").mockRejectedValue({
      error: { message: "Access denied for non-clinical role." },
    });

    render(
      <NursingWorkspace
        portal={NURSING_PORTAL}
        activeTab="Overview"
        language="te"
        roleCode="R-04"
      />,
    );

    expect(
      await screen.findByText("Cross-department nursing access is not permitted."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();

    // Read-only view for non-R-04 hides Worklist and Draft/Complete buttons
    vi.restoreAllMocks();
    vi.spyOn(api, "listNursingWorklistApi").mockResolvedValue([]);
    vi.spyOn(api, "listNursingAssessmentsApi").mockResolvedValue({
      items: [makeAssessment({ status: "completed", completed_by_name: "Demo Nurse" })],
      totalCount: 1,
    });

    render(
      <NursingWorkspace
        portal={NURSING_PORTAL}
        activeTab="Handover"
        language="en"
        roleCode="R-03"
      />,
    );

    expect(await screen.findByText("NUR-2026-001001")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Save Draft Assessment" }),
    ).not.toBeInTheDocument();
  });

  it("renders a single v4-hero banner only on Overview", async () => {
    vi.spyOn(api, "listNursingWorklistApi").mockResolvedValue([]);
    vi.spyOn(api, "listNursingAssessmentsApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    const { container, rerender } = render(
      <NursingWorkspace
        portal={NURSING_PORTAL}
        activeTab="Overview"
        language="en"
        roleCode="R-04"
      />,
    );
    await screen.findByText(/CONNECTED CARE • OUTPATIENT NURSING/i);
    expect(container.querySelectorAll(".v4-hero")).toHaveLength(1);

    rerender(
      <NursingWorkspace
        portal={NURSING_PORTAL}
        activeTab="Handover"
        language="en"
        roleCode="R-04"
      />,
    );
    expect(container.querySelectorAll(".v4-hero")).toHaveLength(0);
  });
});
