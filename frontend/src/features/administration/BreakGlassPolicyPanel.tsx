import { useCallback, useEffect, useState, type FormEvent } from "react";

import { apiRequest } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import {
  createBreakGlassPolicy,
  extractApiErrorMessage,
  listBreakGlassPolicies,
  transitionBreakGlassPolicy,
  type BreakGlassPolicy,
} from "./api";

const DEFAULT_POLICY = {
  enabled: true,
  eligible_role_codes: ["R-03"],
  duration_minutes: 30,
  review_deadline_hours: 24,
  allowed_record_categories: ["demographics"],
  allowed_actions: ["read"],
  reauthentication_mode: "password" as const,
  notification_recipient_groups: [] as string[],
  escalation_after_hours: null as number | null,
  cross_hospital_enabled: false,
};

function csv(value: string): string[] {
  return value.split(",").map((item) => item.trim()).filter(Boolean);
}

type GrantRow = { id: string; patient_id: string; doctor_id: string; expires_at: string; status: string;
  review_deadline_at?: string | null; reviewed_at?: string | null; review_outcome?: string | null };
type OversightCapabilities = { monitor: boolean; detail: boolean; revoke: boolean; history: boolean; review: boolean; justification: boolean };
type GrantEvent = { id: string; action: string; event_time: string; outcome: string };

function GrantOversightPanel() {
  const [rows, setRows] = useState<GrantRow[]>([]);
  const [capabilities, setCapabilities] = useState<OversightCapabilities | null>(null);
  useEffect(() => {
    void apiRequest<OversightCapabilities>("/iam/break-glass/oversight/").then(result => setCapabilities(result.data)).catch(() => setCapabilities(null));
  }, []);
  const [events, setEvents] = useState<GrantEvent[]>([]);
  const [overdue, setOverdue] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  async function load(nextPage = 1) {
    setBusy(true); setMessage(null);
    try {
      const response = await apiRequest<GrantRow[]>("/iam/break-glass/grants/active/?page=" + nextPage + (overdue ? "&review=overdue" : ""));
      setRows(response.data); setPage(nextPage);
      setTotal(Number(response.meta?.pagination?.count ?? response.data.length));
    } catch (err) { setRows([]); setMessage(extractApiErrorMessage(err)); }
    finally { setBusy(false); }
  }
  async function history(id: string) {
    setBusy(true); setEvents([]); setMessage(null);
    try { setEvents((await apiRequest<GrantEvent[]>("/iam/break-glass/grants/" + id + "/events/")).data); }
    catch (err) { setMessage(extractApiErrorMessage(err)); }
    finally { setBusy(false); }
  }
  async function detail(id: string) {
    setBusy(true); setMessage(null);
    try {
      const result = await apiRequest<GrantRow & { justification?: string }>("/iam/break-glass/grants/" + id + "/");
      setMessage(result.data.justification ? "Justification: " + result.data.justification : "Grant " + result.data.id + " · " + result.data.status);
    } catch (err) { setMessage(extractApiErrorMessage(err)); } finally { setBusy(false); }
  }
  async function review(id: string) {
    const outcome = window.prompt("Review outcome: valid, clarification_required, policy_violation, security_incident, escalated");
    if (!outcome) return;
    setBusy(true); setMessage(null);
    try {
      await apiRequest("/iam/break-glass/grants/" + id + "/review/", { method: "POST", body: JSON.stringify({ outcome }) });
      await load(); setMessage("Review recorded.");
    } catch (err) { setMessage(extractApiErrorMessage(err)); } finally { setBusy(false); }
  }
  async function revoke(id: string, reason: string) {
    setBusy(true); setMessage(null);
    try {
      await apiRequest("/iam/break-glass/grants/" + id + "/revoke/", { method: "POST", body: JSON.stringify({ reason }) });
      setEvents([]); await load(); setMessage("Emergency grant revoked.");
    } catch (err) { setMessage(extractApiErrorMessage(err)); }
    finally { setBusy(false); }
  }
  return <Card className="space-y-3 p-5">
    <h3 className="font-semibold text-ink">Emergency grant oversight</h3>
    <p className="text-sm text-muted">Hospital-scoped access requires separately approved permissions and activation.</p>
    <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={overdue} onChange={e => { setOverdue(e.target.checked); setRows([]); setTotal(0); }} /> Overdue reviews</label>
    <Button disabled={busy || !capabilities?.monitor} variant="secondary" onClick={() => void load()}>Load grants</Button>
    {message && <p role="status" className="text-sm text-muted">{message}</p>}
    {rows.map(row => <div key={row.id} className="space-y-2 rounded-xl border border-line p-3">
      <p className="text-sm">Patient {row.patient_id} · Doctor {row.doctor_id} · {row.status} · Expires {row.expires_at}</p>
      <p className="text-sm text-muted">{row.reviewed_at ? "Reviewed: " + row.review_outcome : "Review due: " + (row.review_deadline_at ?? "Unavailable")}</p>
      <div className="flex flex-wrap gap-2">
        {capabilities?.detail && <Button disabled={busy} variant="secondary" onClick={() => void detail(row.id)}>Grant details</Button>}
        {capabilities?.history && <Button disabled={busy} variant="secondary" onClick={() => void history(row.id)}>View events</Button>}
        {overdue && capabilities?.review && <Button disabled={busy} variant="secondary" onClick={() => void review(row.id)}>Record review</Button>}
        {capabilities?.revoke && row.status === "active" && <select aria-label="Revocation reason" defaultValue="" disabled={busy} className="rounded-lg border border-line bg-canvas px-2"
          onChange={e => { if (e.target.value) void revoke(row.id, e.target.value); }}>
          <option value="" disabled>Revoke with reason</option>
          <option value="policy_review">Policy review</option><option value="security_concern">Security concern</option>
          <option value="access_no_longer_needed">Access no longer needed</option>
        </select>}
      </div>
    </div>)}
    {total > rows.length && <div className="flex items-center gap-2">
      <Button disabled={busy || page === 1} variant="secondary" onClick={() => void load(page - 1)}>Previous</Button>
      <span className="text-sm">Page {page}</span>
      <Button disabled={busy || page * rows.length >= total} variant="secondary" onClick={() => void load(page + 1)}>Next</Button>
    </div>}
    {events.map(event => <p key={event.id} className="text-sm text-muted">{event.event_time} · {event.action} · {event.outcome}</p>)}
  </Card>;
}

export function BreakGlassPolicyPanel() {
  const [policies, setPolicies] = useState<BreakGlassPolicy[]>([]);
  const [governance, setGovernance] = useState<Record<string, { approved: boolean; can_approve: boolean }>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [duration, setDuration] = useState(String(DEFAULT_POLICY.duration_minutes));
  const [deadline, setDeadline] = useState(String(DEFAULT_POLICY.review_deadline_hours));
  const [categories, setCategories] = useState(DEFAULT_POLICY.allowed_record_categories.join(", "));
  const [groups, setGroups] = useState(DEFAULT_POLICY.notification_recipient_groups.join(", "));

  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const items = await listBreakGlassPolicies(); setPolicies(items);
      const entries = await Promise.all(items.filter(item => item.status === "approved" || item.status === "published").map(async item => {
        try {
          const response = await apiRequest<{ approved: boolean; can_approve: boolean }>("/iam/break-glass/policies/" + item.id + "/governance/");
          return [item.id, response.data] as const;
        } catch { return [item.id, { approved: item.governance_approved, can_approve: false }] as const; }
      }));
      setGovernance(Object.fromEntries(entries));
    }
    catch (err) { setError(extractApiErrorMessage(err)); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  async function createPolicy(event: FormEvent) {
    event.preventDefault(); setSaving(true); setError(null); setNotice(null);
    try {
      const created = await createBreakGlassPolicy({ ...DEFAULT_POLICY, duration_minutes: Number(duration), review_deadline_hours: Number(deadline), allowed_record_categories: csv(categories), notification_recipient_groups: csv(groups) });
      setPolicies((items) => [created, ...items]); setNotice("Draft policy created. Submit it when its scope has been reviewed.");
    } catch (err) { setError(extractApiErrorMessage(err)); }
    finally { setSaving(false); }
  }

  async function govern(id: string, revoke: boolean) {
    const reason = window.prompt("Clinical governance decision reason");
    if (!reason?.trim()) return;
    setSaving(true); setError(null);
    try {
      await apiRequest("/iam/break-glass/policies/" + id + "/governance/", {
        method: revoke ? "DELETE" : "POST", body: JSON.stringify({ reason }),
      });
      await load(); setNotice("Clinical governance decision recorded.");
    } catch (err) { setError(extractApiErrorMessage(err)); } finally { setSaving(false); }
  }

  async function advance(policy: BreakGlassPolicy, action: "submit" | "approve" | "publish") {
    setSaving(true); setError(null); setNotice(null);
    try {
      const updated = await transitionBreakGlassPolicy(policy.id, action);
      setPolicies((items) => items.map((item) => item.id === updated.id ? updated : item));
      setNotice(`Policy ${action}ted successfully.`);
    } catch (err) { setError(extractApiErrorMessage(err)); }
    finally { setSaving(false); }
  }

  return <div className="space-y-5">
    <section className="rounded-3xl bg-[#102d43] p-7 text-white">
      <p className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">FR-IAM-12</p>
      <h2 className="mt-2 text-2xl font-bold">Emergency access policy</h2>
      <p className="mt-2 max-w-3xl text-sm text-[#e1f6f6]">Configure the hospital-wide policy that Doctors can read before requesting patient-specific emergency access. Publishing never changes an already active clinical grant.</p>
    </section>
    {error && <ErrorState message={error} onRetry={() => void load()} />}
    {notice && <Card role="status" className="border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-950">{notice}</Card>}
    <Card className="space-y-4 p-5">
      <div><h3 className="font-semibold text-ink">Create policy draft</h3><p className="text-sm text-muted">Initial grants are deliberately read-only. Cross-hospital access and unsupported MFA cannot be enabled here.</p></div>
      <form onSubmit={(event) => void createPolicy(event)} className="grid gap-4 md:grid-cols-2">
        <label className="text-sm font-medium">Duration (minutes)<input value={duration} onChange={(e) => setDuration(e.target.value)} type="number" min="1" required className="mt-1 w-full rounded-lg border border-line bg-canvas px-3 py-2" /></label>
        <label className="text-sm font-medium">Review deadline (hours)<input value={deadline} onChange={(e) => setDeadline(e.target.value)} type="number" min="1" required className="mt-1 w-full rounded-lg border border-line bg-canvas px-3 py-2" /></label>
        <label className="text-sm font-medium">Record categories<input value={categories} onChange={(e) => setCategories(e.target.value)} required className="mt-1 w-full rounded-lg border border-line bg-canvas px-3 py-2" /></label>
        <label className="text-sm font-medium">Notification groups<input value={groups} onChange={(e) => setGroups(e.target.value)} disabled placeholder="Unavailable until approved" className="mt-1 w-full rounded-lg border border-line bg-canvas px-3 py-2" /></label>
        <div className="md:col-span-2"><Button disabled={saving} type="submit">Create draft</Button></div>
      </form>
    </Card>
    <GrantOversightPanel />
    <Card className="space-y-3 p-5"><h3 className="font-semibold text-ink">Policy lifecycle</h3>
      {loading ? <LoadingState message="Loading emergency access policies..." /> : policies.length === 0 ? <p className="text-sm text-muted">No policy has been configured for this hospital.</p> : policies.map((policy) => <div key={policy.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line p-4"><div><div className="flex items-center gap-2"><strong>Version {policy.version}</strong><StatusBadge label={policy.status} tone={policy.status === "published" ? "ok" : policy.status === "draft" ? "neutral" : "warn"} /></div><p className="mt-1 text-sm text-muted">{policy.duration_minutes} minutes · Read-only · {policy.allowed_record_categories.join(", ")}</p></div><div className="flex gap-2">{policy.status === "draft" && <Button disabled={saving} variant="secondary" onClick={() => void advance(policy, "submit")}>Submit</Button>}{policy.status === "submitted" && <Button disabled={saving} variant="secondary" onClick={() => void advance(policy, "approve")}>Approve</Button>}{governance[policy.id] && <span className="text-sm text-muted">{governance[policy.id].approved ? "Clinical governance approved" : "Clinical governance pending"}</span>}
        {governance[policy.id]?.can_approve && <Button disabled={saving} variant="secondary" onClick={() => void govern(policy.id, governance[policy.id].approved)}>{governance[policy.id].approved ? "Revoke governance" : "Record governance approval"}</Button>}
        {policy.status === "approved" && <Button disabled={saving || !governance[policy.id]?.approved} onClick={() => void advance(policy, "publish")}>Publish</Button>}</div></div>)}</Card>
  </div>;
}
