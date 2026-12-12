import { useEffect, useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { V4PortalMeta } from "@/features/iam/portals";
import { mockCreate, mockList, mockTransition, resetMockStore, type MockRecord } from "@/services/mock/provider";

const resourceFor = (slug: string, tab: string) => {
  if (slug === "reception" && tab.includes("Appointment")) return "appointments";
  if (slug === "patient") return tab.includes("Appointment") ? "appointments" : "patients";
  if (slug === "supply-chain") return "inventory";
  if (["ipd", "icu", "nursing"].includes(slug)) return "admissions";
  return `${slug}-${tab.toLowerCase().replaceAll(/[^a-z0-9]+/g, "-")}`;
};

const moduleSummary: Record<string, string> = {
  management: "Executive metrics are calculated from the shared demonstration store.",
  "supply-chain": "Purchasing, receipt, stock, transfer and reorder actions use shared simulated state.",
  ipd: "Admissions, bed allocation, discharge and housekeeping handoff are simulated here.",
  emergency: "Temporary registration, triage and disposition are simulated without clinical decision support.",
  "operation-theatre": "Theatre schedules and checklists are a simulation; no external OT device is connected.",
  insurance: "Claims and eligibility outcomes are simulated and explicitly not payer integrations.",
};

export function MockWorkspace({ portal, activeTab, roleCode }: { portal: V4PortalMeta; activeTab: string; roleCode: string }) {
  const resource = useMemo(() => resourceFor(portal.slug, activeTab), [portal.slug, activeTab]);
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

  return <div className="space-y-5">
    <Card className="border-teal-300 bg-teal-50 p-4 text-sm text-teal-950 dark:bg-teal-950 dark:text-teal-100">
      <strong>Mock mode</strong> — {moduleSummary[portal.slug] || "All actions below use deterministic synthetic records shared across mock workspaces. No hospital backend or external service is contacted."}
    </Card>
    <div className="grid gap-4 md:grid-cols-3">
      {["Open work", "Awaiting approval", "Completed today"].map((label, index) => <Card key={label} className="p-4"><p className="text-sm text-muted">{label}</p><p className="mt-1 text-3xl font-bold">{index === 0 ? records.length : records.filter((item) => index === 1 ? item.status === "pending" : item.status === "completed").length}</p></Card>)}
    </div>
    <Card className="space-y-4 p-5">
      <div><h2 className="text-lg font-semibold">{activeTab}</h2><p className="text-sm text-muted">{portal.name} · role {roleCode} · shared mock workflow</p></div>
      <div className="flex flex-col gap-2 sm:flex-row"><input aria-label="New record description" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder={`Create ${activeTab.toLowerCase()} record`} className="min-w-0 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm" /><Button disabled={busy} onClick={() => void create()}>Create record</Button></div>
      {message && <p role="status" className="text-sm text-teal-700 dark:text-teal-300">{message}</p>}
      <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b border-line text-muted"><tr><th className="p-2">Reference</th><th className="p-2">Record</th><th className="p-2">Status</th><th className="p-2">Action</th></tr></thead><tbody>{records.map((record) => <tr key={record.id} className="border-b border-line"><td className="p-2 font-mono text-xs">{record.id}</td><td className="p-2">{record.title}</td><td className="p-2 capitalize">{record.status}</td><td className="p-2"><Button variant="secondary" className="px-2 py-1 text-xs" disabled={busy || record.status === "completed"} onClick={() => void transition(record.id, record.status === "pending" ? "approved" : "completed")}>{record.status === "pending" ? "Approve" : "Complete"}</Button></td></tr>)}</tbody></table>{!records.length && <p className="p-5 text-sm text-muted">No records yet. Create one to exercise this workflow.</p>}</div>
    </Card>
    <Button variant="secondary" className="px-2 py-1 text-xs" onClick={() => { resetMockStore(); void load(); setMessage("Mock data reset."); }}>Reset mock demonstration data</Button>
  </div>;
}
