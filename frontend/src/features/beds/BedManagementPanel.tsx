import { useCallback, useEffect, useState, type FormEvent } from "react";

import { DataTable } from "@/components/shared/DataTable";
import { FormField, SearchInput } from "@/components/shared/FormControls";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listPatientsApi } from "@/features/patients/api";
import type { PatientSummary } from "@/features/patients/types";
import { useI18n, type UiLanguage } from "@/lib/i18n/translations";

import {
  allocateBedApi,
  cancelBedReservationApi,
  createBedApi,
  createRoomApi,
  createWardApi,
  extractBedApiError,
  getBedOccupancyApi,
  listAdmissionHandoffsApi,
  listBedHistoryApi,
  releaseBedApi,
  reserveBedApi,
  transferBedApi,
  transitionBedStatusApi,
} from "./api";
import type {
  Bed,
  BedOccupancyBoard,
  BedStatus,
  BedTransferHistoryItem,
  BedType,
  PendingAdmissionHandoff,
  RoomType,
  WardType,
} from "./types";

const BED_TEXT = {
  en: {
    loading: "Loading ward and bed occupancy...",
    kpiTotal: "Total Beds",
    kpiAvailable: "Clean Available",
    kpiReserved: "Reserved",
    kpiOccupied: "Occupied",
    kpiCleaning: "Cleaning Queue",
    kpiBlocked: "Isolation / Out of Service",
    kpiOccupancy: "Occupancy %",
    allWards: "All Wards",
    allStatuses: "All Statuses",
    cleanOnly: "Clean & ready only",
    isolationOnly: "Isolation beds only",
    searchPlaceholder: "Search bed, room, or patient UHID...",
    refresh: "Refresh Board",
    handoffsTitle: "Pending OPD Admission Recommendations",
    handoffsSubtitle: "Ordered by clinicians (`FR-OPD`) awaiting IPD/bed assignment.",
    selectHandoff: "Assign This Patient",
    statusAvailable: "Available (Clean)",
    statusReserved: "Reserved",
    statusOccupied: "Occupied",
    statusCleaningRequired: "Cleaning Required",
    statusCleaningInProgress: "Cleaning In Progress",
    statusIsolationBlocked: "Isolation Hold",
    statusOutOfService: "Out of Service",
    cleanPill: "Clean & Ready",
    uncleanBlockedPill: "Unclean — Allocation Blocked",
    isolationBedTag: "Isolation Capable",
    noBedsTitle: "No beds match the selected filters",
    noBedsDesc: "Clear filters or configure new wards, rooms, and beds in Administration.",
    reserveBtn: "Reserve Bed",
    allocateBtn: "Allocate Bed",
    confirmResBtn: "Confirm Admission",
    cancelResBtn: "Cancel Reservation",
    transferBtn: "Transfer Bed",
    releaseBtn: "Release / Discharge",
    reqCleanBtn: "Mark Cleaning Needed",
    startCleanBtn: "Start Cleaning",
    doneCleanBtn: "Complete Cleaning",
    setIsoBtn: "Place Isolation Hold",
    clearIsoBtn: "Clear Isolation (-> Cleaning)",
    setMaintBtn: "Mark Maintenance",
    clearMaintBtn: "Return From Maintenance",
    actionAssignTitle: "Reserve or Allocate Bed",
    actionTransferTitle: "Atomic Bed Transfer",
    actionReleaseTitle: "Release Bed (Triggers Cleaning)",
    searchPatientLabel: "Find Patient (Name / UHID / Mobile)",
    selectedPatientLabel: "Selected Patient",
    notesLabel: "Notes / Reason",
    isolationPrecautionLabel: "Isolation precaution required",
    targetBedLabel: "Target Clean Available Bed",
    submitAction: "Confirm Action",
    cancelAction: "Cancel",
    historyTitle: "Bed Movement & Status History",
    colTime: "Time (IST)",
    colTransferNo: "Ref #",
    colEvent: "Event",
    colTransition: "From -> To",
    colPatient: "Patient",
    colReason: "Reason / By",
    configTitle: "Ward, Room & Bed Master Configuration (R-01)",
    createWard: "Create Ward",
    createRoom: "Create Room",
    createBed: "Create Bed",
  },
  te: {
    loading: "వార్డు మరియు పడకల లభ్యత లోడ్ అవుతోంది...",
    kpiTotal: "మొత్తం పడకలు",
    kpiAvailable: "శుభ్రమైన ఖాళీ పడకలు",
    kpiReserved: "రిజర్వ్ చేసినవి",
    kpiOccupied: "రోగులతో నిండినవి",
    kpiCleaning: "శుభ్రతలో ఉన్నవి",
    kpiBlocked: "ఐసోలేషన్ / మరమ్మతు",
    kpiOccupancy: "ఆక్యుపెన్సీ %",
    allWards: "అన్ని వార్డులు",
    allStatuses: "అన్ని స్థితులు",
    cleanOnly: "శుభ్రమైన ఖాళీ పడకలు మాత్రమే",
    isolationOnly: "ఐసోలేషన్ పడకలు మాత్రమే",
    searchPlaceholder: "పడక, గది లేదా రోగి UHID వెతకండి...",
    refresh: "రిఫ్రెష్",
    handoffsTitle: "పెండింగ్ OPD అడ్మిషన్ సిఫార్సులు",
    handoffsSubtitle: "పడక కేటాయింపు కోసం డాక్టర్ సూచించిన రోగులు.",
    selectHandoff: "రోగిని ఎంచుకోండి",
    statusAvailable: "అందుబాటులో (శుభ్రంగా)",
    statusReserved: "రిజర్వ్ చేయబడింది",
    statusOccupied: "కేటాయించబడింది",
    statusCleaningRequired: "శుభ్రత అవసరం",
    statusCleaningInProgress: "శుభ్రత జరుగుతోంది",
    statusIsolationBlocked: "ఐసోలేషన్ నిలిపివేత",
    statusOutOfService: "సేవలో లేదు",
    cleanPill: "శుభ్రంగా ఉంది",
    uncleanBlockedPill: "అపరిశుభ్రం — కేటాయింపు నిలిపివేత",
    isolationBedTag: "ఐసోలేషన్ పడక",
    noBedsTitle: "ఎంచుకున్న ఫిల్టర్లకు పడకలు లేవు",
    noBedsDesc: "ఫిల్టర్లను మార్చండి లేదా వార్డు & పడకలను జోడించండి.",
    reserveBtn: "రిజర్వ్ చేయండి",
    allocateBtn: "పడక కేటాయించండి",
    confirmResBtn: "కేటాయింపు నిర్ధారించండి",
    cancelResBtn: "రిజర్వేషన్ రద్దు",
    transferBtn: "బదిలీ చేయండి",
    releaseBtn: "విడుదల / డిశ్చార్జ్",
    reqCleanBtn: "శుభ్రతకు పంపండి",
    startCleanBtn: "శుభ్రత ప్రారంభం",
    doneCleanBtn: "శుభ్రత పూర్తయింది",
    setIsoBtn: "ఐసోలేషన్ పెట్టండి",
    clearIsoBtn: "ఐసోలేషన్ తొలగించండి",
    setMaintBtn: "మరమ్మతుకు పంపండి",
    clearMaintBtn: "సేవలోకి తీసుకురండి",
    actionAssignTitle: "పడక రిజర్వ్ లేదా కేటాయింపు",
    actionTransferTitle: "సురక్షిత పడక బదిలీ",
    actionReleaseTitle: "పడక విడుదల (శుభ్రత ప్రారంభం)",
    searchPatientLabel: "రోగిని వెతకండి (పేరు / UHID / ఫోన్)",
    selectedPatientLabel: "ఎంచుకున్న రోగి",
    notesLabel: "కారణం / గమనికలు",
    isolationPrecautionLabel: "ఐసోలేషన్ జాగ్రత్త అవసరం",
    targetBedLabel: "గమ్యస్థాన శుభ్రమైన పడక",
    submitAction: "నిర్ధారించండి",
    cancelAction: "రద్దు",
    historyTitle: "పడక మార్పులు & స్థితి చరిత్ర",
    colTime: "సమయం (IST)",
    colTransferNo: "రెఫ్ #",
    colEvent: "సంఘటన",
    colTransition: "నుండి -> కు",
    colPatient: "రోగి",
    colReason: "కారణం / సిబ్బంది",
    configTitle: "వార్డు, గది & పడక మాస్టర్ సెట్టింగ్లు (R-01)",
    createWard: "వార్డు చేర్చండి",
    createRoom: "గది చేర్చండి",
    createBed: "పడక చేర్చండి",
  },
};

function statusLabelAndTone(
  status: BedStatus,
  t: (typeof BED_TEXT)["en"],
): { label: string; tone: "ok" | "warn" | "error" | "neutral" } {
  switch (status) {
    case "available":
      return { label: t.statusAvailable, tone: "ok" };
    case "reserved":
      return { label: t.statusReserved, tone: "warn" };
    case "occupied":
      return { label: t.statusOccupied, tone: "neutral" };
    case "cleaning_required":
      return { label: t.statusCleaningRequired, tone: "warn" };
    case "cleaning_in_progress":
      return { label: t.statusCleaningInProgress, tone: "warn" };
    case "isolation_blocked":
      return { label: t.statusIsolationBlocked, tone: "error" };
    case "out_of_service":
      return { label: t.statusOutOfService, tone: "error" };
  }
}

type ActiveActionMode =
  | { kind: "reserve" | "allocate"; bed: Bed }
  | { kind: "transfer"; bed: Bed }
  | { kind: "release" | "cancel_reservation"; bed: Bed }
  | null;

export interface BedManagementPanelProps {
  language?: UiLanguage;
  canConfigure?: boolean;
  canUpdateStatus?: boolean;
  departments?: { id: string; code: string; name: string }[];
  showConfigurationSection?: boolean;
}

export function BedManagementPanel({
  language,
  canConfigure = false,
  canUpdateStatus = true,
  departments = [],
  showConfigurationSection = false,
}: BedManagementPanelProps) {
  const { language: ctxLang } = useI18n();
  const lang = language ?? ctxLang;
  const t = BED_TEXT[lang];

  const [board, setBoard] = useState<BedOccupancyBoard | null>(null);
  const [handoffs, setHandoffs] = useState<PendingAdmissionHandoff[]>([]);
  const [history, setHistory] = useState<BedTransferHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Filters
  const [wardFilter, setWardFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [cleanOnly, setCleanOnly] = useState(false);
  const [isolationOnly, setIsolationOnly] = useState(false);
  const [search, setSearch] = useState("");

  // Action drawer state
  const [actionMode, setActionMode] = useState<ActiveActionMode>(null);
  const [patientSearch, setPatientSearch] = useState("");
  const [patientResults, setPatientResults] = useState<PatientSummary[]>([]);
  const [selectedPatient, setSelectedPatient] = useState<{
    id: string;
    label: string;
    recommendationId?: string;
    encounterId?: string;
  } | null>(null);
  const [actionReason, setActionReason] = useState("");
  const [actionIsolation, setActionIsolation] = useState(false);
  const [transferToBedId, setTransferToBedId] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Master config forms (R-01)
  const [newWardDeptId, setNewWardDeptId] = useState(departments[0]?.id ?? "");
  const [newWardCode, setNewWardCode] = useState("");
  const [newWardName, setNewWardName] = useState("");
  const [newWardType, setNewWardType] = useState<WardType>("general");
  const [newRoomWardId, setNewRoomWardId] = useState("");
  const [newRoomNumber, setNewRoomNumber] = useState("");
  const [newRoomType, setNewRoomType] = useState<RoomType>("general_bay");
  const [newRoomCap, setNewRoomCap] = useState("4");
  const [newBedRoomId, setNewBedRoomId] = useState("");
  const [newBedCode, setNewBedCode] = useState("");
  const [newBedLabel, setNewBedLabel] = useState("");
  const [newBedType, setNewBedType] = useState<BedType>("standard");
  const [newBedIso, setNewBedIso] = useState(false);

  const loadBoard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [occRes, histRes, handoffRes] = await Promise.all([
        getBedOccupancyApi({
          ward_id: wardFilter || undefined,
          status: statusFilter || undefined,
          clean_only: cleanOnly,
          isolation_only: isolationOnly,
          search: search || undefined,
        }),
        listBedHistoryApi({ page_size: 15 }),
        listAdmissionHandoffsApi().catch(() => ({ data: [] as PendingAdmissionHandoff[] })),
      ]);
      setBoard(occRes.data);
      setHistory(histRes.data);
      setHandoffs(handoffRes.data);
      if (occRes.data.wards.length > 0 && !newRoomWardId) {
        setNewRoomWardId(occRes.data.wards[0].id);
      }
      if (occRes.data.rooms.length > 0 && !newBedRoomId) {
        setNewBedRoomId(occRes.data.rooms[0].id);
      }
    } catch (err) {
      setError(extractBedApiError(err));
    } finally {
      setLoading(false);
    }
  }, [wardFilter, statusFilter, cleanOnly, isolationOnly, search, newRoomWardId, newBedRoomId]);

  useEffect(() => {
    void loadBoard();
  }, [loadBoard]);

  useEffect(() => {
    if (!newWardDeptId && departments.length > 0) {
      setNewWardDeptId(departments[0].id);
    }
  }, [departments, newWardDeptId]);

  async function handleSearchPatients() {
    if (!patientSearch.trim()) return;
    try {
      const res = await listPatientsApi({ search: patientSearch.trim(), page_size: 8 });
      setPatientResults(res.data);
    } catch (err) {
      setError(extractBedApiError(err));
    }
  }

  async function handleQuickTransition(bed: Bed, action: Parameters<typeof transitionBedStatusApi>[1]["action"]) {
    setError(null);
    setNotice(null);
    try {
      const updated = await transitionBedStatusApi(bed.id, {
        action,
        expected_version: bed.version,
        reason: `Status transition: ${action}`,
      });
      setNotice(`${updated.data.bed_code} -> ${updated.data.status}`);
      await loadBoard();
    } catch (err) {
      setError(extractBedApiError(err));
    }
  }

  async function handleConfirmReservedAllocation(bed: Bed) {
    if (!bed.active_allocation) return;
    setError(null);
    setNotice(null);
    try {
      await allocateBedApi(bed.id, {
        patient_id: bed.active_allocation.patient_id,
        encounter_id: bed.active_allocation.encounter_id,
        admission_recommendation_id: bed.active_allocation.admission_recommendation_id,
        source_context: bed.active_allocation.source_context,
        isolation_precaution: bed.active_allocation.isolation_precaution,
        notes: "Confirmed reserved admission",
      });
      setNotice(`Confirmed allocation for ${bed.bed_code}.`);
      await loadBoard();
    } catch (err) {
      setError(extractBedApiError(err));
    }
  }

  async function handleSubmitAction(event: FormEvent) {
    event.preventDefault();
    if (!actionMode) return;
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      if (actionMode.kind === "reserve" || actionMode.kind === "allocate") {
        if (!selectedPatient) {
          setError("Select a patient first.");
          setSubmitting(false);
          return;
        }
        const payload = {
          patient_id: selectedPatient.id,
          encounter_id: selectedPatient.encounterId ?? null,
          admission_recommendation_id: selectedPatient.recommendationId ?? null,
          source_context: selectedPatient.recommendationId
            ? ("opd_recommendation" as const)
            : ("ipd_admission" as const),
          isolation_precaution: actionIsolation,
          notes: actionReason,
        };
        if (actionMode.kind === "reserve") {
          await reserveBedApi(actionMode.bed.id, payload);
          setNotice(`Reserved ${actionMode.bed.bed_code} for ${selectedPatient.label}.`);
        } else {
          await allocateBedApi(actionMode.bed.id, payload);
          setNotice(`Allocated ${actionMode.bed.bed_code} to ${selectedPatient.label}.`);
        }
      } else if (actionMode.kind === "transfer") {
        if (!transferToBedId) {
          setError("Select a clean available destination bed.");
          setSubmitting(false);
          return;
        }
        await transferBedApi(actionMode.bed.id, {
          to_bed_id: transferToBedId,
          reason: actionReason || "Clinical bed transfer",
          isolation_precaution: actionIsolation,
        });
        setNotice(`Transferred patient from ${actionMode.bed.bed_code}.`);
      } else if (actionMode.kind === "release") {
        await releaseBedApi(actionMode.bed.id, actionReason || "Patient discharged/released");
        setNotice(`${actionMode.bed.bed_code} released and queued for cleaning.`);
      } else if (actionMode.kind === "cancel_reservation") {
        await cancelBedReservationApi(
          actionMode.bed.id,
          actionReason || "Reservation cancelled",
        );
        setNotice(`Cancelled reservation on ${actionMode.bed.bed_code}.`);
      }
      setActionMode(null);
      setActionReason("");
      setActionIsolation(false);
      await loadBoard();
    } catch (err) {
      setError(extractBedApiError(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function handleCreateWard(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const created = await createWardApi({
        department_id: newWardDeptId,
        code: newWardCode,
        name: newWardName,
        ward_type: newWardType,
      });
      setNewWardCode("");
      setNewWardName("");
      setNotice(`Created ward ${created.data.code}.`);
      await loadBoard();
    } catch (err) {
      setError(extractBedApiError(err));
    }
  }

  async function handleCreateRoom(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const created = await createRoomApi({
        ward_id: newRoomWardId,
        room_number: newRoomNumber,
        room_type: newRoomType,
        bed_capacity: Number(newRoomCap) || 1,
      });
      setNewRoomNumber("");
      setNotice(`Created room ${created.data.room_number}.`);
      await loadBoard();
    } catch (err) {
      setError(extractBedApiError(err));
    }
  }

  async function handleCreateBed(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const created = await createBedApi({
        room_id: newBedRoomId,
        bed_code: newBedCode,
        bed_label: newBedLabel,
        bed_type: newBedType,
        is_isolation_bed: newBedIso,
      });
      setNewBedCode("");
      setNewBedLabel("");
      setNotice(`Created bed ${created.data.bed_code}.`);
      await loadBoard();
    } catch (err) {
      setError(extractBedApiError(err));
    }
  }

  const cleanTransferTargets =
    board?.beds.filter(
      (b) =>
        b.status === "available" &&
        b.is_clean &&
        b.is_active &&
        (!actionMode || b.id !== actionMode.bed.id),
    ) ?? [];

  if (loading && !board) {
    return <LoadingState message={t.loading} />;
  }

  return (
    <div className="space-y-5">
      {error && <ErrorState message={error} />}
      {notice && (
        <div
          role="status"
          className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900"
        >
          {notice}
        </div>
      )}

      {board && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
          <Card className="space-y-1 p-3">
            <p className="text-xs text-muted">{t.kpiTotal}</p>
            <p className="text-xl font-bold">{board.summary.total_beds}</p>
          </Card>
          <Card className="space-y-1 p-3">
            <p className="text-xs text-muted">{t.kpiAvailable}</p>
            <p className="text-xl font-bold text-emerald-700">{board.summary.available}</p>
          </Card>
          <Card className="space-y-1 p-3">
            <p className="text-xs text-muted">{t.kpiReserved}</p>
            <p className="text-xl font-bold text-amber-700">{board.summary.reserved}</p>
          </Card>
          <Card className="space-y-1 p-3">
            <p className="text-xs text-muted">{t.kpiOccupied}</p>
            <p className="text-xl font-bold">{board.summary.occupied}</p>
          </Card>
          <Card className="space-y-1 p-3">
            <p className="text-xs text-muted">{t.kpiCleaning}</p>
            <p className="text-xl font-bold text-amber-700">
              {board.summary.cleaning_required + board.summary.cleaning_in_progress}
            </p>
          </Card>
          <Card className="space-y-1 p-3">
            <p className="text-xs text-muted">{t.kpiBlocked}</p>
            <p className="text-xl font-bold text-red-700">
              {board.summary.isolation_blocked + board.summary.out_of_service}
            </p>
          </Card>
          <Card className="space-y-1 p-3">
            <p className="text-xs text-muted">{t.kpiOccupancy}</p>
            <p className="text-xl font-bold">{board.summary.occupancy_percent}%</p>
          </Card>
        </div>
      )}

      {handoffs.length > 0 && (
        <Card className="space-y-2 border-blue-200 bg-blue-50/40">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-ink">{t.handoffsTitle}</h3>
              <p className="text-xs text-muted">{t.handoffsSubtitle}</p>
            </div>
          </div>
          <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
            {handoffs.slice(0, 4).map((h) => (
              <div
                key={h.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-card px-3 py-2 text-xs"
              >
                <div>
                  <span className="font-semibold">{h.patient_name}</span> ({h.patient_uhid}) —{" "}
                  <code>{h.recommendation_number}</code> · {h.target_ward_type || h.department_name}
                  <p className="text-muted">{h.clinical_reason}</p>
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => {
                    setSelectedPatient({
                      id: h.patient_id,
                      label: `${h.patient_name} (${h.patient_uhid})`,
                      recommendationId: h.id,
                      encounterId: h.encounter_id,
                    });
                    setNotice(`Selected handoff patient ${h.patient_name}. Choose an available clean bed.`);
                  }}
                >
                  {t.selectHandoff}
                </Button>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="flex flex-wrap items-center gap-3">
        <div className="w-64">
          <SearchInput
            value={search}
            onChange={setSearch}
            placeholder={t.searchPlaceholder}
            ariaLabel={t.searchPlaceholder}
          />
        </div>
        <select
          aria-label={t.allWards}
          value={wardFilter}
          onChange={(e) => setWardFilter(e.target.value)}
          className="rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
        >
          <option value="">{t.allWards}</option>
          {board?.wards.map((w) => (
            <option key={w.id} value={w.id}>
              {w.code} — {w.name}
            </option>
          ))}
        </select>
        <select
          aria-label={t.allStatuses}
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
        >
          <option value="">{t.allStatuses}</option>
          <option value="available">{t.statusAvailable}</option>
          <option value="reserved">{t.statusReserved}</option>
          <option value="occupied">{t.statusOccupied}</option>
          <option value="cleaning_required">{t.statusCleaningRequired}</option>
          <option value="cleaning_in_progress">{t.statusCleaningInProgress}</option>
          <option value="isolation_blocked">{t.statusIsolationBlocked}</option>
          <option value="out_of_service">{t.statusOutOfService}</option>
        </select>
        <label className="flex items-center gap-1.5 text-sm">
          <input
            type="checkbox"
            checked={cleanOnly}
            onChange={(e) => setCleanOnly(e.target.checked)}
          />
          {t.cleanOnly}
        </label>
        <label className="flex items-center gap-1.5 text-sm">
          <input
            type="checkbox"
            checked={isolationOnly}
            onChange={(e) => setIsolationOnly(e.target.checked)}
          />
          {t.isolationOnly}
        </label>
        <Button type="button" variant="secondary" onClick={() => void loadBoard()}>
          {t.refresh}
        </Button>
      </Card>

      {actionMode && (
        <Card className="border-primary/40 space-y-4">
          <h3 className="text-base font-semibold">
            {actionMode.kind === "transfer"
              ? `${t.actionTransferTitle}: ${actionMode.bed.bed_code}`
              : actionMode.kind === "release" || actionMode.kind === "cancel_reservation"
                ? `${t.actionReleaseTitle}: ${actionMode.bed.bed_code}`
                : `${t.actionAssignTitle}: ${actionMode.bed.bed_code}`}
          </h3>
          <form onSubmit={(e) => void handleSubmitAction(e)} className="space-y-3">
            {(actionMode.kind === "reserve" || actionMode.kind === "allocate") && (
              <div className="space-y-2">
                <div className="flex flex-wrap items-end gap-2">
                  <div className="w-72">
                    <FormField id="bed-patient-search" label={t.searchPatientLabel}>
                      <input
                        id="bed-patient-search"
                        value={patientSearch}
                        onChange={(e) => setPatientSearch(e.target.value)}
                        className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                      />
                    </FormField>
                  </div>
                  <Button type="button" variant="secondary" onClick={() => void handleSearchPatients()}>
                    Search
                  </Button>
                </div>
                {patientResults.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {patientResults.map((p) => (
                      <Button
                        key={p.id}
                        type="button"
                        variant={selectedPatient?.id === p.id ? "default" : "secondary"}
                        onClick={() =>
                          setSelectedPatient({
                            id: p.id,
                            label: `${p.full_name} (${p.uhid})`,
                          })
                        }
                      >
                        {p.full_name} ({p.uhid})
                      </Button>
                    ))}
                  </div>
                )}
                {selectedPatient && (
                  <p className="text-sm font-medium text-ink">
                    {t.selectedPatientLabel}: {selectedPatient.label}
                  </p>
                )}
              </div>
            )}

            {actionMode.kind === "transfer" && (
              <FormField id="transfer-to-bed" label={t.targetBedLabel} required>
                <select
                  id="transfer-to-bed"
                  value={transferToBedId}
                  onChange={(e) => setTransferToBedId(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                >
                  <option value="">-- Select Clean Available Bed --</option>
                  {cleanTransferTargets.map((target) => (
                    <option key={target.id} value={target.id}>
                      {target.bed_code} — {target.ward_name} / {target.room_number}
                    </option>
                  ))}
                </select>
              </FormField>
            )}

            <FormField id="bed-action-reason" label={t.notesLabel}>
              <input
                id="bed-action-reason"
                value={actionReason}
                onChange={(e) => setActionReason(e.target.value)}
                required={
                  actionMode.kind === "transfer" ||
                  actionMode.kind === "release" ||
                  actionMode.kind === "cancel_reservation"
                }
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
              />
            </FormField>

            {(actionMode.kind === "reserve" ||
              actionMode.kind === "allocate" ||
              actionMode.kind === "transfer") && (
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={actionIsolation}
                  onChange={(e) => setActionIsolation(e.target.checked)}
                />
                {t.isolationPrecautionLabel}
              </label>
            )}

            <div className="flex gap-2">
              <Button type="submit" disabled={submitting}>
                {t.submitAction}
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={() => setActionMode(null)}
              >
                {t.cancelAction}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {!board || board.beds.length === 0 ? (
        <EmptyState title={t.noBedsTitle} description={t.noBedsDesc} />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {board.beds.map((bed) => {
            const st = statusLabelAndTone(bed.status, t);
            return (
              <Card key={bed.id} className="flex flex-col justify-between gap-3">
                <div className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-xs font-medium text-muted">
                        {bed.ward_code} · {bed.room_number} · {bed.department_name}
                      </p>
                      <h3 className="text-base font-semibold text-ink">
                        {bed.bed_code} — {bed.bed_label}
                      </h3>
                    </div>
                    <StatusBadge label={st.label} tone={st.tone} />
                  </div>

                  <div className="flex flex-wrap gap-1.5 text-xs">
                    <StatusBadge
                      label={bed.is_clean ? t.cleanPill : t.uncleanBlockedPill}
                      tone={bed.is_clean ? "ok" : "error"}
                    />
                    {bed.is_isolation_bed && (
                      <StatusBadge label={t.isolationBedTag} tone="warn" />
                    )}
                  </div>

                  {bed.active_allocation && (
                    <div className="rounded-lg border border-line bg-canvas p-2.5 text-xs space-y-0.5">
                      <p className="font-semibold text-ink">
                        {bed.active_allocation.patient_name} ({bed.active_allocation.patient_uhid})
                      </p>
                      <p className="text-muted">
                        <code>{bed.active_allocation.allocation_number}</code> ·{" "}
                        {bed.active_allocation.allocation_status}
                        {bed.active_allocation.isolation_precaution ? " · Isolation" : ""}
                      </p>
                    </div>
                  )}

                  {bed.status_reason && (
                    <p className="text-xs text-muted">{bed.status_reason}</p>
                  )}
                </div>

                <div className="flex flex-wrap gap-1.5 pt-1">
                  {bed.status === "available" && bed.is_clean && (
                    <>
                      <Button
                        type="button"
                        onClick={() => setActionMode({ kind: "allocate", bed })}
                      >
                        {t.allocateBtn}
                      </Button>
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() => setActionMode({ kind: "reserve", bed })}
                      >
                        {t.reserveBtn}
                      </Button>
                      {canUpdateStatus && (
                        <>
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => void handleQuickTransition(bed, "request_cleaning")}
                          >
                            {t.reqCleanBtn}
                          </Button>
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => void handleQuickTransition(bed, "set_isolation")}
                          >
                            {t.setIsoBtn}
                          </Button>
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => void handleQuickTransition(bed, "set_maintenance")}
                          >
                            {t.setMaintBtn}
                          </Button>
                        </>
                      )}
                    </>
                  )}

                  {bed.status === "reserved" && (
                    <>
                      <Button
                        type="button"
                        onClick={() => void handleConfirmReservedAllocation(bed)}
                      >
                        {t.confirmResBtn}
                      </Button>
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() => setActionMode({ kind: "cancel_reservation", bed })}
                      >
                        {t.cancelResBtn}
                      </Button>
                    </>
                  )}

                  {bed.status === "occupied" && (
                    <>
                      <Button
                        type="button"
                        onClick={() => {
                          setTransferToBedId(cleanTransferTargets[0]?.id ?? "");
                          setActionMode({ kind: "transfer", bed });
                        }}
                      >
                        {t.transferBtn}
                      </Button>
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() => setActionMode({ kind: "release", bed })}
                      >
                        {t.releaseBtn}
                      </Button>
                    </>
                  )}

                  {(bed.status === "cleaning_required" || bed.status === "cleaning_in_progress") &&
                    canUpdateStatus && (
                      <>
                        {bed.status === "cleaning_required" && (
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => void handleQuickTransition(bed, "start_cleaning")}
                          >
                            {t.startCleanBtn}
                          </Button>
                        )}
                        <Button
                          type="button"
                          onClick={() => void handleQuickTransition(bed, "complete_cleaning")}
                        >
                          {t.doneCleanBtn}
                        </Button>
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => void handleQuickTransition(bed, "set_maintenance")}
                        >
                          {t.setMaintBtn}
                        </Button>
                      </>
                    )}

                  {bed.status === "isolation_blocked" && canUpdateStatus && (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => void handleQuickTransition(bed, "clear_isolation")}
                    >
                      {t.clearIsoBtn}
                    </Button>
                  )}

                  {bed.status === "out_of_service" && canUpdateStatus && (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => void handleQuickTransition(bed, "clear_maintenance")}
                    >
                      {t.clearMaintBtn}
                    </Button>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {canConfigure && showConfigurationSection && (
        <Card className="space-y-5">
          <h3 className="text-base font-semibold">{t.configTitle}</h3>
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            <form onSubmit={(e) => void handleCreateWard(e)} className="space-y-3">
              <h4 className="text-sm font-semibold">{t.createWard}</h4>
              <FormField id="ward-dept" label="Department" required>
                <select
                  id="ward-dept"
                  value={newWardDeptId}
                  onChange={(e) => setNewWardDeptId(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                >
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.code} — {d.name}
                    </option>
                  ))}
                </select>
              </FormField>
              <FormField id="ward-code" label="Ward Code" required>
                <input
                  id="ward-code"
                  value={newWardCode}
                  onChange={(e) => setNewWardCode(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                />
              </FormField>
              <FormField id="ward-name" label="Ward Name" required>
                <input
                  id="ward-name"
                  value={newWardName}
                  onChange={(e) => setNewWardName(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                />
              </FormField>
              <FormField id="ward-type" label="Ward Type">
                <select
                  id="ward-type"
                  value={newWardType}
                  onChange={(e) => setNewWardType(e.target.value as WardType)}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                >
                  <option value="general">General</option>
                  <option value="icu">ICU</option>
                  <option value="emergency">Emergency</option>
                  <option value="isolation">Isolation</option>
                  <option value="maternity">Maternity</option>
                </select>
              </FormField>
              <Button type="submit">{t.createWard}</Button>
            </form>

            <form onSubmit={(e) => void handleCreateRoom(e)} className="space-y-3">
              <h4 className="text-sm font-semibold">{t.createRoom}</h4>
              <FormField id="room-ward" label="Ward" required>
                <select
                  id="room-ward"
                  value={newRoomWardId}
                  onChange={(e) => setNewRoomWardId(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                >
                  {board?.wards.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.code} — {w.name}
                    </option>
                  ))}
                </select>
              </FormField>
              <FormField id="room-number" label="Room Number" required>
                <input
                  id="room-number"
                  value={newRoomNumber}
                  onChange={(e) => setNewRoomNumber(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                />
              </FormField>
              <FormField id="room-type" label="Room Type">
                <select
                  id="room-type"
                  value={newRoomType}
                  onChange={(e) => setNewRoomType(e.target.value as RoomType)}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                >
                  <option value="general_bay">General Bay</option>
                  <option value="semi_private">Semi-Private</option>
                  <option value="private_suite">Private Suite</option>
                  <option value="icu_bay">ICU Bay</option>
                  <option value="isolation_negative">Isolation Negative</option>
                  <option value="observation_er">ER Observation</option>
                </select>
              </FormField>
              <FormField id="room-cap" label="Bed Capacity" required>
                <input
                  id="room-cap"
                  type="number"
                  min={1}
                  max={50}
                  value={newRoomCap}
                  onChange={(e) => setNewRoomCap(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                />
              </FormField>
              <Button type="submit">{t.createRoom}</Button>
            </form>

            <form onSubmit={(e) => void handleCreateBed(e)} className="space-y-3">
              <h4 className="text-sm font-semibold">{t.createBed}</h4>
              <FormField id="bed-room" label="Room" required>
                <select
                  id="bed-room"
                  value={newBedRoomId}
                  onChange={(e) => setNewBedRoomId(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                >
                  {board?.rooms.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.ward_code} / {r.room_number} (cap {r.bed_capacity})
                    </option>
                  ))}
                </select>
              </FormField>
              <FormField id="bed-code" label="Bed Code" required>
                <input
                  id="bed-code"
                  value={newBedCode}
                  onChange={(e) => setNewBedCode(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                />
              </FormField>
              <FormField id="bed-label" label="Bed Label" required>
                <input
                  id="bed-label"
                  value={newBedLabel}
                  onChange={(e) => setNewBedLabel(e.target.value)}
                  required
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                />
              </FormField>
              <FormField id="bed-type" label="Bed Type">
                <select
                  id="bed-type"
                  value={newBedType}
                  onChange={(e) => setNewBedType(e.target.value as BedType)}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
                >
                  <option value="standard">Standard</option>
                  <option value="electric">Electric</option>
                  <option value="icu_ventilator">ICU / Ventilator</option>
                  <option value="er_trolley">ER Trolley</option>
                </select>
              </FormField>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={newBedIso}
                  onChange={(e) => setNewBedIso(e.target.checked)}
                />
                {t.isolationBedTag}
              </label>
              <Button type="submit">{t.createBed}</Button>
            </form>
          </div>
        </Card>
      )}

      {history.length > 0 && (
        <Card className="space-y-3">
          <h3 className="text-base font-semibold">{t.historyTitle}</h3>
          <DataTable
            rows={history}
            rowKey={(item) => item.id}
            columns={[
              {
                key: "time",
                header: t.colTime,
                render: (item) => new Date(item.occurred_at).toLocaleString(),
              },
              {
                key: "no",
                header: t.colTransferNo,
                render: (item) => <code>{item.transfer_number}</code>,
              },
              {
                key: "event",
                header: t.colEvent,
                render: (item) => <code>{item.event_type}</code>,
              },
              {
                key: "beds",
                header: t.colTransition,
                render: (item) =>
                  `${item.from_bed_code ?? "—"} (${item.from_status || "—"}) -> ${item.to_bed_code ?? "—"} (${item.to_status || "—"})`,
              },
              {
                key: "patient",
                header: t.colPatient,
                render: (item) =>
                  item.patient_name ? `${item.patient_name} (${item.patient_uhid ?? ""})` : "—",
              },
              {
                key: "reason",
                header: t.colReason,
                render: (item) => `${item.reason} · ${item.performed_by_name}`,
              },
            ]}
          />
        </Card>
      )}
    </div>
  );
}
