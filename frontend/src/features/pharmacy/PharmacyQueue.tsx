import { useEffect, useMemo, useState } from "react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listPrescriptionsApi } from "@/features/prescriptions/api";
import type { PrescriptionRecord } from "@/features/prescriptions/types";
import type { PreferredLanguage } from "@/features/patients/types";

export function PharmacyQueue({ language, onOpenPrescriptions, onOpenBilling }: {
  language: PreferredLanguage;
  onOpenPrescriptions: () => void;
  onOpenBilling?: (prescriptionId: string) => void;
}) {
  const te = language === "te";
  const [search, setSearch] = useState("");
  const [rows, setRows] = useState<PrescriptionRecord[]>();
  const [failed, setFailed] = useState(false);
  const [selectedId, setSelectedId] = useState("");

  useEffect(() => {
    let active = true;
    listPrescriptionsApi({ status: "finalized", page_size: "50" })
      .then((result) => { if (active) setRows(result.items); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);

  const filtered = useMemo(() => (rows ?? []).filter((rx) => {
    const term = search.trim().toLowerCase();
    return !term || [rx.prescription_number, rx.patient_name, rx.patient_uhid].some((value) => value.toLowerCase().includes(term));
  }), [rows, search]);
  const selected = rows?.find((rx) => rx.id === selectedId) ?? null;

  if (failed) return <ErrorState message="Could not load prescriptions for billing." />;
  if (!rows) return <LoadingState message="Loading pharmacy billing..." />;

  return <div className="space-y-5">
    <p role="status" className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
      Frontend dispensing is unavailable until authoritative inventory batch selection is connected. No stock is decremented here.
    </p>
    <Card className="space-y-2"><div className="flex flex-wrap items-center justify-between gap-2"><div><h2 className="text-lg font-semibold text-ink">{te ? "ఫార్మసీ బిల్లింగ్" : "Medicine billing"}</h2><p className="text-sm text-muted">{te ? "బిల్లు చేయడానికి ప్రిస్క్రిప్షన్‌ను ఎంచుకోండి." : "Select a prescription, then continue to Billing to create the invoice."}</p></div><Button type="button" variant="secondary" onClick={onOpenPrescriptions}>{te ? "ప్రిస్క్రిప్షన్లు" : "View prescriptions"}</Button></div></Card>
    <Card className="space-y-3"><label className="block text-sm font-medium text-ink">{te ? "రోగి లేదా ప్రిస్క్రిప్షన్ కోసం వెతకండి" : "Search patient, hospital ID or prescription"}<input value={search} onChange={(event) => setSearch(event.target.value)} className="mt-1 block w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink" placeholder="Name, hospital ID or prescription number" /></label>{filtered.length === 0 ? <EmptyState title="No eligible prescriptions" description="Try another patient or prescription number." /> : <div className="grid grid-cols-1 gap-3 md:grid-cols-2">{filtered.map((rx) => <button key={rx.id} type="button" onClick={() => setSelectedId(rx.id)} className={`rounded-xl border p-4 text-left transition ${selectedId === rx.id ? "border-primary bg-primary/5" : "border-line bg-canvas hover:border-primary"}`}><p className="font-mono text-sm font-semibold text-ink">{rx.prescription_number}</p><p className="mt-1 font-medium text-ink">{rx.patient_name}</p><p className="text-sm text-muted">{rx.patient_uhid} · {rx.items.length} medicine{rx.items.length === 1 ? "" : "s"}</p></button>)}</div>}</Card>
    {selected && <Card className="space-y-4 border-primary/40" aria-label="Selected prescription for billing"><div><p className="text-sm font-semibold text-primary">Ready for billing</p><h3 className="text-lg font-bold text-ink">{selected.patient_name} · {selected.patient_uhid}</h3><p className="text-sm text-muted">{selected.prescription_number} · {selected.items.length} medicine{selected.items.length === 1 ? "" : "s"}</p></div><div className="flex flex-wrap gap-2"><Button type="button" onClick={() => onOpenBilling?.(selected.id)}>Create bill in Billing dashboard</Button><Button type="button" variant="secondary" onClick={() => setSelectedId("")}>Choose another prescription</Button></div></Card>}
  </div>;
}
