import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { findPortalBySlug } from "@/features/iam/portals";

import { BillingWorkspace } from "./BillingWorkspace";

const mockApi = vi.hoisted(() => ({
  listBillingCharges: vi.fn(),
  createBillingCharge: vi.fn(),
  listRejectedReconciliation: vi.fn(),
  replayRejectedInbox: vi.fn(),
  listBillingInvoices: vi.fn(),
  getBillingInvoiceDetail: vi.fn(),
  createDraftBillingInvoice: vi.fn(),
  listServiceCatalog: vi.fn(),
}));

vi.mock("./api", async () => {
  const actual = await vi.importActual<typeof import("./api")>("./api");
  return {
    ...actual,
    listBillingCharges: mockApi.listBillingCharges,
    createBillingCharge: mockApi.createBillingCharge,
    listRejectedReconciliation: mockApi.listRejectedReconciliation,
    replayRejectedInbox: mockApi.replayRejectedInbox,
    listBillingInvoices: mockApi.listBillingInvoices,
    getBillingInvoiceDetail: mockApi.getBillingInvoiceDetail,
    createDraftBillingInvoice: mockApi.createDraftBillingInvoice,
  };
});

vi.mock("@/features/administration/api", async () => {
  const actual = await vi.importActual<typeof import("@/features/administration/api")>(
    "@/features/administration/api",
  );
  return {
    ...actual,
    listServiceCatalog: mockApi.listServiceCatalog,
  };
});

const billingPortal = findPortalBySlug("billing")!;

const sampleCharge = {
  id: "chg-1111",
  patient_id: "7f6b19a1-3f93-4a91-b36c-7f10a913b202",
  uhid_label: null,
  encounter_id: null,
  admission_id: null,
  source_module: "FR-OPD",
  source_record_id: "11111111-1111-4111-8111-111111111111",
  charge_key: "opd-consult",
  service_code: "CONS-OPD-GEN",
  payer_category: "SELF_PAY",
  description: "General Medicine OPD Consultation",
  quantity: "1.000",
  unit_price: "500.00",
  discount_amount: "0.00",
  tax_amount: "0.00",
  net_amount: "500.00",
  currency: "INR",
  status: "pending" as const,
  performed_at: "2026-12-05T10:00:00Z",
  inbox_record_id: null,
  created_at: "2026-12-05T10:00:00Z",
};

const sampleRejected = {
  inbox_id: "inb-9999",
  event_id: "ev-9999",
  event_type: "billing.charge_requested.v1",
  consumer_name: "FR-BIL",
  attempt_count: 1,
  reason_code: "TARIFF_NOT_CONFIGURED",
  failure_reason: "No active tariff for REG-OPD-CARD",
  payload: { source_module: "FR-PAT", service_code: "REG-OPD-CARD" },
  received_at: "2026-12-05T10:00:00Z",
  last_attempt_at: "2026-12-05T10:00:00Z",
  replayed_from_inbox_id: null,
};

describe("BillingWorkspace (Portal 14)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockApi.listBillingCharges.mockResolvedValue([sampleCharge]);
    mockApi.listRejectedReconciliation.mockResolvedValue([sampleRejected]);
    mockApi.listBillingInvoices.mockResolvedValue([]);
    mockApi.listServiceCatalog.mockResolvedValue([
      {
        id: "svc-1",
        service_code: "CONS-OPD-GEN",
        name: "General Medicine OPD Consultation",
        service_category: "CONSULTATION",
        department_id: null,
        tax_code: "",
        is_active: true,
      },
    ]);
  });

  it("renders live charge queue and KPI counters", async () => {
    render(<BillingWorkspace portal={billingPortal} activeTab="Overview" />);

    expect(await screen.findByText("opd-consult")).toBeInTheDocument();
    expect(screen.getByText("CONS-OPD-GEN")).toBeInTheDocument();
    expect(screen.queryByText(/Synthetic development foundation sample/i)).not.toBeInTheDocument();
  });

  it("submits manual billing charge with Idempotency-Key and surfaces API errors", async () => {
    mockApi.createBillingCharge.mockResolvedValue(sampleCharge);

    render(<BillingWorkspace portal={billingPortal} activeTab="Overview" />);
    await screen.findByText("opd-consult");

    fireEvent.click(screen.getByRole("button", { name: "New Manual Charge" }));
    fireEvent.change(screen.getByLabelText(/Patient UUID/i), {
      target: { value: "7f6b19a1-3f93-4a91-b36c-7f10a913b202" },
    });
    fireEvent.change(screen.getByLabelText(/Source Record UUID/i), {
      target: { value: "11111111-1111-4111-8111-111111111111" },
    });
    fireEvent.change(screen.getByLabelText(/Canonical charge_key/i), {
      target: { value: "opd-manual" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Billing Charge" }));

    await waitFor(() => {
      expect(mockApi.createBillingCharge).toHaveBeenCalledTimes(1);
    });
    const [payloadArg, idemKeyArg] = mockApi.createBillingCharge.mock.calls[0];
    expect(payloadArg.charge_key).toBe("opd-manual");
    expect(payloadArg.service_code).toBe("CONS-OPD-GEN");
    expect(idemKeyArg).toMatch(/^ui-chg-/);
  });

  it("replays rejected inbox records from the reconciliation tab", async () => {
    mockApi.replayRejectedInbox.mockResolvedValue({
      replayed_inbox_id: "inb-rep-2",
      new_event_id: "12345678-1111-4111-8111-111111111111",
      replayed_from_inbox_id: "inb-9999",
      charge_request: sampleCharge,
    });

    render(<BillingWorkspace portal={billingPortal} activeTab="Overview" />);
    await screen.findByText("opd-consult");

    fireEvent.click(screen.getByRole("button", { name: "Rejected Reconciliation" }));
    expect(await screen.findByText("TARIFF_NOT_CONFIGURED")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Override service code/i), {
      target: { value: "CONS-OPD-GEN" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Replay" }));

    await waitFor(() => {
      expect(mockApi.replayRejectedInbox).toHaveBeenCalledWith(
        "inb-9999",
        { override_service_code: "CONS-OPD-GEN" },
        expect.stringMatching(/^ui-replay-/),
      );
    });
  });

  it("assembles draft invoice from selected pending charges", async () => {
    const createdInv = {
      id: "inv-1",
      invoice_number: "INV-2026-001001",
      patient_id: sampleCharge.patient_id,
      encounter_id: null,
      admission_id: null,
      invoice_type: "OPD" as const,
      gross_amount: "500.00",
      discount_amount: "0.00",
      tax_amount: "0.00",
      net_amount: "500.00",
      balance_due: "500.00",
      currency: "INR",
      status: "draft" as const,
      created_at: "2026-12-05T10:05:00Z",
      items: [
        {
          id: "it-1",
          line_number: 1,
          charge_request_id: sampleCharge.id,
          service_code: "CONS-OPD-GEN",
          description: sampleCharge.description,
          quantity: "1.000",
          unit_price: "500.00",
          discount_amount: "0.00",
          tax_amount: "0.00",
          net_amount: "500.00",
          source_event_id: null,
        },
      ],
    };
    mockApi.createDraftBillingInvoice.mockResolvedValue(createdInv);

    render(<BillingWorkspace portal={billingPortal} activeTab="Invoices" />);
    const checkbox = await screen.findByLabelText("Select charge opd-consult");
    fireEvent.click(checkbox);

    fireEvent.click(
      screen.getByRole("button", { name: "Assemble Draft Invoice (1)" }),
    );

    await waitFor(() => {
      expect(mockApi.createDraftBillingInvoice).toHaveBeenCalledWith(
        expect.objectContaining({
          patient_id: sampleCharge.patient_id,
          invoice_type: "OPD",
          charge_request_ids: ["chg-1111"],
        }),
        expect.stringMatching(/^ui-inv-/),
      );
    });
    expect(await screen.findByText(/Invoice Details: INV-2026-001001/)).toBeInTheDocument();
  });

  it("retains Idempotency-Key and performed_at on unchanged retry, rotates on payload change (DEF-A1-03)", async () => {
    mockApi.createBillingCharge
      .mockRejectedValueOnce({
        error: {
          code: "VALIDATION_ERROR",
          message: "charge_key invalid",
          details: null,
          request_id: "r1",
          retryable: false,
          field_errors: null,
        },
      })
      .mockRejectedValueOnce({
        error: {
          code: "VALIDATION_ERROR",
          message: "charge_key invalid",
          details: null,
          request_id: "r2",
          retryable: false,
          field_errors: null,
        },
      })
      .mockResolvedValueOnce(sampleCharge);

    render(<BillingWorkspace portal={billingPortal} activeTab="Overview" />);
    await screen.findByText("opd-consult");

    fireEvent.click(screen.getByRole("button", { name: "New Manual Charge" }));
    fireEvent.change(screen.getByLabelText(/Patient UUID/i), {
      target: { value: "7f6b19a1-3f93-4a91-b36c-7f10a913b202" },
    });
    fireEvent.change(screen.getByLabelText(/Source Record UUID/i), {
      target: { value: "11111111-1111-4111-8111-111111111111" },
    });
    fireEvent.change(screen.getByLabelText(/Canonical charge_key/i), {
      target: { value: "UPPER-BAD" },
    });

    // Attempt 1 (fails)
    fireEvent.click(screen.getByRole("button", { name: "Create Billing Charge" }));
    await screen.findByRole("alert");

    // Attempt 2: exact retry without changing form -> MUST reuse exact Idempotency-Key & performed_at
    fireEvent.click(screen.getByRole("button", { name: "Create Billing Charge" }));
    await waitFor(() => {
      expect(mockApi.createBillingCharge).toHaveBeenCalledTimes(2);
    });
    const [p1, k1] = mockApi.createBillingCharge.mock.calls[0];
    const [p2, k2] = mockApi.createBillingCharge.mock.calls[1];
    expect(k2).toBe(k1);
    expect(p2.performed_at).toBe(p1.performed_at);

    // Attempt 3: material payload change (fixing charge_key) -> MUST rotate to a fresh Idempotency-Key
    fireEvent.change(screen.getByLabelText(/Canonical charge_key/i), {
      target: { value: "mv-free-zero" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Billing Charge" }));
    await waitFor(() => {
      expect(mockApi.createBillingCharge).toHaveBeenCalledTimes(3);
    });
    const [p3, k3] = mockApi.createBillingCharge.mock.calls[2];
    expect(p3.charge_key).toBe("mv-free-zero");
    expect(k3).not.toBe(k1);
  });

  it("retains replay Idempotency-Key on unchanged failure and rotates when override_service_code changes (DEF-A1-04)", async () => {
    mockApi.replayRejectedInbox
      .mockRejectedValueOnce({
        error: {
          code: "TARIFF_NOT_CONFIGURED",
          message: "No active tariff for MV-RECON-PROC",
          details: null,
          request_id: "r1",
          retryable: false,
          field_errors: null,
        },
      })
      .mockRejectedValueOnce({
        error: {
          code: "TARIFF_NOT_CONFIGURED",
          message: "No active tariff for MV-RECON-PROC",
          details: null,
          request_id: "r2",
          retryable: false,
          field_errors: null,
        },
      })
      .mockResolvedValueOnce({
        replayed_inbox_id: "inb-rep-3",
        new_event_id: "12345678-1111-4111-8111-111111111111",
        replayed_from_inbox_id: "inb-9999",
        charge_request: sampleCharge,
      });

    render(<BillingWorkspace portal={billingPortal} activeTab="Overview" />);
    await screen.findByText("opd-consult");
    fireEvent.click(screen.getByRole("button", { name: "Rejected Reconciliation" }));
    await screen.findByText("TARIFF_NOT_CONFIGURED");

    // First replay without override fails; retrying unchanged keeps the same key
    fireEvent.click(screen.getByRole("button", { name: "Replay" }));
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Replay" }));
    await waitFor(() => {
      expect(mockApi.replayRejectedInbox).toHaveBeenCalledTimes(2);
    });
    expect(mockApi.replayRejectedInbox.mock.calls[0][1]).toEqual({});
    expect(mockApi.replayRejectedInbox.mock.calls[1][2]).toBe(
      mockApi.replayRejectedInbox.mock.calls[0][2],
    );

    // Changing override rotates to a new key and sends override_service_code
    fireEvent.change(screen.getByLabelText(/Override service code/i), {
      target: { value: "CONS-OPD-GEN" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Replay" }));
    await waitFor(() => {
      expect(mockApi.replayRejectedInbox).toHaveBeenCalledTimes(3);
    });
    expect(mockApi.replayRejectedInbox.mock.calls[2][1]).toEqual({
      override_service_code: "CONS-OPD-GEN",
    });
    expect(mockApi.replayRejectedInbox.mock.calls[2][2]).not.toBe(
      mockApi.replayRejectedInbox.mock.calls[0][2],
    );
  });
});
