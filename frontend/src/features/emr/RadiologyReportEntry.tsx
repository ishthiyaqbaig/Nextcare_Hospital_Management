import { useState } from "react";
import { Button } from "@/components/ui/button";
import { triggerBlobDownload } from "@/features/payments/paymentUtils";
import type { PreferredLanguage } from "@/features/patients/types";
import { downloadEmrRadiologyPdf } from "./api";
import type { EmrRadiologyReport } from "./types";

export function RadiologyReportEntry({ report, patientId, language }: {
  report: EmrRadiologyReport;
  patientId: string;
  language: PreferredLanguage;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const te = language === "te";
  const date = (value: string) => new Date(value).toLocaleString(te ? "te-IN" : "en-IN");
  async function download() {
    setBusy(true);
    setError("");
    try {
      const blob = await downloadEmrRadiologyPdf(patientId, report.report_id, report.version);
      triggerBlobDownload(blob, `radiology-${report.report_id}-v${report.version}.pdf`);
    } catch (err) {
      const unavailable = err instanceof Error && ["401", "403", "404"].includes(err.message);
      setError(unavailable
        ? (te ? "ఈ నివేదిక అందుబాటులో లేదు." : "This report is unavailable or access is restricted.")
        : (te ? "PDF డౌన్‌లోడ్ విఫలమైంది." : "PDF download failed. Try again."));
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="mt-2 min-w-0 rounded-lg border border-line p-2 [overflow-wrap:anywhere]">
      <summary className="cursor-pointer font-semibold">
        {report.procedure} · {report.modality} · {report.report_number} · v{report.version}
      </summary>
      <dl className="mt-2 space-y-2">
        <div><dt>{te ? "పరీక్ష పూర్తయిన సమయం" : "Study completed"}</dt><dd>{report.completed_at ? date(report.completed_at) : "—"}</dd></div>
        <div><dt>{te ? "విడుదల" : "Released"}</dt><dd>{date(report.released_at)} · {report.radiologist}</dd></div>
        <div><dt>{te ? "పరిశీలనలు" : "Findings"}</dt><dd className="whitespace-pre-wrap">{report.findings}</dd></div>
        <div><dt>{te ? "నిర్ధారణ" : "Impression"}</dt><dd className="whitespace-pre-wrap">{report.impression}</dd></div>
        {report.recommendations && <div><dt>{te ? "సిఫార్సులు" : "Recommendations"}</dt><dd className="whitespace-pre-wrap">{report.recommendations}</dd></div>}
      </dl>
      <Button className="mt-2" type="button" disabled={busy} onClick={() => void download()}>
        {busy ? (te ? "డౌన్‌లోడ్ అవుతోంది…" : "Downloading…") : (te ? "PDF డౌన్‌లోడ్" : "Download PDF")}
      </Button>
      {error && <p role="alert">{error}</p>}
    </details>
  );
}
