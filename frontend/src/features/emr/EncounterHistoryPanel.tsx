import { useCallback, useEffect, useState } from "react";
import { Activity, AlertTriangle, ClipboardList, Download, FileText, Pill } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { RadiologyReportEntry } from "./RadiologyReportEntry";
import type { NursingAssessment } from "@/features/nursing/types";
import { triggerBlobDownload } from "@/features/payments/paymentUtils";
import type { PrescriptionRecord } from "@/features/prescriptions/types";
import type { PreferredLanguage } from "@/features/patients/types";
import type { ApiErrorEnvelope } from "@/lib/api/client";

import {
  downloadEmrDischargeSummaryPdf,
  downloadEmrPatientClinicalRecordPdf,
  getEmrPatientTimelineApi,
  listPatientEncounterHistoryApi,
} from "./api";
import type {
  EmrIntegrationFeed,
  EmrLaboratoryReport,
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
    nursingEmpty: "No completed nursing assessments recorded for these encounters.",
    rxHeading: "Prescriptions Integration",
    rxEmpty: "No prescriptions recorded for these encounters.",
    nonFormularyBadge: "Non-Formulary",
    nfReasonLabel: "NF Reason",
    unavailable: "Unavailable",
    escalationFlagged: "Escalation",
    nurseLabel: "Nurse",
    recordedLabel: "Recorded",
    completedLabel: "Completed",
    observationsLabel: "Observations",
    handoffLabel: "Handoff",
    downloadRecordPdf: "Clinical Record PDF",
    downloadDischargePdf: "Discharge Summary PDF",
    followUpHistoryHeading: "Follow-Up History",
    referralsHeading: "Specialist Referrals",
    admissionAdviceHeading: "Admission Recommendations",
    warningSignsLabel: "Warning Signs",
    fallbackNotice:
      "Showing canonical OPD Encounter summary; full structured EMR timeline feed is unavailable.",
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
    nursingEmpty: "ఈ ఎన్కౌంటర్లకు పూర్తయిన నర్సింగ్ అంచనాలు నమోదు కాలేదు.",
    rxHeading: "ప్రిస్క్రిప్షన్స్ ఇంటిగ్రేషన్",
    rxEmpty: "ఈ ఎన్కౌంటర్లకు ప్రిస్క్రిప్షన్లు నమోదు కాలేదు.",
    nonFormularyBadge: "నాన్-ఫార్ములరీ",
    nfReasonLabel: "నాన్-ఫార్ములరీ కారణం",
    unavailable: "అందుబాటులో లేదు",
    escalationFlagged: "ఎస్కలేషన్",
    nurseLabel: "నర్స్",
    recordedLabel: "నమోదు",
    completedLabel: "పూర్తయింది",
    observationsLabel: "పరిశీలనలు",
    handoffLabel: "హ్యాండోవర్",
    downloadRecordPdf: "క్లినికల్ రికార్డ్ PDF",
    downloadDischargePdf: "డిశ్చార్జ్ సారాంశం PDF",
    followUpHistoryHeading: "తదుపరి సందర్శన చరిత్ర",
    referralsHeading: "స్పెషలిస్ట్ రెఫరల్స్",
    admissionAdviceHeading: "అడ్మిషన్ సిఫార్సులు",
    warningSignsLabel: "హెచ్చరిక లక్షణాలు",
    fallbackNotice:
      "ప్రామాణిక OPD ఎన్కౌంటర్ చరిత్ర చూపబడుతోంది; పూర్తి EMR ఫీడ్ ప్రస్తుతం అందుబాటులో లేదు.",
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

function IntegrationBanner<T>({
  title,
  feed,
  icon: Icon,
}: {
  title: string;
  feed: EmrIntegrationFeed<T>;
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

function formatNursingVitalsLine(
  item: NursingAssessment,
  unavailable: string,
): string {
  const hasBp =
    item.systolic_bp_mmhg !== null || item.diastolic_bp_mmhg !== null;
  const bpVal = hasBp
    ? `${item.systolic_bp_mmhg ?? unavailable}/${item.diastolic_bp_mmhg ?? unavailable} mmHg`
    : unavailable;
  const metrics = [
    `Temp: ${item.temperature_c !== null && item.temperature_c !== "" ? `${item.temperature_c} °C` : unavailable}`,
    `Pulse: ${item.pulse_bpm !== null ? `${item.pulse_bpm} bpm` : unavailable}`,
    `RR: ${item.respiratory_rate !== null ? `${item.respiratory_rate} /min` : unavailable}`,
    `BP: ${bpVal}`,
    `SpO2: ${item.spo2_percent !== null && item.spo2_percent !== "" ? `${item.spo2_percent}%` : unavailable}`,
    `Wt: ${item.weight_kg !== null && item.weight_kg !== "" ? `${item.weight_kg} kg` : unavailable}`,
    `Ht: ${item.height_cm !== null && item.height_cm !== "" ? `${item.height_cm} cm` : unavailable}`,
    `Pain: ${item.pain_score !== null ? `${item.pain_score}/10` : unavailable}`,
  ];
  return metrics.join(" • ");
}

function NursingIntegrationSection({
  title,
  feed,
  labels,
}: {
  title: string;
  feed: EmrIntegrationFeed<NursingAssessment>;
  labels: (typeof LABELS)["en"];
}) {
  if (feed.integration_status !== "integrated") {
    return (
      <IntegrationBanner
        title={title}
        feed={feed}
        icon={Activity}
      />
    );
  }

  return (
    <div className="rounded-lg border border-line bg-canvas p-3 text-xs space-y-2 sm:col-span-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-semibold text-ink">
          <Activity className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          <span>{title}</span>
        </div>
        <StatusBadge label={`${feed.items.length} record(s)`} tone="ok" />
      </div>

      {feed.items.length === 0 ? (
        <p className="text-muted">{labels.nursingEmpty}</p>
      ) : (
        <ul className="space-y-2">
          {feed.items.map((item) => (
            <li
              key={item.id}
              className="rounded-lg border border-line bg-surface px-3 py-2 space-y-1"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-mono font-semibold text-ink">
                    {item.assessment_number}
                  </span>
                  <span className="font-mono text-muted">
                    ({item.encounter_number})
                  </span>
                  <StatusBadge label={item.status} tone="ok" />
                  {item.escalation_flag ? (
                    <StatusBadge label={labels.escalationFlagged} tone="warn" />
                  ) : null}
                </div>
                <span className="text-muted">
                  {labels.completedLabel}:{" "}
                  {item.completed_at
                    ? new Date(item.completed_at).toLocaleString()
                    : item.recorded_at
                      ? new Date(item.recorded_at).toLocaleString()
                      : labels.unavailable}
                </span>
              </div>
              <p className="font-mono text-ink">
                {formatNursingVitalsLine(item, labels.unavailable)}
              </p>
              {item.escalation_flag ? (
                <p className="flex items-center gap-1 text-amber-700 dark:text-amber-400">
                  <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
                  <span>{item.escalation_note?.trim() || labels.unavailable}</span>
                </p>
              ) : null}
              <p className="text-muted">
                <span className="font-medium">{labels.observationsLabel}: </span>
                <span className="text-ink">
                  {item.observations?.trim() || labels.unavailable}
                </span>
                {item.handoff_note?.trim() ? (
                  <>
                    {" • "}
                    <span className="font-medium">{labels.handoffLabel}: </span>
                    <span className="text-ink">{item.handoff_note.trim()}</span>
                  </>
                ) : null}
              </p>
              <p className="text-muted">
                {labels.nurseLabel}:{" "}
                <span className="text-ink">
                  {item.completed_by_name ||
                    item.recorded_by_name ||
                    labels.unavailable}
                </span>
                {" • "}
                {labels.recordedLabel}:{" "}
                {item.recorded_at
                  ? new Date(item.recorded_at).toLocaleString()
                  : labels.unavailable}
              </p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function PrescriptionIntegrationSection({
  title,
  feed,
  labels,
}: {
  title: string;
  feed: EmrIntegrationFeed<PrescriptionRecord>;
  labels: (typeof LABELS)["en"];
}) {
  if (feed.integration_status !== "integrated") {
    return (
      <IntegrationBanner
        title={title}
        feed={feed}
        icon={Pill}
      />
    );
  }

  return (
    <div className="rounded-lg border border-line bg-canvas p-3 text-xs space-y-2 sm:col-span-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-semibold text-ink">
          <Pill className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          <span>{title}</span>
        </div>
        <StatusBadge label={`${feed.items.length} record(s)`} tone="ok" />
      </div>

      {feed.items.length === 0 ? (
        <p className="text-muted">{labels.rxEmpty}</p>
      ) : (
        <ul className="space-y-2">
          {feed.items.map((rx) => (
            <li
              key={rx.id}
              className="rounded-lg border border-line bg-surface px-3 py-2 space-y-1.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="font-mono font-semibold text-ink">
                    {rx.prescription_number}
                  </span>
                  <span className="font-mono text-muted">
                    ({rx.encounter_number})
                  </span>
                  <StatusBadge
                    label={rx.status}
                    tone={rx.status === "finalized" ? "ok" : rx.status === "cancelled" ? "neutral" : "warn"}
                  />
                </div>
                <span className="text-muted">
                  {rx.prescriber_name_snapshot || rx.prescribed_by_name} •{" "}
                  {new Date(rx.finalized_at || rx.created_at).toLocaleString()}
                </span>
              </div>
              {rx.items.length > 0 && (
                <ul className="space-y-1 text-ink">
                  {rx.items.map((item) => (
                    <li key={item.id} className="flex flex-wrap items-center gap-1.5">
                      <span className="font-medium">
                        {item.medicine_name_snapshot}
                        {item.strength_snapshot ? ` (${item.strength_snapshot})` : ""}
                      </span>
                      <span>
                        — {item.dose} {item.dose_unit}, {item.route}, {item.frequency},{" "}
                        {item.duration} {item.duration_unit}
                      </span>
                      {item.is_non_formulary && (
                        <>
                          <StatusBadge label={labels.nonFormularyBadge} tone="warn" />
                          {item.non_formulary_reason?.trim() ? (
                            <span className="text-muted">
                              ({labels.nfReasonLabel}: {item.non_formulary_reason.trim()})
                            </span>
                          ) : null}
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function LaboratoryIntegrationSection({
  feed,
}: {
  feed: EmrIntegrationFeed<EmrLaboratoryReport>;
}) {
  if (feed.integration_status !== "integrated") {
    return <IntegrationBanner title="Laboratory Results" feed={feed} icon={FileText} />;
  }
  return (
    <div className="rounded-lg border border-line bg-canvas p-3 text-xs space-y-2 sm:col-span-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 font-semibold text-ink">
          <FileText className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          <span>Released Laboratory Results</span>
        </div>
        <StatusBadge label={`${feed.items.length} report(s)`} tone="ok" />
      </div>
      {feed.items.length === 0 ? <p className="text-muted">No released laboratory reports recorded for this patient.</p> : (
        <ul className="space-y-2">
          {feed.items.map((report) => (
            <li key={report.id} className="rounded-lg border border-line bg-surface px-3 py-2 space-y-1">
              <div className="flex flex-wrap justify-between gap-2">
                <span className="font-mono font-semibold text-ink">{report.report_number} ({report.order_number})</span>
                <span className="flex items-center gap-2 text-muted">
                  {new Date(report.released_at).toLocaleString()}
                  <a
                    className="font-medium text-primary underline"
                    href={`${import.meta.env.VITE_API_BASE_URL || "/api/v1"}/lab/reports/${report.id}/pdf/`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Report PDF
                  </a>
                </span>
              </div>
              {report.results.map((result) => (
                <p key={result.result_id} className="text-ink">
                  <span className="font-medium">{result.test_name}:</span> {result.result_value}{result.unit ? ` ${result.unit}` : ""}
                  {Object.values(result.reference_range || {}).length ? ` (ref: ${Object.values(result.reference_range).filter(Boolean).join(" – ")})` : ""}
                  {result.abnormal_flag ? <span className="ml-1 text-amber-700">[{result.abnormal_flag}]</span> : null}
                </p>
              ))}
            </li>
          ))}
        </ul>
      )}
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
  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);

  const handleDownloadPdf = async (key: string, filename: string, fetcher: () => Promise<Blob>) => {
    setDownloadingKey(key);
    try {
      const blob = await fetcher();
      triggerBlobDownload(blob, filename);
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setDownloadingKey(null);
    }
  };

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
        <div className="flex flex-wrap items-center gap-2">
          {timeline ? (
            <Button
              type="button"
              variant="secondary"
              disabled={downloadingKey === "patient-record"}
              onClick={() =>
                void handleDownloadPdf(
                  "patient-record",
                  `${timeline.uhid || patientId}-clinical-record.pdf`,
                  () => downloadEmrPatientClinicalRecordPdf(patientId, true),
                )
              }
            >
              <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
              {t.downloadRecordPdf}
            </Button>
          ) : null}
          <StatusBadge label="B5 EMR • Canonical Encounter" tone="neutral" />
        </div>
      </div>
      <p className="text-xs text-muted">{t.subtitle}</p>

      {fallbackNotice ? (
        <p className="rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-muted">
          {t.fallbackNotice}
        </p>
      ) : null}

      {timeline ? (
        <div className="grid gap-2 sm:grid-cols-2">
          <NursingIntegrationSection
            title={t.nursingHeading}
            feed={timeline.nursing_integration}
            labels={t}
          />
          <PrescriptionIntegrationSection
            title={t.rxHeading}
            feed={timeline.prescription_integration}
            labels={t}
          />
          <LaboratoryIntegrationSection feed={timeline.laboratory_integration ?? { integration_status: "integrated", dependency: null, items: [] }} />
          {timeline.follow_up_history && timeline.follow_up_history.length > 0 ? (
            <div className="rounded-lg border border-line bg-canvas p-3 text-xs space-y-1.5 sm:col-span-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-ink">{t.followUpHistoryHeading}</span>
                <StatusBadge label={`${timeline.follow_up_history.length} plan(s)`} tone="ok" />
              </div>
              <ul className="space-y-1">
                {timeline.follow_up_history.map((f) => (
                  <li key={f.id} className="rounded border border-line bg-surface px-2.5 py-1.5">
                    <span className="font-mono font-semibold text-ink">{f.follow_up_date}</span>{" "}
                    <span className="text-muted">({f.encounter_number})</span>
                    {f.follow_up_department_name ? ` • ${f.follow_up_department_name}` : ""}
                    {" — "}
                    <span className="text-ink">{f.instructions}</span>
                    {f.warning_signs ? (
                      <span className="block text-amber-700 dark:text-amber-300">
                        {t.warningSignsLabel}: {f.warning_signs}
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {timeline.referrals && timeline.referrals.length > 0 ? (
            <div className="rounded-lg border border-line bg-canvas p-3 text-xs space-y-1.5 sm:col-span-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-ink">{t.referralsHeading}</span>
                <StatusBadge label={`${timeline.referrals.length} referral(s)`} tone="ok" />
              </div>
              <ul className="space-y-1">
                {timeline.referrals.map((r) => (
                  <li key={r.id} className="rounded border border-line bg-surface px-2.5 py-1.5">
                    <span className="font-mono font-semibold text-ink">{r.referral_number}</span>{" "}
                    ({r.status}) →{" "}
                    {r.target_doctor_name || r.target_department_name || r.external_facility_name || r.external_specialist_name}
                    : {r.reason}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {timeline.admission_recommendations && timeline.admission_recommendations.length > 0 ? (
            <div className="rounded-lg border border-line bg-canvas p-3 text-xs space-y-1.5 sm:col-span-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-ink">{t.admissionAdviceHeading}</span>
                <StatusBadge label="IPD Pending Phase 3" tone="neutral" />
              </div>
              <ul className="space-y-1">
                {timeline.admission_recommendations.map((a) => (
                  <li key={a.id} className="rounded border border-line bg-surface px-2.5 py-1.5">
                    <span className="font-mono font-semibold text-ink">{a.recommendation_number}</span>{" "}
                    ({a.status}) • {a.recommended_department_name} ({a.preferred_ward_type}): {a.provisional_diagnosis}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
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
          {timeline?.radiology_integration?.integration_status === "integrated" &&
            timeline.radiology_integration.items.length === 0 && (
              <li className="text-xs text-muted">
                {language === "te" ? "విడుదలైన రేడియాలజీ నివేదికలు లేవు." : "No released radiology reports for these encounters."}
              </li>
            )}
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
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      type="button"
                      variant="secondary"
                      disabled={downloadingKey === enc.id}
                      onClick={() =>
                        void handleDownloadPdf(
                          enc.id,
                          `${enc.encounter_number}-discharge-summary.pdf`,
                          () => downloadEmrDischargeSummaryPdf(enc.id, true),
                        )
                      }
                    >
                      <Download className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                      {t.downloadDischargePdf}
                    </Button>
                    <span className="text-muted">
                      {new Date(enc.created_at).toLocaleString()}
                    </span>
                  </div>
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
                {timeline?.radiology_integration?.items
                  .filter((report) => report.encounter_id === enc.id)
                  .map((report) => (
                    <RadiologyReportEntry key={report.report_id} report={report} patientId={patientId} language={language} />
                  ))}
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
