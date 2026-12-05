import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type CSSProperties,
  type FormEvent,
} from "react";

import { DataTable } from "@/components/shared/DataTable";
import {
  CurrencyDisplay,
  FormField,
  SearchInput,
} from "@/components/shared/FormControls";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  extractApiErrorMessage,
  listServiceCatalog,
  type AdminServiceCatalogItem,
} from "@/features/administration/api";
import { PortalArt } from "@/features/iam/PortalArt";
import type { V4PortalMeta } from "@/features/iam/portals";

import {
  createBillingCharge,
  createDraftBillingInvoice,
  generateIdempotencyKey,
  getBillingInvoiceDetail,
  listBillingCharges,
  listBillingInvoices,
  listRejectedReconciliation,
  replayRejectedInbox,
  type BillingChargeRequest,
  type BillingInvoice,
  type BillingInvoiceType,
  type RejectedInboxItem,
} from "./api";

type OverviewSection = "charges" | "create-charge" | "reconciliation";

const OVERVIEW_SUBTABS: { key: OverviewSection; label: string }[] = [
  { key: "charges", label: "Charge Queue" },
  { key: "create-charge", label: "New Manual Charge" },
  { key: "reconciliation", label: "Rejected Reconciliation" },
];

function chargeStatusTone(status: BillingChargeRequest["status"]): "ok" | "warn" | "error" {
  if (status === "invoiced") return "ok";
  if (status === "pending") return "warn";
  return "error";
}

function invoiceStatusTone(status: BillingInvoice["status"]): "ok" | "warn" | "error" {
  if (status === "paid" || status === "final") return "ok";
  if (status === "cancelled") return "error";
  return "warn";
}

export function BillingWorkspace({
  portal,
  activeTab,
}: {
  portal: V4PortalMeta;
  activeTab: string;
}) {
  const [section, setSection] = useState<OverviewSection>("charges");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [charges, setCharges] = useState<BillingChargeRequest[]>([]);
  const [rejectedItems, setRejectedItems] = useState<RejectedInboxItem[]>([]);
  const [invoices, setInvoices] = useState<BillingInvoice[]>([]);
  const [services, setServices] = useState<AdminServiceCatalogItem[]>([]);
  const [selectedInvoice, setSelectedInvoice] = useState<BillingInvoice | null>(null);

  // Filters
  const [chargeSearch, setChargeSearch] = useState("");
  const [chargeStatusFilter, setChargeStatusFilter] = useState("");
  const [invoiceStatusFilter, setInvoiceStatusFilter] = useState("");
  const [reconcileFilter, setReconcileFilter] = useState("");

  // Manual Charge Creation Form
  const [patientId, setPatientId] = useState("");
  const [sourceModule, setSourceModule] = useState("FR-BIL");
  const [sourceRecordId, setSourceRecordId] = useState("");
  const [chargeKey, setChargeKey] = useState("");
  const [serviceCode, setServiceCode] = useState("");
  const [quantity, setQuantity] = useState("1.000");
  const [discountAmount, setDiscountAmount] = useState("0.00");
  const [description, setDescription] = useState("");
  const [chargeIdemKey, setChargeIdemKey] = useState(() =>
    generateIdempotencyKey("ui-chg"),
  );
  const [submittingCharge, setSubmittingCharge] = useState(false);

  // Reconciliation replay overrides per inbox row & operation-scoped idempotency tracking
  const [overrideServiceMap, setOverrideServiceMap] = useState<Record<string, string>>(
    {},
  );
  const [replayingId, setReplayingId] = useState<string | null>(null);
  const [lastChargeAttempt, setLastChargeAttempt] = useState<{
    key: string;
    fingerprint: string;
    performedAt: string;
  } | null>(null);
  const [replayAttemptMap, setReplayAttemptMap] = useState<
    Record<string, { key: string; override: string }>
  >({});
  const [invoiceAttempt, setInvoiceAttempt] = useState<{
    key: string;
    fingerprint: string;
  } | null>(null);

  // Draft Invoice assembly selection
  const [selectedChargeIds, setSelectedChargeIds] = useState<string[]>([]);
  const [invoiceType, setInvoiceType] = useState<BillingInvoiceType>("OPD");
  const [creatingInvoice, setCreatingInvoice] = useState(false);

  const loadBillingData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [chargesData, rejectedData, invoicesData, catalogData] = await Promise.all([
        listBillingCharges({
          search: chargeSearch || undefined,
          status: chargeStatusFilter || undefined,
        }),
        listRejectedReconciliation({
          source_module: reconcileFilter || undefined,
        }),
        listBillingInvoices({
          status: invoiceStatusFilter || undefined,
        }),
        listServiceCatalog().catch(() => [] as AdminServiceCatalogItem[]),
      ]);
      setCharges(chargesData);
      setRejectedItems(rejectedData);
      setInvoices(invoicesData);
      setServices(catalogData);
      if (catalogData.length > 0) {
        setServiceCode((prev) => prev || catalogData[0].service_code);
      }
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [chargeSearch, chargeStatusFilter, invoiceStatusFilter, reconcileFilter]);

  useEffect(() => {
    void loadBillingData();
  }, [loadBillingData]);

  const pendingCharges = useMemo(
    () => charges.filter((c) => c.status === "pending"),
    [charges],
  );

  const selectedCharges = useMemo(
    () => pendingCharges.filter((c) => selectedChargeIds.includes(c.id)),
    [pendingCharges, selectedChargeIds],
  );

  const selectedPatientId = useMemo(() => {
    if (selectedCharges.length === 0) return null;
    return selectedCharges[0].patient_id;
  }, [selectedCharges]);

  const draftChargeFingerprint = useMemo(
    () =>
      JSON.stringify({
        patient_id: patientId.trim(),
        source_module: sourceModule.trim(),
        source_record_id: sourceRecordId.trim(),
        charge_key: chargeKey,
        service_code: serviceCode.trim(),
        quantity: quantity.trim(),
        discount_amount: discountAmount.trim() || "0.00",
        description: description.trim(),
      }),
    [
      patientId,
      sourceModule,
      sourceRecordId,
      chargeKey,
      serviceCode,
      quantity,
      discountAmount,
      description,
    ],
  );

  // Rotate manual charge Idempotency-Key automatically when payload changes after an attempt
  useEffect(() => {
    if (
      lastChargeAttempt !== null &&
      lastChargeAttempt.fingerprint !== draftChargeFingerprint
    ) {
      setLastChargeAttempt(null);
      setChargeIdemKey(generateIdempotencyKey("ui-chg"));
    }
  }, [draftChargeFingerprint, lastChargeAttempt]);

  async function handleCreateCharge(e: FormEvent) {
    e.preventDefault();
    if (submittingCharge) return;
    setError(null);
    setNotice(null);
    setSubmittingCharge(true);

    const samePayloadRetry =
      lastChargeAttempt !== null &&
      lastChargeAttempt.fingerprint === draftChargeFingerprint;
    const effectiveKey = samePayloadRetry
      ? lastChargeAttempt.key
      : lastChargeAttempt !== null
        ? generateIdempotencyKey("ui-chg")
        : chargeIdemKey.trim() || generateIdempotencyKey("ui-chg");
    const effectivePerformedAt = samePayloadRetry
      ? lastChargeAttempt.performedAt
      : new Date().toISOString();

    if (!samePayloadRetry) {
      setChargeIdemKey(effectiveKey);
      setLastChargeAttempt({
        key: effectiveKey,
        fingerprint: draftChargeFingerprint,
        performedAt: effectivePerformedAt,
      });
    }

    try {
      const created = await createBillingCharge(
        {
          patient_id: patientId.trim(),
          source_module: sourceModule.trim(),
          source_record_id: sourceRecordId.trim(),
          charge_key: chargeKey,
          service_code: serviceCode.trim(),
          quantity: quantity.trim(),
          discount_amount: discountAmount.trim() || "0.00",
          description: description.trim() || undefined,
          performed_at: effectivePerformedAt,
        },
        effectiveKey,
      );
      setNotice(
        `Charge '${created.charge_key}' posted (${created.service_code}, INR ${created.net_amount}).`,
      );
      setChargeKey("");
      setDescription("");
      setLastChargeAttempt(null);
      setChargeIdemKey(generateIdempotencyKey("ui-chg"));
      setSection("charges");
      await loadBillingData();
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setSubmittingCharge(false);
    }
  }

  async function handleReplayInbox(item: RejectedInboxItem) {
    if (replayingId) return;
    setError(null);
    setNotice(null);
    setReplayingId(item.inbox_id);

    const override = (overrideServiceMap[item.inbox_id] || "").trim();
    const prior = replayAttemptMap[item.inbox_id];
    const effectiveKey =
      prior && prior.override === override
        ? prior.key
        : generateIdempotencyKey("ui-replay");

    setReplayAttemptMap((prev) => ({
      ...prev,
      [item.inbox_id]: { key: effectiveKey, override },
    }));

    try {
      const res = await replayRejectedInbox(
        item.inbox_id,
        override ? { override_service_code: override } : {},
        effectiveKey,
      );
      setReplayAttemptMap((prev) => {
        const next = { ...prev };
        delete next[item.inbox_id];
        return next;
      });
      setNotice(
        `Inbox event replayed (${res.new_event_id.slice(0, 8)}…) -> Charge posted.`,
      );
      await loadBillingData();
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setReplayingId(null);
    }
  }

  function toggleChargeSelection(charge: BillingChargeRequest) {
    setSelectedChargeIds((prev) => {
      if (prev.includes(charge.id)) {
        return prev.filter((id) => id !== charge.id);
      }
      if (selectedPatientId && charge.patient_id !== selectedPatientId) {
        setError("All selected charges for a draft invoice must belong to one patient.");
        return prev;
      }
      setError(null);
      return [...prev, charge.id];
    });
  }

  async function handleAssembleDraftInvoice() {
    if (selectedCharges.length === 0 || !selectedPatientId || creatingInvoice) return;
    setError(null);
    setNotice(null);
    setCreatingInvoice(true);

    const fingerprint = JSON.stringify({
      patient_id: selectedPatientId,
      invoice_type: invoiceType,
      charge_request_ids: selectedCharges.map((c) => c.id),
      encounter_id: selectedCharges[0].encounter_id,
    });
    const effectiveKey =
      invoiceAttempt && invoiceAttempt.fingerprint === fingerprint
        ? invoiceAttempt.key
        : generateIdempotencyKey("ui-inv");
    setInvoiceAttempt({ key: effectiveKey, fingerprint });

    try {
      const created = await createDraftBillingInvoice(
        {
          patient_id: selectedPatientId,
          invoice_type: invoiceType,
          charge_request_ids: selectedCharges.map((c) => c.id),
          encounter_id: selectedCharges[0].encounter_id,
        },
        effectiveKey,
      );
      setInvoiceAttempt(null);
      setSelectedChargeIds([]);
      setSelectedInvoice(created);
      setNotice(
        `Draft invoice ${created.invoice_number} created (Net INR ${created.net_amount}).`,
      );
      await loadBillingData();
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setCreatingInvoice(false);
    }
  }

  async function handleInspectInvoice(invoiceId: string) {
    setError(null);
    try {
      const detail = await getBillingInvoiceDetail(invoiceId);
      setSelectedInvoice(detail);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    }
  }

  return (
    <div className="space-y-5">
      <section
        className="v4-hero flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-7 text-white"
        style={{ "--nc-accent": portal.accent } as CSSProperties}
      >
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
            REVENUE CYCLE • FR-BIL LIVE WORKSPACE
          </small>
          <h2 className="mt-2 text-2xl md:text-3xl font-bold">{portal.name} workspace</h2>
          <p className="mt-2 text-sm text-[#e1f6f6]">
            Authoritative tariff pricing, reconciliation DLQ replay, and draft invoice assembly.
          </p>
        </div>
        <PortalArt portal={portal} />
      </section>

      {error && (
        <ErrorState
          title="Billing operation error"
          message={error}
          onRetry={() => void loadBillingData()}
        />
      )}

      {notice && (
        <Card className="border-emerald-200 bg-emerald-50 text-emerald-950 p-3 text-sm">
          {notice}
        </Card>
      )}

      {activeTab === "Overview" && (
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <Card className="p-4">
              <div className="text-xs text-muted uppercase">Pending Charges</div>
              <div className="mt-1 text-2xl font-bold">{pendingCharges.length}</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-muted uppercase">Rejected Reconciliation</div>
              <div className="mt-1 text-2xl font-bold">{rejectedItems.length}</div>
            </Card>
            <Card className="p-4">
              <div className="text-xs text-muted uppercase">Draft Invoices</div>
              <div className="mt-1 text-2xl font-bold">
                {invoices.filter((i) => i.status === "draft").length}
              </div>
            </Card>
          </div>

          <div className="flex flex-wrap gap-2">
            {OVERVIEW_SUBTABS.map((tab) => (
              <Button
                key={tab.key}
                type="button"
                variant={section === tab.key ? "default" : "secondary"}
                onClick={() => setSection(tab.key)}
              >
                {tab.label}
              </Button>
            ))}
          </div>

          {loading ? (
            <LoadingState message="Loading live billing data..." />
          ) : section === "charges" ? (
            <Card className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <SearchInput
                  value={chargeSearch}
                  onChange={setChargeSearch}
                  placeholder="Search service, charge key, or module..."
                />
                <div className="flex items-center gap-2">
                  <label htmlFor="charge-status-filter" className="text-xs text-muted">
                    Status
                  </label>
                  <select
                    id="charge-status-filter"
                    value={chargeStatusFilter}
                    onChange={(e) => setChargeStatusFilter(e.target.value)}
                    className="rounded-md border px-2 py-1.5 text-sm bg-background"
                  >
                    <option value="">All statuses</option>
                    <option value="pending">pending</option>
                    <option value="invoiced">invoiced</option>
                    <option value="reversed">reversed</option>
                    <option value="on_hold_tariff">on_hold_tariff</option>
                  </select>
                </div>
              </div>

              {charges.length === 0 ? (
                <EmptyState
                  title="No billing charges found"
                  description="Create a manual charge or consume billing.charge_requested.v1 outbox events."
                />
              ) : (
                <DataTable
                  columns={[
                    {
                      key: "charge_key",
                      header: "Charge Key",
                      render: (r) => (
                        <div>
                          <div className="font-mono text-xs font-medium">{r.charge_key}</div>
                          <div className="text-xs text-muted">{r.source_module}</div>
                        </div>
                      ),
                    },
                    {
                      key: "service_code",
                      header: "Service",
                      render: (r) => (
                        <div>
                          <div className="font-medium">{r.service_code}</div>
                          <div className="text-xs text-muted">{r.description}</div>
                        </div>
                      ),
                    },
                    {
                      key: "patient",
                      header: "Patient Ref",
                      render: (r) => (
                        <span className="font-mono text-xs">
                          {r.uhid_label || `${r.patient_id.slice(0, 8)}…`}
                        </span>
                      ),
                    },
                    {
                      key: "unit_price",
                      header: "Tariff (INR)",
                      render: (r) => <CurrencyDisplay amount={r.unit_price} />,
                    },
                    {
                      key: "net_amount",
                      header: "Net (INR)",
                      render: (r) => <CurrencyDisplay amount={r.net_amount} />,
                    },
                    {
                      key: "status",
                      header: "Status",
                      render: (r) => (
                        <StatusBadge
                          label={r.status}
                          tone={chargeStatusTone(r.status)}
                        />
                      ),
                    },
                  ]}
                  rows={charges}
                  rowKey={(r) => r.id}
                />
              )}
            </Card>
          ) : section === "create-charge" ? (
            <Card className="space-y-4">
              <div>
                <h3 className="text-base font-semibold">Manual Billing Charge Request</h3>
                <p className="text-xs text-muted">
                  Unit prices resolve strictly on the server from active FR-ADM INR tariffs
                  (explicit 0.00 free service permitted; missing tariff rejects 422).
                </p>
              </div>
              <form className="grid gap-4 md:grid-cols-2" onSubmit={handleCreateCharge}>
                <FormField label="Patient UUID" id="bill-patient-id" required>
                  <input
                    id="bill-patient-id"
                    value={patientId}
                    onChange={(e) => setPatientId(e.target.value)}
                    placeholder="e.g. 7f6b19a1-3f93-4a91-b36c-7f10a913b202"
                    className="w-full rounded-md border px-3 py-2 text-sm"
                    required
                  />
                </FormField>

                <FormField label="Source Module" id="bill-source-module" required>
                  <input
                    id="bill-source-module"
                    value={sourceModule}
                    onChange={(e) => setSourceModule(e.target.value)}
                    className="w-full rounded-md border px-3 py-2 text-sm"
                    required
                  />
                </FormField>

                <FormField label="Source Record UUID" id="bill-source-record-id" required>
                  <input
                    id="bill-source-record-id"
                    value={sourceRecordId}
                    onChange={(e) => setSourceRecordId(e.target.value)}
                    placeholder="Encounter, dispense, or order UUID"
                    className="w-full rounded-md border px-3 py-2 text-sm"
                    required
                  />
                </FormField>

                <FormField
                  label="Canonical charge_key"
                  id="bill-charge-key"
                  help="Lowercase 1..80 matching ^[a-z0-9][a-z0-9._:-]*$ (no default)."
                  required
                >
                  <input
                    id="bill-charge-key"
                    value={chargeKey}
                    onChange={(e) => setChargeKey(e.target.value)}
                    placeholder="e.g. opd-consult or reg-card"
                    className="w-full rounded-md border px-3 py-2 text-sm font-mono"
                    required
                  />
                </FormField>

                <FormField label="Service Code" id="bill-service-code" required>
                  {services.length > 0 ? (
                    <select
                      id="bill-service-code"
                      value={serviceCode}
                      onChange={(e) => setServiceCode(e.target.value)}
                      className="w-full rounded-md border px-3 py-2 text-sm bg-background"
                      required
                    >
                      {services.map((s) => (
                        <option key={s.id} value={s.service_code}>
                          {s.service_code} — {s.name}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      id="bill-service-code"
                      value={serviceCode}
                      onChange={(e) => setServiceCode(e.target.value)}
                      placeholder="CONS-OPD-GEN"
                      className="w-full rounded-md border px-3 py-2 text-sm"
                      required
                    />
                  )}
                </FormField>

                <FormField label="Quantity" id="bill-quantity" required>
                  <input
                    id="bill-quantity"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    className="w-full rounded-md border px-3 py-2 text-sm"
                    required
                  />
                </FormField>

                <FormField label="Discount (INR)" id="bill-discount">
                  <input
                    id="bill-discount"
                    value={discountAmount}
                    onChange={(e) => setDiscountAmount(e.target.value)}
                    className="w-full rounded-md border px-3 py-2 text-sm"
                  />
                </FormField>

                <FormField label="Idempotency-Key" id="bill-idem-key" required>
                  <input
                    id="bill-idem-key"
                    value={chargeIdemKey}
                    onChange={(e) => setChargeIdemKey(e.target.value)}
                    className="w-full rounded-md border px-3 py-2 text-sm font-mono"
                    required
                  />
                </FormField>

                <div className="md:col-span-2">
                  <FormField label="Description" id="bill-description">
                    <input
                      id="bill-description"
                      value={description}
                      onChange={(e) => setDescription(e.target.value)}
                      placeholder="Optional line description"
                      className="w-full rounded-md border px-3 py-2 text-sm"
                    />
                  </FormField>
                </div>

                <div className="md:col-span-2 flex justify-end gap-2">
                  <Button type="submit" disabled={submittingCharge}>
                    {submittingCharge ? "Posting charge..." : "Create Billing Charge"}
                  </Button>
                </div>
              </form>
            </Card>
          ) : (
            <Card className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-semibold">
                    Rejected Integration Reconciliation Queue
                  </h3>
                  <p className="text-xs text-muted">
                    Failed events preserved cleanly without partial charges. Configure missing
                    tariffs or specify an override service code, then replay.
                  </p>
                </div>
                <SearchInput
                  value={reconcileFilter}
                  onChange={setReconcileFilter}
                  placeholder="Filter source_module (e.g. FR-PAT)..."
                />
              </div>

              {rejectedItems.length === 0 ? (
                <EmptyState
                  title="No rejected inbox events"
                  description="All billing integration events have been processed cleanly."
                />
              ) : (
                <DataTable
                  columns={[
                    {
                      key: "reason",
                      header: "Failure Reason",
                      render: (r) => (
                        <div className="space-y-1">
                          <StatusBadge label={r.reason_code || "REJECTED"} tone="error" />
                          <div className="text-xs text-muted">{r.failure_reason}</div>
                        </div>
                      ),
                    },
                    {
                      key: "event",
                      header: "Event / Failed Service",
                      render: (r) => {
                        const failedSvc =
                          typeof r.payload?.service_code === "string"
                            ? r.payload.service_code
                            : "unknown";
                        const failedKey =
                          typeof r.payload?.charge_key === "string"
                            ? r.payload.charge_key
                            : "";
                        return (
                          <div>
                            <div className="font-mono text-xs font-medium">
                              {failedSvc}
                              {failedKey ? ` • ${failedKey}` : ""}
                            </div>
                            <div className="text-xs text-muted">
                              {r.event_id.slice(0, 8)}… • {r.consumer_name} • attempts:{" "}
                              {r.attempt_count}
                            </div>
                          </div>
                        );
                      },
                    },
                    {
                      key: "override",
                      header: "Override Service Code",
                      render: (r) => (
                        <div className="space-y-1">
                          <input
                            list={`override-services-${r.inbox_id}`}
                            aria-label={`Override service code for ${r.inbox_id}`}
                            value={overrideServiceMap[r.inbox_id] ?? ""}
                            onChange={(e) =>
                              setOverrideServiceMap((prev) => ({
                                ...prev,
                                [r.inbox_id]: e.target.value,
                              }))
                            }
                            placeholder="Optional e.g. CONS-OPD-GEN"
                            className="w-52 rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs font-mono text-ink"
                          />
                          {services.length > 0 && (
                            <datalist id={`override-services-${r.inbox_id}`}>
                              {services.map((s) => (
                                <option key={s.id} value={s.service_code}>
                                  {s.name}
                                </option>
                              ))}
                            </datalist>
                          )}
                        </div>
                      ),
                    },
                    {
                      key: "action",
                      header: "Replay",
                      render: (r) => (
                        <Button
                          type="button"
                          disabled={replayingId === r.inbox_id}
                          onClick={() => void handleReplayInbox(r)}
                        >
                          {replayingId === r.inbox_id ? "Replaying..." : "Replay"}
                        </Button>
                      ),
                    },
                  ]}
                  rows={rejectedItems}
                  rowKey={(r) => r.inbox_id}
                />
              )}
            </Card>
          )}
        </div>
      )}

      {activeTab === "Invoices" && (
        <div className="space-y-5">
          {loading ? (
            <LoadingState message="Loading draft invoices and pending charges..." />
          ) : (
            <>
              <Card className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="text-base font-semibold">Draft Invoice Assembly</h3>
                    <p className="text-xs text-muted">
                      Select one or more pending charges for a single patient to allocate an
                      INV sequence draft invoice.
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <label htmlFor="draft-inv-type" className="text-xs text-muted">
                      Invoice Type
                    </label>
                    <select
                      id="draft-inv-type"
                      value={invoiceType}
                      onChange={(e) => setInvoiceType(e.target.value as BillingInvoiceType)}
                      className="rounded-md border px-2 py-1.5 text-sm bg-background"
                    >
                      <option value="OPD">OPD</option>
                      <option value="OTHER">OTHER</option>
                    </select>
                    <Button
                      type="button"
                      disabled={selectedChargeIds.length === 0 || creatingInvoice}
                      onClick={() => void handleAssembleDraftInvoice()}
                    >
                      {creatingInvoice
                        ? "Assembling..."
                        : `Assemble Draft Invoice (${selectedChargeIds.length})`}
                    </Button>
                  </div>
                </div>

                {pendingCharges.length === 0 ? (
                  <EmptyState
                    title="No pending charges available"
                    description="All posted charges are already invoiced or reversed."
                  />
                ) : (
                  <DataTable
                    columns={[
                      {
                        key: "select",
                        header: "Select",
                        render: (c) => (
                          <input
                            type="checkbox"
                            aria-label={`Select charge ${c.charge_key}`}
                            checked={selectedChargeIds.includes(c.id)}
                            onChange={() => toggleChargeSelection(c)}
                          />
                        ),
                      },
                      {
                        key: "charge_key",
                        header: "Charge Key",
                        render: (c) => <span className="font-mono text-xs">{c.charge_key}</span>,
                      },
                      {
                        key: "service",
                        header: "Service",
                        render: (c) => `${c.service_code} — ${c.description}`,
                      },
                      {
                        key: "patient",
                        header: "Patient UUID",
                        render: (c) => (
                          <span className="font-mono text-xs">{c.patient_id.slice(0, 8)}…</span>
                        ),
                      },
                      {
                        key: "net",
                        header: "Net (INR)",
                        render: (c) => <CurrencyDisplay amount={c.net_amount} />,
                      },
                    ]}
                    rows={pendingCharges}
                    rowKey={(c) => c.id}
                  />
                )}
              </Card>

              <Card className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h3 className="text-base font-semibold">Invoices</h3>
                  <select
                    aria-label="Filter invoices by status"
                    value={invoiceStatusFilter}
                    onChange={(e) => setInvoiceStatusFilter(e.target.value)}
                    className="rounded-md border px-2 py-1.5 text-sm bg-background"
                  >
                    <option value="">All statuses</option>
                    <option value="draft">draft</option>
                    <option value="final">final</option>
                    <option value="part_paid">part_paid</option>
                    <option value="paid">paid</option>
                    <option value="cancelled">cancelled</option>
                  </select>
                </div>

                {invoices.length === 0 ? (
                  <EmptyState
                    title="No invoices found"
                    description="Select pending charges above to create your first draft invoice."
                  />
                ) : (
                  <DataTable
                    columns={[
                      {
                        key: "number",
                        header: "Invoice #",
                        render: (inv) => (
                          <button
                            type="button"
                            className="font-mono font-semibold text-primary underline"
                            onClick={() => void handleInspectInvoice(inv.id)}
                          >
                            {inv.invoice_number}
                          </button>
                        ),
                      },
                      {
                        key: "type",
                        header: "Type",
                        render: (inv) => inv.invoice_type,
                      },
                      {
                        key: "net",
                        header: "Net Amount",
                        render: (inv) => <CurrencyDisplay amount={inv.net_amount} />,
                      },
                      {
                        key: "balance",
                        header: "Balance Due",
                        render: (inv) => <CurrencyDisplay amount={inv.balance_due} />,
                      },
                      {
                        key: "status",
                        header: "Status",
                        render: (inv) => (
                          <StatusBadge
                            label={inv.status}
                            tone={invoiceStatusTone(inv.status)}
                          />
                        ),
                      },
                    ]}
                    rows={invoices}
                    rowKey={(inv) => inv.id}
                  />
                )}
              </Card>

              {selectedInvoice && (
                <Card className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h4 className="text-base font-semibold">
                      Invoice Details: {selectedInvoice.invoice_number}
                    </h4>
                    <StatusBadge
                      label={selectedInvoice.status}
                      tone={invoiceStatusTone(selectedInvoice.status)}
                    />
                  </div>
                  <div className="flex flex-wrap gap-6 text-sm">
                    <div>
                      Gross: <CurrencyDisplay amount={selectedInvoice.gross_amount} />
                    </div>
                    <div>
                      Discount: <CurrencyDisplay amount={selectedInvoice.discount_amount} />
                    </div>
                    <div>
                      Net: <CurrencyDisplay amount={selectedInvoice.net_amount} />
                    </div>
                    <div>
                      Balance Due: <CurrencyDisplay amount={selectedInvoice.balance_due} />
                    </div>
                  </div>
                  {selectedInvoice.items && selectedInvoice.items.length > 0 && (
                    <DataTable
                      columns={[
                        {
                          key: "line",
                          header: "#",
                          render: (it) => it.line_number,
                        },
                        {
                          key: "service",
                          header: "Service",
                          render: (it) => `${it.service_code} — ${it.description}`,
                        },
                        {
                          key: "qty",
                          header: "Qty",
                          render: (it) => it.quantity,
                        },
                        {
                          key: "unit",
                          header: "Tariff",
                          render: (it) => <CurrencyDisplay amount={it.unit_price} />,
                        },
                        {
                          key: "net",
                          header: "Line Net",
                          render: (it) => <CurrencyDisplay amount={it.net_amount} />,
                        },
                      ]}
                      rows={selectedInvoice.items}
                      rowKey={(it) => it.id}
                    />
                  )}
                </Card>
              )}
            </>
          )}
        </div>
      )}

      {(activeTab === "Payments" || activeTab === "Refunds") && (
        <Card className="space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">{activeTab}</h2>
            <StatusBadge label="Planned (Phase 2)" tone="warn" />
          </div>
          <p className="text-sm text-muted">
            Invoice finalization, receipts (`FR-PAY`), and credit-note adjustments are planned for
            Phase 2 of the Option B roadmap and are intentionally inactive in Phase 1 (`A-CP03`).
          </p>
        </Card>
      )}
    </div>
  );
}
