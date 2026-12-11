import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { DiagnosticsWorkspace } from "./DiagnosticsWorkspace";
import { DoctorLabOrderPanel } from "./DoctorLabOrderPanel";
import * as labApi from "./api";
import type { LabResult, LabTest } from "./types";

vi.mock("./api", () => ({
  getLabDashboard: vi.fn(),
  listLabTests: vi.fn(),
  listLabTestsPage: vi.fn(),
  createLabTest: vi.fn(),
  updateLabTest: vi.fn(),
  listLabCategories: vi.fn(),
  listLabBillingServices: vi.fn(),
  listLabTestPackages: vi.fn(),
  createLabTestPackage: vi.fn(),
  createLabCategory: vi.fn(),
  listLabOrders: vi.fn(),
  createLabOrder: vi.fn(),
  listLabSamples: vi.fn(),
  collectLabSample: vi.fn(),
  receiveLabSample: vi.fn(),
  acceptLabSample: vi.fn(),
  rejectLabSample: vi.fn(),
  recollectLabSample: vi.fn(),
  startLabProcessing: vi.fn(),
  getLabProcessingWorklist: vi.fn(),
  listLabResults: vi.fn(),
  listLabResultsPage: vi.fn(),
  createLabResult: vi.fn(),
  verifyLabResult: vi.fn(),
  approveLabResult: vi.fn(),
  amendLabResult: vi.fn(),
  listLabResultHistory: vi.fn(),
  listLabSampleHistory: vi.fn(),
  listLabReports: vi.fn(),
  approveLabReport: vi.fn(),
  releaseLabReport: vi.fn(),
  correctLabReport: vi.fn(),
  downloadLabReportPdf: vi.fn(),
  downloadLabSampleLabel: vi.fn(),
  listCriticalLabResults: vi.fn(),
}));

const dashboard = {
  total_orders: 14,
  pending_orders: 4,
  samples_awaiting_collection: 3,
  samples_awaiting_processing: 2,
  samples_rejected: 1,
  results_awaiting_verification: 2,
  results_awaiting_approval: 1,
  reports_awaiting_approval: 1,
  released_reports: 8,
  critical_results: 1,
  average_turnaround_minutes: 76.5,
};

const testRow: LabTest = {
  id: "test-1", category: "category-1", category_name: "Haematology", service: "service-1", service_code: "LAB-CBC", service_name: "CBC Billing", tariff_options: [{ payer_category: "SELF_PAY", unit_price: "350.00" }],
  test_code: "CBC", test_name: "Complete Blood Count", description: "", sample_type: "EDTA blood",
  container_requirement: "EDTA tube", preparation_instructions: "", processing_instructions: "", unit: "g/L",
  result_type: "numeric", result_options: [], reference_range: {}, is_critical_capable: false, turnaround_minutes: 90, samples_required: 1, is_active: true,
};

const resultRow: LabResult = {
  id: "result-1", order_item: "item-1", sample: "sample-1", order_number: "LAB-001", encounter_id: "encounter-1", test_name: "CBC", patient_uhid: "NC-001",
  result_value: "14", numeric_value: "14", unit: "g/L", reference_range_snapshot: {}, abnormal_flag: "normal", is_critical: false,
  status: "submitted" as const, entered_by: "tech-1", updated_by: null, verified_by: null, verified_at: null,
  entered_at: "2026-12-10T10:00:00Z", processing_notes: "", result_version: 1,
};

beforeEach(() => vi.clearAllMocks());

describe("DiagnosticsWorkspace", () => {
  it("renders live dashboard counts from the API", async () => {
    vi.mocked(labApi.getLabDashboard).mockResolvedValue(dashboard);
    render(<DiagnosticsWorkspace activeTab="Overview" roleCode="R-07" language="en" />);
    expect(await screen.findByText("14")).toBeInTheDocument();
    expect(screen.getByText("Total orders")).toBeInTheDocument();
    expect(screen.getByText("Average turnaround (min)")).toBeInTheDocument();
  });

  it("shows a useful error when dashboard loading fails", async () => {
    vi.mocked(labApi.getLabDashboard).mockRejectedValue(new Error("API unavailable"));
    render(<DiagnosticsWorkspace activeTab="Overview" roleCode="R-07" language="en" />);
    expect(await screen.findByText("API unavailable")).toBeInTheDocument();
  });

  it("does not expose verification controls to a laboratory technician", async () => {
    vi.mocked(labApi.listLabResultsPage).mockResolvedValue({ items: [resultRow], pagination: null });
    render(<DiagnosticsWorkspace activeTab="Verification" roleCode="R-07" language="en" />);
    expect(await screen.findByText("CBC")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Verify" })).not.toBeInTheDocument();
  });

  it("shows verification controls to the laboratory approver", async () => {
    vi.mocked(labApi.listLabResultsPage).mockResolvedValue({ items: [resultRow], pagination: null });
    render(<DiagnosticsWorkspace activeTab="Verification" roleCode="R-08" language="en" />);
    expect(await screen.findByRole("button", { name: "Verify" })).toBeInTheDocument();
  });

  it("renders the configured test catalogue rather than hardcoded production rows", async () => {
    vi.mocked(labApi.listLabTestsPage).mockResolvedValue({ items: [testRow], pagination: null });
    vi.mocked(labApi.listLabCategories).mockResolvedValue([{ id: "category-1", code: "HAEM", name: "Haematology", description: "", is_active: true }]);
    vi.mocked(labApi.listLabBillingServices).mockResolvedValue([{ id: "service-1", service_code: "LAB-CBC", name: "CBC Billing", tax_code: "", tariff_options: [{ payer_category: "SELF_PAY", unit_price: "350.00" }] }]);
    vi.mocked(labApi.listLabTestPackages).mockResolvedValue([]);
    render(<DiagnosticsWorkspace activeTab="Test Catalog" roleCode="R-07" language="en" />);
    expect(await screen.findByText("Complete Blood Count")).toBeInTheDocument();
    expect(screen.getByText("CBC")).toBeInTheDocument();
  });
});

describe("DoctorLabOrderPanel", () => {
  it("loads available tests and submits an encounter-linked order", async () => {
    vi.mocked(labApi.listLabTests).mockResolvedValue([testRow]);
    vi.mocked(labApi.createLabOrder).mockResolvedValue({
      id: "order-1", order_number: "LAB-20261210-001", patient: "patient-1", patient_uhid: "NC-001", patient_name: "Test Patient",
      encounter: "encounter-1", ordered_by: "doctor-1", ordering_clinician: "Doctor", ordering_department: "dept-1",
      lab_department: "lab-dept", lab_department_name: "Laboratory", priority: "routine", status: "ordered", ordered_at: "2026-12-10T10:00:00Z", clinical_notes: "", items: [],
    });
    render(<DoctorLabOrderPanel patientId="patient-1" encounterId="encounter-1" orderingDepartmentId="dept-1" language="en" />);
    fireEvent.click(await screen.findByLabelText(/Complete Blood Count/));
    fireEvent.click(screen.getByRole("button", { name: "Place laboratory order" }));
    await waitFor(() => expect(labApi.createLabOrder).toHaveBeenCalledWith(expect.objectContaining({
      patient_id: "patient-1", encounter_id: "encounter-1", ordering_department_id: "dept-1", test_ids: ["test-1"],
    }), expect.any(String)));
    expect(await screen.findByText(/Laboratory order created/)).toBeInTheDocument();
  });
});
