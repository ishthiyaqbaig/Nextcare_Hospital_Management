import { useCallback, useEffect, useState } from "react";

import { EmptyState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { DashboardLanguage } from "@/lib/i18n/translations";
import { isMockMode } from "@/services/mock/provider";

import {
  acknowledgeReceptionPatientContactRequest,
  listReceptionPatientContactRequests,
  type PatientContactRequest,
} from "./patientPortalApi";

const COPY = {
  en: { title: "Patient messages for Reception", loading: "Loading patient messages…", empty: "No patient messages are waiting.", refresh: "Refresh", acknowledge: "Start review", received: "Received", under_review: "Under review", resolved: "Resolved", demo: "Synthetic demo inbox. Requests are not sent outside this preview." },
  te: { title: "రిసెప్షన్‌కు రోగుల సందేశాలు", loading: "రోగుల సందేశాలు లోడ్ అవుతున్నాయి…", empty: "రోగుల సందేశాలు ఏవీ లేవు.", refresh: "రిఫ్రెష్", acknowledge: "సమీక్ష ప్రారంభించండి", received: "అందింది", under_review: "సమీక్షలో ఉంది", resolved: "పరిష్కరించబడింది", demo: "కల్పిత డెమో ఇన్‌బాక్స్. ఈ ప్రివ్యూ వెలుపల అభ్యర్థనలు పంపబడవు." },
  hi: { title: "रिसेप्शन के लिए मरीजों के संदेश", loading: "मरीजों के संदेश लोड हो रहे हैं…", empty: "कोई मरीज संदेश प्रतीक्षा में नहीं है।", refresh: "रीफ़्रेश", acknowledge: "समीक्षा शुरू करें", received: "प्राप्त", under_review: "समीक्षाधीन", resolved: "हल किया गया", demo: "केवल सिमुलेटेड डेमो इनबॉक्स। अनुरोध इस प्रीव्यू से बाहर नहीं भेजे जाते।" },
  ur: { title: "ریسیپشن کے لیے مریضوں کے پیغامات", loading: "مریضوں کے پیغامات لوڈ ہو رہے ہیں…", empty: "کوئی مریض پیغام انتظار میں نہیں ہے۔", refresh: "ریفریش", acknowledge: "جائزہ شروع کریں", received: "موصول", under_review: "جائزے میں", resolved: "حل شدہ", demo: "صرف فرضی ڈیمو اِن باکس۔ درخواستیں اس پیش نظارہ سے باہر نہیں بھیجی جاتیں۔" },
} satisfies Record<DashboardLanguage, Record<string, string>>;

export function ReceptionContactInbox({ language }: { language: DashboardLanguage }) {
  const t = COPY[language];
  const [requests, setRequests] = useState<PatientContactRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const load = useCallback(async () => {
    setLoading(true);
    try { setRequests(await listReceptionPatientContactRequests()); }
    catch { setRequests([]); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);
  if (!isMockMode) return null;

  async function beginReview(request: PatientContactRequest) {
    setBusyId(request.id);
    try {
      const updated = await acknowledgeReceptionPatientContactRequest(request.id);
      setRequests((rows) => rows.map((row) => row.id === updated.id ? updated : row));
    } finally { setBusyId(null); }
  }

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><h3 className="font-semibold text-ink">{t.title}</h3><p className="text-xs text-muted">{t.demo}</p></div>
        <Button type="button" variant="secondary" onClick={() => void load()} disabled={loading}>{t.refresh}</Button>
      </div>
      {loading ? <p className="text-sm text-muted">{t.loading}</p> : requests.length === 0 ? (
        <EmptyState title={t.title} description={t.empty} />
      ) : (
        <div className="space-y-3">
          {requests.map((request) => (
            <div key={request.id} className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-line bg-canvas p-4">
              <div className="min-w-0 space-y-1">
                <div className="flex flex-wrap items-center gap-2"><strong>{request.patient_name}</strong><span className="font-mono text-xs text-muted">{request.patient_uhid}</span><StatusBadge label={t[request.status]} tone={request.status === "resolved" ? "ok" : request.status === "received" ? "warn" : "neutral"} /></div>
                <p className="text-xs text-muted">{request.reference} · {request.category} · {request.created_at_ist}</p>
                <p className="whitespace-pre-wrap text-sm">{request.message}</p>
              </div>
              {request.status === "received" && <Button type="button" variant="secondary" disabled={busyId === request.id} onClick={() => void beginReview(request)}>{t.acknowledge}</Button>}
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
