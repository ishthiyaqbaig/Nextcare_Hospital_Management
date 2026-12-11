import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { apiRequest } from "@/lib/api/client";
import { PharmacyQueue } from "./PharmacyQueue";

vi.mock("@/lib/api/client", () => ({ apiRequest: vi.fn() }));

it("loads the live queue and explains why stock operations are unavailable", async () => {
  vi.mocked(apiRequest).mockResolvedValue({
    data: [],
    meta: { request_id: null, timestamp: "", pagination: null },
    links: null,
  });
  render(<PharmacyQueue language="en" onOpenPrescriptions={vi.fn()} />);
  expect(await screen.findByText("No eligible prescriptions")).toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent("require FR-INV");
  expect(apiRequest).toHaveBeenCalledWith("/pharmacy/queue/?search=&page=1", expect.anything());
  expect(screen.queryByRole("button", { name: /dispense/i })).toBeNull();
});
