import { useCallback, useEffect, useState } from "react";
import { Download } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { triggerBlobDownload } from "@/features/payments/paymentUtils";
import type { PreferredLanguage } from "@/features/patients/types";
import { downloadLabReportPdf, listLabReports } from "./api";
import type { LabReport } from "./types";

export function DoctorLabReportsPanel({ encounterId, language }: { encounterId: string; language: PreferredLanguage }) {
  const te = language === "te";
  const [reports, setReports] = useState<LabReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const rows = await listLabReports();
      setReports(rows.filter((report) => report.encounter_id === encounterId));
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load released reports.");
    } finally {
      setLoading(false);
    }
  }, [encounterId]);

  useEffect(() => { void load(); }, [load]);

  return (
    <Card className="space-y-3">
      <div><h3 className="text-base font-semibold">{te ? "ప్రయోగశాల నివేదికలు" : "Laboratory reports"}</h3><p className="text-xs text-muted">{te ? "ఈ ఎన్‌కౌంటర్‌కు సంబంధించిన విడుదలైన నివేదికలు మాత్రమే." : "Released report versions linked to this encounter."}</p></div>
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      {loading ? <LoadingState message={te ? "నివేదికలు లోడ్ అవుతున్నాయి..." : "Loading released reports..."} /> : reports.length === 0 ? <EmptyState title={te ? "విడుదలైన నివేదికలు లేవు" : "No released reports"} description={te ? "ధృవీకరించి విడుదల చేసిన నివేదికలు ఇక్కడ కనిపిస్తాయి." : "Verified and released laboratory reports will appear here."} /> : (
        <div className="space-y-2">{reports.map((report) => <div key={report.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-canvas p-3"><div><div className="font-semibold">{report.report_number}</div><div className="text-xs text-muted">{report.order_number} · v{report.current_version_detail?.version ?? report.current_version}</div></div><div className="flex items-center gap-2"><StatusBadge label={report.status} tone="ok" /><Button type="button" variant="secondary" onClick={() => void downloadLabReportPdf(report.id).then((blob) => triggerBlobDownload(blob, `${report.report_number}.pdf`))}><Download className="mr-1 h-4 w-4" />{te ? "PDF" : "Download"}</Button></div></div>)}</div>
      )}
    </Card>
  );
}
