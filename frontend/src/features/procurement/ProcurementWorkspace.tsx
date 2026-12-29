import { useCallback, useEffect, useMemo, useState } from "react";

import { DataTable } from "@/components/shared/DataTable";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiRequest, apiUrl } from "@/lib/api/client";
import type { PreferredLanguage } from "@/features/patients/types";
import {
  procurementApi, rowsOf, type ApHandoff, type ApprovalPolicy, type GoodsReceipt,
  type PurchaseOrder, type PurchaseReturn, type Quotation, type Requisition,
  type Rfq, type Supplier, type SupplierInvoice,
} from "./api";

type ResourceRow = Supplier | ApprovalPolicy | Requisition | Rfq | Quotation | PurchaseOrder | GoodsReceipt | PurchaseReturn | SupplierInvoice | ApHandoff;
const TABS = ["Overview", "Suppliers", "Approval policies", "Requisitions", "RFQs", "Quotations", "Purchase orders", "Goods receipts", "Purchase returns", "Invoices", "AP handoffs", "Reports"] as const;
const RESOURCE_ENDPOINT: Record<string, string> = {
  Suppliers: "suppliers/", "Approval policies": "approval-policies/", Requisitions: "requisitions/",
  RFQs: "rfqs/", Quotations: "quotations/", "Purchase orders": "orders/",
  "Goods receipts": "goods-receipts/", "Purchase returns": "returns/", Invoices: "supplier-invoices/",
  "AP handoffs": "ap-handoffs/",
};
const CREATE_LABEL: Record<string, string> = {
  Suppliers: "Record supplier", "Approval policies": "Create approval policy", Requisitions: "Create requisition",
  RFQs: "Create RFQ", Quotations: "Record quotation", "Purchase orders": "Create draft order",
  "Goods receipts": "Record receipt", "Purchase returns": "Create purchase return", Invoices: "Record supplier invoice",
};
const EMPTY_PAYLOAD: Record<string, string> = {
  Suppliers: '{\n  "supplier_code": "SUP-001",\n  "name": "Supplier name"\n}',
  "Approval policies": '{\n  "policy_code": "PRO-POL-01",\n  "name": "Standard procurement policy",\n  "requisition_approval_limit": "50000.00",\n  "po_approval_limit": "100000.00",\n  "require_maker_checker": true\n}',
  Requisitions: '{\n  "department_id": "<department UUID>",\n  "justification": "Operational need",\n  "lines": [{"description":"Item","quantity":"1.000","unit_of_measure":"each"}]\n}',
  RFQs: '{\n  "requisition_id": "<requisition UUID>",\n  "title": "RFQ for medical supplies",\n  "supplier_ids": ["<supplier UUID>"]\n}',
  Quotations: '{\n  "requisition_id": "<requisition UUID>",\n  "supplier_id": "<supplier UUID>",\n  "quotation_reference": "QUOTE-001",\n  "quoted_at": "2026-12-29T10:00:00Z",\n  "lines": [{"requisition_line_id":"<line UUID>","quantity":"1.000","unit_price":"0.00"}]\n}',
  "Purchase orders": '{\n  "supplier_id": "<supplier UUID>",\n  "requisition_id": "<requisition UUID>",\n  "lines": [{"requisition_line_id":"<line UUID>","description":"Item","quantity":"1.000","unit_of_measure":"each","unit_price":"0.00"}]\n}',
  "Goods receipts": '{\n  "purchase_order_id": "<order UUID>",\n  "received_at": "2026-12-29T10:00:00Z",\n  "lines": [{"purchase_order_line_id":"<line UUID>","quantity_received":"1.000"}]\n}',
  "Purchase returns": '{\n  "purchase_order_id": "<order UUID>",\n  "goods_receipt_id": "<receipt UUID>",\n  "reason": "Damaged or non-conforming goods",\n  "lines": [{"goods_receipt_line_id":"<receipt line UUID>","return_source":"accepted","quantity":"1.000","reason":"Damaged"}]\n}',
  Invoices: '{\n  "purchase_order_id": "<order UUID>",\n  "invoice_number": "INV-001",\n  "invoice_date": "2026-12-29",\n  "submitted_amount": "0.00",\n  "lines": [{"purchase_order_line_id":"<line UUID>","invoiced_quantity":"1.000","unit_price":"0.00"}]\n}',
};

function errorMessage(error: unknown): string {
  if (typeof error === "object" && error && "error" in error) {
    const envelope = error as { error?: { message?: string } };
    return envelope.error?.message || "The procurement request could not be completed.";
  }
  return error instanceof Error ? error.message : "The procurement request could not be completed.";
}

export function ProcurementWorkspace({ activeTab, language = "en" }: { activeTab: string; language?: PreferredLanguage }) {
  const [tab, setTab] = useState<string>(activeTab || "Overview");
  const [rows, setRows] = useState<ResourceRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [payload, setPayload] = useState(EMPTY_PAYLOAD[tab] || "{}");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [targetId, setTargetId] = useState("");
  const [reason, setReason] = useState("");
  const [inspectionPayload, setInspectionPayload] = useState('{"lines":[{"receipt_line_id":"<receipt line UUID>","result":"passed"}]}');
  const [comparison, setComparison] = useState<unknown>(null);
  const [reportData, setReportData] = useState<unknown>(null);
  const [departmentId, setDepartmentId] = useState("");
  const [itemDescription, setItemDescription] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [justification, setJustification] = useState("");
  const [departments, setDepartments] = useState<{ id: string; name?: string; code?: string }[]>([]);
  const [catalogItems, setCatalogItems] = useState<{ id: string; item_name?: string; item_code?: string }[]>([]);
  const isTe = language === "te";

  useEffect(() => { setTab(activeTab || "Overview"); }, [activeTab]);

  const refresh = useCallback(async () => {
    if (tab === "Overview" || tab === "Reports") {
      setLoading(true); setError("");
      try {
        const [summary, rec] = await Promise.all([
          procurementApi.reportSummary().catch(() => ({})),
          procurementApi.reconciliation().catch(() => ({})),
        ]);
        setReportData({ summary: (summary as { data?: unknown }).data ?? summary, reconciliation: (rec as { data?: unknown }).data ?? rec });
        setRows([]);
      } catch (cause) { setError(errorMessage(cause)); }
      finally { setLoading(false); }
      return;
    }
    const endpoint = RESOURCE_ENDPOINT[tab];
    if (!endpoint) { setRows([]); setLoading(false); return; }
    setLoading(true); setError("");
    try {
      const result = await apiRequest<ResourceRow[] | { data: ResourceRow[]; handoffs?: ApHandoff[] }>(`/procurement/${endpoint}`);
      const inner = result.data as unknown;
      if (tab === "AP handoffs" && inner && typeof inner === "object" && !Array.isArray(inner) && Array.isArray((inner as { handoffs?: ApHandoff[] }).handoffs)) {
        setRows((inner as { handoffs: ApHandoff[] }).handoffs);
      } else {
        setRows(rowsOf(result.data as ResourceRow[] | { data: ResourceRow[] }));
      }
    } catch (cause) { setError(errorMessage(cause)); }
    finally { setLoading(false); }
  }, [tab]);

  useEffect(() => { void refresh(); setPayload(EMPTY_PAYLOAD[tab] || "{}"); setNotice(""); setComparison(null); setTargetId(""); setReason(""); }, [tab, refresh]);

  useEffect(() => {
    if (tab !== "Requisitions") return;
    let live = true;
    void Promise.all([
      apiRequest<{ id: string; name?: string; code?: string }[] | { data: { id: string; name?: string; code?: string }[] }>("/admin/departments/?page_size=100"),
      apiRequest<{ id: string; item_name?: string; item_code?: string }[] | { data: { id: string; item_name?: string; item_code?: string }[] }>("/inventory/items/?page_size=100"),
    ]).then(([departmentResult, itemResult]) => {
      if (!live) return;
      setDepartments(rowsOf(departmentResult));
      setCatalogItems(rowsOf(itemResult));
    }).catch(() => undefined);
    return () => { live = false; };
  }, [tab]);

  const create = async () => {
    setBusy(true); setNotice(""); setError("");
    try {
      const parsed: unknown = JSON.parse(payload);
      const submit = {
        Suppliers: procurementApi.createSupplier,
        "Approval policies": procurementApi.createApprovalPolicy,
        Requisitions: procurementApi.createRequisition,
        RFQs: procurementApi.createRfq,
        Quotations: procurementApi.createQuotation,
        "Purchase orders": procurementApi.createOrder,
        "Goods receipts": procurementApi.createReceipt,
        "Purchase returns": procurementApi.createReturn,
        Invoices: procurementApi.createInvoice,
      }[tab];
      if (!submit) return;
      await submit(parsed);
      setNotice("Record saved."); await refresh();
    } catch (cause) { setError(cause instanceof SyntaxError ? "Enter valid JSON matching the displayed request shape." : errorMessage(cause)); }
    finally { setBusy(false); }
  };

  const createGuidedRequisition = async () => {
    setPayload(JSON.stringify({ department_id: departmentId, justification, lines: [{ description: itemDescription, quantity, unit_of_measure: "each" }] }, null, 2));
    setBusy(true); setNotice(""); setError("");
    try {
      await procurementApi.createRequisition({ department_id: departmentId, justification, lines: [{ description: itemDescription, quantity, unit_of_measure: "each" }] });
      setNotice("Requisition created and saved to the approval queue.");
      await refresh();
    } catch (cause) { setError(errorMessage(cause)); }
    finally { setBusy(false); }
  };

  const mutate = async (operation: () => Promise<unknown>, success: string) => {
    setBusy(true); setError(""); setNotice("");
    try {
      const res = await operation();
      setNotice(success);
      if (res && typeof res === "object") setComparison(res);
      await refresh();
    } catch (cause) { setError(errorMessage(cause)); }
    finally { setBusy(false); }
  };

  const downloadExport = async (resource: string, fileType: "pdf" | "xlsx") => {
    setBusy(true); setError("");
    try {
      const response = await fetch(apiUrl(`/procurement/reports/${resource}/export/?file_type=${fileType}`), { credentials: "include", headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("Export was rejected.");
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a"); link.href = url; link.download = `procurement-${resource}.${fileType}`; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (cause) { setError(errorMessage(cause)); }
    finally { setBusy(false); }
  };

  const columns = useMemo(() => {
    const keys = Object.keys(rows[0] || {}).filter((key) => key !== "id" && !key.endsWith("_id"));
    return [
      ...keys.slice(0, 6).map((key) => ({
        key, header: ({ requisition_number: "Requisition", po_number: "PO #", grn_number: "GRN #", return_number: "Return #", requested_by: "Requested by", needed_by: "Needed by", justification: "Purpose", status: "Status" } as Record<string, string>)[key] || key.replaceAll("_", " "),
        render: (row: ResourceRow) => {
          const value = (row as unknown as Record<string, unknown>)[key];
          return key === "status" || key === "receipt_status" || key === "match_status" || key === "comparison_result"
            ? <StatusBadge label={String(value ?? "—")} tone={String(value).includes("pending") ? "warn" : "neutral"} />
            : <span className="break-all">{value == null ? "—" : typeof value === "object" ? JSON.stringify(value) : String(value)}</span>;
        },
      })),
      {
        key: "_select",
        header: "Select",
        render: (row: ResourceRow) => {
          const id = String((row as { id?: string }).id || "");
          return <button type="button" onClick={() => setTargetId(id)} className="text-xs font-medium text-emerald-700 underline">{targetId === id ? "Selected" : "Select"}</button>;
        },
      },
    ];
  }, [rows, targetId]);

  const navBar = (
    <Card className="p-2">
      <nav aria-label="Procurement sections" className="flex flex-wrap gap-1.5">
        {TABS.map((item) => (
          <button key={item} type="button" onClick={() => setTab(item)} className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${tab === item ? "bg-emerald-700 text-white shadow-sm" : "text-foreground hover:bg-slate-100 dark:hover:bg-slate-800"}`}>{item}</button>
        ))}
      </nav>
    </Card>
  );

  if (tab === "Overview" || tab === "Reports") return (
    <div className="space-y-4">
      {navBar}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xl font-semibold">{tab === "Reports" ? "Procurement reports & reconciliation" : "Procurement workspace"}</h2>
            <p className="text-sm text-muted">End-to-end PO → GRN → FR-INV stock posting → Supplier invoice matching → Finance AP handoff.</p>
          </div>
          <Button type="button" variant="secondary" onClick={() => void refresh()}>{isTe ? "రిఫ్రెష్" : "Refresh"}</Button>
        </div>
        {error && <ErrorState title="Request failed" message={error} />}
        {loading ? <LoadingState message="Loading procurement summary…" /> : reportData != null && <pre className="max-h-96 overflow-auto rounded-lg bg-canvas p-3 text-xs">{JSON.stringify(reportData, null, 2)}</pre>}
      </Card>
      {tab === "Reports" && (
        <Card className="space-y-3">
          <h3 className="font-semibold">Export procurement reports</h3>
          <div className="flex flex-wrap gap-3 text-sm">
            {(["requisitions", "orders", "goods-receipts", "returns", "supplier-invoices"] as const).map((res) => (
              <div key={res} className="flex items-center gap-2 rounded-lg border border-line px-3 py-2">
                <span className="font-medium capitalize">{res.replace("-", " ")}</span>
                <button type="button" disabled={busy} onClick={() => void downloadExport(res, "pdf")} className="underline">PDF</button>
                <button type="button" disabled={busy} onClick={() => void downloadExport(res, "xlsx")} className="underline">Excel</button>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );

  return (
    <div className="space-y-4">
      {navBar}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><h2 className="text-xl font-semibold">{tab}</h2><p className="text-sm text-muted">Procurement records are access controlled and changes are audit logged.</p></div>
          <Button type="button" variant="secondary" onClick={() => void refresh()}>{isTe ? "రిఫ్రెష్" : "Refresh"}</Button>
        </div>
        {notice && <p role="status" className="text-sm text-emerald-700">{notice}</p>}
        {error && <ErrorState title="Request failed" message={error} />}
        {loading ? <LoadingState message="Loading procurement records…" /> : rows.length === 0 ? <EmptyState title="No records yet" description="Create a record below when you have the required references." /> : columns.length > 0 ? <DataTable columns={columns} rows={rows} rowKey={(row) => String((row as { id?: string }).id)} /> : null}
      </Card>

      {CREATE_LABEL[tab] && (
        <Card className="space-y-3">
          <div><h3 className="font-semibold">{CREATE_LABEL[tab]}</h3><p className="text-sm text-muted">Submit new records to the canonical procurement service with full audit logging.</p></div>
          {tab === "Requisitions" && <div className="grid gap-3 rounded-xl border border-line bg-canvas p-4 md:grid-cols-2">
            <label className="space-y-1 text-sm"><span>Requesting department</span><select aria-label="Requesting department" value={departmentId} onChange={(e) => setDepartmentId(e.target.value)} className="w-full rounded-lg border border-line bg-surface px-3 py-2"><option value="">Select department</option>{departments.map((department) => <option key={department.id} value={department.id}>{department.code ? `${department.code} — ` : ""}{department.name || department.id}</option>)}</select></label>
            <label className="space-y-1 text-sm"><span>Catalog item</span><select aria-label="Catalog item" value={itemDescription} onChange={(e) => { const item = catalogItems.find((entry) => entry.id === e.target.value); setItemDescription(item ? `${item.item_code ? `${item.item_code} — ` : ""}${item.item_name || item.id}` : e.target.value); }} className="w-full rounded-lg border border-line bg-surface px-3 py-2"><option value="">Select catalog item</option>{catalogItems.map((item) => <option key={item.id} value={item.id}>{item.item_code ? `${item.item_code} — ` : ""}{item.item_name || item.id}</option>)}</select></label>
            <label className="space-y-1 text-sm"><span>Quantity</span><input aria-label="Quantity" type="number" min="1" value={quantity} onChange={(e) => setQuantity(e.target.value)} className="w-full rounded-lg border border-line bg-surface px-3 py-2" /></label>
            <label className="space-y-1 text-sm md:col-span-2"><span>Justification</span><textarea aria-label="Justification" value={justification} onChange={(e) => setJustification(e.target.value)} placeholder="Explain the operational need" className="min-h-20 w-full rounded-lg border border-line bg-surface px-3 py-2" /></label>
            <Button type="button" disabled={busy || !departmentId || !itemDescription || !justification} onClick={() => void createGuidedRequisition()}>Create requisition</Button>
          </div>}
          <div className="space-y-2">
            <label className="block space-y-1 text-sm"><span>Request payload JSON</span><textarea aria-label="Request payload JSON" className="min-h-28 w-full rounded-lg border border-line bg-canvas p-3 font-mono text-xs" value={payload} onChange={(event) => setPayload(event.target.value)} /></label>
            <Button type="button" disabled={busy} onClick={() => void create()}>{CREATE_LABEL[tab]}</Button>
          </div>

          {tab === "Approval policies" && <div className="flex flex-wrap gap-2 border-t border-line pt-3"><input aria-label="Policy ID" className="min-w-64 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Approval policy UUID" value={targetId} onChange={(e) => setTargetId(e.target.value)} /><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.requestPolicyApproval(targetId), "Policy submitted for approval.")}>Request approval</Button><Button type="button" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.approvePolicy(targetId), "Approval policy activated.")}>Approve policy</Button></div>}

          {tab === "Requisitions" && <div className="space-y-2 border-t border-line pt-3"><div className="flex flex-wrap gap-2"><input aria-label="Requisition ID" className="min-w-64 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Select a requisition to continue" value={targetId} onChange={(e) => setTargetId(e.target.value)} /><input aria-label="Decision note or reason" className="min-w-48 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Note or reason" value={reason} onChange={(e) => setReason(e.target.value)} /></div><div className="flex flex-wrap gap-2"><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.submitRequisition(targetId), "Requisition submitted.")}>Submit requisition</Button><Button type="button" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.approveRequisition(targetId, reason), "Requisition approved.")}>Approve requisition</Button><Button type="button" variant="secondary" disabled={!targetId || !reason.trim() || busy} onClick={() => void mutate(() => procurementApi.rejectRequisition(targetId, reason), "Requisition rejected.")}>Reject requisition</Button><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.cancelRequisition(targetId, reason), "Requisition cancelled.")}>Cancel requisition</Button><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={async () => { try { setComparison(await procurementApi.compareQuotations(targetId)); } catch (cause) { setError(errorMessage(cause)); } }}>Compare quotations</Button></div></div>}

          {tab === "RFQs" && <div className="flex flex-wrap gap-2 border-t border-line pt-3"><input aria-label="RFQ ID" className="min-w-64 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="RFQ UUID" value={targetId} onChange={(e) => setTargetId(e.target.value)} /><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.closeRfq(targetId), "RFQ closed.")}>Close RFQ</Button></div>}

          {tab === "Quotations" && <div className="flex flex-wrap gap-2 border-t border-line pt-3"><input aria-label="Quotation ID" className="min-w-64 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Quotation UUID" value={targetId} onChange={(e) => setTargetId(e.target.value)} /><Button type="button" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.selectQuotation(targetId), "Winning quotation selected.")}>Select quotation</Button></div>}

          {tab === "Purchase orders" && <div className="space-y-2 border-t border-line pt-3"><div className="flex flex-wrap gap-2"><input aria-label="Purchase order ID" className="min-w-64 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Purchase order UUID" value={targetId} onChange={(e) => setTargetId(e.target.value)} /><input aria-label="Order decision note or reason" className="min-w-48 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Note or reason" value={reason} onChange={(e) => setReason(e.target.value)} /></div><div className="flex flex-wrap gap-2"><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.submitOrder(targetId), "Purchase order submitted.")}>Submit draft order</Button><Button type="button" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.approveOrder(targetId, reason), "Purchase order approved.")}>Approve order</Button><Button type="button" variant="secondary" disabled={!targetId || !reason.trim() || busy} onClick={() => void mutate(() => procurementApi.rejectOrder(targetId, reason), "Purchase order rejected.")}>Reject order</Button><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.cancelOrder(targetId, reason), "Purchase order cancelled.")}>Cancel order</Button></div></div>}

          {tab === "Goods receipts" && <div className="space-y-2 border-t border-line pt-3"><label className="block space-y-1 text-sm"><span>Inspection result JSON</span><textarea aria-label="Inspection result JSON" className="min-h-24 w-full rounded-lg border border-line bg-canvas p-3 font-mono text-xs" value={inspectionPayload} onChange={(e) => setInspectionPayload(e.target.value)} /></label><div className="flex flex-wrap gap-2"><input aria-label="Goods receipt ID" className="min-w-64 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Goods receipt UUID" value={targetId} onChange={(e) => setTargetId(e.target.value)} /><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={() => { let parsed: unknown; try { parsed = JSON.parse(inspectionPayload); } catch { setError("Enter valid inspection JSON."); return; } void mutate(() => procurementApi.inspectReceipt(targetId, parsed), "Inspection recorded and accepted lines posted to Inventory."); }}>Record inspection</Button><Button type="button" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.postReceiptToInventory(targetId), "Accepted receipt quantities posted to Inventory.")}>Post to Inventory</Button></div></div>}

          {tab === "Purchase returns" && <div className="flex flex-wrap gap-2 border-t border-line pt-3"><input aria-label="Purchase return ID" className="min-w-64 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Purchase return UUID" value={targetId} onChange={(e) => setTargetId(e.target.value)} /><input aria-label="Dispatch reference" className="min-w-48 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Dispatch reference" value={reason} onChange={(e) => setReason(e.target.value)} /><Button type="button" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.dispatchReturn(targetId, reason), "Purchase return dispatched and Inventory reversed.")}>Dispatch return</Button></div>}

          {tab === "Invoices" && <div className="flex flex-wrap gap-2 border-t border-line pt-3"><input aria-label="Supplier invoice ID" className="min-w-64 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" placeholder="Supplier invoice UUID" value={targetId} onChange={(e) => setTargetId(e.target.value)} /><Button type="button" variant="secondary" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.matchInvoice(targetId), "Invoice comparison complete.")}>Compare invoice</Button><Button type="button" disabled={!targetId || busy} onClick={() => void mutate(() => procurementApi.handoffInvoiceToAp(targetId), "Invoice handed off to Finance AP.")}>Handoff to Finance AP</Button></div>}

          {comparison != null && <pre className="max-h-72 overflow-auto rounded-lg bg-canvas p-3 text-xs">{JSON.stringify(comparison, null, 2)}</pre>}
        </Card>
      )}
    </div>
  );
}
