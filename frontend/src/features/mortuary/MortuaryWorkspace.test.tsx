import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { MortuaryWorkspace } from "./MortuaryWorkspace";
import type { MortuaryPermission } from "./api";

const { apiRequestMock } = vi.hoisted(() => ({ apiRequestMock: vi.fn() }));

vi.mock("@/lib/api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api/client")>();
  return { ...actual, apiRequest: apiRequestMock };
});

const dashboard = {
  total_records: 1,
  current_admissions: 1,
  available_storage_units: 0,
  occupied_storage_units: 0,
  reserved_storage_units: 0,
  pending_identification: 1,
  pending_documentation: 1,
  awaiting_authorization: 0,
  ready_for_release: 0,
  completed_releases: 0,
  pending_transfers: 0,
  preservation_alerts: 0,
  today_admissions: 1,
  today_releases: 0,
  filtered_count: 1,
};

const externalRecord = {
  id: "record-1",
  mortuary_number: "MOR-2026-000001",
  patient: null,
  patient_name_snapshot: "",
  external_identity_name: "Unidentified person",
  identification_tag: "TAG-001",
  identification_status: "pending",
  status: "received",
  case_status: "none",
  received_at: "2026-12-10T10:00:00Z",
  active_storage_code: null,
  mrd_clearance: { status: "not_applicable", is_cleared: false },
};

const recordsOnly: MortuaryPermission[] = [
  { resource: "records", action: "view" },
];

function configureApi() {
  apiRequestMock.mockImplementation(async (path: string) => {
    if (path === "/mortuary/dashboard/") return { data: dashboard };
    if (path.startsWith("/mortuary/records/")) return { data: [externalRecord] };
    return { data: [] };
  });
}

describe("MortuaryWorkspace permission-driven UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    apiRequestMock.mockReset();
    configureApi();
  });

  it("renders backend dashboard data and hides panels without grants", async () => {
    render(<MortuaryWorkspace permissions={recordsOnly} />);

    expect(await screen.findByText("Total mortuary records")).toBeInTheDocument();
    expect(screen.getByText("Total mortuary records").parentElement).toHaveTextContent("1");
    expect(screen.getByRole("button", { name: "Records" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Registration" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Releases" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Audit" })).not.toBeInTheDocument();
  });

  it("hides clinical review actions without the specific permission", async () => {
    render(<MortuaryWorkspace permissions={recordsOnly} />);

    fireEvent.click(await screen.findByRole("button", { name: "Records" }));
    fireEvent.click(await screen.findByRole("button", { name: "MOR-2026-000001" }));
    expect(await screen.findByRole("heading", { name: "MOR-2026-000001" })).toBeInTheDocument();
    expect(screen.queryByText(/Medical Officer review of external death declaration/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Record clinical review" })).not.toBeInTheDocument();
  });

  it("does not request protected detail lists for create-only permissions", async () => {
    const permissions: MortuaryPermission[] = [
      ...recordsOnly,
      { resource: "contact", action: "create" },
      { resource: "belongings", action: "create" },
      { resource: "document", action: "create" },
      { resource: "transfer", action: "create" },
    ];
    render(<MortuaryWorkspace permissions={permissions} />);

    fireEvent.click(await screen.findByRole("button", { name: "Records" }));
    fireEvent.click(await screen.findByRole("button", { name: "MOR-2026-000001" }));
    expect(await screen.findByRole("heading", { name: "MOR-2026-000001" })).toBeInTheDocument();
    expect(screen.getByText("Register a contact (pending authorization)")).toBeInTheDocument();
    expect(screen.getByText("Personal belongings custody")).toBeInTheDocument();
    expect(screen.getByText("Document references and clearance")).toBeInTheDocument();
    expect(screen.getByText("Authorized transfers")).toBeInTheDocument();

    const detailReadPaths = ["contacts/", "belongings/", "documents/", "transfers/"];
    for (const suffix of detailReadPaths) {
      expect(apiRequestMock.mock.calls.some(([path, options]) =>
        String(path).includes(`/records/${externalRecord.id}/${suffix}`) && !(options as RequestInit | undefined)?.method,
      )).toBe(false);
    }
  });

  it("cancels sensitive clinical review without posting", async () => {
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    const permissions: MortuaryPermission[] = [
      ...recordsOnly,
      { resource: "death_verification", action: "approve" },
    ];
    render(<MortuaryWorkspace permissions={permissions} />);

    fireEvent.click(await screen.findByRole("button", { name: "Records" }));
    fireEvent.click(await screen.findByRole("button", { name: "MOR-2026-000001" }));
    const dateField = await screen.findByLabelText(/Date and time of death/);
    fireEvent.change(dateField, { target: { value: "2026-12-10T09:30" } });
    fireEvent.change(screen.getByLabelText(/Death declaration reference/), { target: { value: "DECL-001" } });
    fireEvent.change(screen.getByLabelText(/Declaring professional reference/), { target: { value: "PRO-001" } });
    fireEvent.change(screen.getByLabelText("Review decision"), { target: { value: "verified" } });
    fireEvent.click(screen.getByRole("button", { name: "Record clinical review" }));

    await waitFor(() => expect(confirm).toHaveBeenCalledTimes(1));
    expect(apiRequestMock.mock.calls.some(([path, options]) =>
      String(path).includes("death-verification") && (options as RequestInit | undefined)?.method === "POST",
    )).toBe(false);
    confirm.mockRestore();
  });

  it("posts external death review only after confirmation", async () => {
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    const permissions: MortuaryPermission[] = [
      ...recordsOnly,
      { resource: "death_verification", action: "approve" },
    ];
    render(<MortuaryWorkspace permissions={permissions} />);

    fireEvent.click(await screen.findByRole("button", { name: "Records" }));
    fireEvent.click(await screen.findByRole("button", { name: "MOR-2026-000001" }));
    fireEvent.change(await screen.findByLabelText(/Date and time of death/), { target: { value: "2026-12-10T09:30" } });
    fireEvent.change(screen.getByLabelText(/Death declaration reference/), { target: { value: "DECL-001" } });
    fireEvent.change(screen.getByLabelText(/Declaring professional reference/), { target: { value: "PRO-001" } });
    fireEvent.change(screen.getByLabelText("Review decision"), { target: { value: "verified" } });
    fireEvent.click(screen.getByRole("button", { name: "Record clinical review" }));

    await waitFor(() => expect(apiRequestMock.mock.calls.some(([path, options]) =>
      String(path).includes("death-verification") && (options as RequestInit | undefined)?.method === "POST",
    )).toBe(true));
    confirm.mockRestore();
  });
});
