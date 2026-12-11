import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { downloadEmrRadiologyPdf } from "./api";
import { RadiologyReportEntry } from "./RadiologyReportEntry";

vi.mock("./api", () => ({ downloadEmrRadiologyPdf: vi.fn() }));

it("renders long released findings and requests the displayed version", async () => {
  vi.mocked(downloadEmrRadiologyPdf).mockRejectedValueOnce(new Error("403"));
  const findings = "Synthetic finding ".repeat(100);
  render(<RadiologyReportEntry language="en" patientId="patient" report={{
    report_id: "report", report_number: "RAD-1", encounter_id: "encounter",
    order_number: "ORDER-1", procedure: "Chest study", modality: "X-ray",
    findings, impression: "Synthetic impression", recommendations: "",
    version: 2, radiologist: "Demo radiologist",
    released_at: "2026-12-09T10:00:00Z", completed_at: null,
  }} />);
  const summary = screen.getByText(/Chest study.*v2/);
  expect(summary).toBeInTheDocument();
  summary.closest("details")?.setAttribute("open", "");
  expect(screen.getByText(/Synthetic finding/)).toHaveClass("whitespace-pre-wrap");
  fireEvent.click(screen.getByRole("button", { name: "Download PDF" }));
  await waitFor(() => expect(downloadEmrRadiologyPdf).toHaveBeenCalledWith("patient", "report", 2));
  expect(await screen.findByRole("alert")).toHaveTextContent("access is restricted");
});
