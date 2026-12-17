import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type FormEvent,
} from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";

import { DataTable } from "@/components/shared/DataTable";
import { FormField, SearchInput } from "@/components/shared/FormControls";
import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PortalArt } from "@/features/iam/PortalArt";
import type { V4PortalMeta } from "@/features/iam/portals";
import type { PreferredLanguage } from "@/features/patients/types";
import { buildWebSocketUrl, type RealtimeEnvelope } from "@/lib/realtime/socket";

import {
  completeNursingAssessmentApi,
  createNursingAssessmentApi,
  createNursingIdempotencyKey,
  extractNursingApiError,
  listNursingAssessmentsApi,
  listNursingWorklistApi,
  updateNursingAssessmentApi,
} from "./api";
import type {
  NursingAssessment,
  NursingVitalPayload,
  NursingWorklistItem,
} from "./types";

const LABELS = {
  en: {
    eyebrow: "CONNECTED CARE • OUTPATIENT NURSING",
    title: "Outpatient Nursing & Vitals Handoff",
    subtitle:
      "Record department-scoped outpatient vital signs, nursing observations, and immutable doctor handoffs linked to canonical encounters.",
    refresh: "Refresh",
    searchPlaceholder: "Search UHID, patient name, or encounter #",
    worklistTitle: "Department Nursing Worklist",
    identityBanner: "Patient Identity Verification",
    identityCheckbox: "Verified patient name, UHID, and encounter assignment",
    identityRequired: "Confirm patient identity verification before saving or completing.",
    vitalsTitle: "Vital Signs & Observations",
    saveDraft: "Save Draft Assessment",
    updateDraft: "Update Draft Assessment",
    saving: "Saving...",
    completeHandoff: "Complete & Hand Over",
    completing: "Completing...",
    completedReadonly: "Completed Assessment (Read-Only Immutable Record)",
    handoffHistory: "Assessments & Doctor Handoff History",
    kpiActive: "Active Worklist",
    kpiPendingVitals: "Awaiting Vitals",
    kpiDrafts: "Open Drafts",
    kpiCompleted: "Completed Handoffs",
    openHandover: "Handover History",
    openEncountersOpt: "Open Encounters",
    draftEncOpt: "Draft Encounter",
    inConsOpt: "In Consultation",
    completedOpt: "Completed",
    allAssessOpt: "All Assessment States",
    noVitalsOpt: "No Vitals Yet",
    draftAssessOpt: "Draft Assessment",
    doneAssessOpt: "Completed Handoff",
    colPatient: "Patient & UHID",
    colEncounter: "Encounter & Token",
    colDoctor: "Assigned Doctor",
    colAssessment: "Assessment Status",
  },
  te: {
    eyebrow: "కనెక్టెడ్ కేర్ • నర్సింగ్ విభాగం",
    title: "అవుట్‌పేషెంట్ నర్సింగ్ & వైటల్స్ హ్యాండోవర్",
    subtitle:
      "విభాగ పరిధిలోని రోగుల వైటల్ సైన్స్, నర్సింగ్ పరిశీలనలు మరియు వైద్యుని హ్యాండోవర్‌ను నమోదు చేయండి.",
    refresh: "రిఫ్రెష్",
    searchPlaceholder: "UHID, రోగి పేరు లేదా ఎన్‌కౌంటర్ # శోధించండి",
    worklistTitle: "విభాగ నర్సింగ్ వర్క్‌లిస్ట్",
    identityBanner: "రోగి గుర్తింపు నిర్ధారణ",
    identityCheckbox: "రోగి పేరు, UHID మరియు ఎన్‌కౌంటర్ వివరాలు సరిచూసుకోబడ్డాయి",
    identityRequired: "నమోదు చేయడానికి ముందు రోగి గుర్తింపును నిర్ధారించండి.",
    vitalsTitle: "వైటల్ సైన్స్ & పరిశీలనలు",
    saveDraft: "డ్రాఫ్ట్‌గా సేవ్ చేయండి",
    updateDraft: "డ్రాఫ్ట్ నవీకరించండి",
    saving: "సేవ్ అవుతోంది...",
    completeHandoff: "పూర్తి చేసి వైద్యునికి హ్యాండోవర్ చేయండి",
    completing: "పూర్తవుతోంది...",
    completedReadonly: "పూర్తయిన నర్సింగ్ రికార్డు (మార్పులకు వీలు లేదు)",
    handoffHistory: "అసెస్‌మెంట్‌లు & హ్యాండోవర్ చరిత్ర",
    kpiActive: "వర్క్‌లిస్ట్ రోగులు",
    kpiPendingVitals: "వైటల్స్ పెండింగ్",
    kpiDrafts: "డ్రాఫ్ట్‌లు",
    kpiCompleted: "పూర్తయిన హ్యాండోవర్లు",
    openHandover: "హ్యాండోవర్ చరిత్ర",
    openEncountersOpt: "తెరిచి ఉన్న ఎన్కౌంటర్లు",
    draftEncOpt: "డ్రాఫ్ట్ ఎన్కౌంటర్",
    inConsOpt: "కన్సల్టేషన్లో",
    completedOpt: "పూర్తయింది",
    allAssessOpt: "అన్ని అసెస్‌మెంట్ స్థితులు",
    noVitalsOpt: "వైటల్స్ ఇంకా లేవు",
    draftAssessOpt: "డ్రాఫ్ట్ అసెస్‌మెంట్",
    doneAssessOpt: "పూర్తయిన హ్యాండోవర్",
    colPatient: "రోగి & UHID",
    colEncounter: "ఎన్కౌంటర్ & టోకెన్",
    colDoctor: "వైద్యుడు",
    colAssessment: "అసెస్‌మెంట్ స్థితి",
  },
};

const INPUT_CLASS =
  "w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink";
const SELECT_CLASS =
  "rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink [color-scheme:light] dark:[color-scheme:dark]";

const NURSING_ROSTER = [
  { name: "Nurse Priya Nair", shift: "Morning", time: "07:00 – 15:00", area: "General Medicine OPD", onDuty: true },
  { name: "Nurse S. Kavitha", shift: "Morning", time: "07:00 – 15:00", area: "Emergency & Triage", onDuty: false },
  { name: "Nurse Arjun Das", shift: "Evening", time: "15:00 – 23:00", area: "Cardiology OPD", onDuty: false },
  { name: "Nurse Farah Khan", shift: "Night", time: "23:00 – 07:00", area: "General Medicine Ward", onDuty: false },
];

interface VitalFormState {
  temperature_c: string;
  pulse_bpm: string;
  respiratory_rate: string;
  systolic_bp_mmhg: string;
  diastolic_bp_mmhg: string;
  spo2_percent: string;
  weight_kg: string;
  height_cm: string;
  pain_score: string;
  observations: string;
  escalation_flag: boolean;
  escalation_note: string;
  handoff_note: string;
}

const EMPTY_FORM: VitalFormState = {
  temperature_c: "",
  pulse_bpm: "",
  respiratory_rate: "",
  systolic_bp_mmhg: "",
  diastolic_bp_mmhg: "",
  spo2_percent: "",
  weight_kg: "",
  height_cm: "",
  pain_score: "",
  observations: "",
  escalation_flag: false,
  escalation_note: "",
  handoff_note: "",
};

function formFromAssessment(item: NursingAssessment): VitalFormState {
  return {
    temperature_c: item.temperature_c ?? "",
    pulse_bpm: item.pulse_bpm !== null ? String(item.pulse_bpm) : "",
    respiratory_rate:
      item.respiratory_rate !== null ? String(item.respiratory_rate) : "",
    systolic_bp_mmhg:
      item.systolic_bp_mmhg !== null ? String(item.systolic_bp_mmhg) : "",
    diastolic_bp_mmhg:
      item.diastolic_bp_mmhg !== null ? String(item.diastolic_bp_mmhg) : "",
    spo2_percent: item.spo2_percent ?? "",
    weight_kg: item.weight_kg ?? "",
    height_cm: item.height_cm ?? "",
    pain_score: item.pain_score !== null ? String(item.pain_score) : "",
    observations: item.observations || "",
    escalation_flag: Boolean(item.escalation_flag),
    escalation_note: item.escalation_note || "",
    handoff_note: item.handoff_note || "",
  };
}

function parseOptionalInt(
  raw: string,
  label: string,
  min: number,
  max: number,
): { value: number | null; error?: string } {
  const trimmed = raw.trim();
  if (!trimmed) return { value: null };
  if (!/^\d+$/.test(trimmed)) {
    return { value: null, error: `${label} must be a whole number.` };
  }
  const n = Number(trimmed);
  if (!Number.isInteger(n) || n < min || n > max) {
    return { value: null, error: `${label} must be between ${min} and ${max}.` };
  }
  return { value: n };
}

function parseOptionalDecimal(
  raw: string,
  label: string,
  min: number,
  max: number,
): { value: string | null; error?: string } {
  const trimmed = raw.trim();
  if (!trimmed) return { value: null };
  if (!/^\d+(\.\d{1,2})?$/.test(trimmed)) {
    return {
      value: null,
      error: `${label} must be a numeric value with up to 2 decimal places.`,
    };
  }
  const n = Number(trimmed);
  if (Number.isNaN(n) || !Number.isFinite(n) || n < min || n > max) {
    return { value: null, error: `${label} must be between ${min} and ${max}.` };
  }
  return { value: trimmed };
}

function validateAndSerializeVitals(
  form: VitalFormState,
): { payload?: NursingVitalPayload; errors: Record<string, string> } {
  const errors: Record<string, string> = {};
  const temp = parseOptionalDecimal(form.temperature_c, "Temperature (°C)", 25, 45);
  if (temp.error) errors.temperature_c = temp.error;
  const pulse = parseOptionalInt(form.pulse_bpm, "Pulse (bpm)", 20, 300);
  if (pulse.error) errors.pulse_bpm = pulse.error;
  const rr = parseOptionalInt(form.respiratory_rate, "Respiratory rate", 4, 80);
  if (rr.error) errors.respiratory_rate = rr.error;
  const sys = parseOptionalInt(form.systolic_bp_mmhg, "Systolic BP (mmHg)", 30, 300);
  if (sys.error) errors.systolic_bp_mmhg = sys.error;
  const dia = parseOptionalInt(
    form.diastolic_bp_mmhg,
    "Diastolic BP (mmHg)",
    10,
    250,
  );
  if (dia.error) errors.diastolic_bp_mmhg = dia.error;
  if (
    sys.value !== null &&
    dia.value !== null &&
    !sys.error &&
    !dia.error &&
    sys.value <= dia.value
  ) {
    errors.systolic_bp_mmhg =
      "Systolic BP (mmHg) must be greater than Diastolic BP (mmHg).";
  }
  const spo2 = parseOptionalDecimal(form.spo2_percent, "SpO2 (%)", 0, 100);
  if (spo2.error) errors.spo2_percent = spo2.error;
  const weight = parseOptionalDecimal(form.weight_kg, "Weight (kg)", 0.2, 500);
  if (weight.error) errors.weight_kg = weight.error;
  const height = parseOptionalDecimal(form.height_cm, "Height (cm)", 20, 275);
  if (height.error) errors.height_cm = height.error;
  const pain = parseOptionalInt(form.pain_score, "Pain score (0–10)", 0, 10);
  if (pain.error) errors.pain_score = pain.error;

  const obs = form.observations.trim();
  const hasAny =
    temp.value !== null ||
    pulse.value !== null ||
    rr.value !== null ||
    sys.value !== null ||
    dia.value !== null ||
    spo2.value !== null ||
    weight.value !== null ||
    height.value !== null ||
    pain.value !== null ||
    Boolean(obs) ||
    Boolean(form.escalation_note.trim());

  if (!hasAny) {
    errors.observations =
      "Enter at least one vital sign measurement or nursing observation.";
  }

  if (Object.keys(errors).length > 0) {
    return { errors };
  }

  return {
    errors: {},
    payload: {
      temperature_c: temp.value,
      pulse_bpm: pulse.value,
      respiratory_rate: rr.value,
      systolic_bp_mmhg: sys.value,
      diastolic_bp_mmhg: dia.value,
      spo2_percent: spo2.value,
      weight_kg: weight.value,
      height_cm: height.value,
      pain_score: pain.value,
      observations: obs,
      escalation_flag: form.escalation_flag,
      escalation_note: form.escalation_note.trim(),
      handoff_note: form.handoff_note.trim(),
    },
  };
}

function formatVital(val: string | number | null, unit: string): string {
  if (val === null || val === undefined || val === "") return "—";
  return `${val} ${unit}`;
}

export function NursingWorkspace({
  portal,
  activeTab,
  language = "en",
  roleCode = "R-04",
  onNavigateTab,
}: {
  portal: V4PortalMeta;
  activeTab: string;
  language?: PreferredLanguage;
  roleCode?: string;
  onNavigateTab?: (tab: string) => void;
}) {
  const t = LABELS[language];
  const isNurse = roleCode === "R-04";

  const [initialLoading, setInitialLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [encounterFilter, setEncounterFilter] = useState("");
  const [assessmentFilter, setAssessmentFilter] = useState("");

  const [worklist, setWorklist] = useState<NursingWorklistItem[]>([]);
  const [assessments, setAssessments] = useState<NursingAssessment[]>([]);

  const [selectedEncounter, setSelectedEncounter] =
    useState<NursingWorklistItem | null>(null);
  const [activeAssessment, setActiveAssessment] =
    useState<NursingAssessment | null>(null);
  const [identityVerified, setIdentityVerified] = useState(false);
  const [form, setForm] = useState<VitalFormState>(EMPTY_FORM);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const [saving, setSaving] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [confirmCompleteOpen, setConfirmCompleteOpen] = useState(false);

  const reqSeqRef = useRef(0);
  const saveKeyRef = useRef<{ sig: string; key: string } | null>(null);
  const completeKeyRef = useRef<{ sig: string; key: string } | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(
      () => setDebouncedSearch(searchQuery.trim()),
      180,
    );
    return () => window.clearTimeout(timer);
  }, [searchQuery]);

  const loadData = useCallback(async () => {
    const seq = ++reqSeqRef.current;
    setRefreshing(true);
    setError(null);
    try {
      const [wlRows, assmtRes] = await Promise.all([
        isNurse
          ? listNursingWorklistApi({
              search: debouncedSearch || undefined,
              status: encounterFilter || undefined,
              assessment_status: assessmentFilter || undefined,
            })
          : Promise.resolve([]),
        listNursingAssessmentsApi({
          search: debouncedSearch || undefined,
          page_size: 50,
        }),
      ]);
      if (seq !== reqSeqRef.current) return;
      setWorklist(wlRows);
      setAssessments(assmtRes.items);
    } catch (err) {
      if (seq !== reqSeqRef.current) return;
      setError(extractNursingApiError(err));
    } finally {
      if (seq === reqSeqRef.current) {
        setRefreshing(false);
        setInitialLoading(false);
      }
    }
  }, [assessmentFilter, debouncedSearch, encounterFilter, isNurse]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  // Real-time invalidation listener (zero-PHI WS notifies REST reload)
  useEffect(() => {
    if (typeof WebSocket === "undefined" || !isNurse) return;
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(buildWebSocketUrl("/workspace/nursing/"));
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data) as RealtimeEnvelope;
          if (
            msg.event_type === "nursing.assessment.updated" ||
            msg.event_type === "nursing.assessment.completed" ||
            msg.event_type === "queue.token.created"
          ) {
            void loadData();
          }
        } catch {
          // Ignore malformed WS payloads
        }
      };
    } catch {
      ws = null;
    }
    return () => {
      if (ws && ws.readyState < 2) {
        ws.close();
      }
    };
  }, [isNurse, loadData]);

  const metrics = useMemo(() => {
    const active = worklist.length;
    const awaiting = worklist.filter((w) => !w.has_draft && !w.has_completed).length;
    const drafts = assessments.filter((a) => a.status === "draft").length;
    const completed = assessments.filter((a) => a.status === "completed").length;
    return { active, awaiting, drafts, completed };
  }, [assessments, worklist]);

  const handleSelectWorklistPatient = (row: NursingWorklistItem) => {
    setSelectedEncounter(row);
    setIdentityVerified(false);
    setFieldErrors({});
    setSuccessMsg(null);
    setError(null);
    saveKeyRef.current = null;
    completeKeyRef.current = null;

    const existingDraft = assessments.find(
      (a) => a.encounter_id === row.encounter_id && a.status === "draft",
    );
    if (existingDraft) {
      setActiveAssessment(existingDraft);
      setForm(formFromAssessment(existingDraft));
    } else {
      setActiveAssessment(null);
      setForm(EMPTY_FORM);
    }
  };

  const handleSelectAssessment = (assmt: NursingAssessment) => {
    setActiveAssessment(assmt);
    setSelectedEncounter(
      worklist.find((w) => w.encounter_id === assmt.encounter_id) ?? {
        encounter_id: assmt.encounter_id,
        encounter_number: assmt.encounter_number,
        encounter_status: assmt.encounter_status,
        visit_type: "outpatient",
        reason: "",
        department_id: assmt.department_id,
        department_code: assmt.department_code,
        department_name: assmt.department_name,
        patient_id: assmt.patient_id,
        patient_uhid: assmt.patient_uhid,
        patient_name: assmt.patient_name,
        patient_date_of_birth: assmt.patient_date_of_birth,
        patient_approximate_age: assmt.patient_approximate_age,
        patient_sex: assmt.patient_sex,
        assigned_doctor_id: assmt.assigned_doctor_id,
        assigned_doctor_name: assmt.assigned_doctor_name,
        queue_token_id: null,
        display_token: null,
        queue_status: null,
        priority: null,
        counter_label: null,
        latest_assessment_id: assmt.id,
        latest_assessment_number: assmt.assessment_number,
        latest_assessment_status: assmt.status,
        completed_assessment_count: assmt.status === "completed" ? 1 : 0,
        has_draft: assmt.status === "draft",
        has_completed: assmt.status === "completed",
        encounter_created_at: assmt.created_at,
        started_at: null,
      },
    );
    setForm(formFromAssessment(assmt));
    setIdentityVerified(assmt.status === "completed");
    setFieldErrors({});
    setSuccessMsg(null);
    setError(null);
    saveKeyRef.current = null;
    completeKeyRef.current = null;
  };

  const handleStartNewSerialAssessment = () => {
    if (!selectedEncounter) return;
    setActiveAssessment(null);
    setForm(EMPTY_FORM);
    setFieldErrors({});
    setSuccessMsg(null);
    saveKeyRef.current = null;
    completeKeyRef.current = null;
  };

  const handleSaveDraft = async (event?: FormEvent) => {
    if (event) event.preventDefault();
    if (!isNurse || !selectedEncounter || saving || completing) return;
    if (activeAssessment?.status === "completed") return;

    if (!identityVerified) {
      setFieldErrors({ identity: t.identityRequired });
      return;
    }

    const { payload, errors } = validateAndSerializeVitals(form);
    if (!payload) {
      setFieldErrors(errors);
      return;
    }

    setFieldErrors({});
    setError(null);
    setSuccessMsg(null);
    setSaving(true);

    try {
      const sig = JSON.stringify({
        id: activeAssessment?.id ?? null,
        encounter_id: selectedEncounter.encounter_id,
        payload,
      });
      if (!saveKeyRef.current || saveKeyRef.current.sig !== sig) {
        saveKeyRef.current = {
          sig,
          key: createNursingIdempotencyKey("nur-save"),
        };
      }
      const saved = activeAssessment
        ? await updateNursingAssessmentApi(
            activeAssessment.id,
            { ...payload, expected_version: activeAssessment.version },
            saveKeyRef.current.key,
          )
        : await createNursingAssessmentApi(
            {
              encounter_id: selectedEncounter.encounter_id,
              patient_id: selectedEncounter.patient_id,
              department_id: selectedEncounter.department_id,
              ...payload,
            },
            saveKeyRef.current.key,
          );
      setActiveAssessment(saved);
      setForm(formFromAssessment(saved));
      saveKeyRef.current = null;
      setSuccessMsg(
        `Saved draft ${saved.assessment_number} for ${saved.patient_name}.`,
      );
      await loadData();
    } catch (err) {
      setError(extractNursingApiError(err));
    } finally {
      setSaving(false);
    }
  };

  const handleRequestComplete = () => {
    if (!isNurse || !selectedEncounter || saving || completing) return;
    if (activeAssessment?.status === "completed") return;
    if (!identityVerified) {
      setFieldErrors({ identity: t.identityRequired });
      return;
    }
    const { payload, errors } = validateAndSerializeVitals(form);
    if (!payload) {
      setFieldErrors(errors);
      return;
    }
    setFieldErrors({});
    setConfirmCompleteOpen(true);
  };

  const handleConfirmComplete = async () => {
    if (!isNurse || !selectedEncounter || completing) return;
    const { payload, errors } = validateAndSerializeVitals(form);
    if (!payload) {
      setFieldErrors(errors);
      setConfirmCompleteOpen(false);
      return;
    }

    setConfirmCompleteOpen(false);
    setCompleting(true);
    setError(null);
    setSuccessMsg(null);

    try {
      let target = activeAssessment;
      const saveSig = JSON.stringify({
        step: "pre-complete",
        id: target?.id ?? null,
        encounter_id: selectedEncounter.encounter_id,
        payload,
      });
      if (!saveKeyRef.current || saveKeyRef.current.sig !== saveSig) {
        saveKeyRef.current = {
          sig: saveSig,
          key: createNursingIdempotencyKey("nur-pre"),
        };
      }
      if (!target) {
        target = await createNursingAssessmentApi(
          {
            encounter_id: selectedEncounter.encounter_id,
            patient_id: selectedEncounter.patient_id,
            department_id: selectedEncounter.department_id,
            ...payload,
          },
          saveKeyRef.current.key,
        );
      } else if (target.status === "draft") {
        target = await updateNursingAssessmentApi(
          target.id,
          { ...payload, expected_version: target.version },
          saveKeyRef.current.key,
        );
      }
      saveKeyRef.current = null;

      const compSig = JSON.stringify({
        id: target.id,
        version: target.version,
        handoff_note: form.handoff_note.trim(),
      });
      if (!completeKeyRef.current || completeKeyRef.current.sig !== compSig) {
        completeKeyRef.current = {
          sig: compSig,
          key: createNursingIdempotencyKey("nur-comp"),
        };
      }
      const completed = await completeNursingAssessmentApi(
        target.id,
        {
          handoff_confirmed: true,
          handoff_note: form.handoff_note.trim(),
          expected_version: target.version,
        },
        completeKeyRef.current.key,
      );
      completeKeyRef.current = null;
      setActiveAssessment(completed);
      setForm(formFromAssessment(completed));
      setSuccessMsg(
        `Completed ${completed.assessment_number} and confirmed handoff to ${
          completed.assigned_doctor_name || "assigned physician"
        }.`,
      );
      await loadData();
    } catch (err) {
      setError(extractNursingApiError(err));
    } finally {
      setCompleting(false);
    }
  };

  if (initialLoading) {
    return <LoadingState message="Loading department nursing worklist..." />;
  }

  const isCompletedReadonly = activeAssessment?.status === "completed";
  const showWorklist =
    activeTab === "Overview" ||
    activeTab === "Assigned patients" ||
    activeTab === "Care tasks";
  const showAssessmentForm =
    (activeTab === "Overview" ||
      activeTab === "Care tasks" ||
      activeTab === "Assigned patients") &&
    selectedEncounter !== null;
  const showHistory = activeTab === "Overview" || activeTab === "Handover";

  return (
    <div className="space-y-5">
      {error && (
        <ErrorState
          title="Nursing action error"
          message={error}
          onRetry={() => void loadData()}
        />
      )}

      {successMsg && (
        <Card
          role="status"
          className="flex items-center gap-2 border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-100"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="text-sm font-medium">{successMsg}</span>
        </Card>
      )}

      {activeTab === "Overview" && (
        <>
          <section
            className="v4-hero flex flex-wrap items-center justify-between gap-6 overflow-hidden rounded-3xl p-6 text-white"
            style={{ "--nc-accent": portal.accent } as CSSProperties}
          >
            <div className="max-w-2xl">
              <small className="text-xs font-semibold uppercase tracking-wider text-blue-100">
                {t.eyebrow}
              </small>
              <h2 className="mt-1 text-2xl font-bold">{t.title}</h2>
              <p className="mt-1 text-sm text-blue-50">{t.subtitle}</p>
              <div className="mt-4 flex flex-wrap gap-2">
                {onNavigateTab && (
                  <Button type="button" onClick={() => onNavigateTab("Handover")}>
                    {t.openHandover}
                  </Button>
                )}
                <Button
                  type="button"
                  variant="secondary"
                  disabled={refreshing}
                  onClick={() => void loadData()}
                >
                  <RefreshCw
                    className={`mr-1.5 h-4 w-4 ${refreshing ? "animate-spin" : ""}`}
                    aria-hidden="true"
                  />
                  {t.refresh}
                </Button>
              </div>
            </div>
            <PortalArt portal={portal} />
          </section>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="space-y-1">
            <span className="text-xs font-semibold uppercase tracking-wide text-muted">
              {t.kpiActive}
            </span>
            <p className="text-2xl font-bold text-ink">{metrics.active}</p>
          </Card>
          <Card className="space-y-1">
            <span className="text-xs font-semibold uppercase tracking-wide text-muted">
              {t.kpiPendingVitals}
            </span>
            <p className="text-2xl font-bold text-ink">{metrics.awaiting}</p>
          </Card>
          <Card className="space-y-1">
            <span className="text-xs font-semibold uppercase tracking-wide text-muted">
              {t.kpiDrafts}
            </span>
            <p className="text-2xl font-bold text-ink">{metrics.drafts}</p>
          </Card>
          <Card className="space-y-1">
            <span className="text-xs font-semibold uppercase tracking-wide text-muted">
              {t.kpiCompleted}
            </span>
            <p className="text-2xl font-bold text-ink">{metrics.completed}</p>
          </Card>
        </div>
        <Card className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-ink">Today’s nursing roster</h3>
              <p className="text-sm text-muted">13 December 2026 · Assigned nurses and duty shifts</p>
            </div>
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-200">
              Your shift: Morning · 07:00 – 15:00
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[620px] text-left text-sm">
              <thead className="border-b border-line text-xs font-semibold uppercase tracking-wide text-muted">
                <tr><th className="p-2">Nurse</th><th className="p-2">Shift</th><th className="p-2">Duty hours</th><th className="p-2">Assigned area</th></tr>
              </thead>
              <tbody>
                {NURSING_ROSTER.map((entry) => <tr key={entry.name} className={entry.onDuty ? "border-b border-line bg-teal-50/60 dark:bg-teal-950/20" : "border-b border-line"}>
                  <td className="p-2 font-medium text-ink">{entry.name}{entry.onDuty && <span className="ml-2 text-xs font-semibold text-teal-700 dark:text-teal-300">You</span>}</td>
                  <td className="p-2">{entry.shift}</td><td className="p-2">{entry.time}</td><td className="p-2">{entry.area}</td>
                </tr>)}
              </tbody>
            </table>
          </div>
        </Card>
        </>
      )}

      {showWorklist && isNurse && (
        <Card className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <ClipboardList className="h-5 w-5 text-primary" aria-hidden="true" />
              <h3 className="text-base font-semibold text-ink">{t.worklistTitle}</h3>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="w-64">
                <SearchInput
                  id="nursing-worklist-search"
                  value={searchQuery}
                  onChange={setSearchQuery}
                  placeholder={t.searchPlaceholder}
                  ariaLabel="Search nursing worklist"
                />
              </div>
              <select
                aria-label="Filter encounter status"
                value={encounterFilter}
                onChange={(e) => setEncounterFilter(e.target.value)}
                className={SELECT_CLASS}
              >
                <option value="">{t.openEncountersOpt}</option>
                <option value="draft">{t.draftEncOpt}</option>
                <option value="in_progress">{t.inConsOpt}</option>
                <option value="completed">{t.completedOpt}</option>
              </select>
              <select
                aria-label="Filter assessment status"
                value={assessmentFilter}
                onChange={(e) => setAssessmentFilter(e.target.value)}
                className={SELECT_CLASS}
              >
                <option value="">{t.allAssessOpt}</option>
                <option value="none">{t.noVitalsOpt}</option>
                <option value="draft">{t.draftAssessOpt}</option>
                <option value="completed">{t.doneAssessOpt}</option>
              </select>
            </div>
          </div>

          {worklist.length === 0 ? (
            <EmptyState
              title="No matching encounters in department worklist"
              description="Checked-in outpatient encounters for your granted clinical department will appear here."
            />
          ) : (
            <DataTable
              rowKey={(row) => row.encounter_id}
              rows={worklist}
              columns={[
                {
                  key: "patient",
                  header: t.colPatient,
                  render: (row) => (
                    <div>
                      <div className="font-semibold text-ink">{row.patient_name}</div>
                      <div className="text-xs text-muted">
                        {row.patient_uhid}
                        {row.patient_approximate_age !== null
                          ? ` • ${row.patient_approximate_age}y`
                          : ""}
                        {row.patient_sex ? ` • ${row.patient_sex}` : ""}
                      </div>
                    </div>
                  ),
                },
                {
                  key: "encounter",
                  header: t.colEncounter,
                  render: (row) => (
                    <div>
                      <div className="font-medium text-ink">{row.encounter_number}</div>
                      <div className="text-xs text-muted">
                        {row.display_token ? `Token ${row.display_token}` : "Direct Encounter"}
                        {row.counter_label ? ` (${row.counter_label})` : ""}
                      </div>
                    </div>
                  ),
                },
                {
                  key: "doctor",
                  header: t.colDoctor,
                  render: (row) => (
                    <span>{row.assigned_doctor_name || "Unassigned"}</span>
                  ),
                },
                {
                  key: "assessment",
                  header: t.colAssessment,
                  render: (row) =>
                    row.has_draft ? (
                      <StatusBadge label="Draft open" tone="warn" />
                    ) : row.has_completed ? (
                      <StatusBadge
                        label={`${row.completed_assessment_count} completed`}
                        tone="ok"
                      />
                    ) : (
                      <StatusBadge label="Awaiting vitals" tone="neutral" />
                    ),
                },
                {
                  key: "actions",
                  header: "Actions",
                  render: (row) => (
                    <Button
                      type="button"
                      variant={
                        selectedEncounter?.encounter_id === row.encounter_id
                          ? "default"
                          : "secondary"
                      }
                      onClick={() => handleSelectWorklistPatient(row)}
                    >
                      {row.has_draft
                        ? "Resume Draft"
                        : row.encounter_status === "completed"
                          ? "Inspect"
                          : "Record Vitals"}
                    </Button>
                  ),
                },
              ]}
            />
          )}
        </Card>
      )}

      {showAssessmentForm && selectedEncounter && (
        <Card className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-3">
            <div>
              <div className="flex items-center gap-2">
                <Activity className="h-5 w-5 text-primary" aria-hidden="true" />
                <h3 className="text-base font-semibold text-ink">
                  {activeAssessment
                    ? `${activeAssessment.assessment_number} — ${t.vitalsTitle}`
                    : t.vitalsTitle}
                </h3>
                {activeAssessment && (
                  <StatusBadge
                    label={
                      activeAssessment.status === "completed" ? "Completed" : "Draft"
                    }
                    tone={activeAssessment.status === "completed" ? "ok" : "warn"}
                  />
                )}
              </div>
              {isCompletedReadonly && (
                <p className="mt-1 text-xs font-medium text-emerald-700 dark:text-emerald-300">
                  {t.completedReadonly}
                </p>
              )}
            </div>
            {isNurse &&
              isCompletedReadonly &&
              selectedEncounter.encounter_status !== "completed" && (
                <Button
                  type="button"
                  variant="secondary"
                  onClick={handleStartNewSerialAssessment}
                >
                  New Serial Assessment
                </Button>
              )}
          </div>

          <section
            aria-label={t.identityBanner}
            className="rounded-xl border border-blue-200 bg-blue-50/70 p-4 dark:border-blue-900 dark:bg-blue-950/30"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-blue-800 dark:text-blue-300">
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                  <span>{t.identityBanner}</span>
                </div>
                <div className="text-sm font-semibold text-ink">
                  {selectedEncounter.patient_name} ({selectedEncounter.patient_uhid})
                </div>
                <div className="text-xs text-muted">
                  Encounter: <strong>{selectedEncounter.encounter_number}</strong> •{" "}
                  Department: <strong>{selectedEncounter.department_name}</strong> •{" "}
                  Doctor:{" "}
                  <strong>
                    {selectedEncounter.assigned_doctor_name || "Unassigned"}
                  </strong>
                  {selectedEncounter.patient_date_of_birth
                    ? ` • DOB: ${selectedEncounter.patient_date_of_birth}`
                    : selectedEncounter.patient_approximate_age !== null
                      ? ` • Approx. Age: ${selectedEncounter.patient_approximate_age}y`
                      : ""}
                </div>
              </div>
              {isNurse && !isCompletedReadonly && (
                <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-blue-300 bg-surface px-3 py-2 text-xs font-semibold text-ink dark:border-blue-800">
                  <input
                    id="nursing-identity-verified"
                    type="checkbox"
                    checked={identityVerified}
                    onChange={(e) => setIdentityVerified(e.target.checked)}
                    className="h-4 w-4 accent-primary"
                  />
                  <span>{t.identityCheckbox}</span>
                </label>
              )}
            </div>
            {fieldErrors.identity && (
              <p role="alert" className="mt-2 text-xs font-medium text-danger">
                {fieldErrors.identity}
              </p>
            )}
          </section>

          {isCompletedReadonly && activeAssessment ? (
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                <div className="rounded-lg border border-line bg-canvas p-3">
                  <div className="text-xs text-muted">Temperature</div>
                  <div className="text-sm font-semibold text-ink">
                    {formatVital(activeAssessment.temperature_c, "°C")}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-canvas p-3">
                  <div className="text-xs text-muted">Pulse</div>
                  <div className="text-sm font-semibold text-ink">
                    {formatVital(activeAssessment.pulse_bpm, "bpm")}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-canvas p-3">
                  <div className="text-xs text-muted">Respiratory Rate</div>
                  <div className="text-sm font-semibold text-ink">
                    {formatVital(activeAssessment.respiratory_rate, "/min")}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-canvas p-3">
                  <div className="text-xs text-muted">Blood Pressure</div>
                  <div className="text-sm font-semibold text-ink">
                    {activeAssessment.systolic_bp_mmhg !== null ||
                    activeAssessment.diastolic_bp_mmhg !== null
                      ? `${activeAssessment.systolic_bp_mmhg ?? "—"}/${
                          activeAssessment.diastolic_bp_mmhg ?? "—"
                        } mmHg`
                      : "—"}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-canvas p-3">
                  <div className="text-xs text-muted">SpO2</div>
                  <div className="text-sm font-semibold text-ink">
                    {formatVital(activeAssessment.spo2_percent, "%")}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-canvas p-3">
                  <div className="text-xs text-muted">Weight</div>
                  <div className="text-sm font-semibold text-ink">
                    {formatVital(activeAssessment.weight_kg, "kg")}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-canvas p-3">
                  <div className="text-xs text-muted">Height</div>
                  <div className="text-sm font-semibold text-ink">
                    {formatVital(activeAssessment.height_cm, "cm")}
                  </div>
                </div>
                <div className="rounded-lg border border-line bg-canvas p-3">
                  <div className="text-xs text-muted">Pain Score (0–10)</div>
                  <div className="text-sm font-semibold text-ink">
                    {activeAssessment.pain_score !== null
                      ? `${activeAssessment.pain_score} / 10`
                      : "—"}
                  </div>
                </div>
              </div>

              <div className="space-y-2 rounded-lg border border-line bg-canvas p-3 text-sm">
                <div>
                  <span className="font-semibold text-ink">Observations: </span>
                  <span className="text-ink">
                    {activeAssessment.observations || "None noted"}
                  </span>
                </div>
                {activeAssessment.escalation_flag && (
                  <div className="flex items-start gap-2 rounded-md border border-amber-300 bg-amber-50 p-2 text-amber-900 dark:border-amber-700 dark:bg-amber-950/50 dark:text-amber-100">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>
                      <strong>Clinical escalation flagged:</strong>{" "}
                      {activeAssessment.escalation_note || "Nurse requested review."}
                    </span>
                  </div>
                )}
                <div>
                  <span className="font-semibold text-ink">Doctor Handoff: </span>
                  <span className="text-ink">
                    {activeAssessment.handoff_note || "Confirmed for clinician review."}
                  </span>
                </div>
                <div className="text-xs text-muted">
                  Recorded by {activeAssessment.recorded_by_name} • Completed by{" "}
                  {activeAssessment.completed_by_name || activeAssessment.recorded_by_name}
                  {activeAssessment.completed_at
                    ? ` at ${new Date(activeAssessment.completed_at).toLocaleString()}`
                    : ""}
                </div>
              </div>
            </div>
          ) : isNurse && selectedEncounter.encounter_status !== "completed" ? (
            <form onSubmit={(e) => void handleSaveDraft(e)} className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <FormField
                  id="nur-temp"
                  label="Temperature (°C)"
                  error={fieldErrors.temperature_c}
                >
                  <input
                    id="nur-temp"
                    type="text"
                    inputMode="decimal"
                    placeholder="e.g. 37.1"
                    value={form.temperature_c}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, temperature_c: e.target.value }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>

                <FormField
                  id="nur-pulse"
                  label="Pulse (beats/min)"
                  error={fieldErrors.pulse_bpm}
                >
                  <input
                    id="nur-pulse"
                    type="text"
                    inputMode="numeric"
                    placeholder="e.g. 78"
                    value={form.pulse_bpm}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, pulse_bpm: e.target.value }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>

                <FormField
                  id="nur-rr"
                  label="Respiratory Rate (breaths/min)"
                  error={fieldErrors.respiratory_rate}
                >
                  <input
                    id="nur-rr"
                    type="text"
                    inputMode="numeric"
                    placeholder="e.g. 16"
                    value={form.respiratory_rate}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        respiratory_rate: e.target.value,
                      }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>

                <FormField
                  id="nur-sys-bp"
                  label="Systolic BP (mmHg)"
                  error={fieldErrors.systolic_bp_mmhg}
                >
                  <input
                    id="nur-sys-bp"
                    type="text"
                    inputMode="numeric"
                    placeholder="e.g. 120"
                    value={form.systolic_bp_mmhg}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        systolic_bp_mmhg: e.target.value,
                      }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>

                <FormField
                  id="nur-dia-bp"
                  label="Diastolic BP (mmHg)"
                  error={fieldErrors.diastolic_bp_mmhg}
                >
                  <input
                    id="nur-dia-bp"
                    type="text"
                    inputMode="numeric"
                    placeholder="e.g. 80"
                    value={form.diastolic_bp_mmhg}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        diastolic_bp_mmhg: e.target.value,
                      }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>

                <FormField
                  id="nur-spo2"
                  label="SpO2 (%)"
                  error={fieldErrors.spo2_percent}
                >
                  <input
                    id="nur-spo2"
                    type="text"
                    inputMode="decimal"
                    placeholder="e.g. 98.5"
                    value={form.spo2_percent}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, spo2_percent: e.target.value }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>

                <FormField
                  id="nur-weight"
                  label="Weight (kg)"
                  error={fieldErrors.weight_kg}
                >
                  <input
                    id="nur-weight"
                    type="text"
                    inputMode="decimal"
                    placeholder="e.g. 66.5"
                    value={form.weight_kg}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, weight_kg: e.target.value }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>

                <FormField
                  id="nur-height"
                  label="Height (cm)"
                  error={fieldErrors.height_cm}
                >
                  <input
                    id="nur-height"
                    type="text"
                    inputMode="decimal"
                    placeholder="e.g. 170"
                    value={form.height_cm}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, height_cm: e.target.value }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>

                <FormField
                  id="nur-pain"
                  label="Pain Score (0–10)"
                  help="Leave blank if not assessed; enter 0 only when assessed as no pain."
                  error={fieldErrors.pain_score}
                >
                  <input
                    id="nur-pain"
                    type="text"
                    inputMode="numeric"
                    placeholder="0 to 10 (optional)"
                    value={form.pain_score}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, pain_score: e.target.value }))
                    }
                    className={INPUT_CLASS}
                  />
                </FormField>
              </div>

              <FormField
                id="nur-observations"
                label="Nursing Observations"
                error={fieldErrors.observations}
              >
                <textarea
                  id="nur-observations"
                  rows={3}
                  maxLength={2000}
                  value={form.observations}
                  onChange={(e) =>
                    setForm((prev) => ({ ...prev, observations: e.target.value }))
                  }
                  placeholder="Presenting complaints, nurse observations, and triage context"
                  className={INPUT_CLASS}
                />
              </FormField>

              <div className="space-y-3 rounded-lg border border-line bg-canvas p-3">
                <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-ink">
                  <input
                    id="nur-escalation-flag"
                    type="checkbox"
                    checked={form.escalation_flag}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        escalation_flag: e.target.checked,
                      }))
                    }
                    className="h-4 w-4 accent-primary"
                  />
                  <span>Flag for clinician review (nurse-entered escalation)</span>
                </label>
                {form.escalation_flag && (
                  <FormField
                    id="nur-escalation-note"
                    label="Escalation Note"
                    error={fieldErrors.escalation_note}
                  >
                    <input
                      id="nur-escalation-note"
                      type="text"
                      maxLength={500}
                      value={form.escalation_note}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          escalation_note: e.target.value,
                        }))
                      }
                      placeholder="Concise reason for physician attention"
                      className={INPUT_CLASS}
                    />
                  </FormField>
                )}
              </div>

              <FormField
                id="nur-handoff-note"
                label="Doctor Handoff Note (Optional)"
                error={fieldErrors.handoff_note}
              >
                <input
                  id="nur-handoff-note"
                  type="text"
                  maxLength={1000}
                  value={form.handoff_note}
                  onChange={(e) =>
                    setForm((prev) => ({ ...prev, handoff_note: e.target.value }))
                  }
                  placeholder="Summary note visible to the assigned doctor on handoff"
                  className={INPUT_CLASS}
                />
              </FormField>

              <div className="flex flex-wrap items-center gap-3">
                <Button type="submit" disabled={saving || completing}>
                  {saving
                    ? t.saving
                    : activeAssessment
                      ? t.updateDraft
                      : t.saveDraft}
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  disabled={saving || completing}
                  onClick={handleRequestComplete}
                >
                  {completing ? t.completing : t.completeHandoff}
                </Button>
              </div>
            </form>
          ) : (
            <EmptyState
              title="Encounter closed or read-only access"
              description="Routine nursing assessments cannot be added or modified on completed encounters or without R-04 Nurse scope."
            />
          )}
        </Card>
      )}

      {showHistory && (
        <Card className="space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-ink">{t.handoffHistory}</h3>
            <span className="text-xs text-muted">
              {assessments.length} record(s)
            </span>
          </div>
          {assessments.length === 0 ? (
            <EmptyState
              title="No nursing assessments recorded yet"
              description="Select a checked-in encounter from the worklist to record outpatient vitals and confirm doctor handoff."
            />
          ) : (
            <DataTable
              rowKey={(item) => item.id}
              rows={assessments}
              columns={[
                {
                  key: "number",
                  header: "Assessment #",
                  render: (item) => (
                    <div>
                      <div className="font-semibold text-ink">
                        {item.assessment_number}
                      </div>
                      <div className="text-xs text-muted">
                        {item.encounter_number}
                      </div>
                    </div>
                  ),
                },
                {
                  key: "patient",
                  header: "Patient",
                  render: (item) => (
                    <div>
                      <div className="font-medium text-ink">{item.patient_name}</div>
                      <div className="text-xs text-muted">{item.patient_uhid}</div>
                    </div>
                  ),
                },
                {
                  key: "vitals",
                  header: "Vitals Snapshot",
                  render: (item) => (
                    <div className="text-xs text-ink">
                      T {formatVital(item.temperature_c, "°C")} • P{" "}
                      {formatVital(item.pulse_bpm, "bpm")} • BP{" "}
                      {item.systolic_bp_mmhg !== null ||
                      item.diastolic_bp_mmhg !== null
                        ? `${item.systolic_bp_mmhg ?? "—"}/${
                            item.diastolic_bp_mmhg ?? "—"
                          }`
                        : "—"}{" "}
                      • SpO2 {formatVital(item.spo2_percent, "%")}
                    </div>
                  ),
                },
                {
                  key: "status",
                  header: "Status",
                  render: (item) => (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <StatusBadge
                        label={item.status === "completed" ? "Completed" : "Draft"}
                        tone={item.status === "completed" ? "ok" : "warn"}
                      />
                      {item.escalation_flag && (
                        <StatusBadge label="Escalated" tone="error" />
                      )}
                    </div>
                  ),
                },
                {
                  key: "open",
                  header: "View",
                  render: (item) => (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => handleSelectAssessment(item)}
                    >
                      {item.status === "completed" || !isNurse ? "View" : "Edit Draft"}
                    </Button>
                  ),
                },
              ]}
            />
          )}
        </Card>
      )}

      <ConfirmDialog
        open={confirmCompleteOpen}
        title="Confirm Nursing Assessment & Doctor Handoff"
        message={`Complete nursing assessment for ${
          selectedEncounter?.patient_name ?? "patient"
        } (${
          selectedEncounter?.encounter_number ?? ""
        }) and release it as an immutable read-only record for ${
          selectedEncounter?.assigned_doctor_name || "the assigned doctor"
        }?`}
        confirmLabel="Confirm & Complete"
        onConfirm={() => void handleConfirmComplete()}
        onCancel={() => setConfirmCompleteOpen(false)}
      />
    </div>
  );
}
