import { useCallback, useEffect, useState, type CSSProperties } from "react";
import { Calendar, ClipboardList, RefreshCw, Users } from "lucide-react";

import { DataTable } from "@/components/shared/DataTable";
import { ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listAppointmentsApi } from "@/features/appointments/api";
import { PortalArt } from "@/features/iam/PortalArt";
import type { V4PortalMeta } from "@/features/iam/portals";
import { listQueueTokensApi } from "@/features/queue/api";
import type { QueueTokenItem } from "@/features/queue/types";
import {
  getPortalDisplayName,
  getPortalDisplayTagline,
  useI18n,
  type UiLanguage,
} from "@/lib/i18n/translations";

import { listPatientsApi } from "./api";

function todayIstIso(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

const TEXT = {
  en: {
    eyebrow: "CONNECTED CARE • PATIENT ACCESS",
    refresh: "Refresh",
    loading: "Loading reception summary...",
    totalPatients: "Registered Patients",
    todayAppts: "Today's Appointments (IST)",
    checkedIn: "Checked In (Listed Today)",
    waitingQueue: "Waiting Queue Tokens",
    queuePreview: "Recent Queue Snapshot",
    quickActions: "Quick Workflows",
    openPatients: "Register / Search Patients",
    openAppointments: "Manage Appointments",
    openQueue: "Open Queue Desk",
    tokenCol: "Token",
    patientCol: "Patient / UHID",
    statusCol: "Status",
    counterCol: "Counter",
    noTokens: "No queue tokens issued today yet.",
  },
  te: {
    eyebrow: "సమన్వయ సేవ • రిసెప్షన్ డెస్క్",
    refresh: "రిఫ్రెష్",
    loading: "రిసెప్షన్ వివరాలు లోడ్ అవుతున్నాయి...",
    totalPatients: "నమోదైన రోగులు",
    todayAppts: "నేటి అపాయింట్‌మెంట్లు (IST)",
    checkedIn: "చెక్-ఇన్ అయినవి",
    waitingQueue: "వేచి ఉన్న క్యూ టోకెన్లు",
    queuePreview: "ఇటీవలి క్యూ స్థితి",
    quickActions: "త్వరిత సేవలు",
    openPatients: "రోగుల నమోదు / శోధన",
    openAppointments: "అపాయింట్‌మెంట్లు",
    openQueue: "క్యూ & టోకెన్ డెస్క్",
    tokenCol: "టోకెన్",
    patientCol: "రోగి / UHID",
    statusCol: "స్థితి",
    counterCol: "కౌంటర్",
    noTokens: "నేటి క్యూ టోకెన్లు ఇంకా లేవు.",
  },
};

export function ReceptionOverviewPanel({
  portal,
  language,
  onNavigateTab,
}: {
  portal: V4PortalMeta;
  language?: UiLanguage;
  onNavigateTab: (tab: string) => void;
}) {
  const { language: ctxLang } = useI18n();
  const lang = language ?? ctxLang;
  const t = TEXT[lang];

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [patientTotal, setPatientTotal] = useState(0);
  const [todayApptTotal, setTodayApptTotal] = useState(0);
  const [checkedInCount, setCheckedInCount] = useState(0);
  const [waitingTotal, setWaitingTotal] = useState(0);
  const [tokens, setTokens] = useState<QueueTokenItem[]>([]);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const today = todayIstIso();
      const [patRes, apptRes, waitRes, recentTokensRes] = await Promise.all([
        listPatientsApi({ page: 1, page_size: 1 }),
        listAppointmentsApi({ date: today, page_size: 50 }),
        listQueueTokensApi({ status: "waiting", page_size: 1 }),
        listQueueTokensApi({ page_size: 10 }),
      ]);
      const patPag = patRes.meta?.pagination as Record<string, unknown> | null;
      const pCount =
        patPag && typeof patPag.count === "number" ? patPag.count : patRes.data.length;
      setPatientTotal(pCount);
      setTodayApptTotal(apptRes.totalCount);
      setCheckedInCount(
        apptRes.items.filter((a) => a.status === "checked_in" || a.status === "completed").length,
      );
      setWaitingTotal(waitRes.totalCount);
      setTokens(recentTokensRes.items.slice(0, 6));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reception summary.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  return (
    <div className="space-y-5">
      <section
        className="v4-hero flex flex-wrap items-center justify-between gap-6 overflow-hidden rounded-3xl p-6 text-white"
        style={{ "--nc-accent": portal.accent } as CSSProperties}
      >
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
            {t.eyebrow}
          </small>
          <h2 className="mt-1 text-2xl font-bold">
            {getPortalDisplayName(portal.slug, portal.name, lang)}
          </h2>
          <p className="mt-1 text-sm text-[#e1f6f6]">
            {getPortalDisplayTagline(portal.slug, portal.tagline, lang)}
          </p>
          <div className="mt-4">
            <Button type="button" variant="secondary" onClick={() => void loadSummary()}>
              <RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" />
              {t.refresh}
            </Button>
          </div>
        </div>
        <PortalArt portal={portal} />
      </section>

      {error && <ErrorState message={error} onRetry={() => void loadSummary()} />}

      {loading ? (
        <LoadingState message={t.loading} />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Card className="space-y-1">
              <p className="text-xs uppercase tracking-wide text-muted">{t.totalPatients}</p>
              <p className="text-2xl font-bold text-ink">{patientTotal}</p>
            </Card>
            <Card className="space-y-1">
              <p className="text-xs uppercase tracking-wide text-muted">{t.todayAppts}</p>
              <p className="text-2xl font-bold text-ink">{todayApptTotal}</p>
            </Card>
            <Card className="space-y-1">
              <p className="text-xs uppercase tracking-wide text-muted">{t.checkedIn}</p>
              <p className="text-2xl font-bold text-ink">{checkedInCount}</p>
            </Card>
            <Card className="space-y-1">
              <p className="text-xs uppercase tracking-wide text-muted">{t.waitingQueue}</p>
              <p className="text-2xl font-bold text-ink">{waitingTotal}</p>
            </Card>
          </div>

          <Card className="space-y-3">
            <h3 className="text-base font-semibold text-ink">{t.quickActions}</h3>
            <div className="flex flex-wrap gap-2">
              <Button type="button" onClick={() => onNavigateTab("Patients")}>
                <Users className="mr-1.5 h-4 w-4" aria-hidden="true" />
                {t.openPatients}
              </Button>
              <Button type="button" variant="secondary" onClick={() => onNavigateTab("Appointments")}>
                <Calendar className="mr-1.5 h-4 w-4" aria-hidden="true" />
                {t.openAppointments}
              </Button>
              <Button type="button" variant="secondary" onClick={() => onNavigateTab("Queue")}>
                <ClipboardList className="mr-1.5 h-4 w-4" aria-hidden="true" />
                {t.openQueue}
              </Button>
            </div>
          </Card>

          <Card className="space-y-3">
            <h3 className="text-base font-semibold text-ink">{t.queuePreview}</h3>
            {tokens.length === 0 ? (
              <p className="text-sm text-muted">{t.noTokens}</p>
            ) : (
              <DataTable
                columns={[
                  { key: "token", header: t.tokenCol, render: (r) => <code>{r.display_token}</code> },
                  {
                    key: "patient",
                    header: t.patientCol,
                    render: (r) => `${r.patient_name || "—"} (${r.uhid || "—"})`,
                  },
                  {
                    key: "status",
                    header: t.statusCol,
                    render: (r) => (
                      <StatusBadge
                        label={r.status}
                        tone={r.status === "waiting" ? "warn" : r.status === "completed" ? "ok" : "neutral"}
                      />
                    ),
                  },
                  { key: "counter", header: t.counterCol, render: (r) => r.counter_label || "—" },
                ]}
                rows={tokens}
                rowKey={(r) => r.id}
              />
            )}
          </Card>
        </>
      )}
    </div>
  );
}
