import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  CheckCircle2,
  Play,
  RefreshCw,
  Save,
  Stethoscope,
  UserCheck,
} from "lucide-react";

import { DataTable } from "@/components/shared/DataTable";
import { FormField } from "@/components/shared/FormControls";
import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmrClinicalPanel } from "@/features/emr/EmrClinicalPanel";
import { EncounterHistoryPanel } from "@/features/emr/EncounterHistoryPanel";
import type { PreferredLanguage } from "@/features/patients/types";
import type { ApiErrorEnvelope } from "@/lib/api/client";
import { buildWebSocketUrl, type RealtimeEnvelope } from "@/lib/realtime/socket";

import {
  completeOpdEncounterApi,
  getOpdEncounterDetailApi,
  listOpdEncountersApi,
  listOpdWorklistApi,
  startOpdEncounterApi,
  updateOpdEncounterApi,
} from "./api";
import type {
  OpdEncounterItem,
  OpdEncounterStatus,
  OpdVisitType,
} from "./types";

const LABELS = {
  en: {
    heading: "Doctor OPD Consultation Workspace",
    subtitle:
      "Review consultations assigned strictly to you, update visit notes, and run canonical start/complete transitions.",
    worklistTitle: "Assigned-doctor consultation worklist",
    activeMode: "Active worklist",
    historyMode: "All encounters",
    statusFilter: "Status",
    visitTypeFilter: "Visit type",
    searchPlaceholder: "Search UHID, patient, encounter #",
    refresh: "Refresh",
    loadingList: "Loading assigned OPD consultations...",
    loadingDetail: "Loading encounter detail...",
    emptyTitle: "No assigned consultations",
    emptyDesc:
      "Checked-in or walk-in encounters assigned to you will appear here.",
    selectAction: "Open consultation",
    detailTitle: "Selected Consultation Context",
    patientBanner: "Patient & Encounter Identity",
    reasonLabel: "Visit reason / chief complaint",
    followUpLabel: "Clinical follow-up instructions",
    saveNotes: "Save notes",
    savingNotes: "Saving...",
    startAction: "Start consultation",
    startingAction: "Starting...",
    completeAction: "Complete consultation",
    completingAction: "Completing...",
    confirmCompleteTitle: "Complete OPD consultation?",
    confirmCompleteMessage:
      "Completing this consultation finalizes encounter edits, marks the linked appointment/token completed, and requests OPD consultation billing.",
    confirmButton: "Confirm completion",
    selectPrompt:
      "Select an encounter from your assigned worklist to inspect patient context and record consultation actions.",
    completedImmutableNote:
      "This encounter is completed; operational notes are finalized and read-only.",
  },
  te: {
    heading: "డాక్టర్ OPD కన్సల్టేషన్ వర్క్‌స్పేస్",
    subtitle:
      "మీకు కేటాయించిన రోగుల కన్సల్టేషన్లను వీక్షించండి, వివరాలను నమోదు చేయండి మరియు ప్రారంభం/పూర్తి చేయండి.",
    worklistTitle: "మీకు కేటాయించిన కన్సల్టేషన్ జాబితా",
    activeMode: "సక్రియ జాబితా",
    historyMode: "అన్ని ఎన్కౌంటర్లు",
    statusFilter: "స్థితి",
    visitTypeFilter: "సందర్శన రకం",
    searchPlaceholder: "UHID, రోగి పేరు లేదా ఎన్కౌంటర్ నం.",
    refresh: "రిఫ్రెష్",
    loadingList: "కన్సల్టేషన్ జాబితా లోడ్ అవుతోంది...",
    loadingDetail: "ఎన్కౌంటర్ వివరాలు లోడ్ అవుతున్నాయి...",
    emptyTitle: "కేటాయించిన కన్సల్టేషన్లు లేవు",
    emptyDesc:
      "మీకు కేటాయించిన చెక్-ఇన్ లేదా వాక్-ఇన్ ఎన్కౌంటర్లు ఇక్కడ కనిపిస్తాయి.",
    selectAction: "తెరవండి",
    detailTitle: "ఎంచుకున్న కన్సల్టేషన్ వివరాలు",
    patientBanner: "రోగి మరియు ఎన్కౌంటర్ వివరాలు",
    reasonLabel: "సందర్శన కారణం",
    followUpLabel: "తదుపరి సూచనలు (Follow-up)",
    saveNotes: "నోట్స్ సేవ్ చేయండి",
    savingNotes: "సేవ్ అవుతోంది...",
    startAction: "కన్సల్టేషన్ ప్రారంభించండి",
    startingAction: "ప్రారంభమవుతోంది...",
    completeAction: "కన్సల్టేషన్ పూర్తి చేయండి",
    completingAction: "పూర్తవుతోంది...",
    confirmCompleteTitle: "OPD కన్సల్టేషన్ పూర్తి చేయాలా?",
    confirmCompleteMessage:
      "పూర్తి చేసిన తర్వాత ఎన్కౌంటర్ వివరాలు మార్చలేము మరియు బిల్లింగ్ అభ్యర్థన జారీ అవుతుంది.",
    confirmButton: "పూర్తి చేయడానికి నిర్ధారించండి",
    selectPrompt:
      "రోగి వివరాలను చూడటానికి జాబితా నుండి ఒక ఎన్కౌంటర్ను ఎంచుకోండి.",
    completedImmutableNote:
      "ఈ ఎన్కౌంటర్ పూర్తయింది; మార్పులు అనుమతించబడవు.",
  },
};

function extractErr(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const apiErr = err as ApiErrorEnvelope;
    return apiErr.error?.message || "OPD request failed.";
  }
  return "Unable to reach NextCare OPD API.";
}

function encounterTone(
  status: OpdEncounterStatus,
): "ok" | "warn" | "error" | "neutral" {
  switch (status) {
    case "completed":
      return "ok";
    case "in_progress":
      return "warn";
    default:
      return "neutral";
  }
}

function snapshotTone(
  snapStatus: OpdEncounterItem["consultation_service_snapshot_status"],
): "ok" | "warn" | "neutral" {
  if (snapStatus === "captured") return "ok";
  if (snapStatus === "unconfigured") return "warn";
  return "neutral";
}

export function DoctorWorkspace({
  language = "en",
  defaultMode = "worklist",
}: {
  language?: PreferredLanguage;
  defaultMode?: "worklist" | "all";
}) {
  const t = LABELS[language];

  const [listMode, setListMode] = useState<"worklist" | "all">(defaultMode);
  const [statusFilter, setStatusFilter] = useState<OpdEncounterStatus | "">("");
  const [visitTypeFilter, setVisitTypeFilter] = useState<OpdVisitType | "">("");
  const [searchTerm, setSearchTerm] = useState("");

  const [encounters, setEncounters] = useState<OpdEncounterItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedEncounter, setSelectedEncounter] =
    useState<OpdEncounterItem | null>(null);

  const [reasonDraft, setReasonDraft] = useState("");
  const [followUpDraft, setFollowUpDraft] = useState("");
  const [wsConnected, setWsConnected] = useState(false);

  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [savingNotes, setSavingNotes] = useState(false);
  const [transitioning, setTransitioning] = useState(false);
  const [confirmCompleteOpen, setConfirmCompleteOpen] = useState(false);
  const [historyRefreshKey, setHistoryRefreshKey] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadWorklist = useCallback(async () => {
    setLoadingList(true);
    setError(null);
    try {
      const fetcher =
        listMode === "worklist" ? listOpdWorklistApi : listOpdEncountersApi;
      const res = await fetcher({
        status: statusFilter || undefined,
        visit_type: visitTypeFilter || undefined,
        search: searchTerm.trim() || undefined,
        page_size: 50,
      });
      setEncounters(res.items);
      setTotalCount(res.totalCount);
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setLoadingList(false);
    }
  }, [listMode, statusFilter, visitTypeFilter, searchTerm]);

  const loadDetail = useCallback(async (encounterId: string) => {
    setLoadingDetail(true);
    setError(null);
    try {
      const res = await getOpdEncounterDetailApi(encounterId);
      setSelectedEncounter(res.data);
      setReasonDraft(res.data.reason || "");
      setFollowUpDraft(res.data.follow_up || "");
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    void loadWorklist();
  }, [loadWorklist]);

  useEffect(() => {
    if (selectedId) {
      void loadDetail(selectedId);
    }
  }, [selectedId, loadDetail]);

  // Scoped doctor WebSocket invalidation listener -> authoritative REST resync
  useEffect(() => {
    if (typeof WebSocket === "undefined") return;
    let socket: WebSocket | null = null;
    try {
      socket = new WebSocket(buildWebSocketUrl("/workspace/doctor/"));
    } catch {
      return;
    }
    socket.onopen = () => {
      setWsConnected(true);
      void loadWorklist();
    };
    socket.onmessage = (event) => {
      try {
        const msg = JSON.parse(String(event.data)) as RealtimeEnvelope;
        if (
          msg.event_type?.startsWith("queue.token.") ||
          msg.event_type === "appointment.status_changed"
        ) {
          void loadWorklist();
          if (selectedId) {
            void loadDetail(selectedId);
          }
        }
      } catch {
        // Ignore malformed non-JSON messages
      }
    };
    socket.onclose = () => {
      setWsConnected(false);
    };
    return () => {
      socket?.close();
    };
  }, [loadWorklist, loadDetail, selectedId]);

  const handleSaveNotes = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedEncounter) return;
    setError(null);
    setNotice(null);
    setSavingNotes(true);
    try {
      const res = await updateOpdEncounterApi(selectedEncounter.id, {
        reason: reasonDraft,
        follow_up: followUpDraft,
      });
      setSelectedEncounter(res.data);
      setReasonDraft(res.data.reason || "");
      setFollowUpDraft(res.data.follow_up || "");
      setNotice(`Notes saved for ${res.data.encounter_number}.`);
      setHistoryRefreshKey((k) => k + 1);
      await loadWorklist();
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setSavingNotes(false);
    }
  };

  const handleStart = async () => {
    if (!selectedEncounter) return;
    setError(null);
    setNotice(null);
    setTransitioning(true);
    try {
      const res = await startOpdEncounterApi(selectedEncounter.id);
      setSelectedEncounter(res.data);
      setNotice(`Consultation ${res.data.encounter_number} started.`);
      setHistoryRefreshKey((k) => k + 1);
      await loadWorklist();
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setTransitioning(false);
    }
  };

  const handleCompleteConfirmed = async () => {
    if (!selectedEncounter) return;
    setConfirmCompleteOpen(false);
    setError(null);
    setNotice(null);
    setTransitioning(true);
    try {
      const res = await completeOpdEncounterApi(selectedEncounter.id);
      setSelectedEncounter(res.data);
      setNotice(
        `Consultation ${res.data.encounter_number} completed and billing outbox queued.`,
      );
      setHistoryRefreshKey((k) => k + 1);
      await loadWorklist();
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setTransitioning(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Stethoscope className="h-5 w-5 text-primary" aria-hidden="true" />
            <h2 className="text-lg font-bold text-ink">{t.heading}</h2>
          </div>
          <StatusBadge
            label={wsConnected ? "Live WS Sync" : "REST Sync Ready"}
            tone={wsConnected ? "ok" : "neutral"}
          />
        </div>
        <p className="text-sm text-muted">{t.subtitle}</p>
      </Card>

      {error && <ErrorState message={error} onRetry={() => void loadWorklist()} />}

      {notice && (
        <Card
          role="status"
          className="flex items-center gap-2 border-emerald-300 bg-emerald-50 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span className="text-sm font-medium">{notice}</span>
        </Card>
      )}

      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-base font-semibold text-ink">
            {t.worklistTitle} ({totalCount})
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant={listMode === "worklist" ? "default" : "secondary"}
              onClick={() => setListMode("worklist")}
            >
              {t.activeMode}
            </Button>
            <Button
              type="button"
              variant={listMode === "all" ? "default" : "secondary"}
              onClick={() => setListMode("all")}
            >
              {t.historyMode}
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <input
            type="search"
            aria-label={t.searchPlaceholder}
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder={t.searchPlaceholder}
            className="rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
          />

          <select
            aria-label={t.statusFilter}
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(e.target.value as OpdEncounterStatus | "")
            }
            className="rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
          >
            <option value="">All statuses</option>
            <option value="draft">Draft</option>
            <option value="in_progress">In progress</option>
            <option value="completed">Completed</option>
          </select>

          <select
            aria-label={t.visitTypeFilter}
            value={visitTypeFilter}
            onChange={(e) =>
              setVisitTypeFilter(e.target.value as OpdVisitType | "")
            }
            className="rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
          >
            <option value="">All visit types</option>
            <option value="new">New consultation</option>
            <option value="follow_up">Follow-up</option>
            <option value="urgent">Urgent</option>
          </select>

          <Button
            type="button"
            variant="secondary"
            onClick={() => void loadWorklist()}
          >
            <RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" />
            {t.refresh}
          </Button>
        </div>

        {loadingList ? (
          <LoadingState message={t.loadingList} />
        ) : encounters.length === 0 ? (
          <EmptyState title={t.emptyTitle} description={t.emptyDesc} />
        ) : (
          <DataTable
            rows={encounters}
            rowKey={(row) => row.id}
            columns={[
              {
                key: "encounter",
                header: "Encounter",
                render: (r) => (
                  <div>
                    <div className="font-mono font-semibold text-ink">
                      {r.encounter_number}
                    </div>
                    <div className="text-xs text-muted">
                      {r.visit_type} • {r.department_code}
                    </div>
                  </div>
                ),
              },
              {
                key: "patient",
                header: "Patient",
                render: (r) => (
                  <div>
                    <div className="font-medium text-ink">{r.patient_name}</div>
                    <div className="text-xs text-muted">{r.uhid}</div>
                  </div>
                ),
              },
              {
                key: "token",
                header: "Queue Token",
                render: (r) =>
                  r.queue_token_number ? (
                    <span className="font-mono text-xs text-ink">
                      {r.queue_token_number} ({r.queue_token_status})
                    </span>
                  ) : (
                    <span className="text-xs text-muted">—</span>
                  ),
              },
              {
                key: "service",
                header: "Service Snapshot",
                render: (r) => (
                  <div className="flex flex-col gap-1">
                    <span className="font-mono text-xs text-ink">
                      {r.consultation_service_code || "—"}
                    </span>
                    <StatusBadge
                      label={r.consultation_service_snapshot_status}
                      tone={snapshotTone(r.consultation_service_snapshot_status)}
                    />
                  </div>
                ),
              },
              {
                key: "status",
                header: "Status",
                render: (r) => (
                  <StatusBadge label={r.status} tone={encounterTone(r.status)} />
                ),
              },
              {
                key: "action",
                header: "Action",
                render: (r) => (
                  <Button
                    type="button"
                    variant={selectedId === r.id ? "default" : "secondary"}
                    onClick={() => setSelectedId(r.id)}
                  >
                    {t.selectAction}
                  </Button>
                ),
              },
            ]}
          />
        )}
      </Card>

      {!selectedId ? (
        <Card>
          <p className="text-sm text-muted">{t.selectPrompt}</p>
        </Card>
      ) : loadingDetail ? (
        <LoadingState message={t.loadingDetail} />
      ) : selectedEncounter ? (
        <div className="space-y-6">
          <Card className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <UserCheck className="h-4 w-4 text-primary" aria-hidden="true" />
                <h3 className="text-base font-semibold text-ink">
                  {t.detailTitle} — {selectedEncounter.encounter_number}
                </h3>
              </div>
              <StatusBadge
                label={selectedEncounter.status}
                tone={encounterTone(selectedEncounter.status)}
              />
            </div>

            <div
              aria-label={t.patientBanner}
              className="grid grid-cols-1 gap-3 rounded-xl border border-line bg-canvas p-4 text-sm sm:grid-cols-2 lg:grid-cols-3"
            >
              <div>
                <div className="text-xs text-muted">Patient</div>
                <div className="font-semibold text-ink">
                  {selectedEncounter.patient_name}
                </div>
                <div className="font-mono text-xs text-muted">
                  {selectedEncounter.uhid}
                </div>
              </div>
              <div>
                <div className="text-xs text-muted">Clinician & Department</div>
                <div className="font-medium text-ink">
                  {selectedEncounter.doctor_name || "—"}
                </div>
                <div className="text-xs text-muted">
                  {selectedEncounter.department_name} ({selectedEncounter.visit_type})
                </div>
              </div>
              <div>
                <div className="text-xs text-muted">Consultation Service</div>
                <div className="font-medium text-ink">
                  {selectedEncounter.consultation_service_name ||
                    "Default service unconfigured"}
                </div>
                <div className="font-mono text-xs text-muted">
                  {selectedEncounter.consultation_service_code ||
                    selectedEncounter.consultation_service_snapshot_status}
                </div>
              </div>
            </div>

            {selectedEncounter.status === "completed" && (
              <p className="rounded-lg border border-line bg-canvas px-3 py-2 text-xs text-muted">
                {t.completedImmutableNote}
              </p>
            )}

            <form
              onSubmit={(e) => void handleSaveNotes(e)}
              className="space-y-4"
            >
              <FormField id="opd-reason" label={t.reasonLabel}>
                <input
                  id="opd-reason"
                  type="text"
                  maxLength={300}
                  disabled={selectedEncounter.status === "completed"}
                  value={reasonDraft}
                  onChange={(e) => setReasonDraft(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink disabled:opacity-60"
                />
              </FormField>

              <FormField id="opd-follow-up" label={t.followUpLabel}>
                <textarea
                  id="opd-follow-up"
                  rows={4}
                  maxLength={4000}
                  disabled={selectedEncounter.status === "completed"}
                  value={followUpDraft}
                  onChange={(e) => setFollowUpDraft(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink disabled:opacity-60"
                />
              </FormField>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  {selectedEncounter.status !== "completed" && (
                    <Button
                      type="submit"
                      variant="secondary"
                      disabled={savingNotes || transitioning}
                    >
                      <Save className="mr-1.5 h-4 w-4" aria-hidden="true" />
                      {savingNotes ? t.savingNotes : t.saveNotes}
                    </Button>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {selectedEncounter.status === "draft" && (
                    <Button
                      type="button"
                      disabled={transitioning || savingNotes}
                      onClick={() => void handleStart()}
                    >
                      <Play className="mr-1.5 h-4 w-4" aria-hidden="true" />
                      {transitioning ? t.startingAction : t.startAction}
                    </Button>
                  )}
                  {selectedEncounter.status === "in_progress" && (
                    <Button
                      type="button"
                      disabled={transitioning || savingNotes}
                      onClick={() => setConfirmCompleteOpen(true)}
                    >
                      <CheckCircle2
                        className="mr-1.5 h-4 w-4"
                        aria-hidden="true"
                      />
                      {transitioning ? t.completingAction : t.completeAction}
                    </Button>
                  )}
                </div>
              </div>
            </form>
          </Card>

          <EmrClinicalPanel
            encounter={selectedEncounter}
            refreshTrigger={historyRefreshKey}
            onClinicalUpdated={() => setHistoryRefreshKey((k) => k + 1)}
            language={language}
          />

          <EncounterHistoryPanel
            patientId={selectedEncounter.patient_id}
            activeEncounterId={selectedEncounter.id}
            refreshTrigger={historyRefreshKey}
            language={language}
          />
        </div>
      ) : null}

      <ConfirmDialog
        open={confirmCompleteOpen}
        title={t.confirmCompleteTitle}
        message={t.confirmCompleteMessage}
        confirmLabel={t.confirmButton}
        onConfirm={() => void handleCompleteConfirmed()}
        onCancel={() => setConfirmCompleteOpen(false)}
      />
    </div>
  );
}
