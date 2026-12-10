import { useCallback, useEffect, useState } from "react";
import { AlertTriangle } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { PreferredLanguage } from "@/features/patients/types";
import { acknowledgeCriticalLabResult, listCriticalLabResults } from "./api";
import type { LabResult } from "./types";

export function DoctorLabCriticalResultsPanel({ encounterId, language }: { encounterId: string; language: PreferredLanguage }) {
  const te = language === "te";
  const [rows, setRows] = useState<LabResult[]>([]);
  const [acknowledged, setAcknowledged] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const results = await listCriticalLabResults();
      setRows(results.filter((result) => result.encounter_id === encounterId));
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load critical results.");
    } finally {
      setLoading(false);
    }
  }, [encounterId]);

  useEffect(() => { void load(); }, [load]);

  async function acknowledge(resultId: string) {
    setError("");
    try {
      await acknowledgeCriticalLabResult(resultId);
      setAcknowledged((current) => current.includes(resultId) ? current : [...current, resultId]);
    } catch (ackError) {
      setError(ackError instanceof Error ? ackError.message : "Unable to acknowledge the result.");
    }
  }

  return (
    <Card className="space-y-3">
      <div className="flex items-center gap-2"><AlertTriangle className="h-5 w-5 text-danger" /><div><h3 className="text-base font-semibold">{te ? "క్రిటికల్ ల్యాబ్ ఫలితాలు" : "Critical laboratory results"}</h3><p className="text-xs text-muted">{te ? "ఈ ఎన్‌కౌంటర్‌కు సంబంధించిన క్రిటికల్ ఫలితాలు." : "Critical results associated with this encounter."}</p></div></div>
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      {loading ? <LoadingState message={te ? "క్రిటికల్ ఫలితాలు లోడ్ అవుతున్నాయి..." : "Loading critical results..."} /> : rows.length === 0 ? <EmptyState title={te ? "క్రిటికల్ ఫలితాలు లేవు" : "No critical results"} description={te ? "క్రిటికల్ పరిమితులు దాటిన ఫలితాలు ఇక్కడ కనిపిస్తాయి." : "Results crossing configured critical thresholds appear here."} /> : (
        <div className="space-y-2">{rows.map((row) => <div key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-danger/30 bg-danger/5 p-3"><div><div className="font-semibold">{row.test_name}</div><div className="text-sm">{row.result_value} {row.unit}</div><div className="text-xs text-muted">{row.order_number} · {row.patient_uhid}</div></div><div className="flex items-center gap-2"><StatusBadge label="CRITICAL" tone="error" /><Button type="button" variant="secondary" disabled={acknowledged.includes(row.id)} onClick={() => void acknowledge(row.id)}>{acknowledged.includes(row.id) ? (te ? "గుర్తించారు" : "Acknowledged") : (te ? "గుర్తించండి" : "Acknowledge")}</Button></div></div>)}</div>
      )}
    </Card>
  );
}
