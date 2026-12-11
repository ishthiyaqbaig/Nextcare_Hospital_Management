import { useCallback, useEffect, useState } from "react";
import { Bell, Play, RefreshCw, SkipForward, Volume2 } from "lucide-react";

import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { ApiErrorEnvelope } from "@/lib/api/client";
import type { PreferredLanguage } from "@/features/patients/types";

import {
  callQueueTokenApi,
  listQueueTokensApi,
  recallQueueTokenApi,
  skipQueueTokenApi,
  startQueueTokenApi,
} from "./api";
import type { QueueTokenItem, QueueTokenStatus } from "./types";

const TEXT = {
  en: {
    heading: "Department OPD Queue",
    badge: "FR-QUE • Priority Ordered",
    refresh: "Refresh Queue",
    call: "Call",
    recall: "Recall",
    skip: "Skip",
    startToken: "Start Token",
    openEncounter: "Open Encounter",
    skipPromptTitle: "Skip token",
    skipPlaceholder: "Reason for skipping",
    skipConfirm: "Confirm skip",
    cancel: "Cancel",
    unassigned: "Unassigned",
  },
  te: {
    heading: "విభాగం OPD క్యూ",
    badge: "FR-QUE • ప్రాధాన్యత క్రమం",
    refresh: "క్యూ రిఫ్రెష్",
    call: "పిలువు",
    recall: "మళ్లీ పిలువు",
    skip: "దాటు",
    startToken: "ప్రారంభించు",
    openEncounter: "ఎన్కౌంటర్ తెరవండి",
    skipPromptTitle: "టోకెన్ దాటవేత",
    skipPlaceholder: "కారణం నమోదు చేయండి",
    skipConfirm: "నిర్ధారించండి",
    cancel: "రద్దు",
    unassigned: "కేటాయించబడలేదు",
  },
};

function toneForStatus(status: QueueTokenStatus): "ok" | "warn" | "error" | "neutral" {
  if (status === "called" || status === "recalled" || status === "in_service" || status === "completed") {
    return "ok";
  }
  if (status === "waiting" || status === "skipped") return "warn";
  if (status === "cancelled") return "error";
  return "neutral";
}

function extractMsg(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    return (err as ApiErrorEnvelope).error?.message || "Queue action failed.";
  }
  return "Queue action failed.";
}

export function DoctorQueuePanel({
  language = "en",
  refreshTrigger = 0,
  onSelectEncounter,
  onQueueChanged,
}: {
  language?: PreferredLanguage;
  refreshTrigger?: number;
  onSelectEncounter?: (encounterId: string) => void;
  onQueueChanged?: () => void;
}) {
  const t = TEXT[language];
  const [tokens, setTokens] = useState<QueueTokenItem[]>([]);
  const [actionError, setActionError] = useState<string | null>(null);
  const [skipTarget, setSkipTarget] = useState<QueueTokenItem | null>(null);
  const [skipReason, setSkipReason] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    try {
      const res = await listQueueTokensApi({
        active_only: true,
        ordering: "priority",
        page_size: 20,
      });
      setTokens(Array.isArray(res?.items) ? res.items : []);
    } catch {
      setTokens([]);
    }
  }, []);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue, refreshTrigger]);

  if (tokens.length === 0) {
    return null;
  }

  const runAction = async (token: QueueTokenItem, fn: () => Promise<unknown>) => {
    setActionError(null);
    setBusyId(token.id);
    try {
      await fn();
      await loadQueue();
      onQueueChanged?.();
    } catch (err) {
      setActionError(extractMsg(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <Card className="space-y-3" aria-label={t.heading}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Bell className="h-4 w-4 text-primary" aria-hidden="true" />
          <h3 className="text-base font-semibold text-ink">
            {t.heading} ({tokens.length})
          </h3>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge label={t.badge} tone="neutral" />
          <Button type="button" variant="secondary" onClick={() => void loadQueue()}>
            <RefreshCw className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
            {t.refresh}
          </Button>
        </div>
      </div>

      {actionError && (
        <p role="alert" className="text-xs font-medium text-red-700 dark:text-red-300">
          {actionError}
        </p>
      )}

      {skipTarget && (
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-amber-300 bg-canvas p-2.5">
          <span className="text-xs font-semibold text-ink">
            {t.skipPromptTitle} {skipTarget.display_token}:
          </span>
          <input
            type="text"
            aria-label={t.skipPlaceholder}
            value={skipReason}
            onChange={(e) => setSkipReason(e.target.value)}
            placeholder={t.skipPlaceholder}
            className="flex-1 rounded-md border border-line bg-surface px-2.5 py-1 text-xs text-ink"
          />
          <Button
            type="button"
            disabled={!skipReason.trim() || busyId === skipTarget.id}
            onClick={() =>
              void runAction(skipTarget, async () => {
                await skipQueueTokenApi(skipTarget.id, {
                  reason: skipReason.trim(),
                  expected_version: skipTarget.version,
                });
                setSkipTarget(null);
                setSkipReason("");
              })
            }
          >
            {t.skipConfirm}
          </Button>
          <Button
            type="button"
            variant="secondary"
            onClick={() => {
              setSkipTarget(null);
              setSkipReason("");
            }}
          >
            {t.cancel}
          </Button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
        {tokens.map((tok) => (
          <div
            key={tok.id}
            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-canvas p-3"
          >
            <div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-sm font-bold text-ink">
                  {tok.display_token}
                </span>
                <StatusBadge label={`P${tok.priority}`} tone={tok.priority <= 2 ? "warn" : "neutral"} />
                <StatusBadge label={tok.status} tone={toneForStatus(tok.status)} />
              </div>
              <div className="text-xs text-muted">
                {tok.patient_name} ({tok.uhid}) • {tok.doctor_name || t.unassigned}
                {tok.counter_label ? ` • ${tok.counter_label}` : ""}
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {tok.status === "waiting" && (
                <Button
                  type="button"
                  variant="secondary"
                  disabled={busyId === tok.id}
                  onClick={() =>
                    void runAction(tok, () =>
                      callQueueTokenApi(tok.id, { expected_version: tok.version }),
                    )
                  }
                >
                  <Volume2 className="mr-1 h-3 w-3" aria-hidden="true" />
                  {t.call}
                </Button>
              )}
              {(tok.status === "called" || tok.status === "skipped") && (
                <Button
                  type="button"
                  variant="secondary"
                  disabled={busyId === tok.id}
                  onClick={() =>
                    void runAction(tok, () =>
                      recallQueueTokenApi(tok.id, { expected_version: tok.version }),
                    )
                  }
                >
                  {t.recall}
                </Button>
              )}
              {(tok.status === "waiting" || tok.status === "called" || tok.status === "recalled") && (
                <Button
                  type="button"
                  variant="secondary"
                  disabled={busyId === tok.id}
                  onClick={() => {
                    setSkipTarget(tok);
                    setSkipReason("");
                  }}
                >
                  <SkipForward className="mr-1 h-3 w-3" aria-hidden="true" />
                  {t.skip}
                </Button>
              )}
              {tok.encounter_id &&
                (tok.status === "called" || tok.status === "recalled") && (
                  <Button
                    type="button"
                    disabled={busyId === tok.id}
                    onClick={() =>
                      void runAction(tok, () =>
                        startQueueTokenApi(tok.id, { expected_version: tok.version }),
                      )
                    }
                  >
                    <Play className="mr-1 h-3 w-3" aria-hidden="true" />
                    {t.startToken}
                  </Button>
                )}
              {tok.encounter_id && onSelectEncounter && (
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => onSelectEncounter(tok.encounter_id!)}
                >
                  {t.openEncounter}
                </Button>
              )}
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
