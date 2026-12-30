import { useEffect, useState, type FormEvent } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useAuth, extractApiErrorMessage } from "@/features/iam/authContextHelpers";
import { listDocumentSequences, createDocumentSequence, patchDocumentSequence, type AdminDocumentSequence } from "./api";

export function NumberingPanel() {
  const { user } = useAuth();
  const canEdit = !!user?.effective_permissions?.some(p => p.module_code === "FR-ADM" && p.resource_code === "document_sequences" && p.action === "configure");
  const [rows, setRows] = useState<AdminDocumentSequence[]>([]);
  const [draft, setDraft] = useState({document_type: "", prefix: "", financial_year: "", padding_length: 6});
  const [editing, setEditing] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  async function load() {
    setLoading(true); setError("");
    try { setRows(await listDocumentSequences()); } catch (e) { setError(extractApiErrorMessage(e)); } finally { setLoading(false); }
  }
  useEffect(() => { void load(); }, []);
  async function save(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      if (editing) await patchDocumentSequence(editing, {prefix: draft.prefix, padding_length: draft.padding_length});
      else await createDocumentSequence(draft);
      setEditing(""); setDraft({document_type: "", prefix: "", financial_year: "", padding_length: 6}); await load();
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  return <Card className="space-y-4 p-5"><h2 className="text-xl font-semibold">Document numbering</h2>
    <p className="text-sm text-muted">Current values are allocated by the document services. Counters cannot be reset here.</p>
    {error && <div role="alert"><p>{error}</p><Button type="button" variant="secondary" onClick={() => void load()}>Reload sequences</Button></div>}
    {loading ? <p role="status" className="text-muted">Loading sequences…</p> : error ? null : rows.length ? rows.map(r => <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line p-3">
      <span>{r.document_type} · {r.prefix} · FY {r.financial_year} · Current value: {r.current_value}</span>
      {canEdit && <Button variant="secondary" onClick={() => {setEditing(r.id); setDraft(r);}}>Edit</Button>}
    </div>) : <p className="text-muted">No document sequences configured.</p>}
    {canEdit && <form onSubmit={save} className="grid gap-3 sm:grid-cols-2">
      <label>Document type<input disabled={!!editing} required className="block w-full border border-line bg-canvas p-2" value={draft.document_type} onChange={e => setDraft({...draft, document_type: e.target.value})}/></label>
      <label>Financial year<input disabled={!!editing} required className="block w-full border border-line bg-canvas p-2" value={draft.financial_year} onChange={e => setDraft({...draft, financial_year: e.target.value})}/></label>
      <label>Prefix<input required className="block w-full border border-line bg-canvas p-2" value={draft.prefix} onChange={e => setDraft({...draft, prefix: e.target.value})}/></label>
      <label>Padding<input type="number" min={4} max={10} required className="block w-full border border-line bg-canvas p-2" value={draft.padding_length} onChange={e => setDraft({...draft, padding_length: Number(e.target.value)})}/></label>
      <Button disabled={busy}>{editing ? "Save sequence" : "Create sequence"}</Button>
      {editing && <Button type="button" variant="secondary" onClick={() => {setEditing(""); setDraft({document_type: "", prefix: "", financial_year: "", padding_length: 6});}}>Cancel</Button>}
    </form>}
  </Card>;
}
