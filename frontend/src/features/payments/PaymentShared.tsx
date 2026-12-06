import { DataTable, type DataColumn } from "@/components/shared/DataTable";
import { CurrencyDisplay } from "@/components/shared/FormControls";
import { EmptyState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

import type { CollectionsSummary, PaymentRecord } from "./api";
import {
  formatIstDateTime,
  paymentMethodLabel,
  paymentStatusTone,
} from "./paymentUtils";

export function PaymentCollectionsSummaryGrid({
  summary,
  loading = false,
}: {
  summary: CollectionsSummary | null;
  loading?: boolean;
}) {
  const totalCollected = summary?.total_collected ?? "0.00";
  const totalCount = summary?.payment_count ?? 0;
  const cashTotal = summary?.methods?.cash?.amount ?? "0.00";
  const cardTotal = summary?.methods?.card?.amount ?? "0.00";
  const upiTotal = summary?.methods?.upi?.amount ?? "0.00";
  const periodLabel = summary
    ? `${summary.from_date} to ${summary.to_date} (${summary.timezone})`
    : "Today (IST)";

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span>Collections Window: {periodLabel}</span>
        <span>
          {summary?.note ||
            "Gross posted receipts only (not refund-adjusted — refunds planned for A4 / Phase 2)."}
        </span>
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-muted">
            Total Collected
          </div>
          <div className="mt-1 text-xl font-bold text-ink">
            {loading ? "..." : <CurrencyDisplay amount={totalCollected} />}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-muted">
            Receipts Posted
          </div>
          <div className="mt-1 text-xl font-bold text-ink">
            {loading ? "..." : totalCount}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-muted">
            Cash
          </div>
          <div className="mt-1 text-lg font-semibold text-ink">
            {loading ? "..." : <CurrencyDisplay amount={cashTotal} />}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-muted">
            Card
          </div>
          <div className="mt-1 text-lg font-semibold text-ink">
            {loading ? "..." : <CurrencyDisplay amount={cardTotal} />}
          </div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-medium uppercase tracking-wide text-muted">
            UPI
          </div>
          <div className="mt-1 text-lg font-semibold text-ink">
            {loading ? "..." : <CurrencyDisplay amount={upiTotal} />}
          </div>
        </Card>
      </div>
    </div>
  );
}

export function PaymentHistoryTable({
  payments,
  downloadingReceiptId,
  onDownloadReceipt,
  emptyTitle = "No payments recorded",
  emptyDescription = "Posted receipts for finalized invoices will appear here.",
  includeInvoiceColumn = true,
  includePatientColumn = true,
}: {
  payments: PaymentRecord[];
  downloadingReceiptId: string | null;
  onDownloadReceipt: (payment: PaymentRecord) => void;
  emptyTitle?: string;
  emptyDescription?: string;
  includeInvoiceColumn?: boolean;
  includePatientColumn?: boolean;
}) {
  if (payments.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }

  const columns: DataColumn<PaymentRecord>[] = [
    {
      key: "receipt",
      header: "Receipt #",
      render: (p) => (
        <div className="font-mono text-xs font-semibold text-ink">
          <div>{p.receipt_number}</div>
          <div className="text-[11px] font-normal text-muted">{p.payment_number}</div>
        </div>
      ),
    },
  ];

  if (includeInvoiceColumn) {
    columns.push({
      key: "invoice",
      header: "Invoice #",
      render: (p) => (
        <span className="font-mono text-xs text-ink">
          {p.invoice_number || p.invoice_id}
        </span>
      ),
    });
  }

  if (includePatientColumn) {
    columns.push({
      key: "patient",
      header: "Patient",
      render: (p) => (
        <span className="font-mono text-xs text-ink">
          {p.uhid_label || p.patient_id}
        </span>
      ),
    });
  }

  columns.push(
    {
      key: "method",
      header: "Method / Ref",
      render: (p) => (
        <div className="text-xs">
          <div className="font-medium text-ink">
            {paymentMethodLabel(p.payment_method)}
          </div>
          <div className="text-muted">
            {p.transaction_reference ? `Ref: ${p.transaction_reference}` : "Cash counter"}
          </div>
        </div>
      ),
    },
    {
      key: "amount",
      header: "Amount",
      render: (p) => (
        <div className="text-xs">
          <div className="font-semibold text-ink">
            <CurrencyDisplay amount={p.amount} />
          </div>
          <div className="text-muted">
            Bal after: <CurrencyDisplay amount={p.invoice_balance_after} />
          </div>
        </div>
      ),
    },
    {
      key: "paid_at",
      header: "Recorded (IST)",
      render: (p) => (
        <span className="text-xs text-muted">{formatIstDateTime(p.paid_at)}</span>
      ),
    },
    {
      key: "status",
      header: "Status",
      render: (p) => (
        <StatusBadge label={p.status} tone={paymentStatusTone(p.status)} />
      ),
    },
    {
      key: "actions",
      header: "Receipt PDF",
      render: (p) => (
        <Button
          type="button"
          variant="secondary"
          disabled={downloadingReceiptId === p.id}
          onClick={() => onDownloadReceipt(p)}
        >
          {downloadingReceiptId === p.id ? "Generating..." : "Receipt PDF"}
        </Button>
      ),
    },
  );

  return <DataTable columns={columns} rows={payments} rowKey={(p) => p.id} />;
}
