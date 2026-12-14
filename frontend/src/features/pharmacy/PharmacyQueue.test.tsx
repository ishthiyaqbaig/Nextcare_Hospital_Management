import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { listPrescriptionsApi } from "@/features/prescriptions/api";
import { PharmacyQueue } from "./PharmacyQueue";

vi.mock("@/features/prescriptions/api", () => ({ listPrescriptionsApi: vi.fn() }));

it("loads the live queue and explains why stock operations are unavailable", async () => {
  vi.mocked(listPrescriptionsApi).mockResolvedValue({ items: [], totalCount: 0 });
  render(<PharmacyQueue language="en" onOpenPrescriptions={vi.fn()} />);
  expect(await screen.findByText("No eligible prescriptions")).toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent("No stock is decremented here");
  expect(listPrescriptionsApi).toHaveBeenCalledWith({ status: "finalized", page_size: "50" });
  expect(screen.queryByRole("button", { name: /dispense/i })).toBeNull();
});
