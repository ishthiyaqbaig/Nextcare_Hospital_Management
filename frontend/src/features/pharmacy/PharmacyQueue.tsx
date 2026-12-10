import { useEffect, useState } from "react";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiRequest } from "@/lib/api/client";
import type { PrescriptionRecord } from "@/features/prescriptions/types";
import type { PreferredLanguage } from "@/features/patients/types";

export function PharmacyQueue({ language, onOpenPrescriptions }: {
  language: PreferredLanguage;
  onOpenPrescriptions: () => void;
}) {
  const te = language === "te";
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [result, setResult] = useState<{ rows: PrescriptionRecord[]; more: boolean }>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ search, page: String(page) });
    apiRequest<PrescriptionRecord[]>(`/pharmacy/queue/?${params}`, { signal: controller.signal })
      .then(({ data, meta }) => {
        if (!controller.signal.aborted) {
          setResult({ rows: data, more: Boolean(meta.pagination?.next) });
        }
      })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [search, page, refresh]);
  function resetResult() {
    setFailed(false);
    setResult(undefined);
  }
  return (
    <Card className="space-y-4">
      <h2 className="text-lg font-semibold">{te ? "ఫార్మసీ సమీక్ష" : "Pharmacy review queue"}</h2>
      <p role="status" className="text-sm text-muted">
        {te ? "నిల్వ మరియు పంపిణీకి FR-INV అవసరం." : "Stock availability, dispensing and returns require FR-INV. No stock or charges are recorded here."}
      </p>
      <Button variant="secondary" onClick={onOpenPrescriptions}>{te ? "ప్రిస్క్రిప్షన్ చరిత్ర" : "Prescription history and PDFs"}</Button>
      <label className="block text-sm">
        {te ? "ప్రిస్క్రిప్షన్ లేదా రోగిని వెతకండి" : "Search by prescription, encounter or patient"}
        <input type="search" value={search} className="block w-full rounded border border-line bg-canvas p-2"
          onChange={(event) => { resetResult(); setPage(1); setSearch(event.target.value); }} />
      </label>
      {failed ? <ErrorState message={te ? "వివరాలు లోడ్ కాలేదు." : "Could not load the pharmacy queue."}
        onRetry={() => { resetResult(); setRefresh((n) => n + 1); }} />
        : !result ? <LoadingState />
        : !result.rows.length ? <EmptyState title={te ? "ప్రిస్క్రిప్షన్లు లేవు" : "No eligible prescriptions"}
          description={te ? "వెతుకులాటను మార్చి చూడండి." : "Try a different search or check again after a prescription is finalized."} />
        : result.rows.map((rx) => (
          <details key={rx.id} className="rounded border border-line p-3 [overflow-wrap:anywhere]">
            <summary className="cursor-pointer font-medium">{rx.prescription_number} · {rx.patient_name} · {rx.patient_uhid}</summary>
            <p className="my-2 text-sm text-muted">{rx.prescriber_name_snapshot || rx.prescribed_by_name} · {rx.finalized_at && new Date(rx.finalized_at).toLocaleString(te ? "te-IN" : "en-IN")}</p>
            <p className="text-sm">{te ? "అలర్జీలను క్లినికల్ రికార్డులో ధృవీకరించండి." : "Verify allergies in the clinical record. This queue does not verify allergy status."}</p>
            <ul className="mt-2 space-y-1 text-sm">
              {rx.items.map((item) => <li key={item.id}>
                {item.medicine_name_snapshot} · {te ? "సూచించిన పరిమాణం" : "Prescribed quantity"} {item.quantity ?? "—"}
                {item.instructions && <p className="whitespace-pre-wrap">{item.instructions}</p>}
              </li>)}
            </ul>
          </details>
        ))}
      <div className="flex gap-2">
        <Button variant="secondary" disabled={page === 1 || !result} onClick={() => { resetResult(); setPage(page - 1); }}>{te ? "మునుపటి" : "Previous"}</Button>
        <Button variant="secondary" disabled={!result?.more} onClick={() => { resetResult(); setPage(page + 1); }}>{te ? "తదుపరి" : "Next"}</Button>
      </div>
    </Card>
  );
}
