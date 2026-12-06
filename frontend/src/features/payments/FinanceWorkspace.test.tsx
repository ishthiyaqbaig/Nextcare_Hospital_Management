import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { findPortalBySlug } from "@/features/iam/portals";

import { FinanceWorkspace } from "./FinanceWorkspace";

const mockPaymentsApi = vi.hoisted(() => ({
  listPaymentsPage: vi.fn(),
  getCollectionsSummary: vi.fn(),
  downloadPaymentReceiptPdf: vi.fn(),
}));

vi.mock("./api", async () => {
  const actual = await vi.importActual<typeof import("./api")>("./api");
  return {
    ...actual,
    listPaymentsPage: mockPaymentsApi.listPaymentsPage,
    getCollectionsSummary: mockPaymentsApi.getCollectionsSummary,
    downloadPaymentReceiptPdf: mockPaymentsApi.downloadPaymentReceiptPdf,
  };
});

const financePortal = findPortalBySlug("finance")!;

const samplePayment = {
  id: "pay-1111",
  payment_number: "PAY-2026-000001",
  receipt_number: "RCP-2026-000001",
  invoice_id: "inv-1111",
  invoice_number: "INV-2026-001003",
  invoice_status: "paid",
  invoice_balance_due: "0.00",
  patient_id: "7f6b19a1-3f93-4a91-b36c-7f10a913b202",
  uhid_label: "LKSH-000001",
  amount: "500.00",
  currency: "INR",
  payment_method: "upi" as const,
  transaction_reference: "UTR-9988776655",
  status: "completed" as const,
  paid_at: "2026-12-06T05:30:00Z",
  recorded_by_id: "usr-1",
  recorded_by_name: "Demo Billing",
  notes: "OPD payment",
  invoice_net_amount_snapshot: "500.00",
  invoice_balance_before: "500.00",
  invoice_balance_after: "0.00",
  created_at: "2026-12-06T05:30:00Z",
};

const sampleSummary = {
  from_date: "2026-12-06",
  to_date: "2026-12-06",
  timezone: "Asia/Kolkata",
  currency: "INR",
  refund_adjusted: false,
  note: "Gross posted receipts only (not refund-adjusted — refunds planned for A4 / Phase 2).",
  total_collected: "500.00",
  payment_count: 1,
  methods: {
    cash: { amount: "0.00", count: 0 },
    card: { amount: "0.00", count: 0 },
    upi: { amount: "500.00", count: 1 },
  },
};

describe("FinanceWorkspace (Portal 16)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockPaymentsApi.getCollectionsSummary.mockResolvedValue(sampleSummary);
    mockPaymentsApi.listPaymentsPage.mockResolvedValue({
      items: [samplePayment],
      totalCount: 1,
    });
    mockPaymentsApi.downloadPaymentReceiptPdf.mockResolvedValue(
      new Blob(["%PDF-1.4\n"], { type: "application/pdf" }),
    );
  });

  it("renders IST daily collections summary, honest refund disclosure, and receipt download on Overview", async () => {
    render(<FinanceWorkspace portal={financePortal} activeTab="Overview" />);

    expect(await screen.findByText(/Today's Collections \(IST\)/i)).toBeInTheDocument();
    expect(screen.getByText(/not refund-adjusted/i)).toBeInTheDocument();
    expect(screen.getByText("RCP-2026-000001")).toBeInTheDocument();
    expect(screen.getByText("INV-2026-001003")).toBeInTheDocument();
    expect(screen.getByText(/UTR-9988776655/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Receipt PDF" }));
    await waitFor(() => {
      expect(mockPaymentsApi.downloadPaymentReceiptPdf).toHaveBeenCalledWith(
        "pay-1111",
        true,
      );
    });
    expect(await screen.findByText(/Downloaded receipt RCP-2026-000001/i)).toBeInTheDocument();
  });

  it("applies method and IST date range filters on Ledger tab", async () => {
    render(<FinanceWorkspace portal={financePortal} activeTab="Ledger" />);

    expect(await screen.findByText(/Payments & Receipts Ledger/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Method"), {
      target: { value: "card" },
    });
    fireEvent.change(screen.getByLabelText(/From Date \(IST\)/i), {
      target: { value: "2026-12-06" },
    });
    fireEvent.change(screen.getByLabelText(/To Date \(IST\)/i), {
      target: { value: "2026-12-06" },
    });

    await waitFor(() => {
      expect(mockPaymentsApi.listPaymentsPage).toHaveBeenCalledWith(
        expect.objectContaining({
          payment_method: "card",
          from: "2026-12-06",
          to: "2026-12-06",
        }),
      );
    });
  });

  it("renders Reports date breakdown and honest Phase 2 Expenses notice", async () => {
    const { rerender } = render(
      <FinanceWorkspace portal={financePortal} activeTab="Reports" />,
    );

    expect(
      await screen.findByText(/Collections Breakdown Report \(IST\)/i),
    ).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/From \(IST\)/i), {
      target: { value: "2026-12-01" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Apply Date Range" }));
    await waitFor(() => {
      expect(mockPaymentsApi.getCollectionsSummary).toHaveBeenCalledWith(
        expect.objectContaining({ from: "2026-12-01" }),
      );
    });

    rerender(<FinanceWorkspace portal={financePortal} activeTab="Expenses" />);
    expect(await screen.findByText("Planned (Phase 2+)")).toBeInTheDocument();
  });
});
