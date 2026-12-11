import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, FilePlus2, FileText, History, ShieldAlert, Stethoscope } from "lucide-react";

import { FormField } from "@/components/shared/FormControls";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { OpdEncounterItem } from "@/features/opd/types";
import type { PreferredLanguage } from "@/features/patients/types";
import type { ApiErrorEnvelope } from "@/lib/api/client";

import {
  amendClinicalNoteApi,
  createEncounterDiagnosisApi,
  createEncounterNoteApi,
  createPatientAllergyApi,
  finalizeClinicalNoteApi,
  listEncounterDiagnosesApi,
  listEncounterNotesApi,
  listPatientAllergiesApi,
} from "./api";
import type {
  AllergyStatus,
  ClinicalDiagnosisItem,
  ClinicalNoteItem,
  DiagnosisStatus,
  DiagnosisType,
  NoteStatus,
  PatientAllergyItem,
} from "./types";

const LABELS = {
  en: {
    heading: "Clinical EMR Documentation",
    subtitle:
      "Assigned-doctor allergy alerts, diagnoses, structured consultation notes, and immutable version amendments.",
    badge: "FR-EMR • Assigned Doctor",
    loading: "Loading encounter allergies, diagnoses, and clinical notes...",
    pendingMount:
      "EMR clinical endpoint (/api/v1/emr/) is currently unreachable; clinical writes require an active EMR API response.",
    activeAllergiesHeading: "Active Allergy Alert",
    noAllergies: "No allergies recorded for this patient yet.",
    addAllergyHeading: "Record Patient Allergy",
    substanceLabel: "Allergen / Substance",
    reactionLabel: "Clinical Reaction",
    severityLabel: "Severity",
    allergyStatusLabel: "Allergy Status",
    saveAllergy: "Record allergy",
    diagnosesHeading: "Encounter Diagnoses",
    noDiagnoses: "No diagnoses recorded for this encounter yet.",
    addDiagnosisHeading: "Add Clinical Diagnosis",
    codeSystemLabel: "Code System",
    diagnosisCodeLabel: "Diagnosis Code",
    diagnosisTextLabel: "Diagnosis Description",
    diagnosisTypeLabel: "Diagnosis Type",
    diagnosisStatusLabel: "Diagnosis Status",
    primaryDiagnosisLabel: "Primary diagnosis",
    saveDiagnosis: "Add diagnosis",
    notesHeading: "Structured Clinical Notes & Versions",
    noNotes: "No clinical notes recorded for this encounter yet.",
    addNoteHeading: "Create Clinical Note",
    noteTypeLabel: "Note Type",
    noteStatusLabel: "Initial Status",
    subjectiveLabel: "Subjective / History",
    objectiveLabel: "Objective / Examination",
    assessmentLabel: "Assessment",
    planLabel: "Plan",
    saveNote: "Save clinical note",
    encounterLockedNotice:
      "This encounter is closed; new diagnoses and new notes are locked. You may still append a reasoned amendment to finalized clinical notes.",
    amendButton: "Append amendment",
    finalizeNoteButton: "Finalize draft note",
    finalizingNoteButton: "Finalizing...",
    draftFinalizesHint: "Draft — finalizes automatically when consultation is completed.",
    amendHeading: "Controlled Clinical Note Amendment",
    amendmentReasonLabel: "Amendment Reason (Mandatory)",
    submitAmendment: "Submit amendment",
    cancelAmendment: "Cancel",
    versionHistoryLabel: "Immutable Version History",
  },
  te: {
    heading: "క్లినికల్ EMR డాక్యుమెంటేషన్",
    subtitle:
      "కేటాయించిన వైద్యుడికి మాత్రమే అలర్జీ హెచ్చరికలు, రోగ నిర్ధారణలు, క్లినికల్ నోట్స్ మరియు సవరణ చరిత్ర.",
    badge: "FR-EMR • కేటాయించిన వైద్యుడు",
    loading: "అలర్జీలు, రోగ నిర్ధారణలు మరియు క్లినికల్ నోట్స్ లోడ్ అవుతున్నాయి...",
    pendingMount:
      "EMR ఎండ్‌పాయింట్ (/api/v1/emr/) ప్రస్తుతం అందుబాటులో లేదు.",
    activeAllergiesHeading: "క్రియాశీల అలర్జీ హెచ్చరిక",
    noAllergies: "ఈ రోగికి ఇంకా అలర్జీలు నమోదు కాలేదు.",
    addAllergyHeading: "రోగి అలర్జీని నమోదు చేయండి",
    substanceLabel: "అలర్జీ పదార్థం",
    reactionLabel: "ప్రతిచర్య",
    severityLabel: "తీవ్రత",
    allergyStatusLabel: "అలర్జీ స్థితి",
    saveAllergy: "అలర్జీ సేవ్ చేయండి",
    diagnosesHeading: "ఎన్కౌంటర్ రోగ నిర్ధారణలు",
    noDiagnoses: "ఈ ఎన్కౌంటర్ కోసం ఇంకా రోగ నిర్ధారణలు నమోదు కాలేదు.",
    addDiagnosisHeading: "రోగ నిర్ధారణను జోడించండి",
    codeSystemLabel: "కోడ్ సిస్టమ్",
    diagnosisCodeLabel: "రోగ నిర్ధారణ కోడ్",
    diagnosisTextLabel: "రోగ నిర్ధారణ వివరణ",
    diagnosisTypeLabel: "నిర్ధారణ రకం",
    diagnosisStatusLabel: "నిర్ధారణ స్థితి",
    primaryDiagnosisLabel: "ప్రధాన రోగ నిర్ధారణ",
    saveDiagnosis: "నిర్ధారణ సేవ్ చేయండి",
    notesHeading: "స్ట్రక్చర్డ్ క్లినికల్ నోట్స్ & వెర్షన్లు",
    noNotes: "ఈ ఎన్కౌంటర్ కోసం ఇంకా క్లినికల్ నోట్స్ నమోదు కాలేదు.",
    addNoteHeading: "క్లినికల్ నోట్ రూపొందించండి",
    noteTypeLabel: "నోట్ రకం",
    noteStatusLabel: "ప్రారంభ స్థితి",
    subjectiveLabel: "రోగి లక్షణాలు",
    objectiveLabel: "వైద్య పరీక్ష",
    assessmentLabel: "అంచనా",
    planLabel: "చికిత్స ప్రణాళిక",
    saveNote: "నోట్ సేవ్ చేయండి",
    encounterLockedNotice:
      "ఈ ఎన్కౌంటర్ పూర్తయింది; కొత్త నిర్ధారణలు మరియు కొత్త నోట్లు నిరోధించబడ్డాయి. ఖరారు చేసిన నోట్లపై కారణంతో సవరణ జోడించవచ్చు.",
    amendButton: "సవరణ జోడించండి",
    finalizeNoteButton: "డ్రాఫ్ట్ నోట్ ఖరారు చేయి",
    finalizingNoteButton: "ఖరారు చేస్తోంది...",
    draftFinalizesHint: "డ్రాఫ్ట్ — సంప్రదింపు పూర్తయినప్పుడు ఆటోమేటిక్‌గా ఖరారు అవుతుంది.",
    amendHeading: "నియంత్రిత క్లినికల్ నోట్ సవరణ",
    amendmentReasonLabel: "సవరణ కారణం (తప్పనిసరి)",
    submitAmendment: "సవరణ సమర్పించండి",
    cancelAmendment: "రద్దు చేయండి",
    versionHistoryLabel: "మార్పులేని వెర్షన్ చరిత్ర",
  },
};

function isApiError(err: unknown): err is ApiErrorEnvelope {
  return Boolean(err && typeof err === "object" && "error" in err);
}

function extractApiMessage(err: unknown, fallback: string): string {
  if (isApiError(err)) {
    const fieldErrors = err.error?.field_errors;
    if (fieldErrors) {
      const firstKey = Object.keys(fieldErrors)[0];
      if (firstKey && fieldErrors[firstKey]?.length) {
        return `${firstKey}: ${fieldErrors[firstKey][0]}`;
      }
    }
    return err.error?.message || fallback;
  }
  return fallback;
}

function noteStatusTone(status: NoteStatus): "ok" | "warn" | "neutral" {
  if (status === "final") return "ok";
  if (status === "amended") return "warn";
  return "neutral";
}

function stringValue(record: Record<string, unknown> | null | undefined, key: string): string {
  const val = record?.[key];
  return typeof val === "string" ? val : "";
}

export function EmrClinicalPanel({
  encounter,
  refreshTrigger = 0,
  onClinicalUpdated,
  language = "en",
}: {
  encounter: OpdEncounterItem;
  refreshTrigger?: number;
  onClinicalUpdated?: () => void;
  language?: PreferredLanguage;
}) {
  const t = LABELS[language];
  const isEncounterClosed = encounter.status === "completed";

  const [allergies, setAllergies] = useState<PatientAllergyItem[]>([]);
  const [diagnoses, setDiagnoses] = useState<ClinicalDiagnosisItem[]>([]);
  const [notes, setNotes] = useState<ClinicalNoteItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [unmountedNotice, setUnmountedNotice] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<{
    tone: "ok" | "err";
    text: string;
  } | null>(null);

  // Allergy form state
  const [substance, setSubstance] = useState("");
  const [reaction, setReaction] = useState("");
  const [severity, setSeverity] = useState("moderate");
  const [allergyStatus, setAllergyStatus] = useState<AllergyStatus>("active");
  const [savingAllergy, setSavingAllergy] = useState(false);

  // Diagnosis form state
  const [codeSystem, setCodeSystem] = useState("ICD-10");
  const [diagnosisCode, setDiagnosisCode] = useState("");
  const [diagnosisText, setDiagnosisText] = useState("");
  const [diagnosisType, setDiagnosisType] = useState<DiagnosisType>("provisional");
  const [diagnosisStatus, setDiagnosisStatus] = useState<DiagnosisStatus>("active");
  const [isPrimary, setIsPrimary] = useState(false);
  const [savingDiagnosis, setSavingDiagnosis] = useState(false);

  // Note creation form state
  const [noteType, setNoteType] = useState<"consultation" | "progress" | "discharge">(
    "consultation",
  );
  const [noteStatus, setNoteStatus] = useState<"draft" | "final">("final");
  const [subjective, setSubjective] = useState("");
  const [objective, setObjective] = useState("");
  const [assessment, setAssessment] = useState("");
  const [plan, setPlan] = useState("");
  const [savingNote, setSavingNote] = useState(false);

  // Controlled amendment state
  const [amendingNoteId, setAmendingNoteId] = useState<string | null>(null);
  const [amendingExpectedVersion, setAmendingExpectedVersion] = useState<number>(1);
  const [amendSubjective, setAmendSubjective] = useState("");
  const [amendAssessment, setAmendAssessment] = useState("");
  const [amendPlan, setAmendPlan] = useState("");
  const [amendmentReason, setAmendmentReason] = useState("");
  const [savingAmendment, setSavingAmendment] = useState(false);
  const [finalizingNoteId, setFinalizingNoteId] = useState<string | null>(null);

  const loadClinicalRecords = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    setUnmountedNotice(false);
    try {
      const [allergyRes, diagRes, noteRes] = await Promise.all([
        listPatientAllergiesApi(encounter.patient_id, { page_size: 50 }),
        listEncounterDiagnosesApi(encounter.id, { page_size: 50 }),
        listEncounterNotesApi(encounter.id, { page_size: 50 }),
      ]);
      setAllergies(allergyRes.items);
      setDiagnoses(diagRes.items);
      setNotes(noteRes.items);
    } catch (err) {
      if (isApiError(err) && err.error?.code === "NOT_FOUND") {
        setUnmountedNotice(true);
        setAllergies([]);
        setDiagnoses([]);
        setNotes([]);
      } else {
        setLoadError(extractApiMessage(err, "Unable to load EMR clinical records."));
      }
    } finally {
      setLoading(false);
    }
  }, [encounter.id, encounter.patient_id]);

  useEffect(() => {
    void loadClinicalRecords();
  }, [loadClinicalRecords, refreshTrigger]);

  async function handleSaveAllergy(e: FormEvent) {
    e.preventDefault();
    if (!substance.trim()) {
      setActionMessage({ tone: "err", text: "Allergy substance is required." });
      return;
    }
    setSavingAllergy(true);
    setActionMessage(null);
    try {
      const res = await createPatientAllergyApi(encounter.patient_id, {
        encounter_id: encounter.id,
        substance: substance.trim(),
        reaction: reaction.trim() || null,
        severity: severity.trim() || null,
        status: allergyStatus,
      });
      setSubstance("");
      setReaction("");
      setActionMessage({
        tone: "ok",
        text: `Recorded allergy: ${res.data.substance} (${res.data.status}).`,
      });
      await loadClinicalRecords();
      onClinicalUpdated?.();
    } catch (err) {
      setActionMessage({
        tone: "err",
        text: extractApiMessage(err, "Failed to record patient allergy."),
      });
    } finally {
      setSavingAllergy(false);
    }
  }

  async function handleSaveDiagnosis(e: FormEvent) {
    e.preventDefault();
    if (!diagnosisText.trim()) {
      setActionMessage({ tone: "err", text: "Diagnosis description is required." });
      return;
    }
    setSavingDiagnosis(true);
    setActionMessage(null);
    try {
      const res = await createEncounterDiagnosisApi(encounter.id, {
        code_system: codeSystem.trim() || null,
        diagnosis_code: diagnosisCode.trim() || null,
        diagnosis_text: diagnosisText.trim(),
        diagnosis_type: diagnosisType,
        is_primary: isPrimary,
        status: diagnosisStatus,
      });
      setDiagnosisCode("");
      setDiagnosisText("");
      setIsPrimary(false);
      setActionMessage({
        tone: "ok",
        text: `Recorded diagnosis: ${res.data.diagnosis_text}.`,
      });
      await loadClinicalRecords();
      onClinicalUpdated?.();
    } catch (err) {
      setActionMessage({
        tone: "err",
        text: extractApiMessage(err, "Failed to record clinical diagnosis."),
      });
    } finally {
      setSavingDiagnosis(false);
    }
  }

  async function handleSaveNote(e: FormEvent) {
    e.preventDefault();
    const content: Record<string, string> = {};
    if (subjective.trim()) content.subjective = subjective.trim();
    if (objective.trim()) content.objective = objective.trim();
    if (assessment.trim()) content.assessment = assessment.trim();
    if (plan.trim()) content.plan = plan.trim();

    if (Object.keys(content).length === 0) {
      setActionMessage({
        tone: "err",
        text: "Provide at least one structured section (Subjective, Objective, Assessment, or Plan).",
      });
      return;
    }
    setSavingNote(true);
    setActionMessage(null);
    try {
      const res = await createEncounterNoteApi(encounter.id, {
        note_type: noteType,
        note_status: noteStatus,
        content,
      });
      setSubjective("");
      setObjective("");
      setAssessment("");
      setPlan("");
      setActionMessage({
        tone: "ok",
        text: `Saved clinical note v${res.data.current_version} (${res.data.note_status}).`,
      });
      await loadClinicalRecords();
      onClinicalUpdated?.();
    } catch (err) {
      setActionMessage({
        tone: "err",
        text: extractApiMessage(err, "Failed to save clinical note."),
      });
    } finally {
      setSavingNote(false);
    }
  }

  function openAmendForm(note: ClinicalNoteItem) {
    setAmendingNoteId(note.id);
    setAmendingExpectedVersion(note.version);
    setAmendSubjective(stringValue(note.latest_content, "subjective"));
    setAmendAssessment(stringValue(note.latest_content, "assessment"));
    setAmendPlan(stringValue(note.latest_content, "plan"));
    setAmendmentReason("");
    setActionMessage(null);
  }

  async function handleSubmitAmendment(e: FormEvent) {
    e.preventDefault();
    if (!amendingNoteId) return;
    if (!amendmentReason.trim()) {
      setActionMessage({
        tone: "err",
        text: "A clinical amendment reason is mandatory.",
      });
      return;
    }
    const content: Record<string, string> = {};
    if (amendSubjective.trim()) content.subjective = amendSubjective.trim();
    if (amendAssessment.trim()) content.assessment = amendAssessment.trim();
    if (amendPlan.trim()) content.plan = amendPlan.trim();
    if (Object.keys(content).length === 0) {
      setActionMessage({
        tone: "err",
        text: "Amended clinical note content cannot be empty.",
      });
      return;
    }
    setSavingAmendment(true);
    setActionMessage(null);
    try {
      const res = await amendClinicalNoteApi(amendingNoteId, {
        content,
        amendment_reason: amendmentReason.trim(),
        expected_version: amendingExpectedVersion,
      });
      setAmendingNoteId(null);
      setAmendmentReason("");
      setActionMessage({
        tone: "ok",
        text: `Appended amendment v${res.data.current_version} cleanly while preserving immutable history.`,
      });
      await loadClinicalRecords();
      onClinicalUpdated?.();
    } catch (err) {
      setActionMessage({
        tone: "err",
        text: extractApiMessage(err, "Failed to append clinical amendment."),
      });
    } finally {
      setSavingAmendment(false);
    }
  }

  async function handleFinalizeDraftNote(note: ClinicalNoteItem) {
    setFinalizingNoteId(note.id);
    setActionMessage(null);
    try {
      const res = await finalizeClinicalNoteApi(note.id, note.version);
      setActionMessage({
        tone: "ok",
        text: `Finalized clinical note v${res.data.current_version} cleanly.`,
      });
      await loadClinicalRecords();
      onClinicalUpdated?.();
    } catch (err) {
      setActionMessage({
        tone: "err",
        text: extractApiMessage(err, "Failed to finalize draft clinical note."),
      });
    } finally {
      setFinalizingNoteId(null);
    }
  }

  const activeAllergies = allergies.filter((a) => a.status === "active");

  return (
    <Card className="space-y-4" aria-label={t.heading}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Stethoscope className="h-4 w-4 text-primary" aria-hidden="true" />
          <h4 className="text-base font-semibold text-ink">{t.heading}</h4>
        </div>
        <StatusBadge label={t.badge} tone="neutral" />
      </div>
      <p className="text-xs text-muted">{t.subtitle}</p>

      {unmountedNotice ? (
        <div
          role="status"
          className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-ink"
        >
          {t.pendingMount}
        </div>
      ) : null}

      {actionMessage ? (
        <div
          role={actionMessage.tone === "err" ? "alert" : "status"}
          className={
            actionMessage.tone === "err"
              ? "rounded-lg border border-danger/40 bg-danger/10 px-3 py-2 text-xs font-medium text-danger"
              : "rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs font-medium text-ink"
          }
        >
          {actionMessage.text}
        </div>
      ) : null}

      {loading ? (
        <LoadingState message={t.loading} />
      ) : loadError ? (
        <ErrorState message={loadError} onRetry={() => void loadClinicalRecords()} />
      ) : (
        <div className="space-y-5">
          {/* Active Allergies Safety Banner */}
          <div className="space-y-3 rounded-lg border border-line bg-canvas p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldAlert
                  className={activeAllergies.length > 0 ? "h-4 w-4 text-danger" : "h-4 w-4 text-primary"}
                  aria-hidden="true"
                />
                <h5 className="text-sm font-semibold text-ink">{t.activeAllergiesHeading}</h5>
              </div>
              <StatusBadge
                label={
                  activeAllergies.length > 0
                    ? `${activeAllergies.length} active`
                    : "No active allergies"
                }
                tone={activeAllergies.length > 0 ? "error" : "ok"}
              />
            </div>

            {allergies.length === 0 ? (
              <p className="text-xs text-muted">{t.noAllergies}</p>
            ) : (
              <ul className="space-y-2">
                {allergies.map((alg) => (
                  <li
                    key={alg.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-surface px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-semibold text-ink">{alg.substance}</span>
                      {alg.reaction ? (
                        <span className="ml-2 text-muted">— {alg.reaction}</span>
                      ) : null}
                      {alg.severity ? (
                        <span className="ml-2 text-muted">({alg.severity})</span>
                      ) : null}
                    </div>
                    <StatusBadge
                      label={alg.status}
                      tone={alg.status === "active" ? "error" : "neutral"}
                    />
                  </li>
                ))}
              </ul>
            )}

            <form
              onSubmit={(e) => void handleSaveAllergy(e)}
              className="grid gap-3 border-t border-line pt-3 sm:grid-cols-4"
              aria-label={t.addAllergyHeading}
            >
              <FormField id="emr-allergy-substance" label={t.substanceLabel} required>
                <input
                  id="emr-allergy-substance"
                  type="text"
                  value={substance}
                  onChange={(e) => setSubstance(e.target.value)}
                  placeholder="e.g. Penicillin"
                  className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                />
              </FormField>
              <FormField id="emr-allergy-reaction" label={t.reactionLabel}>
                <input
                  id="emr-allergy-reaction"
                  type="text"
                  value={reaction}
                  onChange={(e) => setReaction(e.target.value)}
                  placeholder="e.g. Urticaria"
                  className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                />
              </FormField>
              <FormField id="emr-allergy-severity" label={t.severityLabel}>
                <select
                  id="emr-allergy-severity"
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value)}
                  className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                >
                  <option value="mild">mild</option>
                  <option value="moderate">moderate</option>
                  <option value="high">high</option>
                  <option value="life_threatening">life_threatening</option>
                </select>
              </FormField>
              <div className="flex items-end gap-2">
                <div className="flex-1">
                  <FormField id="emr-allergy-status" label={t.allergyStatusLabel}>
                    <select
                      id="emr-allergy-status"
                      value={allergyStatus}
                      onChange={(e) => setAllergyStatus(e.target.value as AllergyStatus)}
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    >
                      <option value="active">active</option>
                      <option value="unverified">unverified</option>
                      <option value="inactive">inactive</option>
                    </select>
                  </FormField>
                </div>
                <Button type="submit" variant="secondary" disabled={savingAllergy}>
                  {t.saveAllergy}
                </Button>
              </div>
            </form>
          </div>

          {isEncounterClosed ? (
            <div className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-ink">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
              <span>{t.encounterLockedNotice}</span>
            </div>
          ) : null}

          {/* Encounter Diagnoses */}
          <div className="space-y-3 rounded-lg border border-line bg-canvas p-3">
            <h5 className="text-sm font-semibold text-ink">{t.diagnosesHeading}</h5>
            {diagnoses.length === 0 ? (
              <EmptyState title={t.noDiagnoses} description="" />
            ) : (
              <ul className="space-y-2">
                {diagnoses.map((dx) => (
                  <li
                    key={dx.id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-surface px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-semibold text-ink">{dx.diagnosis_text}</span>
                      {dx.diagnosis_code ? (
                        <span className="ml-2 font-mono text-muted">
                          [{dx.code_system || "CODE"} {dx.diagnosis_code}]
                        </span>
                      ) : null}
                      {dx.is_primary ? (
                        <span className="ml-2 rounded bg-primary/15 px-1.5 py-0.5 font-semibold text-primary">
                          Primary
                        </span>
                      ) : null}
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge label={dx.diagnosis_type} tone="neutral" />
                      <StatusBadge
                        label={dx.status}
                        tone={dx.status === "active" ? "ok" : "neutral"}
                      />
                    </div>
                  </li>
                ))}
              </ul>
            )}

            {!isEncounterClosed ? (
              <form
                onSubmit={(e) => void handleSaveDiagnosis(e)}
                className="grid gap-3 border-t border-line pt-3 sm:grid-cols-3"
                aria-label={t.addDiagnosisHeading}
              >
                <FormField id="emr-dx-text" label={t.diagnosisTextLabel} required>
                  <input
                    id="emr-dx-text"
                    type="text"
                    value={diagnosisText}
                    onChange={(e) => setDiagnosisText(e.target.value)}
                    placeholder="e.g. Acute viral pharyngitis"
                    className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                  />
                </FormField>
                <div className="grid grid-cols-2 gap-2">
                  <FormField id="emr-dx-system" label={t.codeSystemLabel}>
                    <input
                      id="emr-dx-system"
                      type="text"
                      value={codeSystem}
                      onChange={(e) => setCodeSystem(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                  <FormField id="emr-dx-code" label={t.diagnosisCodeLabel}>
                    <input
                      id="emr-dx-code"
                      type="text"
                      value={diagnosisCode}
                      onChange={(e) => setDiagnosisCode(e.target.value)}
                      placeholder="J02.9"
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                </div>
                <div className="flex flex-wrap items-end gap-2">
                  <div className="flex-1">
                    <FormField id="emr-dx-type" label={t.diagnosisTypeLabel}>
                      <select
                        id="emr-dx-type"
                        value={diagnosisType}
                        onChange={(e) => setDiagnosisType(e.target.value as DiagnosisType)}
                        className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                      >
                        <option value="provisional">provisional</option>
                        <option value="final">final</option>
                      </select>
                    </FormField>
                  </div>
                  <div className="flex-1">
                    <FormField id="emr-dx-status" label={t.diagnosisStatusLabel}>
                      <select
                        id="emr-dx-status"
                        value={diagnosisStatus}
                        onChange={(e) => setDiagnosisStatus(e.target.value as DiagnosisStatus)}
                        className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                      >
                        <option value="active">active</option>
                        <option value="resolved">resolved</option>
                        <option value="cancelled">cancelled</option>
                      </select>
                    </FormField>
                  </div>
                  <label className="flex items-center gap-1.5 pb-1.5 text-xs font-medium text-ink">
                    <input
                      type="checkbox"
                      checked={isPrimary}
                      onChange={(e) => setIsPrimary(e.target.checked)}
                    />
                    {t.primaryDiagnosisLabel}
                  </label>
                  <Button type="submit" variant="secondary" disabled={savingDiagnosis}>
                    {t.saveDiagnosis}
                  </Button>
                </div>
              </form>
            ) : null}
          </div>

          {/* Clinical Notes & Immutable Version History */}
          <div className="space-y-3 rounded-lg border border-line bg-canvas p-3">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-primary" aria-hidden="true" />
              <h5 className="text-sm font-semibold text-ink">{t.notesHeading}</h5>
            </div>

            {notes.length === 0 ? (
              <p className="text-xs text-muted">{t.noNotes}</p>
            ) : (
              <div className="space-y-3">
                {notes.map((note) => {
                  const canAmend =
                    note.note_status === "final" || note.note_status === "amended";
                  return (
                    <div
                      key={note.id}
                      className="space-y-2 rounded-lg border border-line bg-surface p-3 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold uppercase text-ink">
                            {note.note_type}
                          </span>
                          <StatusBadge
                            label={`${note.note_status} • v${note.current_version}`}
                            tone={noteStatusTone(note.note_status)}
                          />
                          <span className="text-muted">by {note.created_by_name}</span>
                        </div>
                        {canAmend ? (
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => openAmendForm(note)}
                          >
                            <FilePlus2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                            {t.amendButton}
                          </Button>
                        ) : note.note_status === "draft" ? (
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-[11px] text-amber-800">{t.draftFinalizesHint}</span>
                            {!isEncounterClosed ? (
                              <Button
                                type="button"
                                variant="secondary"
                                disabled={finalizingNoteId === note.id}
                                onClick={() => void handleFinalizeDraftNote(note)}
                              >
                                {finalizingNoteId === note.id
                                  ? t.finalizingNoteButton
                                  : t.finalizeNoteButton}
                              </Button>
                            ) : null}
                          </div>
                        ) : null}
                      </div>

                      {note.latest_content ? (
                        <div className="grid gap-2 rounded-md border border-line bg-canvas p-2.5 sm:grid-cols-2">
                          {Object.entries(note.latest_content).map(([k, v]) => (
                            <div key={k}>
                              <span className="font-semibold capitalize text-ink">{k}: </span>
                              <span className="text-muted">
                                {typeof v === "string" ? v : JSON.stringify(v)}
                              </span>
                            </div>
                          ))}
                        </div>
                      ) : null}

                      {/* Immutable version timeline */}
                      <div className="space-y-1.5 border-t border-line pt-2">
                        <div className="flex items-center gap-1.5 font-semibold text-muted">
                          <History className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>{t.versionHistoryLabel}</span>
                        </div>
                        <ul className="space-y-1">
                          {note.versions.map((ver) => (
                            <li
                              key={ver.id}
                              className="rounded border border-line/70 bg-canvas px-2.5 py-1.5 text-[11px]"
                            >
                              <span className="font-mono font-semibold text-ink">
                                v{ver.version_number}
                              </span>
                              <span className="ml-2 text-muted">
                                {ver.approval_status} • {ver.author_name} •{" "}
                                {new Date(ver.recorded_at).toLocaleString()}
                              </span>
                              {ver.amendment_reason ? (
                                <p className="mt-0.5 text-ink">
                                  Reason: {ver.amendment_reason}
                                </p>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {amendingNoteId ? (
              <form
                onSubmit={(e) => void handleSubmitAmendment(e)}
                className="space-y-3 rounded-lg border border-primary/40 bg-surface p-3"
                aria-label={t.amendHeading}
              >
                <div className="flex items-center justify-between gap-2">
                  <h6 className="text-sm font-semibold text-ink">
                    {t.amendHeading} (Expected v{amendingExpectedVersion})
                  </h6>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => setAmendingNoteId(null)}
                  >
                    {t.cancelAmendment}
                  </Button>
                </div>
                <FormField id="emr-amend-reason" label={t.amendmentReasonLabel} required>
                  <input
                    id="emr-amend-reason"
                    type="text"
                    value={amendmentReason}
                    onChange={(e) => setAmendmentReason(e.target.value)}
                    placeholder="Clinical justification for addendum"
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
                  />
                </FormField>
                <div className="grid gap-3 sm:grid-cols-3">
                  <FormField id="emr-amend-subjective" label={t.subjectiveLabel}>
                    <textarea
                      id="emr-amend-subjective"
                      rows={2}
                      value={amendSubjective}
                      onChange={(e) => setAmendSubjective(e.target.value)}
                      className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                  <FormField id="emr-amend-assessment" label={t.assessmentLabel}>
                    <textarea
                      id="emr-amend-assessment"
                      rows={2}
                      value={amendAssessment}
                      onChange={(e) => setAmendAssessment(e.target.value)}
                      className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                  <FormField id="emr-amend-plan" label={t.planLabel}>
                    <textarea
                      id="emr-amend-plan"
                      rows={2}
                      value={amendPlan}
                      onChange={(e) => setAmendPlan(e.target.value)}
                      className="w-full rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                </div>
                <Button type="submit" variant="default" disabled={savingAmendment}>
                  {t.submitAmendment}
                </Button>
              </form>
            ) : null}

            {!isEncounterClosed ? (
              <form
                onSubmit={(e) => void handleSaveNote(e)}
                className="space-y-3 border-t border-line pt-3"
                aria-label={t.addNoteHeading}
              >
                <div className="grid gap-3 sm:grid-cols-2">
                  <FormField id="emr-note-type" label={t.noteTypeLabel}>
                    <select
                      id="emr-note-type"
                      value={noteType}
                      onChange={(e) =>
                        setNoteType(
                          e.target.value as "consultation" | "progress" | "discharge",
                        )
                      }
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    >
                      <option value="consultation">consultation</option>
                      <option value="progress">progress</option>
                      <option value="discharge">discharge</option>
                    </select>
                  </FormField>
                  <FormField id="emr-note-status" label={t.noteStatusLabel}>
                    <select
                      id="emr-note-status"
                      value={noteStatus}
                      onChange={(e) => setNoteStatus(e.target.value as "draft" | "final")}
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    >
                      <option value="final">final</option>
                      <option value="draft">draft</option>
                    </select>
                  </FormField>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <FormField id="emr-note-subjective" label={t.subjectiveLabel}>
                    <textarea
                      id="emr-note-subjective"
                      rows={2}
                      value={subjective}
                      onChange={(e) => setSubjective(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                  <FormField id="emr-note-objective" label={t.objectiveLabel}>
                    <textarea
                      id="emr-note-objective"
                      rows={2}
                      value={objective}
                      onChange={(e) => setObjective(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                  <FormField id="emr-note-assessment" label={t.assessmentLabel}>
                    <textarea
                      id="emr-note-assessment"
                      rows={2}
                      value={assessment}
                      onChange={(e) => setAssessment(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                  <FormField id="emr-note-plan" label={t.planLabel}>
                    <textarea
                      id="emr-note-plan"
                      rows={2}
                      value={plan}
                      onChange={(e) => setPlan(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-sm text-ink"
                    />
                  </FormField>
                </div>
                <Button type="submit" variant="default" disabled={savingNote}>
                  {t.saveNote}
                </Button>
              </form>
            ) : null}
          </div>
        </div>
      )}
    </Card>
  );
}
