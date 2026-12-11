import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  BedDouble,
  CalendarClock,
  CheckCircle2,
  Download,
  FileBadge2,
  FileText,
  Send,
  XCircle,
} from "lucide-react";

import { FormField } from "@/components/shared/FormControls";
import { EmptyState, ErrorState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { ApiErrorEnvelope } from "@/lib/api/client";
import { triggerBlobDownload } from "@/features/payments/paymentUtils";
import type { PreferredLanguage } from "@/features/patients/types";

import {
  cancelAdmissionRecommendationApi,
  cancelMedicalCertificateApi,
  cancelOpdReferralApi,
  createAdmissionRecommendationApi,
  createMedicalCertificateApi,
  createOpdIdempotencyKey,
  createOpdReferralApi,
  downloadMedicalCertificatePdfApi,
  downloadOpdSummaryPdfApi,
  getOpdFollowUpPlanApi,
  listEncounterAdmissionRecommendationsApi,
  listEncounterCertificatesApi,
  listEncounterReferralsApi,
  listOpdReferralTargetsApi,
  upsertOpdFollowUpPlanApi,
} from "./api";
import type {
  AdmissionType,
  CertificateType,
  OpdAdmissionRecommendationItem,
  OpdEncounterItem,
  OpdFollowUpPlanItem,
  OpdMedicalCertificateItem,
  OpdReferralItem,
  OpdReferralTargets,
  PreferredWardType,
  ReferralType,
  ReferralUrgency,
} from "./types";

function todayIstIso(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

function errMsg(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    return (err as ApiErrorEnvelope).error?.message || "OPD operation failed.";
  }
  if (err instanceof Error) return err.message;
  return "Unable to reach NextCare OPD API.";
}

const LABELS = {
  en: {
    summaryCardTitle: "Consultation Documents & Structured Follow-Up",
    downloadSummaryPdf: "Download Consultation Summary PDF",
    downloadingPdf: "Generating PDF...",
    followUpTitle: "Structured Follow-Up Plan",
    followUpDate: "Follow-up Date (IST)",
    followUpDept: "Follow-up Department",
    followUpInstructions: "Follow-up Instructions",
    followUpWarningSigns: "Red-flag / Warning Signs (optional)",
    saveFollowUp: "Save Follow-Up Plan",
    savingFollowUp: "Saving...",
    referralsTitle: "Specialist Referrals",
    referralType: "Referral Type",
    refInternalDept: "Internal Department",
    refInternalDoc: "Internal Specialist",
    refExternal: "External Specialist / Facility",
    refTargetDept: "Target Department",
    refTargetDoc: "Target Doctor",
    refExtDoc: "External Specialist Name",
    refExtFac: "External Facility / Hospital",
    refUrgency: "Urgency",
    refReason: "Referral Reason",
    refSummary: "Clinical Summary (optional)",
    issueReferral: "Create Referral",
    noReferrals: "No referrals issued for this consultation.",
    admissionTitle: "Inpatient Admission Recommendation (IPD Handoff)",
    admDept: "Recommended Department",
    admType: "Admission Type",
    admWard: "Preferred Ward Type",
    admDiag: "Provisional Diagnosis",
    admIndication: "Clinical Indication",
    admLos: "Estimated Stay (days, optional)",
    admIsolation: "Isolation precautions required",
    issueAdmission: "Recommend Admission",
    noAdmission: "No inpatient admission recommended.",
    certificatesTitle: "Medical Certificates",
    certType: "Certificate Type",
    certSickLeave: "Medical / Sick Leave",
    certFitness: "Medical Fitness",
    certAttendance: "OPD Attendance",
    certUnfitness: "Medical Unfitness / Rest",
    certValidFrom: "Valid From",
    certValidTo: "Valid To (optional)",
    certRestDays: "Rest Days (optional)",
    certFitnessStatus: "Fitness / Opinion (optional)",
    certRemarks: "Clinical Remarks",
    issueCertificate: "Issue Certificate",
    downloadCertPdf: "Download Certificate PDF",
    noCertificates: "No medical certificates issued.",
    cancelAction: "Cancel",
    cancelReasonPlaceholder: "Mandatory cancellation reason",
    confirmCancel: "Confirm cancel",
    close: "Close",
    startConsultNotice:
      "Start the consultation (In Progress) to issue new referrals, admission recommendations, or medical certificates.",
  },
  te: {
    summaryCardTitle: "సంప్రదింపు పత్రాలు మరియు తదుపరి ప్లాన్",
    downloadSummaryPdf: "సంప్రదింపు సారాంశం PDF డౌన్‌లోడ్",
    downloadingPdf: "PDF తయారవుతోంది...",
    followUpTitle: "తదుపరి సందర్శన ప్రణాళిక (Follow-Up)",
    followUpDate: "తదుపరి తేదీ (IST)",
    followUpDept: "తదుపరి విభాగం",
    followUpInstructions: "తదుపరి సూచనలు",
    followUpWarningSigns: "హెచ్చరిక లక్షణాలు (ఐచ్ఛికం)",
    saveFollowUp: "ఫాలో-అప్ సేవ్ చేయండి",
    savingFollowUp: "సేవ్ అవుతోంది...",
    referralsTitle: "నిపుణుల రెఫరల్స్ (Referrals)",
    referralType: "రెఫరల్ రకం",
    refInternalDept: "అంతర్గత విభాగం",
    refInternalDoc: "అంతర్గత నిపుణుడు",
    refExternal: "బాహ్య ఆసుపత్రి / నిపుణుడు",
    refTargetDept: "లక్ష్య విభాగం",
    refTargetDoc: "లక్ష్య వైద్యుడు",
    refExtDoc: "బాహ్య వైద్యుని పేరు",
    refExtFac: "బాహ్య ఆసుపత్రి పేరు",
    refUrgency: "అత్యవసరత",
    refReason: "రెఫరల్ కారణం",
    refSummary: "క్లినికల్ సారాంశం (ఐచ్ఛికం)",
    issueReferral: "రెఫరల్ సృష్టించండి",
    noReferrals: "ఈ సంప్రదింపుకు రెఫరల్స్ లేవు.",
    admissionTitle: "అడ్మిషన్ సిఫార్సు (IPD హ్యాండోవర్)",
    admDept: "సిఫార్సు విభాగం",
    admType: "అడ్మిషన్ రకం",
    admWard: "వార్డు రకం",
    admDiag: "ప్రాథమిక నిర్ధారణ",
    admIndication: "వైద్య కారణం",
    admLos: "అంచనా రోజులు (ఐచ్ఛికం)",
    admIsolation: "ఐసోలేషన్ అవసరం",
    issueAdmission: "అడ్మిషన్ సిఫార్సు చేయండి",
    noAdmission: "ఇన్-పేషెంట్ అడ్మిషన్ సిఫార్సు లేదు.",
    certificatesTitle: "వైద్య ధృవపత్రాలు (Certificates)",
    certType: "ధృవపత్రం రకం",
    certSickLeave: "అనారోగ్య సెలవు సర్టిఫికెట్",
    certFitness: "ఫిట్‌నెస్ సర్టిఫికెట్",
    certAttendance: "OPD హాజరు సర్టిఫికెట్",
    certUnfitness: "వైద్య విశ్రాంతి సర్టిఫికెట్",
    certValidFrom: "ప్రారంభ తేదీ",
    certValidTo: "ముగింపు తేదీ (ఐచ్ఛికం)",
    certRestDays: "విశ్రాంతి రోజులు (ఐచ్ఛికం)",
    certFitnessStatus: "అభిప్రాయం (ఐచ్ఛికం)",
    certRemarks: "వైద్య వ్యాఖ్యలు",
    issueCertificate: "సర్టిఫికెట్ జారీ చేయండి",
    downloadCertPdf: "సర్టిఫికెట్ PDF",
    noCertificates: "వైద్య ధృవపత్రాలు జారీ చేయలేదు.",
    cancelAction: "రద్దు చేయి",
    cancelReasonPlaceholder: "రద్దు కారణం తప్పనిసరి",
    confirmCancel: "రద్దు నిర్ధారించండి",
    close: "మూసివేయి",
    startConsultNotice:
      "రెఫరల్స్, అడ్మిషన్ సిఫార్సు లేదా సర్టిఫికెట్లు జారీ చేయడానికి ముందు కన్సల్టేషన్ ప్రారంభించండి.",
  },
};

export function OpdConsultationOrdersAndDocsPanel({
  encounter,
  language = "en",
  onConsultationUpdated,
}: {
  encounter: OpdEncounterItem;
  language?: PreferredLanguage;
  onConsultationUpdated?: () => void;
}) {
  const t = LABELS[language];
  const isCompleted = encounter.status === "completed";
  const isInProgress = encounter.status === "in_progress";

  const [targets, setTargets] = useState<OpdReferralTargets>({
    departments: [],
    doctors: [],
  });
  const [referrals, setReferrals] = useState<OpdReferralItem[]>([]);
  const [admRecs, setAdmRecs] = useState<OpdAdmissionRecommendationItem[]>([]);
  const [certificates, setCertificates] = useState<OpdMedicalCertificateItem[]>([]);
  const [followUpPlan, setFollowUpPlan] = useState<OpdFollowUpPlanItem | null>(null);

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [downloadingSummary, setDownloadingSummary] = useState(false);

  // Follow-up state
  const [fuDate, setFuDate] = useState(todayIstIso);
  const [fuDeptId, setFuDeptId] = useState(encounter.department_id);
  const [fuInstructions, setFuInstructions] = useState(encounter.follow_up || "");
  const [fuWarningSigns, setFuWarningSigns] = useState("");
  const [savingFu, setSavingFu] = useState(false);

  // Referral form state
  const [refType, setRefType] = useState<ReferralType>("internal_department");
  const [refDeptId, setRefDeptId] = useState("");
  const [refDocId, setRefDocId] = useState("");
  const [refExtDoc, setRefExtDoc] = useState("");
  const [refExtFac, setRefExtFac] = useState("");
  const [refUrgency, setRefUrgency] = useState<ReferralUrgency>("routine");
  const [refReason, setRefReason] = useState("");
  const [refSummary, setRefSummary] = useState("");
  const [savingRef, setSavingRef] = useState(false);

  // Admission form state
  const [admDeptId, setAdmDeptId] = useState(encounter.department_id);
  const [admType, setAdmType] = useState<AdmissionType>("elective");
  const [admWard, setAdmWard] = useState<PreferredWardType>("general");
  const [admDiag, setAdmDiag] = useState("");
  const [admInd, setAdmInd] = useState("");
  const [admLos, setAdmLos] = useState("");
  const [admIsolation, setAdmIsolation] = useState(false);
  const [savingAdm, setSavingAdm] = useState(false);

  // Certificate form state
  const [certType, setCertType] = useState<CertificateType>("sick_leave");
  const [certFrom, setCertFrom] = useState(todayIstIso);
  const [certTo, setCertTo] = useState(todayIstIso);
  const [certRestDays, setCertRestDays] = useState("2");
  const [certFitness, setCertFitness] = useState("");
  const [certRemarks, setCertRemarks] = useState("");
  const [savingCert, setSavingCert] = useState(false);

  // Shared inline cancel confirmation
  const [cancelKind, setCancelKind] = useState<
    { type: "referral" | "admission" | "certificate"; id: string; label: string } | null
  >(null);
  const [cancelReason, setCancelReason] = useState("");

  const loadAll = useCallback(async () => {
    const [tgtRes, refRes, admRes, certRes, fuRes] = await Promise.all([
      listOpdReferralTargetsApi().catch(() => ({
        data: { departments: [], doctors: [] } as OpdReferralTargets,
      })),
      listEncounterReferralsApi(encounter.id).catch(() => ({ data: [] as OpdReferralItem[] })),
      listEncounterAdmissionRecommendationsApi(encounter.id).catch(() => ({
        data: [] as OpdAdmissionRecommendationItem[],
      })),
      listEncounterCertificatesApi(encounter.id).catch(() => ({
        data: [] as OpdMedicalCertificateItem[],
      })),
      getOpdFollowUpPlanApi(encounter.id).catch(() => ({
        data: null as OpdFollowUpPlanItem | null,
      })),
    ]);
    setTargets(tgtRes.data);
    setReferrals(refRes.data);
    setAdmRecs(admRes.data);
    setCertificates(certRes.data);
    setFollowUpPlan(fuRes.data);
    if (fuRes.data) {
      setFuDate(fuRes.data.follow_up_date);
      setFuDeptId(fuRes.data.follow_up_department_id || encounter.department_id);
      setFuInstructions(fuRes.data.instructions);
      setFuWarningSigns(fuRes.data.warning_signs || "");
    }
    if (tgtRes.data.departments.length > 0) {
      setRefDeptId((prev) => prev || tgtRes.data.departments[0].id);
    }
  }, [encounter.id, encounter.department_id]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleDownloadSummaryPdf = async () => {
    setError(null);
    setDownloadingSummary(true);
    try {
      const blob = await downloadOpdSummaryPdfApi(encounter.id);
      triggerBlobDownload(blob, `${encounter.encounter_number}-summary.pdf`);
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setDownloadingSummary(false);
    }
  };

  const handleSaveFollowUp = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setSavingFu(true);
    try {
      const res = await upsertOpdFollowUpPlanApi(encounter.id, {
        follow_up_date: fuDate,
        follow_up_department_id: fuDeptId || undefined,
        instructions: fuInstructions.trim(),
        warning_signs: fuWarningSigns.trim(),
      });
      setFollowUpPlan(res.data);
      setNotice(`Follow-up scheduled for ${res.data.follow_up_date}.`);
      onConsultationUpdated?.();
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setSavingFu(false);
    }
  };

  const handleCreateReferral = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setSavingRef(true);
    try {
      const res = await createOpdReferralApi(
        encounter.id,
        {
          referral_type: refType,
          target_department_id: refType !== "external" ? refDeptId || undefined : undefined,
          target_doctor_id: refType === "internal_doctor" ? refDocId || undefined : undefined,
          external_specialist_name: refType === "external" ? refExtDoc.trim() : "",
          external_facility_name: refType === "external" ? refExtFac.trim() : "",
          urgency: refUrgency,
          reason: refReason.trim(),
          clinical_summary: refSummary.trim(),
        },
        createOpdIdempotencyKey("ref"),
      );
      setReferrals((prev) => [res.data, ...prev]);
      setRefReason("");
      setRefSummary("");
      setNotice(`Referral ${res.data.referral_number} created.`);
      onConsultationUpdated?.();
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setSavingRef(false);
    }
  };

  const handleCreateAdmission = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setSavingAdm(true);
    try {
      const res = await createAdmissionRecommendationApi(
        encounter.id,
        {
          recommended_department_id: admDeptId || undefined,
          admission_type: admType,
          preferred_ward_type: admWard,
          provisional_diagnosis: admDiag.trim(),
          clinical_indication: admInd.trim(),
          estimated_length_of_stay_days: admLos ? Number(admLos) : null,
          isolation_required: admIsolation,
        },
        createOpdIdempotencyKey("adm"),
      );
      setAdmRecs((prev) => [res.data, ...prev]);
      setAdmDiag("");
      setAdmInd("");
      setNotice(`Admission recommendation ${res.data.recommendation_number} submitted.`);
      onConsultationUpdated?.();
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setSavingAdm(false);
    }
  };

  const handleCreateCertificate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setSavingCert(true);
    try {
      const res = await createMedicalCertificateApi(
        encounter.id,
        {
          certificate_type: certType,
          valid_from: certFrom,
          valid_to: certTo || null,
          rest_days: certRestDays ? Number(certRestDays) : null,
          fitness_status: certFitness.trim(),
          clinical_remarks: certRemarks.trim(),
        },
        createOpdIdempotencyKey("cert"),
      );
      setCertificates((prev) => [res.data, ...prev]);
      setCertRemarks("");
      setNotice(`Certificate ${res.data.certificate_number} issued.`);
      onConsultationUpdated?.();
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setSavingCert(false);
    }
  };

  const handleConfirmCancel = async (e: FormEvent) => {
    e.preventDefault();
    if (!cancelKind || !cancelReason.trim()) return;
    setError(null);
    try {
      if (cancelKind.type === "referral") {
        await cancelOpdReferralApi(cancelKind.id, cancelReason.trim());
      } else if (cancelKind.type === "admission") {
        await cancelAdmissionRecommendationApi(cancelKind.id, cancelReason.trim());
      } else {
        await cancelMedicalCertificateApi(cancelKind.id, cancelReason.trim());
      }
      setNotice(`Cancelled ${cancelKind.label}.`);
      setCancelKind(null);
      setCancelReason("");
      await loadAll();
    } catch (err) {
      setError(errMsg(err));
    }
  };

  return (
    <div className="space-y-6">
      {error && <ErrorState message={error} />}
      {notice && (
        <Card
          role="status"
          className="flex items-center gap-2 border-emerald-300 bg-emerald-50 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="text-sm font-medium">{notice}</span>
        </Card>
      )}

      {cancelKind && (
        <Card className="space-y-3 border-red-300">
          <div className="flex items-center justify-between">
            <h4 className="text-sm font-semibold text-ink">
              {t.cancelAction}: {cancelKind.label}
            </h4>
            <Button type="button" variant="secondary" onClick={() => setCancelKind(null)}>
              {t.close}
            </Button>
          </div>
          <form onSubmit={(e) => void handleConfirmCancel(e)} className="flex flex-wrap gap-2">
            <input
              type="text"
              required
              aria-label={t.cancelReasonPlaceholder}
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              placeholder={t.cancelReasonPlaceholder}
              className="flex-1 rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
            />
            <Button type="submit">{t.confirmCancel}</Button>
          </form>
        </Card>
      )}

      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-primary" aria-hidden="true" />
            <h3 className="text-base font-semibold text-ink">{t.summaryCardTitle}</h3>
          </div>
          <Button
            type="button"
            variant="secondary"
            disabled={downloadingSummary}
            onClick={() => void handleDownloadSummaryPdf()}
          >
            <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />
            {downloadingSummary ? t.downloadingPdf : t.downloadSummaryPdf}
          </Button>
        </div>

        {!isInProgress && !isCompleted && (
          <p className="rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900 dark:bg-amber-950 dark:text-amber-200">
            {t.startConsultNotice}
          </p>
        )}

        <form onSubmit={(e) => void handleSaveFollowUp(e)} className="space-y-3 border-t border-line pt-4">
          <div className="flex items-center gap-2">
            <CalendarClock className="h-4 w-4 text-primary" aria-hidden="true" />
            <h4 className="text-sm font-semibold text-ink">{t.followUpTitle}</h4>
            {followUpPlan && <StatusBadge label={followUpPlan.status} tone="ok" />}
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <FormField id="opd-fu-date" label={t.followUpDate} required>
              <input
                id="opd-fu-date"
                type="date"
                required
                disabled={isCompleted}
                value={fuDate}
                onChange={(e) => setFuDate(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <FormField id="opd-fu-dept" label={t.followUpDept}>
              <select
                id="opd-fu-dept"
                disabled={isCompleted}
                value={fuDeptId}
                onChange={(e) => setFuDeptId(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              >
                <option value={encounter.department_id}>{encounter.department_name}</option>
                {targets.departments
                  .filter((d) => d.id !== encounter.department_id)
                  .map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} ({d.code})
                    </option>
                  ))}
              </select>
            </FormField>
          </div>
          <FormField id="opd-fu-instr" label={t.followUpInstructions} required>
            <input
              id="opd-fu-instr"
              type="text"
              required
              disabled={isCompleted}
              value={fuInstructions}
              onChange={(e) => setFuInstructions(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
            />
          </FormField>
          <FormField id="opd-fu-warn" label={t.followUpWarningSigns}>
            <input
              id="opd-fu-warn"
              type="text"
              disabled={isCompleted}
              value={fuWarningSigns}
              onChange={(e) => setFuWarningSigns(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
            />
          </FormField>
          {!isCompleted && (
            <Button type="submit" variant="secondary" disabled={savingFu || !fuInstructions.trim()}>
              {savingFu ? t.savingFollowUp : t.saveFollowUp}
            </Button>
          )}
        </form>
      </Card>

      <Card className="space-y-4">
        <div className="flex items-center gap-2">
          <Send className="h-4 w-4 text-primary" aria-hidden="true" />
          <h3 className="text-base font-semibold text-ink">{t.referralsTitle}</h3>
        </div>
        {isInProgress && (
          <form onSubmit={(e) => void handleCreateReferral(e)} className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <FormField id="opd-ref-type" label={t.referralType}>
              <select
                id="opd-ref-type"
                value={refType}
                onChange={(e) => setRefType(e.target.value as ReferralType)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              >
                <option value="internal_department">{t.refInternalDept}</option>
                <option value="internal_doctor">{t.refInternalDoc}</option>
                <option value="external">{t.refExternal}</option>
              </select>
            </FormField>
            <FormField id="opd-ref-urgency" label={t.refUrgency}>
              <select
                id="opd-ref-urgency"
                value={refUrgency}
                onChange={(e) => setRefUrgency(e.target.value as ReferralUrgency)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              >
                <option value="routine">Routine</option>
                <option value="urgent">Urgent</option>
                <option value="emergency">Emergency</option>
              </select>
            </FormField>

            {refType !== "external" ? (
              <>
                <FormField id="opd-ref-dept" label={t.refTargetDept}>
                  <select
                    id="opd-ref-dept"
                    value={refDeptId}
                    onChange={(e) => setRefDeptId(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
                  >
                    {targets.departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.name} ({d.code})
                      </option>
                    ))}
                  </select>
                </FormField>
                {refType === "internal_doctor" && (
                  <FormField id="opd-ref-doc" label={t.refTargetDoc}>
                    <select
                      id="opd-ref-doc"
                      value={refDocId}
                      onChange={(e) => setRefDocId(e.target.value)}
                      className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
                    >
                      <option value="">—</option>
                      {targets.doctors
                        .filter((doc) => !refDeptId || doc.department_id === refDeptId)
                        .map((doc) => (
                          <option key={doc.id} value={doc.id}>
                            {doc.display_name} ({doc.department_code})
                          </option>
                        ))}
                    </select>
                  </FormField>
                )}
              </>
            ) : (
              <>
                <FormField id="opd-ref-ext-doc" label={t.refExtDoc}>
                  <input
                    id="opd-ref-ext-doc"
                    type="text"
                    value={refExtDoc}
                    onChange={(e) => setRefExtDoc(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
                  />
                </FormField>
                <FormField id="opd-ref-ext-fac" label={t.refExtFac}>
                  <input
                    id="opd-ref-ext-fac"
                    type="text"
                    value={refExtFac}
                    onChange={(e) => setRefExtFac(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
                  />
                </FormField>
              </>
            )}

            <FormField id="opd-ref-reason" label={t.refReason} required>
              <input
                id="opd-ref-reason"
                type="text"
                required
                value={refReason}
                onChange={(e) => setRefReason(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <FormField id="opd-ref-summary" label={t.refSummary}>
              <input
                id="opd-ref-summary"
                type="text"
                value={refSummary}
                onChange={(e) => setRefSummary(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <div className="md:col-span-2">
              <Button type="submit" disabled={savingRef || !refReason.trim()}>
                {t.issueReferral}
              </Button>
            </div>
          </form>
        )}

        {referrals.length === 0 ? (
          <EmptyState title={t.noReferrals} description="" />
        ) : (
          <div className="space-y-2">
            {referrals.map((r) => (
              <div
                key={r.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-canvas p-3"
              >
                <div>
                  <div className="font-mono text-sm font-semibold text-ink">
                    {r.referral_number} • {r.target_doctor_name || r.target_department_name || r.external_facility_name || r.external_specialist_name}
                  </div>
                  <div className="text-xs text-muted">
                    {r.urgency} • {r.reason}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge label={r.status} tone={r.status === "cancelled" ? "error" : "ok"} />
                  {r.status === "active" && (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() =>
                        setCancelKind({ type: "referral", id: r.id, label: r.referral_number })
                      }
                    >
                      <XCircle className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                      {t.cancelAction}
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="space-y-4">
        <div className="flex items-center gap-2">
          <BedDouble className="h-4 w-4 text-primary" aria-hidden="true" />
          <h3 className="text-base font-semibold text-ink">{t.admissionTitle}</h3>
        </div>
        {isInProgress && !admRecs.some((a) => a.status !== "cancelled") && (
          <form onSubmit={(e) => void handleCreateAdmission(e)} className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <FormField id="opd-adm-dept" label={t.admDept}>
              <select
                id="opd-adm-dept"
                value={admDeptId}
                onChange={(e) => setAdmDeptId(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              >
                <option value={encounter.department_id}>{encounter.department_name}</option>
                {targets.departments
                  .filter((d) => d.id !== encounter.department_id)
                  .map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} ({d.code})
                    </option>
                  ))}
              </select>
            </FormField>
            <FormField id="opd-adm-type" label={t.admType}>
              <select
                id="opd-adm-type"
                value={admType}
                onChange={(e) => setAdmType(e.target.value as AdmissionType)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              >
                <option value="elective">Elective</option>
                <option value="urgent">Urgent</option>
                <option value="emergency">Emergency</option>
                <option value="day_care">Day Care</option>
              </select>
            </FormField>
            <FormField id="opd-adm-ward" label={t.admWard}>
              <select
                id="opd-adm-ward"
                value={admWard}
                onChange={(e) => setAdmWard(e.target.value as PreferredWardType)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              >
                <option value="general">General Ward</option>
                <option value="semi_private">Semi-Private</option>
                <option value="private">Private Room</option>
                <option value="icu">ICU</option>
                <option value="isolation">Isolation</option>
                <option value="maternity">Maternity</option>
              </select>
            </FormField>
            <FormField id="opd-adm-los" label={t.admLos}>
              <input
                id="opd-adm-los"
                type="number"
                min={1}
                max={365}
                value={admLos}
                onChange={(e) => setAdmLos(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <FormField id="opd-adm-diag" label={t.admDiag} required>
              <input
                id="opd-adm-diag"
                type="text"
                required
                value={admDiag}
                onChange={(e) => setAdmDiag(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <FormField id="opd-adm-ind" label={t.admIndication} required>
              <input
                id="opd-adm-ind"
                type="text"
                required
                value={admInd}
                onChange={(e) => setAdmInd(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <label className="md:col-span-2 inline-flex items-center gap-2 text-xs font-medium text-ink">
              <input
                type="checkbox"
                checked={admIsolation}
                onChange={(e) => setAdmIsolation(e.target.checked)}
              />
              {t.admIsolation}
            </label>
            <div className="md:col-span-2">
              <Button type="submit" disabled={savingAdm || !admDiag.trim() || !admInd.trim()}>
                {t.issueAdmission}
              </Button>
            </div>
          </form>
        )}

        {admRecs.length === 0 ? (
          <EmptyState title={t.noAdmission} description="" />
        ) : (
          <div className="space-y-2">
            {admRecs.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-canvas p-3"
              >
                <div>
                  <div className="font-mono text-sm font-semibold text-ink">
                    {a.recommendation_number} • {a.recommended_department_name} ({a.preferred_ward_type})
                  </div>
                  <div className="text-xs text-muted">
                    {a.admission_type} • {a.provisional_diagnosis}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge label={a.status} tone={a.status === "cancelled" ? "error" : "ok"} />
                  {a.status === "recommended" && (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() =>
                        setCancelKind({
                          type: "admission",
                          id: a.id,
                          label: a.recommendation_number,
                        })
                      }
                    >
                      <XCircle className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                      {t.cancelAction}
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="space-y-4">
        <div className="flex items-center gap-2">
          <FileBadge2 className="h-4 w-4 text-primary" aria-hidden="true" />
          <h3 className="text-base font-semibold text-ink">{t.certificatesTitle}</h3>
        </div>
        {isInProgress && (
          <form onSubmit={(e) => void handleCreateCertificate(e)} className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <FormField id="opd-cert-type" label={t.certType}>
              <select
                id="opd-cert-type"
                value={certType}
                onChange={(e) => setCertType(e.target.value as CertificateType)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              >
                <option value="sick_leave">{t.certSickLeave}</option>
                <option value="fitness">{t.certFitness}</option>
                <option value="attendance">{t.certAttendance}</option>
                <option value="medical_unfitness">{t.certUnfitness}</option>
              </select>
            </FormField>
            <FormField id="opd-cert-fitness" label={t.certFitnessStatus}>
              <input
                id="opd-cert-fitness"
                type="text"
                value={certFitness}
                onChange={(e) => setCertFitness(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <FormField id="opd-cert-from" label={t.certValidFrom} required>
              <input
                id="opd-cert-from"
                type="date"
                required
                value={certFrom}
                onChange={(e) => setCertFrom(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <FormField id="opd-cert-to" label={t.certValidTo}>
              <input
                id="opd-cert-to"
                type="date"
                value={certTo}
                onChange={(e) => setCertTo(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <FormField id="opd-cert-days" label={t.certRestDays}>
              <input
                id="opd-cert-days"
                type="number"
                min={1}
                max={365}
                value={certRestDays}
                onChange={(e) => setCertRestDays(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <FormField id="opd-cert-remarks" label={t.certRemarks} required>
              <input
                id="opd-cert-remarks"
                type="text"
                required
                value={certRemarks}
                onChange={(e) => setCertRemarks(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
              />
            </FormField>
            <div className="md:col-span-2">
              <Button type="submit" disabled={savingCert || !certRemarks.trim()}>
                {t.issueCertificate}
              </Button>
            </div>
          </form>
        )}

        {certificates.length === 0 ? (
          <EmptyState title={t.noCertificates} description="" />
        ) : (
          <div className="space-y-2">
            {certificates.map((c) => (
              <div
                key={c.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-canvas p-3"
              >
                <div>
                  <div className="font-mono text-sm font-semibold text-ink">
                    {c.certificate_number} • {c.certificate_type}
                  </div>
                  <div className="text-xs text-muted">
                    {c.valid_from} {c.valid_to ? `→ ${c.valid_to}` : ""} • {c.clinical_remarks}
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge label={c.status} tone={c.status === "cancelled" ? "error" : "ok"} />
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() =>
                      void downloadMedicalCertificatePdfApi(c.id).then((blob) =>
                        triggerBlobDownload(blob, `${c.certificate_number}.pdf`),
                      )
                    }
                  >
                    <Download className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                    {t.downloadCertPdf}
                  </Button>
                  {c.status === "issued" && (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() =>
                        setCancelKind({
                          type: "certificate",
                          id: c.id,
                          label: c.certificate_number,
                        })
                      }
                    >
                      <XCircle className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                      {t.cancelAction}
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
