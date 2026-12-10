import { useEffect, useRef, useState, type FormEvent } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { PreferredLanguage } from "@/features/patients/types";
import { apiRequest } from "@/lib/api/client";

type BloodRequest = {
  id: string;
  patient_uhid: string;
  encounter_number: string;
  clinician: string;
  component: string;
  quantity: number;
  indication: string;
  priority: "routine" | "urgent";
  created_at: string;
};

export function BloodRequests({ language, encounterId, canSubmit = false }: {
  language: PreferredLanguage;
  encounterId?: string;
  canSubmit?: boolean;
}) {
  const te = language === "te";
  const title = te ? "రక్త భాగాల అభ్యర్థనలు" : "Blood component requests";
  const path = encounterId ? `/blood-bank/encounters/${encounterId}/requests/` : "/blood-bank/requests/";
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [result, setResult] = useState<{ rows: BloodRequest[]; more: boolean }>();
  const [loadError, setLoadError] = useState(false);
  const [submitError, setSubmitError] = useState(false);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const submission = useRef<string | null>(null);
  const submitting = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<BloodRequest[]>(`${path}?page=${page}`, { signal: controller.signal })
      .then(({ data, meta }) => {
        if (!controller.signal.aborted) setResult({ rows: data, more: Boolean(meta.pagination?.next) });
      })
      .catch(() => { if (!controller.signal.aborted) setLoadError(true); });
    return () => controller.abort();
  }, [path, page, refresh]);

  function reload() {
    setResult(undefined);
    setLoadError(false);
    setRefresh((value) => value + 1);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    submitting.current = true;
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    submission.current ??= crypto.randomUUID();
    setBusy(true);
    setSubmitError(false);
    setSaved(false);
    try {
      await apiRequest(path, {
        method: "POST",
        body: JSON.stringify({ ...data, quantity: Number(data.quantity), submission_id: submission.current }),
      });
      submission.current = null;
      form.reset();
      setSaved(true);
      setPage(1);
      reload();
    } catch {
      setSubmitError(true);
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-3">
      <h2 className="font-semibold">{title}</h2>
      <p className="text-sm text-muted">{te ? "అభ్యర్థనలు సమీక్షకు మాత్రమే." : "Requests are held for review. This workspace does not reserve or issue blood."}</p>
      {canSubmit && encounterId && (
        <form onSubmit={(event) => void submit(event)} onChange={() => { submission.current = null; }}>
          <fieldset disabled={busy} className="grid gap-2 sm:grid-cols-2">
            <label>{te ? "రక్త భాగం" : "Requested component"} <input name="component" required maxLength={120} className="block w-full rounded border bg-canvas p-2" /></label>
            <label>{te ? "పరిమాణం" : "Quantity"} <input name="quantity" type="number" min={1} max={32767} required className="block w-full rounded border bg-canvas p-2" /></label>
            <label>{te ? "వైద్య కారణం" : "Clinical indication"} <textarea name="indication" required maxLength={4000} className="block w-full rounded border bg-canvas p-2" /></label>
            <label>{te ? "ప్రాధాన్యత" : "Priority"} <select name="priority" className="block w-full rounded border bg-canvas p-2">
              <option value="routine">{te ? "సాధారణ" : "Routine"}</option><option value="urgent">{te ? "అత్యవసర" : "Urgent"}</option>
            </select></label>
            <Button type="submit" disabled={busy}>{busy ? (te ? "పంపుతోంది…" : "Submitting…") : (te ? "అభ్యర్థన పంపండి" : "Submit request")}</Button>
          </fieldset>
        </form>
      )}
      {saved && <p role="status">{te ? "అభ్యర్థన నమోదైంది." : "Request recorded for review."}</p>}
      {submitError && <ErrorState message={te ? "అభ్యర్థన నమోదు కాలేదు." : "Unable to confirm submission. Retry with the same details."} />}
      {loadError ? <ErrorState message={te ? "అభ్యర్థనలు లోడ్ కాలేదు." : "Unable to load requests."} onRetry={reload} />
        : !result ? <LoadingState /> : !result.rows.length ? <EmptyState title={title} description={te ? "అభ్యర్థనలు లేవు." : "No requests to display."} />
        : <ul className="space-y-2">{result.rows.map((row) => (
          <li key={row.id} className="rounded border border-line p-2 text-sm [overflow-wrap:anywhere]">
            <strong>{row.component} × {row.quantity}</strong>
            <p>{row.patient_uhid} · {row.encounter_number} · {row.clinician}</p>
            <p>{new Date(row.created_at).toLocaleString(te ? "te-IN" : "en-IN")} · {row.priority === "urgent" ? (te ? "అత్యవసర" : "Urgent") : (te ? "సాధారణ" : "Routine")} · {te ? "సమీక్ష పెండింగ్‌లో ఉంది" : "Pending review"}</p>
            <p className="whitespace-pre-wrap">{row.indication}</p>
          </li>
        ))}</ul>}
      <div className="flex gap-2">
        <Button variant="secondary" disabled={page === 1 || !result} onClick={() => { setResult(undefined); setPage(page - 1); }}>{te ? "మునుపటి" : "Previous"}</Button>
        <Button variant="secondary" disabled={!result?.more} onClick={() => { setResult(undefined); setPage(page + 1); }}>{te ? "తదుపరి" : "Next"}</Button>
      </div>
    </Card>
  );
}
