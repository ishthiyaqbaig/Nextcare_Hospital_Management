import { useEffect, useState, type FormEvent } from "react";
import { apiRequest } from "@/lib/api/client";
import { useAuth, extractApiErrorMessage } from "@/features/iam/authContextHelpers";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listDepartments, type AdminDepartment } from "./api";

type Closure = { id: string; department: string | null; date: string; reason: string; active: boolean };
export function ClosurePanel() {
  const { user } = useAuth();
  const canEdit = !!user?.effective_permissions?.some(p => p.module_code === "FR-ADM" && p.resource_code === "master_data" && p.action === "configure");
  const [rows, setRows] = useState<Closure[]>([]);
  const [departments, setDepartments] = useState<AdminDepartment[]>([]);
  const [draft, setDraft] = useState({department: "", date: "", reason: "", active: true});
  const [editing, setEditing] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function load() {
    setLoading(true);
    try {
      const [closures, depts] = await Promise.all([apiRequest<Closure[]>("/admin/closures/"), listDepartments()]);
      setRows(closures.data); setDepartments(depts);
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setLoading(false); }
  }
  useEffect(() => { void load(); }, []);
  async function save(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      await apiRequest("/admin/closures/" + (editing ? editing + "/" : ""), {method: editing ? "PUT" : "POST",
        body: JSON.stringify({...draft, department: draft.department || null})});
      setEditing(""); setDraft({department: "", date: "", reason: "", active: true}); await load();
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  return <Card className="space-y-4 p-5">
    <h2 className="text-xl font-semibold">Operational closures</h2>
    <p className="text-sm text-muted">Closure dates prevent new appointment bookings. Resolve existing appointments before activating a closure.</p>
    {error && <p role="alert">{error}</p>}{loading ? <p role="status">Loading closures…</p> :
      rows.length ? <div className="space-y-2">{rows.map(r => <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line p-3">
        <span>{r.date} · {r.department ? departments.find(d => d.id === r.department)?.name ?? "Department" : "Hospital-wide"} · {r.active ? "Active" : "Inactive"} · {r.reason}</span>
        {canEdit && <Button variant="secondary" onClick={() => { setEditing(r.id); setDraft({...r, department: r.department ?? ""}); }}>Edit</Button>}
      </div>)}</div> : <p className="text-muted">No closure dates configured.</p>}
    {canEdit && <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
      <label>Scope<select className="block w-full rounded-lg border border-line bg-canvas p-2" value={draft.department} onChange={e => setDraft({...draft, department: e.target.value})}>
        <option value="">Hospital-wide</option>{departments.filter(d => d.is_active).map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
      <label>Date<input className="block w-full rounded-lg border border-line bg-canvas p-2" type="date" required value={draft.date} onChange={e => setDraft({...draft, date: e.target.value})}/></label>
      <label>Reason<input className="block w-full rounded-lg border border-line bg-canvas p-2" required maxLength={250} value={draft.reason} onChange={e => setDraft({...draft, reason: e.target.value})}/></label>
      <label className="flex items-center gap-2"><input type="checkbox" checked={draft.active} onChange={e => setDraft({...draft, active: e.target.checked})}/> Active</label>
      <div className="flex gap-2"><Button disabled={busy}>{editing ? "Save changes" : "Add closure"}</Button>
      {editing && <Button type="button" variant="secondary" onClick={() => {setEditing(""); setDraft({department: "", date: "", reason: "", active: true});}}>Cancel</Button>}</div>
    </form>}
  </Card>;
}
