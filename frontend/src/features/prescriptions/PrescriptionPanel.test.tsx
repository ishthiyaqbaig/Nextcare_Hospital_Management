import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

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
});
