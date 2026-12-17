import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { V4PortalMeta } from "@/features/iam/portals";
import { mockCreate, mockList, mockRemoveRecord, mockTransition, resetMockStore, type MockRecord } from "@/services/mock/provider";

const resourceFor = (slug: string, tab: string) => {
  if (slug === "reception" && tab.includes("Appointment")) return "appointments";
  if (slug === "patient") return tab.includes("Appointment") ? "appointments" : "patients";
  if (slug === "supply-chain") return "inventory";
  if (slug === "facilities") return "facilities";
  if (slug === "medical-records") return tab === "Disclosure" ? "record-disclosures" : "medical-records";
  if (slug === "quality") return tab === "Actions" ? "quality-actions" : "quality-incidents";
  if (slug === "emergency") return tab === "Capacity" ? "emergency-capacity" : "emergency-triage";
  if (slug === "ipd") return tab === "Beds" ? "ipd-beds" : "admissions";
  if (slug === "icu") return tab === "Observations" ? "icu-observations" : "icu-census";
  if (slug === "operation-theatre") return tab === "Checklists" ? "ot-checklists" : "ot-schedule";
  if (slug === "maternity") return tab === "Delivery" ? "maternity-delivery" : "maternity-patients";
  if (slug === "laboratory") return tab === "Samples" ? "lab-samples" : tab === "Results" ? "lab-results" : "lab-orders";
  if (["ipd", "icu", "nursing"].includes(slug)) return "admissions";
  return `${slug}-${tab.toLowerCase().replaceAll(/[^a-z0-9]+/g, "-")}`;
};

const moduleSummary: Record<string, string> = {
  management: "Executive metrics are calculated from the shared demonstration store.",
  "supply-chain": "Review medicine and supply stock, purchase orders, and items that need replenishment.",
  facilities: "Track hospital assets, cleaning work, and maintenance tasks.",
  "medical-records": "Review filed patient records and respond to requests for record copies.",
  quality: "Track reported incidents, follow-up work, and completed quality checks.",
  emergency: "Monitor triage, active urgent-care work, and emergency area readiness.",
  ipd: "Track inpatient admissions, bed availability, and discharge readiness.",
  icu: "Review ICU census, bed readiness, and scheduled observations.",
  "operation-theatre": "Coordinate today’s theatre schedule and procedure safety checks.",
  maternity: "Review maternity patients, delivery preparation, and completed post-delivery checks.",
  laboratory: "Track test orders, sample handling, and results awaiting verification.",
  insurance: "Claims and eligibility outcomes are simulated and explicitly not payer integrations.",
};

export function MockWorkspace({ portal, activeTab }: { portal: V4PortalMeta; activeTab: string }) {
  const resource = useMemo(() => resourceFor(portal.slug, activeTab), [portal.slug, activeTab]);
  const overviewOnly = activeTab === "Overview";
  const [records, setRecords] = useState<MockRecord[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const load = async () => setRecords(await mockList(resource));
  useEffect(() => { void mockList(resource).then(setRecords); }, [resource]);

  const create = async () => {
    if (!draft.trim()) { setMessage("Enter a description before creating a record."); return; }
    setBusy(true);
    try { await mockCreate(resource, draft.trim()); setDraft(""); await load(); setMessage("Saved to the shared mock hospital store."); }
    finally { setBusy(false); }
  };
  const transition = async (id: string, status: MockRecord["status"]) => { setBusy(true); try { await mockTransition(resource, id, status); await load(); } finally { setBusy(false); } };
  const remove = async (id: string) => { setBusy(true); try { await mockRemoveRecord(resource, id); await load(); } finally { setBusy(false); } };

  return <div className="space-y-5">
    <Card className="border-teal-300 bg-teal-50 p-4 text-sm text-teal-950 dark:bg-teal-950 dark:text-teal-100">
      <strong>Demo data</strong> — {moduleSummary[portal.slug] || "The examples below are for previewing this workspace."}
    </Card>
    <div className="grid gap-4 md:grid-cols-3">
      {["Open work", "Awaiting approval", "Completed today"].map((label, index) => <Card key={label} className="p-4"><p className="text-sm text-muted">{label}</p><p className="mt-1 text-3xl font-bold">{index === 0 ? records.length : records.filter((item) => index === 1 ? item.status === "pending" : item.status === "completed").length}</p></Card>)}
    </div>
    <Card className="space-y-4 p-5">
      <div><h2 className="text-lg font-semibold">{overviewOnly ? `Current ${portal.name} snapshot` : activeTab}</h2><p className="text-sm text-muted">{overviewOnly ? "Read-only view of current work and status." : `${portal.name} workspace`}</p></div>
      {!overviewOnly && <div className="flex flex-col gap-2 sm:flex-row"><input aria-label="New record description" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder={`Create ${activeTab.toLowerCase()} record`} className="min-w-0 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" /><Button disabled={busy} onClick={() => void create()}>Create record</Button></div>}
      {message && <p role="status" className="text-sm text-teal-700 dark:text-teal-300">{message}</p>}
      <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-line text-muted"><tr><th className="p-2">Reference</th><th className="p-2">Record</th><th className="p-2">Status</th>{!overviewOnly && <th className="p-2">Actions</th>}</tr></thead><tbody>{records.map((record) => <tr key={record.id} className="border-b border-line"><td className="p-2 font-mono text-xs">{record.id}</td><td className="p-2">{record.title}</td><td className="p-2 capitalize">{record.status}</td>{!overviewOnly && <td className="p-2"><select aria-label={`Actions for ${record.title}`} className="rounded-lg border border-line bg-canvas px-2 py-1 text-xs text-ink" defaultValue="" disabled={busy} onChange={(event) => { const action = event.currentTarget.value; event.currentTarget.value = ""; if (action === "approve") void transition(record.id, "approved"); if (action === "complete") void transition(record.id, "completed"); if (action === "remove") void remove(record.id); }}><option value="">Actions</option>{record.status === "pending" && <option value="approve">Approve</option>}{record.status !== "completed" && <option value="complete">Complete</option>}<option value="remove">Remove</option></select></td>}</tr>)}</tbody></table>{!records.length && <p className="p-5 text-sm text-muted">No records yet. Create one to exercise this workflow.</p>}</div>
    </Card>
    {!overviewOnly && <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => { resetMockStore(); void load(); setMessage("Mock data reset."); }}>Reset mock demonstration data</Button>}
  </div>;
}
