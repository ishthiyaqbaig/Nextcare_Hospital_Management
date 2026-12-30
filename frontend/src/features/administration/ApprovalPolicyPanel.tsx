import { useCallback, useEffect, useState, type FormEvent } from "react";
import { apiRequestLive } from "@/lib/api/client";
import type { DashboardLanguage } from "@/lib/i18n/translations";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { extractApiErrorMessage } from "./api";

type Workflow = { owner: string; service: string; scope: string; maker_checker: string };
type Version = { id: string; hospital_id: string; workflow: string; version: number; status: string; reason: string;
  max_requisition_amount: string | null; max_po_amount: string | null };
type Catalogue = { catalogue: Record<string, Workflow>; unsupported: Record<string, string>;
  versions: Version[]; capabilities: { configure: boolean; activate: boolean; deactivate: boolean } };

const labels = {
  en: ["Approval policies", "Domain execution remains authoritative", "Workflow", "Hospital scope", "Requisition limit", "Purchase order limit", "Change reason", "Create draft", "Version history", "Activate", "Deactivate", "Unsupported configuration", "Loading policies", "No versions", "Maker-checker required"],
  te: ["ఆమోద విధానాలు", "అమలు సంబంధిత విభాగం ఆధీనంలో ఉంటుంది", "కార్యప్రవాహం", "ఆసుపత్రి పరిధి", "అభ్యర్థన పరిమితి", "కొనుగోలు ఆర్డర్ పరిమితి", "మార్పు కారణం", "ముసాయిదా సృష్టించండి", "వెర్షన్ చరిత్ర", "సక్రియం చేయండి", "నిలిపివేయండి", "మద్దతు లేని అమరికలు", "విధానాలు లోడ్ అవుతున్నాయి", "వెర్షన్లు లేవు", "స్వతంత్ర ఆమోదం అవసరం"],
  hi: ["अनुमोदन नीतियाँ", "कार्यान्वयन संबंधित विभाग के अधीन है", "कार्यप्रवाह", "अस्पताल का दायरा", "अनुरोध सीमा", "खरीद आदेश सीमा", "बदलाव का कारण", "मसौदा बनाएँ", "संस्करण इतिहास", "सक्रिय करें", "निष्क्रिय करें", "असमर्थित विन्यास", "नीतियाँ लोड हो रही हैं", "कोई संस्करण नहीं", "स्वतंत्र अनुमोदन आवश्यक"],
  ur: ["منظوری کی پالیسیاں", "عمل درآمد متعلقہ شعبے کے اختیار میں ہے", "ورک فلو", "ہسپتال کا دائرہ", "درخواست کی حد", "خریداری آرڈر کی حد", "تبدیلی کی وجہ", "مسودہ بنائیں", "ورژن کی تاریخ", "فعال کریں", "غیر فعال کریں", "غیر معاون ترتیبات", "پالیسیاں لوڈ ہو رہی ہیں", "کوئی ورژن نہیں", "آزاد منظوری ضروری"],
};

export function ApprovalPolicyPanel({ language }: { language: DashboardLanguage }) {
  const t = labels[language];
  const [data, setData] = useState<Catalogue | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [workflow, setWorkflow] = useState("");
  const [req, setReq] = useState("");
  const [po, setPo] = useState("");
  const [reason, setReason] = useState("");
  const load = useCallback(async () => {
    setBusy(true); setError("");
    try {
      const result = await apiRequestLive<Catalogue>("/admin/approval-policies/");
      setData(result.data);
      setWorkflow(previous => previous || Object.keys(result.data.catalogue)[0] || "");
    } catch (err) { setError(extractApiErrorMessage(err)); }
    finally { setBusy(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  async function create(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      await apiRequestLive("/admin/approval-policies/", { method: "POST", body: JSON.stringify({
        workflow, reason, max_requisition_amount: req || null, max_po_amount: po || null,
      }) });
      setReason(""); await load();
    } catch (err) { setError(extractApiErrorMessage(err)); }
    finally { setBusy(false); }
  }
  async function transition(id: string, action: "activate" | "deactivate") {
    setBusy(true); setError("");
    try { await apiRequestLive("/admin/approval-policies/" + id + "/" + action + "/", { method: "POST" }); await load(); }
    catch (err) { setError(extractApiErrorMessage(err)); } finally { setBusy(false); }
  }
  return <div className="space-y-5">
    <Card className="space-y-2 p-6"><h2 className="text-xl font-semibold text-ink">{t[0]}</h2>
      <p className="text-sm text-muted">{t[1]}</p></Card>
    {error && <Card role="alert" className="p-4">{error} <Button variant="secondary" onClick={() => void load()}>Retry</Button></Card>}
    {!data && busy && <p role="status">{t[12]}…</p>}
    {data && <><Card className="space-y-3 p-5"><h3 className="font-semibold">{t[2]}</h3>
      {Object.entries(data.catalogue).map(([key, item]) => <div key={key} className="rounded-lg border border-line p-3">
        <p className="font-medium">{key} · {item.owner}</p><p className="text-sm text-muted">{item.service} · {t[3]} · {t[14]}</p>
      </div>)}
      <details><summary className="cursor-pointer text-sm">{t[11]}</summary>
        {Object.entries(data.unsupported).map(([key, text]) => <p key={key} className="mt-2 text-sm text-muted">{key} · {text}</p>)}
      </details></Card>
      {data.capabilities.configure && <Card className="p-5"><form className="grid gap-4 md:grid-cols-2" onSubmit={e => void create(e)}>
        <label>{t[2]}<select className="mt-1 w-full rounded-lg border border-line bg-canvas p-2" value={workflow} onChange={e => setWorkflow(e.target.value)}>
          {Object.keys(data.catalogue).map(key => <option key={key}>{key}</option>)}</select></label>
        <label>{t[3]}<input className="mt-1 w-full rounded-lg border border-line bg-canvas p-2" value={data.versions[0]?.hospital_id ?? "Current hospital"} disabled /></label>
        <label>{t[4]}<input className="mt-1 w-full rounded-lg border border-line bg-canvas p-2" type="number" min="0" step="0.01" value={req} onChange={e => setReq(e.target.value)} /></label>
        <label>{t[5]}<input className="mt-1 w-full rounded-lg border border-line bg-canvas p-2" type="number" min="0" step="0.01" value={po} onChange={e => setPo(e.target.value)} /></label>
        <label className="md:col-span-2">{t[6]}<input required maxLength={250} className="mt-1 w-full rounded-lg border border-line bg-canvas p-2" value={reason} onChange={e => setReason(e.target.value)} /></label>
        <div><Button disabled={busy} type="submit">{t[7]}</Button></div>
      </form></Card>}
      <Card className="space-y-3 p-5"><h3 className="font-semibold">{t[8]}</h3>
        {!data.versions.length && <p className="text-sm text-muted">{t[13]}</p>}
        {data.versions.map(row => <div key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line p-3">
          <div><p className="font-medium">{row.workflow} · v{row.version} · {row.status}</p><p className="text-sm text-muted">{row.reason}</p></div>
          {row.status === "draft" && data.capabilities.activate && <Button disabled={busy} onClick={() => void transition(row.id, "activate")}>{t[9]}</Button>}
          {row.status === "active" && data.capabilities.deactivate && <Button disabled={busy} variant="secondary" onClick={() => void transition(row.id, "deactivate")}>{t[10]}</Button>}
        </div>)}
      </Card></>}
  </div>;
}
