import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ProcurementWorkspace } from "./ProcurementWorkspace";

function response(data: unknown) {
  return { ok: true, json: async () => ({ data, meta: { request_id: null, timestamp: "", pagination: null }, links: null }) };
}

describe("ProcurementWorkspace", () => {
  it("lists suppliers and records a supplier through the procurement API", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(response([{ id: "sup-1", supplier_code: "SUP-1", name: "North Medical", contact_name: "", email: "", phone: "", is_active: true }]))
      .mockResolvedValueOnce(response({ id: "sup-2", supplier_code: "SUP-2", name: "South Medical", contact_name: "", email: "", phone: "", is_active: true }))
      .mockResolvedValueOnce(response([{ id: "sup-1", supplier_code: "SUP-1", name: "North Medical", contact_name: "", email: "", phone: "", is_active: true }, { id: "sup-2", supplier_code: "SUP-2", name: "South Medical", contact_name: "", email: "", phone: "", is_active: true }]));
    vi.stubGlobal("fetch", fetchMock);

    render(<ProcurementWorkspace activeTab="Suppliers" />);
    expect(await screen.findByText("North Medical")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Request JSON"), { target: { value: '{"supplier_code":"SUP-2","name":"South Medical"}' } });
    fireEvent.click(screen.getByRole("button", { name: "Save record" }));

    await waitFor(() => expect(screen.getByText("South Medical")).toBeTruthy());
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/procurement/suppliers/", expect.objectContaining({ method: "POST" }));
  });

  it("shows procurement policy boundaries and keeps FR-INV stock separate", () => {
    render(<ProcurementWorkspace activeTab="Overview" />);
    expect(screen.getByText(/Over-receipt is rejected/)).toBeTruthy();
    expect(screen.getByText(/FR-INV integration remains pending joint approval/)).toBeTruthy();
  });
});
