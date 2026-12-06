import { useCallback, useEffect, useRef, useState, type CSSProperties } from "react";

import { DataTable } from "@/components/shared/DataTable";
import {
  CurrencyDisplay,
  FormField,
  SearchInput,
} from "@/components/shared/FormControls";
import { ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { extractApiErrorMessage } from "@/features/administration/api";
import { PortalArt } from "@/features/iam/PortalArt";
import type { V4PortalMeta } from "@/features/iam/portals";

import {
  downloadPaymentReceiptPdf,
  getCollectionsSummary,
  listPaymentsPage,
  type CollectionsSummary,
  type PaymentMethod,
  type PaymentRecord,
} from "./api";
import {
  PaymentCollectionsSummaryGrid,
  PaymentHistoryTable,
} from "./PaymentShared";
import {
  PAYMENT_INPUT_CLASS,
  PAYMENT_SELECT_CLASS,
  paymentMethodLabel,
  triggerBlobDownload,
} from "./paymentUtils";

interface FinanceWorkspaceProps {
  portal: V4PortalMeta;
  activeTab: string;
}

function getTodayIstDateString(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

export function FinanceWorkspace({ portal, activeTab }: FinanceWorkspaceProps) {
  const [initialLoading, setInitialLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [todaySummary, setTodaySummary] = useState<CollectionsSummary | null>(null);
  const [recentPayments, setRecentPayments] = useState<PaymentRecord[]>([]);

  // Ledger tab filters
  const [ledgerPayments, setLedgerPayments] = useState<PaymentRecord[]>([]);
  const [ledgerCount, setLedgerCount] = useState(0);
  const [ledgerSearch, setLedgerSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [methodFilter, setMethodFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");

  // Reports tab state
  const [reportFrom, setReportFrom] = useState(() => getTodayIstDateString());
  const [reportTo, setReportTo] = useState(() => getTodayIstDateString());
  const [reportSummary, setReportSummary] = useState<CollectionsSummary | null>(null);
  const [reportLoading, setReportLoading] = useState(false);

  const [downloadingReceiptId, setDownloadingReceiptId] = useState<string | null>(null);
  const ledgerReqSeqRef = useRef(0);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(ledgerSearch.trim());
    }, 250);
    return () => window.clearTimeout(timer);
  }, [ledgerSearch]);

  const fetchOverviewData = useCallback(async () => {
    setError(null);
    const [summaryRes, recentRes] = await Promise.all([
      getCollectionsSummary(),
      listPaymentsPage({ page_size: "10" }),
    ]);
    setTodaySummary(summaryRes);
    setRecentPayments(recentRes.items);
  }, []);

  const fetchLedgerData = useCallback(async () => {
    const seq = ++ledgerReqSeqRef.current;
    setRefreshing(true);
    setError(null);
    try {
      const page = await listPaymentsPage({
        search: debouncedSearch || undefined,
        payment_method: methodFilter || undefined,
        status: statusFilter || undefined,
        from: fromDate || undefined,
        to: toDate || undefined,
        page_size: "50",
      });
      if (seq !== ledgerReqSeqRef.current) return;
      setLedgerPayments(page.items);
      setLedgerCount(page.totalCount);
    } catch (err) {
      if (seq !== ledgerReqSeqRef.current) return;
      setError(extractApiErrorMessage(err));
    } finally {
      if (seq === ledgerReqSeqRef.current) {
        setRefreshing(false);
      }
    }
  }, [debouncedSearch, fromDate, methodFilter, statusFilter, toDate]);

  const fetchReportRange = useCallback(async (fromVal: string, toVal: string) => {
    setReportLoading(true);
    setError(null);
    try {
      const summary = await getCollectionsSummary({
        from: fromVal || undefined,
        to: toVal || undefined,
      });
      setReportSummary(summary);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setReportLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    void fetchOverviewData()
      .catch((err) => {
        if (active) setError(extractApiErrorMessage(err));
      })
      .finally(() => {
        if (active) setInitialLoading(false);
      });
    return () => {
      active = false;
    };
  }, [fetchOverviewData]);

  useEffect(() => {
    void fetchLedgerData();
  }, [fetchLedgerData]);

  useEffect(() => {
    if (activeTab === "Reports" && !reportSummary && !reportLoading) {
      void fetchReportRange(reportFrom, reportTo);
    }
  }, [activeTab, fetchReportRange, reportFrom, reportLoading, reportSummary, reportTo]);

  const handleDownloadReceipt = useCallback(async (payment: PaymentRecord) => {
    setDownloadingReceiptId(payment.id);
    setError(null);
    try {
      const blob = await downloadPaymentReceiptPdf(payment.id, true);
      triggerBlobDownload(blob, `${payment.receipt_number}.pdf`);
      setSuccessMsg(`Downloaded receipt ${payment.receipt_number}.`);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setDownloadingReceiptId(null);
    }
  }, []);

  const handleRefreshAll = useCallback(async () => {
    setRefreshing(true);
    setError(null);
    try {
      await Promise.all([
        fetchOverviewData(),
        fetchLedgerData(),
        activeTab === "Reports" ? fetchReportRange(reportFrom, reportTo) : Promise.resolve(),
      ]);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setRefreshing(false);
    }
  }, [activeTab, fetchLedgerData, fetchOverviewData, fetchReportRange, reportFrom, reportTo]);

  if (initialLoading) {
    return <LoadingState message="Loading finance collections and receipts..." />;
  }

  const effectiveSummary = reportSummary ?? todaySummary;
  const methodRows: { method: PaymentMethod; count: number; total: string }[] = [
    {
      method: "cash",
      count: effectiveSummary?.methods?.cash?.count ?? 0,
      total: effectiveSummary?.methods?.cash?.amount ?? "0.00",
    },
    {
      method: "card",
      count: effectiveSummary?.methods?.card?.count ?? 0,
      total: effectiveSummary?.methods?.card?.amount ?? "0.00",
    },
    {
      method: "upi",
      count: effectiveSummary?.methods?.upi?.count ?? 0,
      total: effectiveSummary?.methods?.upi?.amount ?? "0.00",
    },
  ];

  return (
    <div className="space-y-5">
      <section
        className="v4-hero flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-7 text-white"
        style={{ "--nc-accent": portal.accent } as CSSProperties}
      >
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-indigo-100">
            REVENUE CYCLE • FR-PAY COLLECTIONS WORKSPACE
          </small>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h2 className="text-2xl md:text-3xl font-bold">{portal.name} workspace</h2>
            <StatusBadge label="IST Daily Collections" tone="ok" />
          </div>
          <p className="mt-2 text-sm text-indigo-50">
            Posted patient receipts, payment ledger, and IST daily collections reporting.
          </p>
          <div className="mt-4">
            <Button
              type="button"
              variant="secondary"
              disabled={refreshing}
              onClick={() => void handleRefreshAll()}
            >
              {refreshing ? "Refreshing..." : "Refresh"}
            </Button>
          </div>
        </div>
        <PortalArt portal={portal} />
      </section>

      {error && <ErrorState message={error} />}

      {successMsg && (
        <div
          role="status"
          className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-200"
        >
          {successMsg}
        </div>
      )}

      {activeTab === "Overview" && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <h3 className="text-base font-semibold text-ink">
              Today&apos;s Collections (IST)
            </h3>
            <PaymentCollectionsSummaryGrid summary={todaySummary} />
          </Card>

          <Card className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold text-ink">
                Recent Posted Receipts
              </h3>
              <span className="text-xs text-muted">
                Showing latest {recentPayments.length} receipts
              </span>
            </div>
            <PaymentHistoryTable
              payments={recentPayments}
              downloadingReceiptId={downloadingReceiptId}
              onDownloadReceipt={(p) => void handleDownloadReceipt(p)}
              emptyTitle="No collections posted yet"
              emptyDescription="Recorded payments from Billing appear immediately in Finance collections."
            />
          </Card>
        </div>
      )}

      {activeTab === "Ledger" && (
        <Card className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-ink">
              Payments &amp; Receipts Ledger
            </h3>
            <span className="text-xs text-muted">
              {ledgerCount} matching record{ledgerCount === 1 ? "" : "s"}
            </span>
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-6">
            <div className="md:col-span-2">
              <FormField label="Search ledger" id="finance-ledger-search">
                <SearchInput
                  id="finance-ledger-search"
                  value={ledgerSearch}
                  onChange={setLedgerSearch}
                  placeholder="Search receipt #, payment #, invoice #, reference..."
                  ariaLabel="Search ledger"
                />
              </FormField>
            </div>
            <FormField label="Method" id="finance-method-filter">
              <select
                id="finance-method-filter"
                value={methodFilter}
                onChange={(e) => setMethodFilter(e.target.value)}
                className={PAYMENT_SELECT_CLASS}
              >
                <option value="">All methods</option>
                <option value="cash">Cash</option>
                <option value="card">Card</option>
                <option value="upi">UPI</option>
              </select>
            </FormField>
            <FormField label="Status" id="finance-status-filter">
              <select
                id="finance-status-filter"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className={PAYMENT_SELECT_CLASS}
              >
                <option value="">All statuses</option>
                <option value="completed">Completed</option>
                <option value="reversed">Reversed</option>
                <option value="refunded">Refunded</option>
              </select>
            </FormField>
            <FormField label="From Date (IST)" id="finance-from-date">
              <input
                id="finance-from-date"
                type="date"
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
                className={PAYMENT_INPUT_CLASS}
              />
            </FormField>
            <FormField label="To Date (IST)" id="finance-to-date">
              <input
                id="finance-to-date"
                type="date"
                value={toDate}
                onChange={(e) => setToDate(e.target.value)}
                className={PAYMENT_INPUT_CLASS}
              />
            </FormField>
          </div>

          {(ledgerSearch || methodFilter || statusFilter || fromDate || toDate) && (
            <div>
              <Button
                type="button"
                variant="secondary"
                onClick={() => {
                  setLedgerSearch("");
                  setMethodFilter("");
                  setStatusFilter("");
                  setFromDate("");
                  setToDate("");
                }}
              >
                Clear Ledger Filters
              </Button>
            </div>
          )}

          <PaymentHistoryTable
            payments={ledgerPayments}
            downloadingReceiptId={downloadingReceiptId}
            onDownloadReceipt={(p) => void handleDownloadReceipt(p)}
            emptyTitle="No matching receipts"
            emptyDescription="Adjust the search or IST date range filters to inspect posted payments."
          />
        </Card>
      )}

      {activeTab === "Reports" && (
        <div className="space-y-4">
          <Card className="space-y-4">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h3 className="text-base font-semibold text-ink">
                  Collections Breakdown Report (IST)
                </h3>
                <p className="text-xs text-muted">
                  Inspect payment totals by method over an IST business date window.
                </p>
              </div>
              <div className="flex flex-wrap items-end gap-3">
                <FormField label="From (IST)" id="report-from-date">
                  <input
                    id="report-from-date"
                    type="date"
                    value={reportFrom}
                    onChange={(e) => setReportFrom(e.target.value)}
                    className={PAYMENT_INPUT_CLASS}
                  />
                </FormField>
                <FormField label="To (IST)" id="report-to-date">
                  <input
                    id="report-to-date"
                    type="date"
                    value={reportTo}
                    onChange={(e) => setReportTo(e.target.value)}
                    className={PAYMENT_INPUT_CLASS}
                  />
                </FormField>
                <Button
                  type="button"
                  disabled={reportLoading}
                  onClick={() => void fetchReportRange(reportFrom, reportTo)}
                >
                  {reportLoading ? "Running..." : "Apply Date Range"}
                </Button>
              </div>
            </div>

            <PaymentCollectionsSummaryGrid
              summary={effectiveSummary}
              loading={reportLoading}
            />

            <DataTable
              columns={[
                {
                  key: "method",
                  header: "Payment Method",
                  render: (row) => (
                    <span className="font-medium text-ink">
                      {paymentMethodLabel(row.method)}
                    </span>
                  ),
                },
                {
                  key: "count",
                  header: "Receipt Count",
                  render: (row) => row.count,
                },
                {
                  key: "total",
                  header: "Total Collected (INR)",
                  render: (row) => <CurrencyDisplay amount={row.total} />,
                },
              ]}
              rows={methodRows}
              rowKey={(row) => row.method}
            />
          </Card>
        </div>
      )}

      {activeTab === "Expenses" && (
        <Card className="space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-semibold">Expenses &amp; Disbursements</h3>
            <StatusBadge label="Planned (Phase 2+)" tone="warn" />
          </div>
          <p className="text-sm text-muted">
            Hospital expense vouchers, vendor payouts, and refund adjustments are planned
            for subsequent phases (A4 / Phase 2+) and are intentionally inactive here.
          </p>
        </Card>
      )}
    </div>
  );
}
