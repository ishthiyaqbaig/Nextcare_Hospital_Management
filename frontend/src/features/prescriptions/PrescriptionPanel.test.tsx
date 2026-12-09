import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as emrApi from "@/features/emr/api";
import { PrescriptionPanel } from "./PrescriptionPanel";
import type {
  MedicineRecord,
  PrescriptionEncounterSummary,
  PrescriptionRecord,
} from "./types";

const mockApi = vi.hoisted(() => ({
  listMedicinesApi: vi.fn(),
  listPrescriptionEncountersApi: vi.fn(),
  listPrescriptionsApi: vi.fn(),
  createPrescriptionApi: vi.fn(),
  updatePrescriptionApi: vi.fn(),
  finalizePrescriptionApi: vi.fn(),
  cancelPrescriptionApi: vi.fn(),
  downloadPrescriptionPdfApi: vi.fn(),
}));

vi.mock("./api", async () => {
  const actual = await vi.importActual<typeof import("./api")>("./api");
  return {
    ...actual,
    listMedicinesApi: mockApi.listMedicinesApi,
    listPrescriptionEncountersApi: mockApi.listPrescriptionEncountersApi,
    listPrescriptionsApi: mockApi.listPrescriptionsApi,
    createPrescriptionApi: mockApi.createPrescriptionApi,
    updatePrescriptionApi: mockApi.updatePrescriptionApi,
    finalizePrescriptionApi: mockApi.finalizePrescriptionApi,
    cancelPrescriptionApi: mockApi.cancelPrescriptionApi,
    downloadPrescriptionPdfApi: mockApi.downloadPrescriptionPdfApi,
  };
});

const ENCOUNTER: PrescriptionEncounterSummary = {
  encounter_id: "enc-1",
  encounter_number: "ENC-2026-000101",
  encounter_status: "in_progress",
  visit_type: "opd",
  reason: "Fever and headache",
  department_id: "dept-opd",
  department_code: "OPD-GEN",
  department_name: "General Medicine",
  patient_id: "pat-1",
  patient_uhid: "NC-2026-000010",
  patient_name: "Asha Kumari",
  patient_date_of_birth: "1992-04-12",
  patient_approximate_age: 34,
  patient_sex: "female",
  doctor_id: "doc-1",
  doctor_name: "Dr. Aravind Rao",
  created_at: "2026-12-06T09:00:00Z",
};

const MED_PARA: MedicineRecord = {
  id: "med-para",
  medicine_code: "MED-PARA-500",
  generic_name: "Paracetamol",
  brand_name: "Dolo-500",
  strength: "500 mg",
  dosage_form: "tablet",
  applicable_routes: ["oral"],
  default_route: "oral",
  manufacturer: "Demo Pharma",
  schedule_category: "OTC",
  is_active: true,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const MED_AMOX: MedicineRecord = {
  id: "med-amox",
  medicine_code: "MED-AMOX-500",
  generic_name: "Amoxicillin",
  brand_name: "Mox",
  strength: "500 mg",
  dosage_form: "capsule",
  applicable_routes: ["oral", "iv"],
  default_route: "oral",
  manufacturer: "Demo Pharma",
  schedule_category: "H",
  is_active: true,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const DRAFT_RX: PrescriptionRecord = {
  id: "rx-1",
  prescription_number: "RX-2026-000001",
  encounter_id: "enc-1",
  encounter_number: "ENC-2026-000101",
  encounter_status: "in_progress",
  patient_id: "pat-1",
  patient_uhid: "NC-2026-000010",
  patient_name: "Asha Kumari",
  patient_date_of_birth: "1992-04-12",
  patient_approximate_age: 34,
  patient_sex: "female",
  doctor_id: "doc-1",
  department_id: "dept-opd",
  department_code: "OPD-GEN",
  department_name_snapshot: "General Medicine",
  prescribed_by_id: "user-doc-1",
  prescribed_by_name: "Dr. Aravind Rao",
  prescriber_name_snapshot: "Dr. Aravind Rao",
  prescriber_registration_number_snapshot: "TSMC-99102",
  status: "draft",
  clinical_instructions: "Hydration and rest",
  valid_until: null,
  finalized_by_id: null,
  finalized_by_name: null,
  finalized_at: null,
  cancelled_by_id: null,
  cancelled_by_name: null,
  cancelled_at: null,
  cancellation_reason: "",
  version: 1,
  items: [
    {
      id: "item-1",
      line_number: 1,
      medicine_id: "med-para",
      medicine_code_snapshot: "MED-PARA-500",
      medicine_name_snapshot: "Paracetamol (Dolo-500)",
      generic_name_snapshot: "Paracetamol",
      brand_name_snapshot: "Dolo-500",
      strength_snapshot: "500 mg",
      dosage_form_snapshot: "tablet",
      dose: "1.000",
      dose_unit: "tablet",
      route: "oral",
      frequency: "TID",
      duration: 5,
      duration_unit: "days",
      quantity: "15.000",
      instructions: "After meals",
      substitution_allowed: false,
      created_at: "2026-12-06T09:10:00Z",
      updated_at: "2026-12-06T09:10:00Z",
    },
  ],
  created_at: "2026-12-06T09:10:00Z",
  updated_at: "2026-12-06T09:10:00Z",
};

const FINALIZED_RX: PrescriptionRecord = {
  ...DRAFT_RX,
  status: "finalized",
  version: 2,
  finalized_by_id: "user-doc-1",
  finalized_by_name: "Dr. Aravind Rao",
  finalized_at: "2026-12-06T09:15:00Z",
};

describe("PrescriptionPanel", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(emrApi, "listPatientAllergiesApi").mockResolvedValue({
      items: [],
      totalCount: 0,
    });
    mockApi.listMedicinesApi.mockResolvedValue({
      items: [MED_PARA, MED_AMOX],
      totalCount: 2,
    });
    mockApi.listPrescriptionEncountersApi.mockResolvedValue([ENCOUNTER]);
    mockApi.listPrescriptionsApi.mockResolvedValue({ items: [], totalCount: 0 });
    mockApi.downloadPrescriptionPdfApi.mockResolvedValue(
      new Blob(["%PDF-1.4\n"], { type: "application/pdf" }),
    );
  });

  it("searches medicines, composes and saves draft, validates before finalizing, downloads PDF, and cancels with mandatory reason", async () => {
    mockApi.createPrescriptionApi.mockResolvedValueOnce(DRAFT_RX);
    mockApi.updatePrescriptionApi.mockResolvedValueOnce(DRAFT_RX);
    mockApi.finalizePrescriptionApi.mockResolvedValueOnce(FINALIZED_RX);
    mockApi.cancelPrescriptionApi.mockResolvedValueOnce({
      ...FINALIZED_RX,
      status: "cancelled",
      version: 3,
      cancelled_at: "2026-12-06T09:20:00Z",
      cancellation_reason: "Patient reported drug allergy",
    });

    render(<PrescriptionPanel roleCode="R-03" language="en" />);

    await waitFor(() => {
      expect(screen.getByText("UHID: NC-2026-000010")).toBeInTheDocument();
    });
    expect(screen.getByText("Asha Kumari")).toBeInTheDocument();

    const searchInput = screen.getByLabelText("Search active formulary medicines");
    fireEvent.change(searchInput, { target: { value: "Paracetamol" } });
    await waitFor(() => {
      expect(mockApi.listMedicinesApi).toHaveBeenCalledWith(
        expect.objectContaining({ search: "Paracetamol" }),
      );
    });

    const addButtons = screen.getAllByRole("button", { name: /Add to Rx/i });
    fireEvent.click(addButtons[0]);
    fireEvent.click(addButtons[1]);
    expect(screen.getByLabelText("Remove line 2")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText("Remove line 2"));
    expect(screen.queryByLabelText("Remove line 2")).not.toBeInTheDocument();

    // Finalizing with blank clinical instructions displays validation error
    fireEvent.click(screen.getByRole("button", { name: "Finalize Prescription" }));
    fireEvent.click(screen.getByRole("button", { name: "Finalize now" }));
    expect(
      screen.getByText(/General clinical instructions are required/i),
    ).toBeInTheDocument();

    fireEvent.change(
      screen.getByLabelText("General Clinical & Patient Instructions"),
      { target: { value: "Hydration and rest" } },
    );

    fireEvent.click(screen.getByRole("button", { name: "Save Draft" }));
    await waitFor(() => {
      expect(mockApi.createPrescriptionApi).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByText(/Draft RX-2026-000001 saved/i)).toBeInTheDocument();

    // Finalize now switches card to immutable FINALIZED state
    fireEvent.click(screen.getByRole("button", { name: "Finalize Prescription" }));
    fireEvent.click(screen.getByRole("button", { name: "Finalize now" }));
    await waitFor(() => {
      expect(mockApi.finalizePrescriptionApi).toHaveBeenCalledTimes(1);
    });
    expect(
      screen.queryByRole("button", { name: "Save Draft" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText(/TSMC-99102/)).toBeInTheDocument();

    // Download PDF invokes PDF endpoint
    fireEvent.click(screen.getByRole("button", { name: "Download PDF" }));
    await waitFor(() => {
      expect(mockApi.downloadPrescriptionPdfApi).toHaveBeenCalledWith("rx-1", true);
    });

    // Controlled cancellation requires mandatory reason
    fireEvent.click(screen.getByRole("button", { name: "Cancel Prescription" }));
    const confirmCancel = screen.getByRole("button", { name: "Confirm cancellation" });
    expect(confirmCancel).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Mandatory Cancellation Reason"), {
      target: { value: "Patient reported drug allergy" },
    });
    expect(confirmCancel).toBeEnabled();
    fireEvent.click(confirmCancel);

    await waitFor(() => {
      expect(mockApi.cancelPrescriptionApi).toHaveBeenCalledWith(
        "rx-1",
        { cancellation_reason: "Patient reported drug allergy", expected_version: 2 },
        expect.any(String),
      );
    });
    expect(screen.getByText(/Patient reported drug allergy/)).toBeInTheDocument();
  });

  it("renders read-only finalized prescriptions for Pharmacist / non-doctor roles without draft or mutation buttons", async () => {
    mockApi.listPrescriptionsApi.mockResolvedValue({
      items: [FINALIZED_RX],
      totalCount: 1,
    });

    render(<PrescriptionPanel roleCode="R-06" readOnly language="en" />);

    await waitFor(() => {
      expect(screen.getByText("Paracetamol (Dolo-500) (500 mg)")).toBeInTheDocument();
    });
    expect(screen.getByText(/Read-only clinical view/i)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Save Draft" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Finalize Prescription" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Cancel Prescription" }),
    ).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download PDF" })).toBeInTheDocument();
  });

  it("shows API error cleanly when saving a draft fails", async () => {
    mockApi.createPrescriptionApi.mockRejectedValueOnce({
      error: {
        code: "ENCOUNTER_ALREADY_COMPLETED",
        message: "Prescriptions cannot be created after consultation completion.",
      },
    });

    render(
      <PrescriptionPanel
        encounterId="enc-1"
        encounterSummary={ENCOUNTER}
        roleCode="R-03"
      />,
    );

    await waitFor(() => {
      expect(screen.getByText("UHID: NC-2026-000010")).toBeInTheDocument();
    });

    fireEvent.click(screen.getAllByRole("button", { name: /Add to Rx/i })[0]);
    fireEvent.click(screen.getByRole("button", { name: "Save Draft" }));

    await waitFor(() => {
      expect(
        screen.getByText(/Prescriptions cannot be created after consultation completion/i),
      ).toBeInTheDocument();
    });
  });

  it("supports mixed formulary and non-formulary prescribing, allergy disclosure, explicit safety review, and Telugu labels", async () => {
    vi.spyOn(emrApi, "listPatientAllergiesApi").mockResolvedValue({
      items: [
        {
          id: "alg-1",
          patient_id: "pat-1",
          encounter_id: "enc-1",
          substance: "Sulfa drugs",
          reaction: "Rash",
          severity: "high",
          status: "active",
          onset_date: null,
          recorded_by_id: "u-doc",
          recorded_by_name: "Dr. Aravind Rao",
          verified_by_id: null,
          verified_by_name: null,
          created_at: "2026-12-06T09:00:00Z",
          updated_at: "2026-12-06T09:00:00Z",
        },
      ],
      totalCount: 1,
    });

    const mixedDraft: PrescriptionRecord = {
      ...DRAFT_RX,
      has_non_formulary: true,
      items: [
        DRAFT_RX.items[0],
        {
          id: "item-nf-1",
          line_number: 2,
          medicine_id: null,
          is_non_formulary: true,
          non_formulary_reason: "Custom transdermal strength unavailable",
          medicine_code_snapshot: "NON-FORMULARY",
          medicine_name_snapshot: "Ketoprofen (KetoPatch)",
          generic_name_snapshot: "Ketoprofen",
          brand_name_snapshot: "KetoPatch",
          strength_snapshot: "30 mg",
          dosage_form_snapshot: "transdermal patch",
          dose: "1.000",
          dose_unit: "patch",
          route: "topical",
          frequency: "OD",
          duration: 7,
          duration_unit: "days",
          quantity: "7",
          instructions: "Apply at morning",
          substitution_allowed: false,
          created_at: "2026-12-06T09:10:00Z",
          updated_at: "2026-12-06T09:10:00Z",
        },
      ],
    };
    const mixedFinalized: PrescriptionRecord = {
      ...mixedDraft,
      status: "finalized",
      version: 2,
      non_formulary_review_confirmed: true,
      finalized_by_id: "user-doc-1",
      finalized_by_name: "Dr. Aravind Rao",
      finalized_at: "2026-12-06T09:15:00Z",
    };

    mockApi.createPrescriptionApi.mockResolvedValueOnce(mixedDraft);
    mockApi.updatePrescriptionApi.mockResolvedValueOnce(mixedDraft);
    mockApi.finalizePrescriptionApi.mockResolvedValueOnce(mixedFinalized);

    const { rerender } = render(<PrescriptionPanel roleCode="R-03" language="en" />);
    expect(await screen.findByText("Active Patient Allergy Alerts")).toBeInTheDocument();
    expect(screen.getByText("Sulfa drugs")).toBeInTheDocument();

    // Add formulary medicine
    fireEvent.click(screen.getAllByRole("button", { name: /Add to Rx/i })[0]);

    // Open Non-Formulary Medicine entry and validate required reason
    fireEvent.click(screen.getByRole("button", { name: "Add Non-Formulary Medicine" }));
    fireEvent.change(screen.getByLabelText("Medicine / Generic Name *"), {
      target: { value: "Ketoprofen" },
    });
    fireEvent.change(screen.getByLabelText("Brand Name (Optional)"), {
      target: { value: "KetoPatch" },
    });
    fireEvent.change(screen.getByLabelText("Strength *"), {
      target: { value: "30 mg" },
    });
    fireEvent.change(screen.getByLabelText("Dosage Form *"), {
      target: { value: "other" },
    });
    fireEvent.change(screen.getByLabelText("Custom Dosage Form *"), {
      target: { value: "transdermal patch" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add Non-Formulary to Rx" }));
    expect(
      screen.getByText(/Mandatory non-formulary clinical reason must be at least 3 characters/i),
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Mandatory Non-Formulary Clinical Reason *"), {
      target: { value: "Custom transdermal strength unavailable" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add Non-Formulary to Rx" }));

    expect(
      await screen.findByText("Clinician Review Required — Non-Formulary Medication"),
    ).toBeInTheDocument();

    // Verify Telugu labels work cleanly while draft composer is active
    rerender(<PrescriptionPanel roleCode="R-03" language="te" />);
    expect(screen.getByText("వైద్యుడి భద్రతా సమీక్ష అవసరం — నాన్-ఫార్ములరీ మందు")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "కొత్త డ్రాఫ్ట్" })).toBeInTheDocument();

    rerender(<PrescriptionPanel roleCode="R-03" language="en" />);
    fireEvent.change(
      screen.getByLabelText("General Clinical & Patient Instructions"),
      { target: { value: "Hydration and monitoring" } },
    );

    fireEvent.click(screen.getByRole("button", { name: "Save Draft" }));
    await waitFor(() => {
      expect(mockApi.createPrescriptionApi).toHaveBeenCalledWith(
        expect.objectContaining({
          items: [
            expect.objectContaining({ is_non_formulary: false, medicine_id: "med-para" }),
            expect.objectContaining({
              is_non_formulary: true,
              generic_name: "Ketoprofen",
              brand_name: "KetoPatch",
              strength: "30 mg",
              dosage_form: "transdermal patch",
              non_formulary_reason: "Custom transdermal strength unavailable",
            }),
          ],
        }),
        expect.any(String),
      );
    });
    const sentPayload = mockApi.createPrescriptionApi.mock.calls[0][0];
    expect(sentPayload.items[1]).not.toHaveProperty("medicine_id");

    // Finalizing non-formulary prescription requires explicit checkbox
    fireEvent.click(screen.getByRole("button", { name: "Finalize Prescription" }));
    const confirmFinalizeBtn = screen.getByRole("button", { name: "Finalize now" });
    expect(confirmFinalizeBtn).toBeDisabled();
    fireEvent.click(
      screen.getByLabelText(/I have verified patient allergies, dosing safety/i),
    );
    expect(confirmFinalizeBtn).toBeEnabled();
    fireEvent.click(confirmFinalizeBtn);

    await waitFor(() => {
      expect(mockApi.finalizePrescriptionApi).toHaveBeenCalledWith(
        "rx-1",
        1,
        expect.any(String),
        { nonFormularyReviewed: true },
      );
    });
    expect(await screen.findByText(/Ketoprofen \(KetoPatch\) \(30 mg\)/i)).toBeInTheDocument();
    expect(screen.getByText("Reason: Custom transdermal strength unavailable")).toBeInTheDocument();
  });

  it("opens fresh composer cleanly on New Draft Prescription and protects unsaved changes", async () => {
    mockApi.listPrescriptionsApi.mockResolvedValue({
      items: [FINALIZED_RX],
      totalCount: 1,
    });

    render(<PrescriptionPanel roleCode="R-03" language="en" />);
    expect(await screen.findByText("Paracetamol (Dolo-500) (500 mg)")).toBeInTheDocument();

    // Clicking New Draft when viewing finalized Rx opens empty composer without API DB writes
    fireEvent.click(screen.getByRole("button", { name: "New Draft Prescription" }));
    expect(await screen.findByText("NEW DRAFT")).toBeInTheDocument();
    expect(screen.getByText("UHID: NC-2026-000010")).toBeInTheDocument();
    expect(mockApi.createPrescriptionApi).not.toHaveBeenCalled();

    // Add unsaved item -> clicking New Draft prompts confirmation before clearing
    fireEvent.click(screen.getAllByRole("button", { name: /Add to Rx/i })[0]);
    expect(screen.getByLabelText("Dose 1")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "New Draft Prescription" }));
    expect(await screen.findByText("Discard unsaved prescription changes?")).toBeInTheDocument();

    // Cancel preserves unsaved line; Confirm clears composer cleanly
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByLabelText("Dose 1")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "New Draft Prescription" }));
    fireEvent.click(screen.getByRole("button", { name: "Discard and start new draft" }));
    await waitFor(() => {
      expect(screen.queryByLabelText("Dose 1")).not.toBeInTheDocument();
    });
    expect(mockApi.createPrescriptionApi).not.toHaveBeenCalled();
  });

  it("displays non-formulary identification and reason in Pharmacist read-only view", async () => {
    mockApi.listPrescriptionsApi.mockResolvedValue({
      items: [
        {
          ...FINALIZED_RX,
          has_non_formulary: true,
          non_formulary_review_confirmed: true,
          items: [
            {
              ...FINALIZED_RX.items[0],
              medicine_id: null,
              is_non_formulary: true,
              medicine_code_snapshot: "NON-FORMULARY",
              medicine_name_snapshot: "Montelukast (Montair Demo)",
              generic_name_snapshot: "Montelukast",
              brand_name_snapshot: "Montair Demo",
              strength_snapshot: "10 mg",
              non_formulary_reason: "Patient-specific formulation",
            },
          ],
        },
      ],
      totalCount: 1,
    });

    render(<PrescriptionPanel roleCode="R-06" readOnly language="en" />);
    expect(await screen.findByText("Montelukast (Montair Demo) (10 mg)")).toBeInTheDocument();
    expect(screen.getByText("Non-Formulary")).toBeInTheDocument();
    expect(screen.getByText("Reason: Patient-specific formulation")).toBeInTheDocument();
  });
});
