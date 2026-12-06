import { useCallback, useEffect, useState } from "react";
import { ClipboardList } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card } from "@/components/ui/card";
import type { OpdEncounterItem } from "@/features/opd/types";
import type { PreferredLanguage } from "@/features/patients/types";
import type { ApiErrorEnvelope } from "@/lib/api/client";

import { listPatientEncounterHistoryApi } from "./api";

const LABELS = {
  en: {
    heading: "Longitudinal Encounter History (B5 EMR Foundation)",
    subtitle:
      "Authorized encounter history anchored to the canonical OPD Encounter for this patient.",
    pendingModules:
      "Structured EMR clinical notes, diagnoses, allergies, and vitals modules are pending Developer A app registration (`apps.emr`) and `FR-EMR` permission seed approval.",
    loading: "Loading patient encounter history...",
    emptyTitle: "No recorded encounters",
    emptyDescription: "No prior assigned OPD encounters found for this patient.",
    serviceLabel: "Service snapshot",
    followUpLabel: "Follow-up",
    reasonLabel: "Reason",
  },
  te: {
    heading: "దీర్ఘకాలిక ఎన్కౌంటర్ చరిత్ర (B5 EMR పునాది)",
    subtitle: "ఈ రోగికి సంబంధించిన ప్రామాణిక OPD ఎన్కౌంటర్ చరిత్ర.",
    pendingModules:
      "క్లినికల్ నోట్స్, రోగ నిర్ధారణలు, అలర్జీలు మరియు వైటల్స్ మాడ్యూళ్లు డెవలపర్ A (`apps.emr`, `FR-EMR`) అనుమతి కోసం వేచి ఉన్నాయి.",
    loading: "ఎన్కౌంటర్ చరిత్ర లోడ్ అవుతోంది...",
    emptyTitle: "నమోదైన ఎన్కౌంటర్లు లేవు",
    emptyDescription: "ఈ రోగికి మునుపటి OPD ఎన్కౌంటర్లు కనుగొనబడలేదు.",
    serviceLabel: "సేవ స్నాప్‌షాట్",
    followUpLabel: "తదుపరి సూచనలు",
    reasonLabel: "కారణం",
  },
};

function statusTone(status: OpdEncounterItem["status"]): "ok" | "warn" | "neutral" {
  if (status === "completed") return "ok";
  if (status === "in_progress") return "warn";
  return "neutral";
}

function extractErr(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const apiErr = err as ApiErrorEnvelope;
    return apiErr.error?.message || "Unable to load patient encounter history.";
  }
  return "Unable to reach NextCare encounter history endpoint.";
}

export function EncounterHistoryPanel({
  patientId,
  activeEncounterId,
  refreshTrigger = 0,
  language = "en",
}: {
  patientId: string;
  activeEncounterId?: string;
  refreshTrigger?: number;
  language?: PreferredLanguage;
}) {
  const t = LABELS[language];
  const [encounters, setEncounters] = useState<OpdEncounterItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listPatientEncounterHistoryApi(patientId);
      setEncounters(res.encounters);
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setLoading(false);
    }
  }, [patientId]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory, refreshTrigger]);

  return (
    <Card className="space-y-3" aria-label={t.heading}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ClipboardList className="h-4 w-4 text-primary" aria-hidden="true" />
          <h4 className="text-base font-semibold text-ink">{t.heading}</h4>
        </div>
        <StatusBadge label="B5 EMR Prep • Canonical Encounter" tone="neutral" />
      </div>
      <p className="text-xs text-muted">{t.subtitle}</p>
      <p className="rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-muted">
        {t.pendingModules}
      </p>

      {loading ? (
        <LoadingState message={t.loading} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void loadHistory()} />
      ) : encounters.length === 0 ? (
        <EmptyState title={t.emptyTitle} description={t.emptyDescription} />
      ) : (
        <ul className="space-y-2">
          {encounters.map((enc) => (
            <li
              key={enc.id}
              className={`rounded-xl border p-3 text-sm ${
                enc.id === activeEncounterId
                  ? "border-primary bg-primary/5"
                  : "border-line bg-canvas"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-semibold text-ink">
                    {enc.encounter_number}
                  </span>
                  <span className="text-xs text-muted">
                    {enc.department_name} • {enc.visit_type}
                  </span>
                </div>
                <StatusBadge label={enc.status} tone={statusTone(enc.status)} />
              </div>
              <div className="mt-1.5 grid grid-cols-1 gap-1 text-xs text-muted sm:grid-cols-2">
                <div>
                  <strong className="text-ink">{t.serviceLabel}:</strong>{" "}
                  {enc.consultation_service_code || enc.consultation_service_snapshot_status}
                </div>
                {enc.reason && (
                  <div>
                    <strong className="text-ink">{t.reasonLabel}:</strong> {enc.reason}
                  </div>
                )}
              </div>
              {enc.follow_up && (
                <div className="mt-1 text-xs text-muted">
                  <strong className="text-ink">{t.followUpLabel}:</strong> {enc.follow_up}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
