import {
  Calendar,
  Clock,
  Download,
  FileText,
  Heart,
  LifeBuoy,
  MapPin,
  Pill,
  Receipt,
  RefreshCw,
  User as UserIcon,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState, type CSSProperties, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { CurrencyDisplay, FormField } from "@/components/shared/FormControls";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { extractApiErrorMessage } from "@/features/administration/api";
import { PortalArt } from "@/features/iam/PortalArt";
import type { V4PortalMeta } from "@/features/iam/portals";
import { triggerBlobDownload } from "@/features/payments/paymentUtils";
import { useI18n, type UiLanguage } from "@/lib/i18n/translations";

import {
  cancelPatientPortalAppointment,
  createPatientAppointmentIdempotencyKey,
  downloadPatientCertificatePdf,
  downloadPatientDischargeSummaryPdf,
  downloadPatientInvoicePdf,
  downloadPatientLabReportPdf,
  downloadPatientPaymentPdf,
  downloadPatientPrescriptionPdf,
  getPatientPortalAvailability,
  getPatientPortalClinicalRecords,
  getPatientPortalOverview,
  listPatientPortalAppointments,
  listPatientPortalDoctors,
  listPatientPortalInvoices,
  listPatientPortalLabReports,
  listPatientPortalPayments,
  listPatientPortalPrescriptions,
  listPatientPortalQueueStatus,
  requestPatientPortalAppointment,
  type PatientPortalAppointment,
  type PatientPortalAvailabilitySlot,
  type PatientPortalClinicalRecords,
  type PatientPortalDoctorOption,
  type PatientPortalInvoice,
  type PatientPortalLabReport,
  type PatientPortalOverview,
  type PatientPortalPayment,
  type PatientPortalPrescription,
  type PatientPortalQueueToken,
} from "./patientPortalApi";

const TEXT = {
  en: {
    eyebrow: "MY HEALTH SERVICES",
    welcomePrefix: "Welcome,",
    uhidLabel: "UHID",
    heroDesc:
      "Review your upcoming appointments, waiting queue status, verified prescriptions, and billing receipts.",
    refresh: "Refresh",
    loading: "Loading your health records...",
    loadErrorTitle: "Unable to load patient records",
    kpiAppointments: "Upcoming Appointments",
    kpiQueue: "Active Queue Tokens",
    kpiPrescriptions: "Finalized Prescriptions",
    kpiOutstanding: "Outstanding Balance",
    quickNavTitle: "Quick Access",
    openAppointments: "Appointments",
    openQueue: "Queue Status",
    openPrescriptions: "Prescriptions",
    openBills: "Bills & Receipts",
    nextAppointmentTitle: "Next Scheduled Appointment",
    activeTokenTitle: "Today's Queue Token",
    noUpcomingAppointment: "No upcoming confirmed appointments found.",
    noActiveToken: "No active queue token issued for today.",
    profileTitle: "My Profile & Health Identifier",
    nameField: "Full Name",
    dobAgeField: "Date of Birth / Age",
    sexField: "Gender",
    bloodField: "Blood Group",
    phoneField: "Registered Mobile",
    emailField: "Email",
    addressField: "Address",
    languageField: "Preferred Language",
    registeredAtField: "Registered On (IST)",
    appointmentsTitle: "My Appointments",
    appointmentsEmpty: "No appointments are recorded on your profile yet.",
    requestHeading: "Request an Appointment",
    requestNotice:
      "Submitted appointment requests remain pending until reviewed and approved by hospital Reception.",
    requestDoctor: "Doctor & Department",
    requestDate: "Preferred Date (IST)",
    requestVisitType: "Visit Type",
    requestSlots: "Available IST Slots",
    requestRemarks: "Symptoms / Reason (optional)",
    submitRequestBtn: "Submit Appointment Request",
    submittingRequestBtn: "Submitting...",
    cancelSelfBtn: "Cancel",
    cancelReasonPrompt: "Reason for cancelling appointment",
    confirmCancelSelfBtn: "Confirm Cancel",
    queueTitle: "My Queue Status",
    queueEmpty: "No queue tokens have been issued on your profile.",
    prescriptionsTitle: "My Finalized Prescriptions",
    prescriptionsEmpty: "No finalized prescriptions are available yet.",
    nonFormularyBadge: "Non-Formulary",
    nfReasonPrefix: "Reason",
    downloadPdf: "Download PDF",
    downloading: "Preparing PDF...",
    invoicesTitle: "My Finalized Invoices",
    invoicesEmpty: "No finalized invoices are recorded on your profile.",
    paymentsTitle: "My Payments & Receipts",
    paymentsEmpty: "No completed payments or receipts are recorded yet.",
    downloadInvoicePdf: "Invoice PDF",
    downloadReceiptPdf: "Receipt PDF",
    helpTitle: "Hospital Help & Support",
    helpHospital: "Lakshmi Kishore Super Speciality Hospital",
    helpLocation: "Andhra Pradesh, India",
    helpGuidance:
      "For new appointment bookings, profile corrections, diagnostic inquiries, or in-person payment assistance, please visit the hospital Reception or Billing desk.",
    helpPortalNote:
      "Only your finalized prescriptions, finalized invoices, and completed payment receipts are displayed here for safety and accuracy.",
    publicSiteLink: "Visit Public Hospital Website",
    unavailableNoticeTitle: "Services Handled at Hospital Counters",
    unavailableNoticeBody:
      "Online payments, radiology downloads, and inpatient records are handled through hospital counters until enabled for online access. Appointment booking requests and released laboratory reports are available in your portal.",
    notRecorded: "Not recorded",
    medicalRecordsTitle: "My Medical Records, Follow-Up & Discharge Summaries",
    medicalRecordsEmpty: "No completed visit summaries or discharge records are available yet.",
    allergiesHeading: "Recorded Allergies",
    noAllergies: "No active allergies recorded.",
    followUpHeading: "Follow-Up Schedule & Guidance",
    warningSignsLabel: "Warning Signs",
    dischargePdfBtn: "Discharge Summary PDF",
    certPdfBtn: "Certificate PDF",
  },
  te: {
    eyebrow: "నా ఆరోగ్య సేవలు",
    welcomePrefix: "స్వాగతం,",
    uhidLabel: "UHID",
    heroDesc:
      "మీ రాబోయే అపాయింట్‌మెంట్లు, క్యూ స్థితి, ఖరారు చేసిన ప్రిస్క్రిప్షన్లు మరియు బిల్లు రసీదులను ఇక్కడ చూడవచ్చు.",
    refresh: "రిఫ్రెష్",
    loading: "మీ ఆరోగ్య వివరాలు లోడ్ అవుతున్నాయి...",
    loadErrorTitle: "వివరాలు లోడ్ చేయడంలో సమస్య ఏర్పడింది",
    kpiAppointments: "రాబోయే అపాయింట్‌మెంట్లు",
    kpiQueue: "యాక్టివ్ క్యూ టోకెన్లు",
    kpiPrescriptions: "ఖరారు ప్రిస్క్రిప్షన్లు",
    kpiOutstanding: "చెల్లించాల్సిన బకాయి",
    quickNavTitle: "త్వరిత ప్రవేశం",
    openAppointments: "అపాయింట్‌మెంట్లు",
    openQueue: "క్యూ స్థితి",
    openPrescriptions: "ప్రిస్క్రిప్షన్లు",
    openBills: "బిల్లులు & రసీదులు",
    nextAppointmentTitle: "తదుపరి అపాయింట్‌మెంట్",
    activeTokenTitle: "నేటి క్యూ టోకెన్",
    noUpcomingAppointment: "రాబోయే అపాయింట్‌మెంట్లు లేవు.",
    noActiveToken: "నేటి కోసం యాక్టివ్ క్యూ టోకెన్ లేదు.",
    profileTitle: "నా వివరాలు & ఆరోగ్య గుర్తింపు (UHID)",
    nameField: "పూర్తి పేరు",
    dobAgeField: "పుట్టిన తేదీ / వయస్సు",
    sexField: "లింగం",
    bloodField: "బ్లడ్ గ్రూప్",
    phoneField: "నమోదైన ఫోన్",
    emailField: "ఇమెయిల్",
    addressField: "చిరునామా",
    languageField: "భాష",
    registeredAtField: "నమోదైన తేదీ (IST)",
    appointmentsTitle: "నా అపాయింట్‌మెంట్లు",
    appointmentsEmpty: "మీ ప్రొఫైల్‌లో అపాయింట్‌మెంట్లు నమోదు కాలేదు.",
    requestHeading: "కొత్త అపాయింట్‌మెంట్ అభ్యర్థన",
    requestNotice:
      "మీరు పంపిన అపాయింట్‌మెంట్ అభ్యర్థన రిసెప్షన్ ఆమోదించే వరకు పెండింగ్‌లో ఉంటుంది.",
    requestDoctor: "వైద్యుడు & విభాగం",
    requestDate: "తేదీ (IST)",
    requestVisitType: "సందర్శన రకం",
    requestSlots: "అందుబాటులో ఉన్న IST సమయాలు",
    requestRemarks: "కారణం / వ్యాఖ్యలు (ఐచ్ఛికం)",
    submitRequestBtn: "అపాయింట్‌మెంట్ అభ్యర్థన పంపండి",
    submittingRequestBtn: "పంపుతోంది...",
    cancelSelfBtn: "రద్దు చేయి",
    cancelReasonPrompt: "రద్దు చేయడానికి కారణం",
    confirmCancelSelfBtn: "రద్దు నిర్ధారించండి",
    queueTitle: "నా క్యూ స్థితి",
    queueEmpty: "మీ ప్రొఫైల్‌లో క్యూ టోకెన్లు లేవు.",
    prescriptionsTitle: "నా ఖరారు ప్రిస్క్రిప్షన్లు",
    prescriptionsEmpty: "ఖరారు చేసిన ప్రిస్క్రిప్షన్లు ఇంకా అందుబాటులో లేవు.",
    nonFormularyBadge: "నాన్-ఫార్ములరీ",
    nfReasonPrefix: "కారణం",
    downloadPdf: "PDF డౌన్‌లోడ్",
    downloading: "సిద్ధమవుతోంది...",
    invoicesTitle: "నా బిల్లులు (Invoices)",
    invoicesEmpty: "ఖరారు చేసిన బిల్లులు ఇంకా లేవు.",
    paymentsTitle: "నా చెల్లింపులు & రసీదులు",
    paymentsEmpty: "పూర్తయిన చెల్లింపు రసీదులు ఇంకా లేవు.",
    downloadInvoicePdf: "బిల్లు PDF",
    downloadReceiptPdf: "రసీదు PDF",
    helpTitle: "ఆసుపత్రి సహాయం & మద్దతు",
    helpHospital: "లక్ష్మీ కిషోర్ సూపర్ స్పెషాలిటీ ఆసుపత్రి",
    helpLocation: "ఆంధ్రప్రదేశ్, భారతదేశం",
    helpGuidance:
      "కొత్త అపాయింట్‌మెంట్ బుకింగ్, వివరాల సవరణ లేదా కౌంటర్ చెల్లింపు సహాయం కోసం ఆసుపత్రి రిసెప్షన్ లేదా బిల్లింగ్ డెస్క్‌ను సంప్రదించండి.",
    helpPortalNote:
      "భద్రత మరియు ఖచ్చితత్వం కోసం ఖరారు చేసిన ప్రిస్క్రిప్షన్లు, బిల్లులు మరియు రసీదులు మాత్రమే ఇక్కడ చూపబడతాయి.",
    publicSiteLink: "ఆసుపత్రి పబ్లిక్ వెబ్‌సైట్ చూడండి",
    unavailableNoticeTitle: "ఆసుపత్రి కౌంటర్లలో అందించే సేవలు",
    unavailableNoticeBody:
      "ఆన్‌లైన్ చెల్లింపులు, రేడియాలజీ డౌన్‌లోడ్‌లు మరియు ఇన్‌పేషెంట్ రికార్డులు ప్రస్తుతం ఆసుపత్రి కౌంటర్ల ద్వారా నిర్వహించబడుతున్నాయి. అపాయింట్‌మెంట్ అభ్యర్థనలు మరియు విడుదలైన ల్యాబ్ నివేదికలు పోర్టల్‌లో అందుబాటులో ఉన్నాయి.",
    notRecorded: "నమోదు కాలేదు",
    medicalRecordsTitle: "నా వైద్య రికార్డులు, తదుపరి సందర్శన & డిశ్చార్జ్ సారాంశాలు",
    medicalRecordsEmpty: "పూర్తయిన సందర్శన సారాంశాలు ఇంకా అందుబాటులో లేవు.",
    allergiesHeading: "నమోదైన అలర్జీలు",
    noAllergies: "క్రియాశీల అలర్జీలు నమోదు కాలేదు.",
    followUpHeading: "తదుపరి సందర్శన సూచనలు",
    warningSignsLabel: "హెచ్చరిక లక్షణాలు",
    dischargePdfBtn: "డిశ్చార్జ్ సారాంశం PDF",
    certPdfBtn: "ధృవపత్రం PDF",
  },
};

function todayIstIso(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

function statusTone(status: string): "ok" | "warn" | "error" {
  const s = status.toLowerCase();
  if (["finalized", "paid", "completed", "confirmed", "verified", "checked_in"].includes(s)) {
    return "ok";
  }
  if (["cancelled", "rejected", "no_show", "failed"].includes(s)) {
    return "error";
  }
  return "warn";
}

export function PatientPortalWorkspace({
  portal,
  activeTab,
  language,
  onNavigateTab,
}: {
  portal: V4PortalMeta;
  activeTab: string;
  language?: UiLanguage;
  onNavigateTab?: (tab: string) => void;
}) {
  const { language: ctxLang } = useI18n();
  const lang = language ?? ctxLang;
  const t = TEXT[lang];

  const [overview, setOverview] = useState<PatientPortalOverview | null>(null);
  const [appointments, setAppointments] = useState<PatientPortalAppointment[] | null>(null);
  const [queueTokens, setQueueTokens] = useState<PatientPortalQueueToken[] | null>(null);
  const [prescriptions, setPrescriptions] = useState<PatientPortalPrescription[] | null>(null);
  const [labReports, setLabReports] = useState<PatientPortalLabReport[] | null>(null);
  const [prescriptionPage, setPrescriptionPage] = useState(1);
  const [prescriptionCount, setPrescriptionCount] = useState(0);
  const [prescriptionLoading, setPrescriptionLoading] = useState(false);
  const [invoices, setInvoices] = useState<PatientPortalInvoice[] | null>(null);
  const [payments, setPayments] = useState<PatientPortalPayment[] | null>(null);
  const [clinicalRecords, setClinicalRecords] = useState<PatientPortalClinicalRecords | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);

  const [doctorOptions, setDoctorOptions] = useState<PatientPortalDoctorOption[]>([]);
  const [reqDoctorId, setReqDoctorId] = useState("");
  const [reqDateIst, setReqDateIst] = useState(todayIstIso);
  const [reqVisitType, setReqVisitType] = useState<"new" | "follow_up">("new");
  const [reqSlots, setReqSlots] = useState<PatientPortalAvailabilitySlot[]>([]);
  const [reqStartAt, setReqStartAt] = useState("");
  const [reqEndAt, setReqEndAt] = useState("");
  const [reqRemarks, setReqRemarks] = useState("");
  const [submittingReq, setSubmittingReq] = useState(false);

  const [cancelApptTarget, setCancelApptTarget] = useState<PatientPortalAppointment | null>(null);
  const [cancelApptReason, setCancelApptReason] = useState("");
  const [submittingSelfCancel, setSubmittingSelfCancel] = useState(false);
  const reqIdempRef = useRef<{ fp: string; key: string } | null>(null);
  const cancelIdempRef = useRef<{ fp: string; key: string } | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, appts, qTokens, rxs, labs, invs, pays, emrRecs] = await Promise.all([
        getPatientPortalOverview(),
        listPatientPortalAppointments(1),
        listPatientPortalQueueStatus(1),
        listPatientPortalPrescriptions(1),
        listPatientPortalLabReports(1),
        listPatientPortalInvoices(1),
        listPatientPortalPayments(1),
        getPatientPortalClinicalRecords().catch(() => null),
      ]);
      setOverview(ov);
      setAppointments(appts.items);
      setQueueTokens(qTokens.items);
      setPrescriptions(rxs.items);
      setLabReports(labs.items);
      setPrescriptionPage(1);
      setPrescriptionCount(rxs.totalCount);
      setInvoices(invs.items);
      setPayments(pays.items);
      setClinicalRecords(emrRecs);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (activeTab !== "Appointments") return;
    let active = true;
    void listPatientPortalDoctors(1)
      .then((res) => {
        if (!active) return;
        setDoctorOptions(res.items);
        if (res.items.length > 0) {
          setReqDoctorId((prev) => prev || res.items[0].id);
        }
      })
      .catch(() => {
        // Ignore if test mocks omit doctor list; error state shows on submit
      });
    return () => {
      active = false;
    };
  }, [activeTab]);

  useEffect(() => {
    if (activeTab !== "Appointments" || !reqDoctorId || !reqDateIst) return;
    let active = true;
    void getPatientPortalAvailability(reqDoctorId, reqDateIst)
      .then((res) => {
        if (!active) return;
        setReqSlots(res.slots);
        const firstOpen = res.slots.find((s) => s.status === "available");
        setReqStartAt(firstOpen ? firstOpen.start_at : "");
        setReqEndAt(firstOpen ? firstOpen.end_at : "");
      })
      .catch(() => {
        if (active) setReqSlots([]);
      });
    return () => {
      active = false;
    };
  }, [activeTab, reqDateIst, reqDoctorId]);

  const handleSubmitAppointmentRequest = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setActionNotice(null);
    if (!reqDoctorId || !reqStartAt) {
      setError("Select a doctor and available IST time slot.");
      return;
    }
    const doc = doctorOptions.find((d) => d.id === reqDoctorId);
    const payload = {
      doctor_id: reqDoctorId,
      department_id: doc?.department_id,
      start_at: reqStartAt,
      end_at: reqEndAt || undefined,
      visit_type: reqVisitType,
      remarks: reqRemarks.trim(),
    };
    const fp = JSON.stringify(payload);
    if (!reqIdempRef.current || reqIdempRef.current.fp !== fp) {
      reqIdempRef.current = {
        fp,
        key: createPatientAppointmentIdempotencyKey("request"),
      };
    }
    setSubmittingReq(true);
    try {
      const created = await requestPatientPortalAppointment(payload, reqIdempRef.current.key);
      reqIdempRef.current = null;
      setReqRemarks("");
      setActionNotice(
        `Request ${created.appointment_number} submitted with status '${created.status}' (pending Reception approval).`,
      );
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setSubmittingReq(false);
    }
  };

  const handleSelfCancelSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!cancelApptTarget) return;
    const reason = cancelApptReason.trim();
    if (!reason) {
      setError("Cancellation reason is required.");
      return;
    }
    const fp = `${cancelApptTarget.id}:${reason}`;
    if (!cancelIdempRef.current || cancelIdempRef.current.fp !== fp) {
      cancelIdempRef.current = {
        fp,
        key: createPatientAppointmentIdempotencyKey("cancel"),
      };
    }
    setSubmittingSelfCancel(true);
    setError(null);
    try {
      const updated = await cancelPatientPortalAppointment(
        cancelApptTarget.id,
        reason,
        cancelIdempRef.current.key,
      );
      cancelIdempRef.current = null;
      setCancelApptTarget(null);
      setCancelApptReason("");
      setActionNotice(`Appointment ${updated.appointment_number} cancelled.`);
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setSubmittingSelfCancel(false);
    }
  };

  async function loadPrescriptionPage(page: number) {
    setPrescriptionLoading(true);
    setError(null);
    try {
      const response = await listPatientPortalPrescriptions(page);
      setPrescriptions(response.items);
      setPrescriptionCount(response.totalCount);
      setPrescriptionPage(page);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setPrescriptionLoading(false);
    }
  }

  const handleDownloadPdf = async (
    id: string,
    filename: string,
    fetcher: () => Promise<Blob>,
  ) => {
    setDownloadingId(id);
    setError(null);
    try {
      const blob = await fetcher();
      triggerBlobDownload(blob, filename);
    } catch (err) {
      setError(extractApiErrorMessage(err));
    } finally {
      setDownloadingId(null);
    }
  };

  const profile = overview?.profile ?? null;

  return (
    <div className="space-y-5">
      {error && (
        <ErrorState
          title={t.loadErrorTitle}
          message={error}
          onRetry={() => void loadData()}
        />
      )}

      {activeTab === "Overview" && (
        <>
          <section
            className="v4-hero flex flex-wrap items-center justify-between gap-6 overflow-hidden rounded-3xl p-6 text-white"
            style={{ "--nc-accent": portal.accent } as CSSProperties}
          >
            <div className="max-w-2xl space-y-2">
              <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
                {t.eyebrow}
              </small>
              <h2 className="text-2xl font-bold">
                {profile
                  ? `${t.welcomePrefix} ${profile.full_name}`
                  : portal.name}
              </h2>
              {profile && (
                <div className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-white">
                  <span>{t.uhidLabel}:</span>
                  <span className="font-mono">{profile.uhid}</span>
                </div>
              )}
              <p className="text-sm text-[#e1f6f6]">{t.heroDesc}</p>
              <div className="pt-2 flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  disabled={loading}
                  onClick={() => void loadData()}
                >
                  <RefreshCw
                    className={`mr-1.5 h-4 w-4 ${loading ? "animate-spin" : ""}`}
                    aria-hidden="true"
                  />
                  {t.refresh}
                </Button>
                {onNavigateTab && (
                  <>
                    <Button type="button" onClick={() => onNavigateTab("Appointments")}>
                      {t.openAppointments}
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => onNavigateTab("Prescriptions")}
                    >
                      {t.openPrescriptions}
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => onNavigateTab("Bills & Receipts")}
                    >
                      {t.openBills}
                    </Button>
                  </>
                )}
              </div>
            </div>
            <PortalArt portal={portal} />
          </section>

          {loading ? (
            <LoadingState message={t.loading} />
          ) : overview ? (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Card className="space-y-1 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                    {t.kpiAppointments}
                  </p>
                  <p className="text-2xl font-bold text-ink">
                    {overview.upcoming_appointments_count}
                  </p>
                </Card>
                <Card className="space-y-1 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                    {t.kpiQueue}
                  </p>
                  <p className="text-2xl font-bold text-ink">
                    {overview.active_queue_tokens_count}
                  </p>
                </Card>
                <Card className="space-y-1 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                    {t.kpiPrescriptions}
                  </p>
                  <p className="text-2xl font-bold text-ink">
                    {overview.finalized_prescriptions_count}
                  </p>
                </Card>
                <Card className="space-y-1 p-4">
                  <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                    {t.kpiOutstanding}
                  </p>
                  <p className="text-2xl font-bold text-ink">
                    <CurrencyDisplay amount={overview.outstanding_balance_inr} />
                  </p>
                </Card>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <Card className="space-y-2 p-5">
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-semibold text-ink flex items-center gap-2">
                      <Calendar className="h-4 w-4 text-primary" aria-hidden="true" />
                      {t.nextAppointmentTitle}
                    </h3>
                    {overview.latest_appointment && (
                      <StatusBadge
                        label={overview.latest_appointment.status}
                        tone={statusTone(overview.latest_appointment.status)}
                      />
                    )}
                  </div>
                  {overview.latest_appointment ? (
                    <div className="text-sm space-y-1 text-muted">
                      <p className="font-medium text-ink">
                        {overview.latest_appointment.department_name} •{" "}
                        {overview.latest_appointment.doctor_name}
                      </p>
                      <p>{overview.latest_appointment.start_at_ist}</p>
                      <p className="text-xs">
                        {overview.latest_appointment.appointment_number}
                      </p>
                    </div>
                  ) : (
                    <p className="text-sm text-muted">{t.noUpcomingAppointment}</p>
                  )}
                </Card>

                <Card className="space-y-2 p-5">
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-semibold text-ink flex items-center gap-2">
                      <Clock className="h-4 w-4 text-primary" aria-hidden="true" />
                      {t.activeTokenTitle}
                    </h3>
                    {overview.active_queue_token && (
                      <StatusBadge
                        label={overview.active_queue_token.status}
                        tone={statusTone(overview.active_queue_token.status)}
                      />
                    )}
                  </div>
                  {overview.active_queue_token ? (
                    <div className="text-sm space-y-1 text-muted">
                      <p className="text-xl font-bold text-ink">
                        {overview.active_queue_token.token_number}
                      </p>
                      <p>
                        {overview.active_queue_token.department_name}
                        {overview.active_queue_token.counter_label
                          ? ` • ${overview.active_queue_token.counter_label}`
                          : ""}
                      </p>
                    </div>
                  ) : (
                    <p className="text-sm text-muted">{t.noActiveToken}</p>
                  )}
                </Card>
              </div>

              {clinicalRecords && (
                <Card className="space-y-4 p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-semibold text-ink flex items-center gap-2">
                      <FileText className="h-4 w-4 text-primary" aria-hidden="true" />
                      {t.medicalRecordsTitle}
                    </h3>
                    <StatusBadge
                      label={`${clinicalRecords.completed_encounters.length}`}
                      tone="ok"
                    />
                  </div>

                  <div className="rounded-lg border border-line bg-canvas p-3 text-xs space-y-1">
                    <div className="font-semibold text-ink">{t.allergiesHeading}</div>
                    {clinicalRecords.allergies.length === 0 ? (
                      <p className="text-muted">{t.noAllergies}</p>
                    ) : (
                      <p className="text-ink">
                        {clinicalRecords.allergies
                          .map((a) => `${a.substance}${a.severity ? ` (${a.severity})` : ""}`)
                          .join("; ")}
                      </p>
                    )}
                  </div>

                  {clinicalRecords.completed_encounters.length === 0 ? (
                    <p className="text-sm text-muted">{t.medicalRecordsEmpty}</p>
                  ) : (
                    <div className="space-y-3">
                      {clinicalRecords.completed_encounters.map((enc) => (
                        <div
                          key={enc.id}
                          className="rounded-xl border border-line bg-canvas p-4 space-y-2 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <span className="font-mono font-bold text-ink">
                                {enc.encounter_number}
                              </span>{" "}
                              <span className="text-muted">
                                • {enc.department_name}
                                {enc.doctor_name ? ` • ${enc.doctor_name}` : ""}
                              </span>
                              {enc.completed_at_ist ? (
                                <span className="block text-muted">{enc.completed_at_ist}</span>
                              ) : null}
                            </div>
                            <Button
                              type="button"
                              variant="secondary"
                              disabled={downloadingId === enc.id}
                              onClick={() =>
                                void handleDownloadPdf(
                                  enc.id,
                                  `${enc.encounter_number}-discharge-summary.pdf`,
                                  () => downloadPatientDischargeSummaryPdf(enc.id, true),
                                )
                              }
                            >
                              <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                              {t.dischargePdfBtn}
                            </Button>
                          </div>
                          {enc.diagnoses.length > 0 && (
                            <p className="text-ink">
                              <span className="font-semibold">Diagnoses: </span>
                              {enc.diagnoses.map((d) => d.diagnosis_text).join("; ")}
                            </p>
                          )}
                          {enc.clinical_notes.length > 0 && (
                            <p className="text-ink">
                              <span className="font-semibold">Finalized Notes: </span>
                              {enc.clinical_notes
                                .map(
                                  (n) =>
                                    `${n.note_type} (v${n.current_version}): ${Object.values(
                                      n.content || {},
                                    )
                                      .filter((v) => typeof v === "string")
                                      .join(" | ")}`,
                                )
                                .join(" — ")}
                            </p>
                          )}
                          {enc.follow_up_plan ? (
                            <p className="text-ink">
                              <span className="font-semibold">{t.followUpHeading}: </span>
                              {enc.follow_up_plan.follow_up_date} — {enc.follow_up_plan.instructions}
                              {enc.follow_up_plan.warning_signs ? (
                                <span className="block text-amber-700 dark:text-amber-300">
                                  {t.warningSignsLabel}: {enc.follow_up_plan.warning_signs}
                                </span>
                              ) : null}
                            </p>
                          ) : enc.follow_up ? (
                            <p className="text-ink">
                              <span className="font-semibold">{t.followUpHeading}: </span>
                              {enc.follow_up}
                            </p>
                          ) : null}
                        </div>
                      ))}
                    </div>
                  )}

                  {clinicalRecords.certificates.length > 0 && (
                    <div className="space-y-2 border-t border-line pt-3 text-xs">
                      {clinicalRecords.certificates.map((cert) => (
                        <div
                          key={cert.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-canvas p-3"
                        >
                          <div>
                            <span className="font-mono font-semibold text-ink">
                              {cert.certificate_number}
                            </span>{" "}
                            <span className="text-muted">
                              ({cert.certificate_type} • {cert.valid_from}
                              {cert.valid_to ? ` → ${cert.valid_to}` : ""})
                            </span>
                          </div>
                          <Button
                            type="button"
                            variant="secondary"
                            disabled={downloadingId === cert.id}
                            onClick={() =>
                              void handleDownloadPdf(
                                cert.id,
                                `${cert.certificate_number}.pdf`,
                                () => downloadPatientCertificatePdf(cert.id, true),
                              )
                            }
                          >
                            <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                            {t.certPdfBtn}
                          </Button>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>
              )}
            </>
          ) : null}
        </>
      )}

      {activeTab === "My Profile" && (
        <Card className="space-y-4 p-6">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-lg font-bold text-ink flex items-center gap-2">
              <UserIcon className="h-5 w-5 text-primary" aria-hidden="true" />
              {t.profileTitle}
            </h2>
            {profile && <StatusBadge label={profile.uhid} tone="ok" />}
          </div>
          {loading ? (
            <LoadingState message={t.loading} />
          ) : profile ? (
            <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 text-sm">
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">{t.nameField}</dt>
                <dd className="mt-0.5 font-medium text-ink">{profile.full_name}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">{t.dobAgeField}</dt>
                <dd className="mt-0.5 text-ink">
                  {profile.date_of_birth ??
                    (profile.approximate_age !== null
                      ? `${profile.approximate_age} yrs`
                      : t.notRecorded)}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">{t.sexField}</dt>
                <dd className="mt-0.5 text-ink capitalize">
                  {profile.sex ?? t.notRecorded}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">{t.bloodField}</dt>
                <dd className="mt-0.5 text-ink">{profile.blood_group ?? t.notRecorded}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">{t.phoneField}</dt>
                <dd className="mt-0.5 text-ink">{profile.phone ?? t.notRecorded}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">{t.emailField}</dt>
                <dd className="mt-0.5 text-ink">{profile.email ?? t.notRecorded}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">{t.addressField}</dt>
                <dd className="mt-0.5 text-ink">
                  {[profile.address_line, profile.village, profile.district, profile.state]
                    .filter(Boolean)
                    .join(", ") || t.notRecorded}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">{t.languageField}</dt>
                <dd className="mt-0.5 text-ink uppercase">{profile.preferred_language}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase text-muted">
                  {t.registeredAtField}
                </dt>
                <dd className="mt-0.5 text-ink">{profile.registered_at_ist}</dd>
              </div>
            </dl>
          ) : null}
        </Card>
      )}

      {activeTab === "Appointments" && (
        <div className="space-y-4">
          {actionNotice && (
            <div
              role="status"
              className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
            >
              {actionNotice}
            </div>
          )}

          <Card className="space-y-4 p-6">
            <div>
              <h2 className="text-lg font-bold text-ink flex items-center gap-2">
                <Calendar className="h-5 w-5 text-primary" aria-hidden="true" />
                {t.requestHeading}
              </h2>
              <p className="mt-1 text-xs text-muted">{t.requestNotice}</p>
            </div>
            {doctorOptions.length > 0 && (
              <form
                onSubmit={(e) => void handleSubmitAppointmentRequest(e)}
                className="space-y-4"
              >
                <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                  <FormField id="pat-req-doctor" label={t.requestDoctor} required>
                    <select
                      id="pat-req-doctor"
                      value={reqDoctorId}
                      onChange={(e) => setReqDoctorId(e.target.value)}
                      className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
                    >
                      {doctorOptions.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.display_name} ({d.department_name})
                        </option>
                      ))}
                    </select>
                  </FormField>
                  <FormField id="pat-req-date" label={t.requestDate} required>
                    <input
                      id="pat-req-date"
                      type="date"
                      value={reqDateIst}
                      onChange={(e) => setReqDateIst(e.target.value)}
                      className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
                    />
                  </FormField>
                  <FormField id="pat-req-visit-type" label={t.requestVisitType}>
                    <select
                      id="pat-req-visit-type"
                      value={reqVisitType}
                      onChange={(e) =>
                        setReqVisitType(e.target.value as "new" | "follow_up")
                      }
                      className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
                    >
                      <option value="new">New Consultation</option>
                      <option value="follow_up">Follow-up</option>
                    </select>
                  </FormField>
                </div>

                <div className="space-y-2">
                  <span className="text-sm font-medium text-ink">{t.requestSlots}</span>
                  {reqSlots.length === 0 ? (
                    <p className="text-xs text-muted">
                      No active OPD schedule slots found on {reqDateIst}.
                    </p>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {reqSlots.map((slot) => {
                        const selected = reqStartAt === slot.start_at;
                        const disabled = slot.status !== "available";
                        return (
                          <button
                            key={slot.start_at}
                            type="button"
                            disabled={disabled}
                            aria-pressed={selected}
                            onClick={() => {
                              setReqStartAt(slot.start_at);
                              setReqEndAt(slot.end_at);
                            }}
                            className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                              disabled
                                ? "cursor-not-allowed border-line bg-canvas/50 text-muted line-through opacity-60"
                                : selected
                                  ? "border-primary bg-primary text-white"
                                  : "border-line bg-canvas text-ink hover:border-primary"
                            }`}
                          >
                            {slot.start_ist}–{slot.end_ist}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>

                <FormField id="pat-req-remarks" label={t.requestRemarks}>
                  <input
                    id="pat-req-remarks"
                    type="text"
                    maxLength={300}
                    value={reqRemarks}
                    onChange={(e) => setReqRemarks(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
                  />
                </FormField>

                <div className="flex justify-end">
                  <Button type="submit" disabled={submittingReq || !reqStartAt}>
                    {submittingReq ? t.submittingRequestBtn : t.submitRequestBtn}
                  </Button>
                </div>
              </form>
            )}
          </Card>

          {cancelApptTarget && (
            <Card className="space-y-3 border-red-300 p-5">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-ink">
                  {t.cancelSelfBtn} {cancelApptTarget.appointment_number}
                </h3>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setCancelApptTarget(null)}
                >
                  Close
                </Button>
              </div>
              <form onSubmit={(e) => void handleSelfCancelSubmit(e)} className="space-y-3">
                <FormField id="pat-cancel-reason" label={t.cancelReasonPrompt} required>
                  <input
                    id="pat-cancel-reason"
                    type="text"
                    value={cancelApptReason}
                    onChange={(e) => setCancelApptReason(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
                  />
                </FormField>
                <div className="flex justify-end">
                  <Button type="submit" disabled={submittingSelfCancel}>
                    {t.confirmCancelSelfBtn}
                  </Button>
                </div>
              </form>
            </Card>
          )}

          <Card className="space-y-4 p-6">
            <h2 className="text-lg font-bold text-ink flex items-center gap-2">
              <Calendar className="h-5 w-5 text-primary" aria-hidden="true" />
              {t.appointmentsTitle}
            </h2>
            {loading ? (
              <LoadingState message={t.loading} />
            ) : !appointments || appointments.length === 0 ? (
              <EmptyState title={t.appointmentsTitle} description={t.appointmentsEmpty} />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-line text-xs uppercase text-muted">
                    <tr>
                      <th className="py-2 pr-4">Reference</th>
                      <th className="py-2 pr-4">Date & Time (IST)</th>
                      <th className="py-2 pr-4">Department & Doctor</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {appointments.map((appt) => (
                      <tr key={appt.id}>
                        <td className="py-3 pr-4 font-mono text-xs">
                          {appt.appointment_number}
                        </td>
                        <td className="py-3 pr-4">{appt.start_at_ist}</td>
                        <td className="py-3 pr-4">
                          <div className="font-medium text-ink">{appt.department_name}</div>
                          <div className="text-xs text-muted">
                            {appt.doctor_name}
                            {appt.consultation_room_label
                              ? ` • ${appt.consultation_room_label}`
                              : ""}
                          </div>
                        </td>
                        <td className="py-3 pr-4">
                          <StatusBadge label={appt.status} tone={statusTone(appt.status)} />
                          {appt.reject_reason ? (
                            <div className="mt-1 text-xs text-red-700">
                              {appt.reject_reason}
                            </div>
                          ) : null}
                          {appt.cancel_reason ? (
                            <div className="mt-1 text-xs text-muted">
                              {appt.cancel_reason}
                            </div>
                          ) : null}
                        </td>
                        <td className="py-3">
                          {appt.status === "requested" || appt.status === "confirmed" ? (
                            <Button
                              type="button"
                              variant="secondary"
                              onClick={() => {
                                setCancelApptTarget(appt);
                                setCancelApptReason("");
                              }}
                            >
                              {t.cancelSelfBtn}
                            </Button>
                          ) : (
                            <span className="text-xs text-muted">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {activeTab === "Queue Status" && (
        <Card className="space-y-4 p-6">
          <h2 className="text-lg font-bold text-ink flex items-center gap-2">
            <Clock className="h-5 w-5 text-primary" aria-hidden="true" />
            {t.queueTitle}
          </h2>
          {loading ? (
            <LoadingState message={t.loading} />
          ) : !queueTokens || queueTokens.length === 0 ? (
            <EmptyState title={t.queueTitle} description={t.queueEmpty} />
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {queueTokens.map((tok) => (
                <div
                  key={tok.id}
                  className="rounded-xl border border-line bg-canvas p-4 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-lg font-bold text-ink">{tok.token_number}</span>
                    <StatusBadge label={tok.status} tone={statusTone(tok.status)} />
                  </div>
                  <p className="text-sm font-medium text-ink">{tok.department_name}</p>
                  <p className="text-xs text-muted">
                    {tok.queue_date}
                    {tok.counter_label ? ` • ${tok.counter_label}` : ""}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {activeTab === "Prescriptions" && (
        <Card className="space-y-4 p-6">
          <h2 className="text-lg font-bold text-ink flex items-center gap-2">
            <Pill className="h-5 w-5 text-primary" aria-hidden="true" />
            {t.prescriptionsTitle}
          </h2>
          {loading || prescriptionLoading ? (
            <LoadingState message={t.loading} />
          ) : !prescriptions || prescriptions.length === 0 ? (
            <EmptyState title={t.prescriptionsTitle} description={t.prescriptionsEmpty} />
          ) : (
            <div className="space-y-4">
              {prescriptions.map((rx) => (
                <div
                  key={rx.id}
                  className="rounded-xl border border-line bg-canvas p-4 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="font-mono text-sm font-bold text-ink">
                        {rx.prescription_number}
                      </div>
                      <div className="text-xs text-muted">
                        {rx.prescriber_name_snapshot} • {rx.department_name_snapshot}
                        {rx.finalized_at_ist ? ` • ${rx.finalized_at_ist}` : ""}
                      </div>
                    </div>
                    <Button
                      type="button"
                      variant="secondary"
                      disabled={downloadingId === rx.id}
                      onClick={() =>
                        void handleDownloadPdf(
                          rx.id,
                          `${rx.prescription_number}.pdf`,
                          () => downloadPatientPrescriptionPdf(rx.id, true),
                        )
                      }
                    >
                      <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />
                      {downloadingId === rx.id ? t.downloading : t.downloadPdf}
                    </Button>
                  </div>
                  <ul className="space-y-1.5 text-xs text-ink">
                    {rx.items.map((item) => (
                      <li key={item.id} className="space-y-0.5">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-semibold">{item.medicine_name_snapshot}</span>{" "}
                          {item.strength_snapshot ? `(${item.strength_snapshot})` : ""} —{" "}
                          {item.dose} {item.dose_unit}, {item.route}, {item.frequency},{" "}
                          {item.duration} {item.duration_unit}
                          {item.is_non_formulary && (
                            <StatusBadge label={t.nonFormularyBadge} tone="warn" />
                          )}
                        </div>
                        {item.is_non_formulary && item.non_formulary_reason?.trim() ? (
                          <div className="text-muted">
                            {t.nfReasonPrefix}: {item.non_formulary_reason.trim()}
                          </div>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          )}
          {prescriptionCount > 25 && (
            <div className="flex items-center gap-2">
              <Button variant="secondary" disabled={loading || prescriptionLoading || prescriptionPage === 1}
                onClick={() => void loadPrescriptionPage(prescriptionPage - 1)}>{lang === "te" ? "మునుపటి" : "Previous"}</Button>
              <span className="text-sm">{prescriptionPage} / {Math.ceil(prescriptionCount / 25)}</span>
              <Button variant="secondary" disabled={loading || prescriptionLoading || prescriptionPage * 25 >= prescriptionCount}
                onClick={() => void loadPrescriptionPage(prescriptionPage + 1)}>{lang === "te" ? "తదుపరి" : "Next"}</Button>
            </div>
          )}
        </Card>
      )}

      {activeTab === "Laboratory Reports" && (
        <Card className="space-y-4 p-6">
          <h2 className="text-lg font-bold text-ink flex items-center gap-2">
            <FileText className="h-5 w-5 text-primary" aria-hidden="true" />
            Laboratory Reports
          </h2>
          {loading ? (
            <LoadingState message={t.loading} />
          ) : !labReports || labReports.length === 0 ? (
            <EmptyState title="Laboratory Reports" description="No released laboratory reports are available." />
          ) : (
            <div className="space-y-4">
              {labReports.map((report) => (
                <div key={report.id} className="rounded-xl border border-line bg-canvas p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <div className="font-mono text-sm font-bold text-ink">{report.report_number}</div>
                      <div className="text-xs text-muted">
                        Order {report.order_number}{report.release_date_ist ? ` â€¢ Released ${report.release_date_ist}` : ""}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge label={report.status} tone="ok" />
                      <Button
                        type="button"
                        variant="secondary"
                        disabled={downloadingId === report.id}
                        onClick={() => void handleDownloadPdf(report.id, `${report.report_number}.pdf`, () => downloadPatientLabReportPdf(report.id, true))}
                      >
                        <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />
                        {downloadingId === report.id ? t.downloading : t.downloadPdf}
                      </Button>
                    </div>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-line uppercase text-muted">
                        <tr>
                          <th className="py-2 pr-3">Investigation</th>
                          <th className="py-2 pr-3">Result</th>
                          <th className="py-2 pr-3">Reference range</th>
                          <th className="py-2">Flag</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-line">
                        {report.results.map((result) => (
                          <tr key={result.result_id}>
                            <td className="py-2 pr-3 font-medium text-ink">{result.test_name}</td>
                            <td className="py-2 pr-3">{result.result_value}{result.unit ? ` ${result.unit}` : ""}</td>
                            <td className="py-2 pr-3">{Object.values(result.reference_range || {}).filter((value) => value !== null && value !== "").join(" â€“ ") || "â€”"}</td>
                            <td className="py-2">{result.abnormal_flag ? <StatusBadge label={result.abnormal_flag} tone={result.is_critical ? "error" : "warn"} /> : "â€”"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}

      {activeTab === "Bills & Receipts" && (
        <div className="space-y-5">
          <Card className="space-y-4 p-6">
            <h2 className="text-lg font-bold text-ink flex items-center gap-2">
              <FileText className="h-5 w-5 text-primary" aria-hidden="true" />
              {t.invoicesTitle}
            </h2>
            {loading ? (
              <LoadingState message={t.loading} />
            ) : !invoices || invoices.length === 0 ? (
              <EmptyState title={t.invoicesTitle} description={t.invoicesEmpty} />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-line text-xs uppercase text-muted">
                    <tr>
                      <th className="py-2 pr-4">Invoice #</th>
                      <th className="py-2 pr-4">Date (IST)</th>
                      <th className="py-2 pr-4">Net Amount</th>
                      <th className="py-2 pr-4">Balance Due</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2">Document</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {invoices.map((inv) => (
                      <tr key={inv.id}>
                        <td className="py-3 pr-4 font-mono text-xs">{inv.invoice_number}</td>
                        <td className="py-3 pr-4 text-xs">{inv.finalized_at_ist ?? "—"}</td>
                        <td className="py-3 pr-4">
                          <CurrencyDisplay amount={inv.net_amount} />
                        </td>
                        <td className="py-3 pr-4">
                          <CurrencyDisplay amount={inv.balance_due} />
                        </td>
                        <td className="py-3 pr-4">
                          <StatusBadge label={inv.status} tone={statusTone(inv.status)} />
                        </td>
                        <td className="py-3">
                          <Button
                            type="button"
                            variant="secondary"
                            disabled={downloadingId === inv.id}
                            onClick={() =>
                              void handleDownloadPdf(
                                inv.id,
                                `${inv.invoice_number}.pdf`,
                                () => downloadPatientInvoicePdf(inv.id, true),
                              )
                            }
                          >
                            <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                            {t.downloadInvoicePdf}
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card className="space-y-4 p-6">
            <h2 className="text-lg font-bold text-ink flex items-center gap-2">
              <Receipt className="h-5 w-5 text-primary" aria-hidden="true" />
              {t.paymentsTitle}
            </h2>
            {loading ? (
              <LoadingState message={t.loading} />
            ) : !payments || payments.length === 0 ? (
              <EmptyState title={t.paymentsTitle} description={t.paymentsEmpty} />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-line text-xs uppercase text-muted">
                    <tr>
                      <th className="py-2 pr-4">Receipt #</th>
                      <th className="py-2 pr-4">Invoice #</th>
                      <th className="py-2 pr-4">Method</th>
                      <th className="py-2 pr-4">Amount</th>
                      <th className="py-2 pr-4">Paid At (IST)</th>
                      <th className="py-2">Document</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {payments.map((pay) => (
                      <tr key={pay.id}>
                        <td className="py-3 pr-4 font-mono text-xs">{pay.receipt_number}</td>
                        <td className="py-3 pr-4 font-mono text-xs">{pay.invoice_number}</td>
                        <td className="py-3 pr-4 uppercase text-xs">{pay.payment_method}</td>
                        <td className="py-3 pr-4">
                          <CurrencyDisplay amount={pay.amount} />
                        </td>
                        <td className="py-3 pr-4 text-xs">{pay.paid_at_ist}</td>
                        <td className="py-3">
                          <Button
                            type="button"
                            variant="secondary"
                            disabled={downloadingId === pay.id}
                            onClick={() =>
                              void handleDownloadPdf(
                                pay.id,
                                `${pay.receipt_number}.pdf`,
                                () => downloadPatientPaymentPdf(pay.id, true),
                              )
                            }
                          >
                            <Download className="mr-1.5 h-3.5 w-3.5" aria-hidden="true" />
                            {t.downloadReceiptPdf}
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {activeTab === "Help & Support" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card className="space-y-3 p-6">
            <h2 className="text-lg font-bold text-ink flex items-center gap-2">
              <LifeBuoy className="h-5 w-5 text-primary" aria-hidden="true" />
              {t.helpTitle}
            </h2>
            <p className="font-semibold text-ink">{t.helpHospital}</p>
            <p className="text-xs text-muted flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              {t.helpLocation}
            </p>
            <p className="text-sm leading-relaxed text-muted">{t.helpGuidance}</p>
            <p className="text-xs text-muted">{t.helpPortalNote}</p>
            <div className="pt-1">
              <Link
                to="/public"
                className="inline-flex items-center rounded-lg border border-line bg-canvas px-3 py-2 text-xs font-medium text-ink hover:border-primary"
              >
                {t.publicSiteLink}
              </Link>
            </div>
          </Card>

          <Card className="space-y-3 p-6">
            <h2 className="text-lg font-bold text-ink flex items-center gap-2">
              <Heart className="h-5 w-5 text-primary" aria-hidden="true" />
              {t.unavailableNoticeTitle}
            </h2>
            <p className="text-sm leading-relaxed text-muted">{t.unavailableNoticeBody}</p>
          </Card>
        </div>
      )}
    </div>
  );
}
