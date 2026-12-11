import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Monitor, RefreshCw, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";

import { ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { ApiErrorEnvelope } from "@/lib/api/client";
import { useI18n } from "@/lib/i18n/translations";

import { getPublicQueueDisplayApi } from "./api";
import type { PublicQueueDisplayBoard, QueueTokenStatus } from "./types";

const LABELS = {
  en: {
    title: "OPD Live Queue Display Board",
    subtitle:
      "Public waiting room display showing active token numbers and counters only. Zero patient names, UHIDs, or clinical information are displayed.",
    backPublic: "Hospital Public Home",
    departmentLabel: "Clinical department",
    refresh: "Refresh now",
    loading: "Loading live queue board...",
    nowServing: "Now Serving & Called Tokens",
    waitingNext: "Waiting & Upcoming Tokens",
    noneServing: "No tokens are currently called or in consultation.",
    noneWaiting: "No tokens waiting in queue.",
    generalCounter: "Reception / OPD Counter",
    waitingKpi: "Waiting",
    calledKpi: "Called / Recalled",
    inServiceKpi: "In Service",
    completedKpi: "Completed Today",
    priorityPrefix: "P",
  },
  te: {
    title: "OPD లైవ్ క్యూ డిస్‌ప్లే బోర్డ్",
    subtitle:
      "బహిరంగ వెయిటింగ్ రూమ్ డిస్‌ప్లే — టోకెన్ నంబర్లు మరియు కౌంటర్లు మాత్రమే చూపబడతాయి. రోగి పేరు, UHID లేదా వైద్య వివరాలు ఉండవు.",
    backPublic: "ఆసుపత్రి హోమ్ పేజీ",
    departmentLabel: "వైద్య విభాగం",
    refresh: "రిఫ్రెష్",
    loading: "లైవ్ క్యూ బోర్డు లోడ్ అవుతోంది...",
    nowServing: "ప్రస్తుతం పిలువబడిన / సేవలో ఉన్న టోకెన్లు",
    waitingNext: "వేచి ఉన్న తదుపరి టోకెన్లు",
    noneServing: "ప్రస్తుతం పిలువబడిన టోకెన్లు లేవు.",
    noneWaiting: "వేచి ఉన్న టోకెన్లు లేవు.",
    generalCounter: "OPD కౌంటర్",
    waitingKpi: "వేచి ఉన్నవి",
    calledKpi: "పిలువబడినవి",
    inServiceKpi: "సేవలో",
    completedKpi: "నేడు పూర్తయినవి",
    priorityPrefix: "ప్రాధాన్యత P",
  },
};

function statusTone(status: QueueTokenStatus): "ok" | "warn" | "error" | "neutral" {
  switch (status) {
    case "called":
    case "recalled":
    case "in_service":
    case "completed":
      return "ok";
    case "waiting":
    case "skipped":
      return "warn";
    default:
      return "neutral";
  }
}

export function PublicQueueDisplayPage() {
  const { language } = useI18n();
  const t = LABELS[language];

  const [selectedDeptId, setSelectedDeptId] = useState<string>("");
  const [board, setBoard] = useState<PublicQueueDisplayBoard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBoard = useCallback(async (deptId?: string) => {
    setError(null);
    try {
      const res = await getPublicQueueDisplayApi(
        deptId ? { department_id: deptId } : {},
      );
      setBoard(res.data);
      if (!deptId && res.data.department_id) {
        setSelectedDeptId(res.data.department_id);
      }
    } catch (err) {
      const msg =
        err && typeof err === "object" && "error" in err
          ? (err as ApiErrorEnvelope).error?.message || "Queue board unavailable."
          : "Queue board unavailable.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setLoading(true);
    void loadBoard(selectedDeptId || undefined);
  }, [selectedDeptId, loadBoard]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      void loadBoard(selectedDeptId || undefined);
    }, 15000);
    return () => window.clearInterval(timer);
  }, [selectedDeptId, loadBoard]);

  return (
    <main className="mx-auto w-full max-w-[1300px] flex-1 space-y-6 px-4 py-6 sm:px-6">
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-primary text-white">
              <Monitor className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-xl font-bold text-ink">{t.title}</h1>
              <p className="text-xs text-muted">{t.subtitle}</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge label="Zero-PHI Public Display" tone="ok" />
            <Link
              to="/public"
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-primary"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              {t.backPublic}
            </Link>
          </div>
        </div>

        <div className="flex flex-wrap items-end justify-between gap-3 border-t border-line pt-3">
          <div className="flex flex-wrap items-center gap-3">
            <label htmlFor="pub-que-dept" className="text-xs font-semibold text-muted">
              {t.departmentLabel}
            </label>
            <select
              id="pub-que-dept"
              value={selectedDeptId}
              onChange={(e) => setSelectedDeptId(e.target.value)}
              className="rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              {(board?.departments || []).map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.code})
                </option>
              ))}
            </select>
            {board && (
              <span className="text-xs font-mono text-muted">
                {board.queue_date} • {board.timezone}
              </span>
            )}
          </div>
          <Button
            type="button"
            variant="secondary"
            onClick={() => void loadBoard(selectedDeptId || undefined)}
          >
            <RefreshCw className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
            {t.refresh}
          </Button>
        </div>
      </Card>

      {error && (
        <ErrorState
          message={error}
          onRetry={() => void loadBoard(selectedDeptId || undefined)}
        />
      )}

      {loading && !board ? (
        <LoadingState message={t.loading} />
      ) : board ? (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Card className="space-y-1">
              <p className="text-xs uppercase tracking-wide text-muted">{t.calledKpi}</p>
              <p className="text-2xl font-bold text-ink">
                {(board.summary?.called ?? 0) + (board.summary?.recalled ?? 0)}
              </p>
            </Card>
            <Card className="space-y-1">
              <p className="text-xs uppercase tracking-wide text-muted">{t.inServiceKpi}</p>
              <p className="text-2xl font-bold text-ink">
                {board.summary?.in_service ?? 0}
              </p>
            </Card>
            <Card className="space-y-1">
              <p className="text-xs uppercase tracking-wide text-muted">{t.waitingKpi}</p>
              <p className="text-2xl font-bold text-ink">
                {board.summary?.waiting ?? 0}
              </p>
            </Card>
            <Card className="space-y-1">
              <p className="text-xs uppercase tracking-wide text-muted">{t.completedKpi}</p>
              <p className="text-2xl font-bold text-ink">
                {board.summary?.completed ?? 0}
              </p>
            </Card>
          </div>

          <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card className="space-y-3" aria-label={t.nowServing}>
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-ink">{t.nowServing}</h2>
                <ShieldCheck className="h-4 w-4 text-primary" aria-hidden="true" />
              </div>
              {board.now_serving.length === 0 ? (
                <p className="text-sm text-muted">{t.noneServing}</p>
              ) : (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {board.now_serving.map((tok) => (
                    <div
                      key={tok.token_number}
                      className="flex items-center justify-between rounded-xl border-2 border-primary/40 bg-canvas p-4"
                    >
                      <div>
                        <div className="font-mono text-2xl font-bold text-ink">
                          {tok.display_token}
                        </div>
                        <div className="text-xs font-medium text-muted">
                          {tok.counter_label || t.generalCounter} • {t.priorityPrefix}
                          {tok.priority}
                        </div>
                      </div>
                      <StatusBadge label={tok.status} tone={statusTone(tok.status)} />
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="space-y-3" aria-label={t.waitingNext}>
              <h2 className="text-base font-semibold text-ink">{t.waitingNext}</h2>
              {board.waiting_next.length === 0 ? (
                <p className="text-sm text-muted">{t.noneWaiting}</p>
              ) : (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {board.waiting_next.map((tok) => (
                    <div
                      key={tok.token_number}
                      className="flex items-center justify-between rounded-xl border border-line bg-canvas p-3"
                    >
                      <div>
                        <div className="font-mono text-lg font-bold text-ink">
                          {tok.display_token}
                        </div>
                        <div className="text-xs text-muted">
                          {tok.counter_label || t.generalCounter} • {t.priorityPrefix}
                          {tok.priority}
                        </div>
                      </div>
                      <StatusBadge label={tok.status} tone={statusTone(tok.status)} />
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </section>
        </>
      ) : null}
    </main>
  );
}
