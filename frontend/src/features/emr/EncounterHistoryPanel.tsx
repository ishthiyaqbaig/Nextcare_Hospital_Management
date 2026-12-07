import { useCallback, useEffect, useState } from "react";
import { ClipboardList, Pill, Activity } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card } from "@/components/ui/card";
import type { PreferredLanguage } from "@/features/patients/types";
import type { ApiErrorEnvelope } from "@/lib/api/client";

import { getEmrPatientTimelineApi, listPatientEncounterHistoryApi } from "./api";
import type {
  EmrIntegrationFeed,
  EmrPatientTimelineResponse,
  EmrTimelineEncounterItem,
} from "./types";

const LABELS = {
  en: {
    heading: "Longitudinal Patient Clinical Timeline (B5 EMR)",
    subtitle:
      "Authorized encounter history anchored to the canonical OPD Encounter, allergies, diagnoses, and immutable clinical notes.",
    loading: "Loading longitudinal clinical timeline...",
    emptyTitle: "No recorded encounters",
    emptyDescription: "No prior assigned OPD encounters found for this patient.",
    serviceLabel: "Service snapshot",
    followUpLabel: "Follow-up",
    reasonLabel: "Reason",
    diagnosesLabel: "Diagnoses",
    notesLabel: "Clinical Notes",
    nursingHeading: "Nursing Vitals Integration",
    rxHeading: "Prescriptions Integration",
    fallbackNotice:
      "Showing canonical OPD Encounter timeline; full structured EMR feed awaits Developer A URL mount (`apps.emr`).",
  },
  te: {
    heading: "దీర్ఘకాలిక రోగి క్లినికల్ టైమ్‌లైన్ (B5 EMR)",
    subtitle:
      "ప్రామాణిక OPD ఎన్కౌంటర్, అలర్జీలు, రోగ నిర్ధారణలు మరియు క్లినికల్ నోట్స్ ఆధారిత చరిత్ర.",
    loading: "దీర్ఘకాలిక క్లినికల్ టైమ్‌లైన్ లోడ్ అవుతోంది...",
    emptyTitle: "నమోదైన ఎన్కౌంటర్లు లేవు",
    emptyDescription: "ఈ రోగికి మునుపటి OPD ఎన్కౌంటర్లు కనుగొనబడలేదు.",
    serviceLabel: "సేవ స్నాప్‌షాట్",
    followUpLabel: "తదుపరి సూచనలు",
    reasonLabel: "కారణం",
    diagnosesLabel: "రోగ నిర్ధారణలు",
    notesLabel: "క్లినికల్ నోట్స్",
    nursingHeading: "నర్సింగ్ వైటల్స్ ఇంటిగ్రేషన్",
    rxHeading: "ప్రిస్క్రిప్షన్స్ ఇంటిగ్రేషన్",
    fallbackNotice:
      "ప్రామాణిక OPD ఎన్కౌంటర్ చరిత్ర చూపబడుతోంది; పూర్తి EMR ఫీడ్ కోసం డెవలపర్ A రూట్ నమోదు పెండింగ్‌లో ఉంది.",
  },
};

function statusTone(status: EmrTimelineEncounterItem["status"]): "ok" | "warn" | "neutral" {
  if (status === "completed") return "ok";
  if (status === "in_progress") return "warn";
  return "neutral";
}

function isApiError(err: unknown): err is ApiErrorEnvelope {
  return Boolean(err && typeof err === "object" && "error" in err);
}

function extractErr(err: unknown): string {
  if (isApiError(err)) {
    return err.error?.message || "Unable to load patient clinical timeline.";
  }
  return "Unable to reach NextCare EMR clinical timeline endpoint.";
}

function IntegrationBanner({
  title,
  feed,
  icon: Icon,
}: {
  title: string;
  feed: EmrIntegrationFeed;
  icon: typeof Activity;
}) {
  return (
    <div className="rounded-lg border border-line bg-canvas p-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-semibold text-ink">
          <Icon className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          <span>{title}</span>
        </div>
        <StatusBadge
          label={
            feed.integration_status === "integrated"
              ? `${feed.items.length} record(s)`
              : feed.integration_status === "permission_restricted"
                ? "Permission restricted"
                : "Pending integration"
          }
          tone={feed.integration_status === "integrated" ? "ok" : "neutral"}
        />
      </div>
      {feed.dependency ? <p className="mt-1 text-muted">{feed.dependency}</p> : null}
    </div>
  );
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
  const [timeline, setTimeline] = useState<EmrPatientTimelineResponse | null>(null);
  const [fallbackNotice, setFallbackNotice] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    setFallbackNotice(false);
    try {
      const res = await getEmrPatientTimelineApi(patientId, { page_size: 20 });
      setTimeline(res.timeline);
    } catch (err) {
      // Only fall back when the /api/v1/emr/ mount itself is absent (404 / NOT_FOUND) or in unmounted Vitest mocks
      const shouldFallback =
        !isApiError(err) || err.error?.code === "NOT_FOUND";
      if (shouldFallback) {
        try {
          const basic = await listPatientEncounterHistoryApi(patientId);
          setFallbackNotice(true);
          setTimeline({
            patient_id: patientId,
            uhid: basic.encounters[0]?.uhid || "",
            patient_name: basic.encounters[0]?.patient_name || "",
            identity_status: "active",
            has_active_allergies: false,
            allergies: [],
            encounters: basic.encounters.map((enc) => ({
              id: enc.id,
              encounter_number: enc.encounter_number,
              patient_id: enc.patient_id,
              uhid: enc.uhid,
              patient_name: enc.patient_name,
              doctor_id: enc.doctor_id,
              doctor_name: enc.doctor_name,
              department_id: enc.department_id,
              department_code: enc.department_code,
              department_name: enc.department_name,
              consultation_service_code: enc.consultation_service_code,
              consultation_service_name: enc.consultation_service_name,
              consultation_service_snapshot_status: enc.consultation_service_snapshot_status,
              visit_type: enc.visit_type,
              status: enc.status,
              reason: enc.reason,
              follow_up: enc.follow_up,
              started_at: enc.started_at,
              completed_at: enc.completed_at,
              created_at: enc.created_at,
              diagnoses: [],
              clinical_notes: [],
            })),
            nursing_integration: {
              integration_status: "pending_integration",
              dependency: "Pending Developer A nursing merge & branch integration (PR #19).",
              items: [],
            },
            prescription_integration: {
              integration_status: "pending_integration",
              dependency: "PR #20 (apps.prescriptions) merged on integration/sprint-01; pending branch integration.",
              items: [],
            },
          });
          return;
        } catch (fallbackErr) {
          setError(extractErr(fallbackErr));
          return;
        }
      }
      setError(extractErr(err));
    } finally {
      setLoading(false);
    }
  }, [patientId]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory, refreshTrigger]);

  const encounters = timeline?.encounters ?? [];

  return (
    <Card className="space-y-3" aria-label={t.heading}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ClipboardList className="h-4 w-4 text-primary" aria-hidden="true" />
          <h4 className="text-base font-semibold text-ink">{t.heading}</h4>
        </div>
        <StatusBadge label="B5 EMR • Canonical Encounter" tone="neutral" />
      </div>
      <p className="text-xs text-muted">{t.subtitle}</p>

      {fallbackNotice ? (
        <p className="rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-muted">
          {t.fallbackNotice}
        </p>
      ) : null}

      {timeline ? (
        <div className="grid gap-2 sm:grid-cols-2">
          <IntegrationBanner
            title={t.nursingHeading}
            feed={timeline.nursing_integration}
            icon={Activity}
          />
          <IntegrationBanner
            title={t.rxHeading}
            feed={timeline.prescription_integration}
            icon={Pill}
          />
        </div>
      ) : null}

      {loading ? (
        <LoadingState message={t.loading} />
      ) : error ? (
        <ErrorState message={error} onRetry={() => void loadHistory()} />
      ) : encounters.length === 0 ? (
        <EmptyState title={t.emptyTitle} description={t.emptyDescription} />
      ) : (
        <ul className="space-y-2">
          {encounters.map((enc) => {
            const isActive = enc.id === activeEncounterId;
            return (
              <li
                key={enc.id}
                className="rounded-lg border border-line bg-canvas px-3 py-2.5 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-semibold text-ink">
                      {enc.encounter_number}
                    </span>
                    <StatusBadge label={enc.status} tone={statusTone(enc.status)} />
                    {isActive ? <StatusBadge label="Active" tone="ok" /> : null}
                  </div>
                  <span className="text-muted">
                    {new Date(enc.created_at).toLocaleString()}
                  </span>
                </div>
                <div className="mt-1 grid gap-1 text-muted sm:grid-cols-2">
                  <span>
                    {enc.department_name} • {enc.doctor_name || "Assigned doctor"}
                  </span>
                  <span>
                    {t.serviceLabel}:{" "}
                    {enc.consultation_service_code || enc.consultation_service_snapshot_status}
                  </span>
                </div>
                {enc.reason ? (
                  <p className="mt-1 text-ink">
                    <span className="font-medium text-muted">{t.reasonLabel}: </span>
                    {enc.reason}
                  </p>
                ) : null}
                {enc.follow_up ? (
                  <p className="mt-0.5 text-ink">
                    <span className="font-medium text-muted">{t.followUpLabel}: </span>
                    {enc.follow_up}
                  </p>
                ) : null}
                {enc.diagnoses.length > 0 ? (
                  <p className="mt-1 text-ink">
                    <span className="font-medium text-muted">{t.diagnosesLabel}: </span>
                    {enc.diagnoses
                      .map((d) =>
                        d.diagnosis_code
                          ? `${d.diagnosis_code} ${d.diagnosis_text}`
                          : d.diagnosis_text,
                      )
                      .join("; ")}
                  </p>
                ) : null}
                {enc.clinical_notes.length > 0 ? (
                  <p className="mt-0.5 text-ink">
                    <span className="font-medium text-muted">{t.notesLabel}: </span>
                    {enc.clinical_notes
                      .map((n) => `${n.note_type} (${n.note_status} v${n.current_version})`)
                      .join(", ")}
                  </p>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}
