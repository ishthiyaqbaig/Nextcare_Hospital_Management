import { useEffect, useState, type FormEvent } from "react";
import { apiRequest, apiUrl } from "@/lib/api/client";
import { useAuth, extractApiErrorMessage } from "@/features/iam/authContextHelpers";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

type Kind = "branding" | "prescription" | "invoice" | "report";
type Version = { id: string; kind: Kind; language: string; version: number; enabled: boolean; display_name: string;
  primary_color: string; accent_color: string; contact_line: string; header: string; footer: string; reason: string; has_logo: boolean };
const empty = { enabled: true, display_name: "", primary_color: "#102D43", accent_color: "#087F80",
  contact_line: "", header: "", footer: "", reason: "" };

export function PresentationPanel() {
  const { user } = useAuth();
  const canEdit = !!user?.effective_permissions?.some(p => p.module_code === "FR-ADM" && p.resource_code === "master_data" && p.action === "configure");
  const [kind, setKind] = useState<Kind>("branding");
  const [language, setLanguage] = useState("en");
  const [rows, setRows] = useState<Version[]>([]);
  const [draft, setDraft] = useState(empty);
  const [logo, setLogo] = useState<File | null>(null);
  const [removeLogo, setRemoveLogo] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState("");
  async function load() {
    try { setRows((await apiRequest<Version[]>("/admin/presentation/")).data); }
    catch (e) { setError(extractApiErrorMessage(e)); }
  }
  useEffect(() => { void load(); }, []);
  useEffect(() => {
    return () => { if (preview) URL.revokeObjectURL(preview); };
  }, [preview]);
  function edit(row?: Version) {
    setDraft(row ? { enabled: row.enabled, display_name: row.display_name, primary_color: row.primary_color,
      accent_color: row.accent_color, contact_line: row.contact_line, header: row.header, footer: row.footer, reason: "" } : empty);
    setLogo(null); setRemoveLogo(false); setMessage(""); setError("");
  }
  function form() {
    const body = new FormData();
    Object.entries({ ...draft, kind, language: kind === "branding" ? "en" : language, remove_logo: removeLogo })
      .forEach(([k, v]) => body.append(k, String(v)));
    if (logo) body.append("logo", logo);
    return body;
  }
  async function save(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError(""); setMessage("");
    try { await apiRequest("/admin/presentation/", { method: "POST", body: form() }); await load(); edit(); setMessage("New version saved."); }
    catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  async function showPreview() {
    setBusy(true); setError("");
    try {
      const csrf = document.cookie.split("; ").find(c => c.startsWith("csrftoken="))?.split("=")[1] ?? "";
      const response = await fetch(apiUrl("/admin/presentation/preview/"), { method: "POST", credentials: "include",
        headers: { "X-CSRFToken": decodeURIComponent(csrf) }, body: form() });
      if (!response.ok) throw new Error("Unable to preview this template.");
      setPreview(URL.createObjectURL(await response.blob()));
    } catch (e) { setError(e instanceof Error ? e.message : "Preview failed."); } finally { setBusy(false); }
  }
  const fields = ["display_name", "primary_color", "accent_color", "contact_line", "header", "footer", "reason"] as const;
  const versions = rows.filter(r => r.kind === kind && r.language === (kind === "branding" ? "en" : language));
  return <Card className="space-y-4 p-5">
    <h2 className="text-xl font-semibold">Hospital branding and document templates</h2>
    <p className="text-sm text-muted">Changes create a new version. Finalized documents retain their earlier presentation.</p>
    {error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}
    <div className="grid gap-3 sm:grid-cols-2">
      <label>Document<select className="block w-full border border-line bg-canvas p-2" value={kind}
        onChange={e => { setKind(e.target.value as Kind); edit(); }}>
        {["branding","prescription","invoice","report"].map(k => <option key={k} value={k}>{k}</option>)}
      </select></label>
      {kind !== "branding" && <label>Language<select className="block w-full border border-line bg-canvas p-2" value={language}
        onChange={e => { setLanguage(e.target.value); edit(); }}>
        {[["en","English"],["te","Telugu"],["hi","Hindi"],["ur","Urdu"]].map(([v,l]) => <option key={v} value={v}>{l}</option>)}
      </select></label>}
    </div>
    {versions.length ? <div className="space-y-2">{versions.map(r => <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line p-3" key={r.id}>
      <span>Version {r.version} · {r.enabled ? "Enabled" : "Disabled"} · {r.reason}</span>
      {canEdit && <Button variant="secondary" onClick={() => edit(r)}>Use as draft</Button>}
    </div>)}</div> : <p className="text-muted">No versions configured.</p>}
    {canEdit && <form onSubmit={save} className="space-y-3">
      {kind !== "branding" && <p className="text-sm text-muted">Approved placeholders are {"{hospital_name}, {document_title}, {document_number}"}.</p>}
      <div className="grid gap-3 sm:grid-cols-2">{fields.filter(f => kind === "branding" || ["header","footer","reason"].includes(f)).map(f =>
        <label key={f} className="text-sm">{f.replace(/_/g, " ")}
          <input className="block w-full rounded-lg border border-line bg-canvas p-2" value={draft[f]} maxLength={f === "reason" ? 500 : 250}
            required={f === "reason"} onChange={e => setDraft(d => ({ ...d, [f]: e.target.value }))} /></label>)}</div>
      <label className="flex gap-2"><input type="checkbox" checked={draft.enabled} onChange={e => setDraft(d => ({...d, enabled: e.target.checked}))} /> Enable this version</label>
      {kind === "branding" && <><label>Logo (PNG or JPEG, up to 1 MB)<input type="file" accept="image/png,image/jpeg"
        onChange={e => setLogo(e.target.files?.[0] ?? null)} /></label>
        <label className="flex gap-2"><input type="checkbox" checked={removeLogo} onChange={e => setRemoveLogo(e.target.checked)} /> Remove current logo</label></>}
      <div className="flex flex-wrap gap-2"><Button disabled={busy}>Publish new version</Button>
        <Button type="button" variant="secondary" disabled={busy || !draft.reason.trim()} onClick={() => void showPreview()}>Preview PDF</Button></div>
    </form>}
    {preview && <iframe title="Document preview" src={preview} className="h-96 w-full rounded-lg border border-line" />}
  </Card>;
}
