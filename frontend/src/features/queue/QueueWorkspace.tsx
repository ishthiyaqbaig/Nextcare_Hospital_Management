import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import {
  ArrowUpDown,
  Bell,
  CalendarCheck,
  CheckCircle2,
  ExternalLink,
  Link2,
  Monitor,
  RefreshCw,
  SkipForward,
  Volume2,
  XCircle,
} from "lucide-react";

import { DataTable } from "@/components/shared/DataTable";
import { FormField } from "@/components/shared/FormControls";
import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { ApiErrorEnvelope } from "@/lib/api/client";
import { buildWebSocketUrl, type RealtimeEnvelope } from "@/lib/realtime/socket";

import {
  checkInAppointmentApi,
  createAppointmentIdempotencyKey,
  listAppointmentDoctorsApi,
  listAppointmentsApi,
} from "@/features/appointments/api";
import type { AppointmentItem, DoctorProfileItem } from "@/features/appointments/types";
import { listPatientsApi } from "@/features/patients/api";
import type { PatientSummary, PreferredLanguage } from "@/features/patients/types";

import {
  callQueueTokenApi,
  cancelQueueTokenApi,
  createQueueIdempotencyKey,
  createQueueTokenApi,
  ensureWalkInEncounterApi,
  getQueueDisplayApi,
  listQueueDepartmentsApi,
  listQueueTokensApi,
  recallQueueTokenApi,
  skipQueueTokenApi,
  updateQueueTokenPriorityApi,
} from "./api";
import type {
  QueueDepartmentItem,
  QueueDisplayBoard,
  QueueTokenItem,
  QueueTokenStatus,
} from "./types";

function todayIstIso(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

const PRIORITY_LABELS = {
  en: {
    1: "P1 — Emergency",
    2: "P2 — Urgent",
    3: "P3 — Normal",
    4: "P4 — Follow-up",
    5: "P5 — Routine",
  },
  te: {
    1: "P1 — అత్యవసరం",
    2: "P2 — తక్షణ ప్రాధాన్యత",
    3: "P3 — సాధారణం",
    4: "P4 — ఫాలో-అప్",
    5: "P5 — నిత్య సందర్శన",
  },
} as const;

const LABELS = {
  en: {
    heading: "Queue & Token Management",
    subtitle:
      "Manage department-scoped daily OPD queues, appointment check-ins, walk-in tokens, priority ordering, lifecycle transitions, and zero-PHI public display.",
    loadingMasters: "Loading department queue masters...",
    refreshingQueue: "Refreshing queue tokens...",
    deptLabel: "Active department queue",
    openPublicDisplay: "Open Public Lobby Display",
    issueTitle: "Issue walk-in queue token",
    patientLabel: "Patient",
    deptDoctorLabel: "Doctor (optional for walk-in)",
    unassignedDoctor: "Unassigned (department triage)",
    counterLabel: "Allowlisted counter label (optional)",
    priorityLabel: "Priority (1 highest – 5 lowest)",
    issueButton: "Issue token",
    issuingButton: "Issuing...",
    checkInTitle: "Confirmed Appointments Ready for Check-In",
    checkInEmpty: "No confirmed appointments waiting for check-in today in this department.",
    checkInAction: "Check in",
    checkingInAction: "Checking in...",
    tokensTitle: "Department queue worklist",
    searchPlaceholder: "Search token, UHID, or patient",
    dateFilter: "Queue date (IST)",
    allDatesOpt: "All dates",
    todayIstOpt: "Today (IST)",
    statusFilter: "Filter status",
    allStatuses: "All statuses",
    waitingOpt: "Waiting",
    calledOpt: "Called",
    recalledOpt: "Recalled",
    skippedOpt: "Skipped",
    inServiceOpt: "In service",
    completedOpt: "Completed",
    cancelledOpt: "Cancelled",
    activeOnlyLabel: "Active only",
    refreshButton: "Refresh",
    noTokensTitle: "No queue tokens yet",
    noTokensDesc: "Check in a scheduled appointment or issue a walk-in token.",
    boardTitle: "Zero-PHI Queue Display Board",
    boardNote: "Public-safe projection (no patient names, UHIDs, or clinical details).",
    noBoardTokens: "No active tokens on display board.",
    generalQueue: "General Queue",
    callAction: "Call",
    recallAction: "Recall",
    skipAction: "Skip",
    cancelAction: "Cancel",
    priorityAction: "Priority",
    linkEncounterAction: "Link Encounter",
    linkEncounterTitle: "Link Walk-In Encounter",
    assignedDoctorLabel: "Assigned doctor",
    visitTypeLabel: "Visit type",
    visitNew: "New consultation",
    visitFollowUp: "Follow-up",
    visitUrgent: "Urgent",
    operationalReasonLabel: "Operational reason (optional)",
    linkEncounterSubmit: "Confirm link encounter",
    linkingButton: "Linking...",
    skipTitle: "Skip token",
    skipReasonLabel: "Skip reason",
    skipConfirm: "Confirm skip",
    cancelTitle: "Cancel queue token",
    cancelReasonLabel: "Cancellation reason",
    cancelConfirm: "Confirm cancel",
    priorityTitle: "Update token priority",
    priorityReasonLabel: "Escalation / reason (optional)",
    priorityConfirm: "Update priority",
    closeButton: "Close",
    colToken: "Token",
    colPatient: "Patient",
    colDoctorCounter: "Doctor & Counter",
    colPriority: "Priority",
    colStatus: "Status",
    colActions: "Actions",
    encounterLinked: "Encounter linked",
    kpiWaiting: "Waiting",
    kpiCalled: "Called / Recalled",
    kpiInService: "In Service",
    kpiSkipped: "Skipped",
    kpiCompleted: "Completed",
    skipReasonRequired: "Skip reason is required.",
    cancelReasonRequired: "Cancellation reason is required.",
  },
  te: {
    heading: "క్యూ మరియు టోకెన్ నిర్వహణ (Queue Management)",
    subtitle:
      "విభాగాల వారీగా రోజువారీ OPD క్యూ టోకెన్లు, అపాయింట్‌మెంట్ చెక్-ఇన్‌లు, వాక్-ఇన్ టోకెన్లు, ప్రాధాన్యత క్రమం మరియు సురక్షిత డిస్‌ప్లే బోర్డును నిర్వహించండి.",
    loadingMasters: "క్యూ విభాగ వివరాలు లోడ్ అవుతున్నాయి...",
    refreshingQueue: "క్యూ టోకెన్లు రిఫ్రెష్ అవుతున్నాయి...",
    deptLabel: "క్రియాశీల విభాగం క్యూ",
    openPublicDisplay: "పబ్లిక్ లాబీ డిస్‌ప్లే తెరవండి",
    issueTitle: "వాక్-ఇన్ క్యూ టోకెన్ జారీ చేయండి",
    patientLabel: "రోగి (Patient)",
    deptDoctorLabel: "వైద్యుడు (వాక్-ఇన్‌కు ఐచ్ఛికం)",
    unassignedDoctor: "కేటాయించబడని (విభాగం క్యూ)",
    counterLabel: "అనుమతించబడిన కౌంటర్ పేరు (ఐచ్ఛికం)",
    priorityLabel: "ప్రాధాన్యత (1–5)",
    issueButton: "టోకెన్ జారీ చేయండి",
    issuingButton: "జారీ అవుతోంది...",
    checkInTitle: "చెక్-ఇన్‌కు సిద్ధంగా ఉన్న నిర్ధారిత అపాయింట్‌మెంట్లు",
    checkInEmpty: "ఈ విభాగంలో నేడు చెక్-ఇన్‌కు సిద్ధమైన అపాయింట్‌మెంట్లు లేవు.",
    checkInAction: "చెక్-ఇన్",
    checkingInAction: "చెక్-ఇన్ అవుతోంది...",
    tokensTitle: "విభాగం క్యూ జాబితా",
    searchPlaceholder: "టోకెన్, UHID లేదా రోగి పేరు వెతకండి",
    dateFilter: "క్యూ తేదీ (IST)",
    allDatesOpt: "అన్ని తేదీలు",
    todayIstOpt: "నేడు (IST)",
    statusFilter: "స్థితి వడపోత",
    allStatuses: "అన్ని స్థితులు",
    waitingOpt: "వేచి ఉంది",
    calledOpt: "పిలువబడింది",
    recalledOpt: "మళ్లీ పిలువబడింది",
    skippedOpt: "దాటవేయబడింది",
    inServiceOpt: "సేవలో ఉంది",
    completedOpt: "పూర్తయింది",
    cancelledOpt: "రద్దు చేయబడింది",
    activeOnlyLabel: "సక్రియ టోకెన్లు మాత్రమే",
    refreshButton: "రిఫ్రెష్",
    noTokensTitle: "ఇంకా క్యూ టోకెన్లు లేవు",
    noTokensDesc: "నిర్ధారిత అపాయింట్‌మెంట్ను చెక్-ఇన్ చేయండి లేదా వాక్-ఇన్ టోకెన్ జారీ చేయండి.",
    boardTitle: "క్యూ డిస్‌ప్లే బోర్డ్ (Zero-PHI)",
    boardNote: "సురక్షిత ప్రదర్శన (రోగి పేరు లేదా UHID చూపబడదు).",
    noBoardTokens: "డిస్‌ప్లే బోర్డులో సక్రియ టోకెన్లు లేవు.",
    generalQueue: "సాధారణ క్యూ",
    callAction: "పిలువు (Call)",
    recallAction: "మళ్లీ పిలువు (Recall)",
    skipAction: "దాటు (Skip)",
    cancelAction: "రద్దు చేయి",
    priorityAction: "ప్రాధాన్యత",
    linkEncounterAction: "ఎన్కౌంటర్ లింక్",
    linkEncounterTitle: "వాక్-ఇన్ ఎన్కౌంటర్ లింక్",
    assignedDoctorLabel: "వైద్యుడు",
    visitTypeLabel: "సందర్శన రకం",
    visitNew: "కొత్త కన్సల్టేషన్",
    visitFollowUp: "ఫాలో-అప్",
    visitUrgent: "అత్యవసరం",
    operationalReasonLabel: "కారణం (ఐచ్ఛికం)",
    linkEncounterSubmit: "ఎన్కౌంటర్ లింక్ నిర్ధారించండి",
    linkingButton: "లింక్ అవుతోంది...",
    skipTitle: "టోకెన్ దాటవేత",
    skipReasonLabel: "దాటవేత కారణం",
    skipConfirm: "దాటవేత నిర్ధారించండి",
    cancelTitle: "క్యూ టోకెన్ రద్దు",
    cancelReasonLabel: "రద్దు కారణం",
    cancelConfirm: "రద్దు నిర్ధారించండి",
    priorityTitle: "ప్రాధాన్యత మార్పు",
    priorityReasonLabel: "కారణం (ఐచ్ఛికం)",
    priorityConfirm: "ప్రాధాన్యత సేవ్ చేయండి",
    closeButton: "మూసివేయి",
    colToken: "టోకెన్",
    colPatient: "రోగి",
    colDoctorCounter: "వైద్యుడు & కౌంటర్",
    colPriority: "ప్రాధాన్యత",
    colStatus: "స్థితి",
    colActions: "చర్యలు",
    encounterLinked: "ఎన్కౌంటర్ లింక్ అయింది",
    kpiWaiting: "వేచి ఉన్నవి",
    kpiCalled: "పిలువబడినవి",
    kpiInService: "సేవలో",
    kpiSkipped: "దాటినవి",
    kpiCompleted: "పూర్తయినవి",
    skipReasonRequired: "దాటవేత కారణం తప్పనిసరి.",
    cancelReasonRequired: "రద్దు కారణం తప్పనిసరి.",
  },
};

function extractErr(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const apiErr = err as ApiErrorEnvelope;
    return apiErr.error?.message || "Queue request failed.";
  }
  return "Unable to reach NextCare Queue API.";
}

function tokenTone(status: QueueTokenStatus): "ok" | "warn" | "error" | "neutral" {
  switch (status) {
    case "called":
    case "recalled":
    case "in_service":
    case "completed":
      return "ok";
    case "waiting":
    case "skipped":
      return "warn";
    case "cancelled":
      return "error";
    default:
      return "neutral";
  }
}

function priorityTone(prio: number): "ok" | "warn" | "error" | "neutral" {
  if (prio === 1) return "error";
  if (prio === 2) return "warn";
  if (prio === 3) return "ok";
  return "neutral";
}

export function QueueWorkspace({
  language = "en",
}: {
  language?: PreferredLanguage;
}) {
  const t = LABELS[language];
  const prioMap = PRIORITY_LABELS[language];

  const [departments, setDepartments] = useState<QueueDepartmentItem[]>([]);
  const [selectedDeptId, setSelectedDeptId] = useState("");
  const [doctors, setDoctors] = useState<DoctorProfileItem[]>([]);
  const [patients, setPatients] = useState<PatientSummary[]>([]);
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [selectedDoctorId, setSelectedDoctorId] = useState("");
  const [selectedCounterLabel, setSelectedCounterLabel] = useState("");
  const [priority, setPriority] = useState(3);

  const [tokens, setTokens] = useState<QueueTokenItem[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [confirmedAppts, setConfirmedAppts] = useState<AppointmentItem[]>([]);
  const [checkingInId, setCheckingInId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [queueDateFilter, setQueueDateFilter] = useState<string>(todayIstIso);
  const [searchTerm, setSearchTerm] = useState("");
  const [activeOnly, setActiveOnly] = useState(false);
  const [board, setBoard] = useState<QueueDisplayBoard | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const [loadingInit, setLoadingInit] = useState(true);
  const [loadingQueue, setLoadingQueue] = useState(false);
  const [issuing, setIssuing] = useState(false);
  const [skipTarget, setSkipTarget] = useState<QueueTokenItem | null>(null);
  const [skipReason, setSkipReason] = useState("");
  const [cancelTarget, setCancelTarget] = useState<QueueTokenItem | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [priorityTarget, setPriorityTarget] = useState<QueueTokenItem | null>(null);
  const [priorityDraft, setPriorityDraft] = useState(3);
  const [priorityReason, setPriorityReason] = useState("");
  const [linkTarget, setLinkTarget] = useState<QueueTokenItem | null>(null);
  const [linkDoctorId, setLinkDoctorId] = useState("");
  const [linkVisitType, setLinkVisitType] = useState<"new" | "follow_up" | "urgent">("new");
  const [linkReason, setLinkReason] = useState("");
  const [linkingEncounter, setLinkingEncounter] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const createIdempRef = useRef<{ fp: string; key: string } | null>(null);

  const effectiveDepartments = useMemo<QueueDepartmentItem[]>(() => {
    if (departments.length > 0) return departments;
    const seen = new Map<string, QueueDepartmentItem>();
    for (const d of doctors) {
      if (!seen.has(d.department_id)) {
        seen.set(d.department_id, {
          id: d.department_id,
          code: d.department_code,
          name: d.department_name,
          allows_appointments: true,
          approved_counters: [],
        });
      }
    }
    return Array.from(seen.values());
  }, [departments, doctors]);

  const activeDeptId = selectedDeptId || effectiveDepartments[0]?.id || doctors[0]?.department_id;

  const deptDoctors = useMemo(
    () =>
      activeDeptId
        ? doctors.filter((d) => d.department_id === activeDeptId)
        : doctors,
    [doctors, activeDeptId],
  );

  const selectedDoctor = deptDoctors.find((d) => d.id === selectedDoctorId) || deptDoctors[0] || null;

  const approvedCounters = useMemo(() => {
    const fromDept = effectiveDepartments.find((d) => d.id === activeDeptId)?.approved_counters;
    if (fromDept && fromDept.length > 0) return fromDept;
    return board?.approved_counters || [];
  }, [effectiveDepartments, activeDeptId, board]);

  const loadMasters = useCallback(async () => {
    setLoadingInit(true);
    try {
      const [docRes, patRes, deptRes] = await Promise.all([
        listAppointmentDoctorsApi({ available_only: true, page_size: 50 }),
        listPatientsApi({ page_size: 30 }),
        listQueueDepartmentsApi().catch(() => ({ data: [] as QueueDepartmentItem[] })),
      ]);
      setDoctors(docRes.items);
      setDepartments(deptRes.data);
      const initialDeptId =
        deptRes.data[0]?.id || docRes.items[0]?.department_id || "";
      if (initialDeptId) {
        setSelectedDeptId((prev) => prev || initialDeptId);
      }
      if (docRes.items.length > 0) {
        const firstDocId = docRes.items[0].id;
        setSelectedDoctorId((prev) => prev || firstDocId);
      }
      setPatients(patRes.data);
      if (patRes.data.length > 0) {
        const firstPatId = patRes.data[0].id;
        setSelectedPatientId((prev) => prev || firstPatId);
      }
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setLoadingInit(false);
    }
  }, []);

  const loadQueueAndBoard = useCallback(async () => {
    setLoadingQueue(true);
    try {
      const [tokRes, boardRes, apptRes] = await Promise.all([
        listQueueTokensApi({
          department_id: activeDeptId,
          status: statusFilter || undefined,
          queue_date: queueDateFilter || undefined,
          active_only: activeOnly || undefined,
          search: searchTerm.trim() || undefined,
          ordering: "priority",
          page_size: 50,
        }),
        getQueueDisplayApi({
          department_id: activeDeptId,
          queue_date: queueDateFilter || undefined,
        }),
        listAppointmentsApi({
          department_id: activeDeptId,
          status: "confirmed",
          date: todayIstIso(),
          page_size: 20,
        }).catch(() => ({ items: [] as AppointmentItem[], totalCount: 0 })),
      ]);
      setTokens(tokRes.items);
      setTotalCount(tokRes.totalCount);
      setBoard(boardRes.data);
      setConfirmedAppts(apptRes.items);
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setLoadingQueue(false);
    }
  }, [activeDeptId, statusFilter, queueDateFilter, activeOnly, searchTerm]);

  useEffect(() => {
    void loadMasters();
  }, [loadMasters]);

  useEffect(() => {
    if (loadingInit) return;
    void loadQueueAndBoard();
  }, [loadQueueAndBoard, loadingInit]);

  useEffect(() => {
    if (typeof WebSocket === "undefined") return;
    let socket: WebSocket | null = null;
    try {
      socket = new WebSocket(buildWebSocketUrl("/workspace/reception/"));
    } catch {
      return;
    }
    socket.onopen = () => {
      setWsConnected(true);
      void loadQueueAndBoard();
    };
    socket.onmessage = (event) => {
      try {
        const msg = JSON.parse(String(event.data)) as RealtimeEnvelope;
        if (
          msg.event_type?.startsWith("queue.token.") ||
          msg.event_type === "appointment.status_changed"
        ) {
          void loadQueueAndBoard();
        }
      } catch {
        // Ignore malformed non-JSON control messages
      }
    };
    socket.onclose = () => {
      setWsConnected(false);
    };
    return () => {
      socket?.close();
    };
  }, [loadQueueAndBoard]);

  const handleIssueToken = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    if (!selectedPatientId || !activeDeptId) {
      setError("Select patient and department/doctor to issue a queue token.");
      return;
    }
    const chosenDoctor =
      selectedDoctorId === "__unassigned__"
        ? null
        : selectedDoctor?.id || null;
    const payload = {
      patient_id: selectedPatientId,
      department_id: activeDeptId,
      doctor_id: chosenDoctor,
      priority,
      counter_label: selectedCounterLabel.trim() || undefined,
    };
    const fp = JSON.stringify(payload);
    if (!createIdempRef.current || createIdempRef.current.fp !== fp) {
      createIdempRef.current = {
        fp,
        key: createQueueIdempotencyKey("token"),
      };
    }
    setIssuing(true);
    try {
      const res = await createQueueTokenApi(payload, createIdempRef.current.key);
      createIdempRef.current = null;
      setNotice(`Token ${res.data.display_token} issued (${res.data.status}).`);
      await loadQueueAndBoard();
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setIssuing(false);
    }
  };

  const handleCheckInAppt = async (appt: AppointmentItem) => {
    setError(null);
    setNotice(null);
    setCheckingInId(appt.id);
    try {
      const res = await checkInAppointmentApi(
        appt.id,
        { counter_label: selectedCounterLabel.trim() || undefined },
        createAppointmentIdempotencyKey("que-checkin"),
      );
      setNotice(
        `Checked in ${appt.appointment_number}: ${res.data.display_token}.`,
      );
      await loadQueueAndBoard();
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setCheckingInId(null);
    }
  };

  const handleCall = async (token: QueueTokenItem) => {
    setError(null);
    setNotice(null);
    try {
      const res = await callQueueTokenApi(token.id, {
        counter_label: selectedCounterLabel.trim() || undefined,
        expected_version: token.version,
      });
      setNotice(`Token ${res.data.display_token} called.`);
      await loadQueueAndBoard();
    } catch (err) {
      setError(extractErr(err));
    }
  };

  const handleRecall = async (token: QueueTokenItem) => {
    setError(null);
    setNotice(null);
    try {
      const res = await recallQueueTokenApi(token.id, {
        counter_label: selectedCounterLabel.trim() || undefined,
        expected_version: token.version,
      });
      setNotice(`Token ${res.data.display_token} recalled.`);
      await loadQueueAndBoard();
    } catch (err) {
      setError(extractErr(err));
    }
  };

  const handleConfirmSkip = async (e: FormEvent) => {
    e.preventDefault();
    if (!skipTarget) return;
    const cleaned = skipReason.trim();
    if (!cleaned) {
      setError(t.skipReasonRequired);
      return;
    }
    setError(null);
    try {
      const res = await skipQueueTokenApi(skipTarget.id, {
        reason: cleaned,
        expected_version: skipTarget.version,
      });
      setSkipTarget(null);
      setSkipReason("");
      setNotice(`Token ${res.data.display_token} marked skipped.`);
      await loadQueueAndBoard();
    } catch (err) {
      setError(extractErr(err));
    }
  };

  const handleConfirmCancel = async (e: FormEvent) => {
    e.preventDefault();
    if (!cancelTarget) return;
    const cleaned = cancelReason.trim();
    if (!cleaned) {
      setError(t.cancelReasonRequired);
      return;
    }
    setError(null);
    try {
      const res = await cancelQueueTokenApi(
        cancelTarget.id,
        {
          reason: cleaned,
          expected_version: cancelTarget.version,
        },
        createQueueIdempotencyKey("cancel"),
      );
      setCancelTarget(null);
      setCancelReason("");
      setNotice(`Token ${res.data.display_token} cancelled.`);
      await loadQueueAndBoard();
    } catch (err) {
      setError(extractErr(err));
    }
  };

  const handleConfirmPriority = async (e: FormEvent) => {
    e.preventDefault();
    if (!priorityTarget) return;
    setError(null);
    try {
      const res = await updateQueueTokenPriorityApi(priorityTarget.id, {
        priority: priorityDraft,
        reason: priorityReason.trim(),
        expected_version: priorityTarget.version,
      });
      setPriorityTarget(null);
      setPriorityReason("");
      setNotice(
        `Token ${res.data.display_token} priority updated to P${res.data.priority}.`,
      );
      await loadQueueAndBoard();
    } catch (err) {
      setError(extractErr(err));
    }
  };

  const handleOpenLinkEncounter = (token: QueueTokenItem) => {
    setLinkTarget(token);
    setLinkDoctorId(token.doctor_id || deptDoctors[0]?.id || "");
    setLinkVisitType("new");
    setLinkReason("");
    setError(null);
  };

  const handleConfirmLinkEncounter = async (e: FormEvent) => {
    e.preventDefault();
    if (!linkTarget) return;
    setError(null);
    setNotice(null);
    const chosenDoctor = linkDoctorId || linkTarget.doctor_id || undefined;
    if (!linkTarget.doctor_id && !chosenDoctor) {
      setError("Select a doctor before linking an encounter to this walk-in token.");
      return;
    }
    setLinkingEncounter(true);
    try {
      const res = await ensureWalkInEncounterApi(
        linkTarget.id,
        {
          doctor_id: chosenDoctor,
          visit_type: linkVisitType,
          reason: linkReason.trim(),
          expected_version: linkTarget.version,
        },
        createQueueIdempotencyKey("walkin-enc"),
      );
      setLinkTarget(null);
      setNotice(
        `Encounter ${res.data.encounter_number} linked to ${res.data.queue_token.display_token}.`,
      );
      await loadQueueAndBoard();
    } catch (err) {
      setError(extractErr(err));
    } finally {
      setLinkingEncounter(false);
    }
  };

  if (loadingInit) {
    return <LoadingState message={t.loadingMasters} />;
  }

  return (
    <div className="space-y-6">
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Bell className="h-5 w-5 text-primary" aria-hidden="true" />
            <h2 className="text-lg font-bold text-ink">{t.heading}</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge
              label={wsConnected ? "Live WS Sync" : "REST Sync Ready"}
              tone={wsConnected ? "ok" : "neutral"}
            />
            <a
              href="/queue-display"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-primary"
            >
              <Monitor className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              {t.openPublicDisplay}
              <ExternalLink className="h-3 w-3 text-muted" aria-hidden="true" />
            </a>
          </div>
        </div>
        <p className="text-sm text-muted">{t.subtitle}</p>

        {effectiveDepartments.length > 0 && (
          <div className="flex flex-wrap items-center gap-3 border-t border-line pt-3">
            <label htmlFor="que-active-dept" className="text-xs font-semibold text-muted">
              {t.deptLabel}
            </label>
            <select
              id="que-active-dept"
              value={activeDeptId || ""}
              onChange={(e) => {
                setSelectedDeptId(e.target.value);
                setSelectedDoctorId("");
              }}
              className="rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              {effectiveDepartments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.code})
                </option>
              ))}
            </select>
          </div>
        )}
      </Card>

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

      {board?.summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          <Card className="space-y-1">
            <p className="text-xs uppercase tracking-wide text-muted">{t.kpiWaiting}</p>
            <p className="text-2xl font-bold text-ink">{board.summary.waiting}</p>
          </Card>
          <Card className="space-y-1">
            <p className="text-xs uppercase tracking-wide text-muted">{t.kpiCalled}</p>
            <p className="text-2xl font-bold text-ink">
              {board.summary.called + board.summary.recalled}
            </p>
          </Card>
          <Card className="space-y-1">
            <p className="text-xs uppercase tracking-wide text-muted">{t.kpiInService}</p>
            <p className="text-2xl font-bold text-ink">{board.summary.in_service}</p>
          </Card>
          <Card className="space-y-1">
            <p className="text-xs uppercase tracking-wide text-muted">{t.kpiSkipped}</p>
            <p className="text-2xl font-bold text-ink">{board.summary.skipped}</p>
          </Card>
          <Card className="space-y-1">
            <p className="text-xs uppercase tracking-wide text-muted">{t.kpiCompleted}</p>
            <p className="text-2xl font-bold text-ink">{board.summary.completed}</p>
          </Card>
        </div>
      )}

      <Card className="space-y-4">
        <h3 className="text-base font-semibold text-ink">{t.issueTitle}</h3>
        <form onSubmit={(e) => void handleIssueToken(e)} className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <FormField id="que-patient-id" label={t.patientLabel} required>
            <select
              id="que-patient-id"
              value={selectedPatientId}
              onChange={(e) => setSelectedPatientId(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
            >
              {patients.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.uhid} — {p.full_name}
                </option>
              ))}
            </select>
          </FormField>

          <FormField id="que-doctor-id" label={t.deptDoctorLabel}>
            <select
              id="que-doctor-id"
              value={selectedDoctorId || (deptDoctors[0]?.id ?? "__unassigned__")}
              onChange={(e) => setSelectedDoctorId(e.target.value)}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
            >
              <option value="__unassigned__">{t.unassignedDoctor}</option>
              {deptDoctors.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.display_name} ({d.department_name})
                </option>
              ))}
            </select>
          </FormField>

          <FormField id="que-counter-label" label={t.counterLabel}>
            <input
              id="que-counter-label"
              type="text"
              maxLength={40}
              list="que-approved-counters-list"
              value={selectedCounterLabel}
              onChange={(e) => setSelectedCounterLabel(e.target.value)}
              placeholder={approvedCounters[0] || "OPD Room 1"}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
            />
            <datalist id="que-approved-counters-list">
              {approvedCounters.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </FormField>

          <FormField id="que-priority" label={t.priorityLabel}>
            <select
              id="que-priority"
              value={priority}
              onChange={(e) => setPriority(Number(e.target.value))}
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
            >
              <option value={1}>{prioMap[1]}</option>
              <option value={2}>{prioMap[2]}</option>
              <option value={3}>{prioMap[3]}</option>
              <option value={4}>{prioMap[4]}</option>
              <option value={5}>{prioMap[5]}</option>
            </select>
          </FormField>

          <div className="md:col-span-2 flex justify-end">
            <Button type="submit" disabled={issuing || !selectedPatientId || !activeDeptId}>
              {issuing ? t.issuingButton : t.issueButton}
            </Button>
          </div>
        </form>
      </Card>

      {confirmedAppts.length > 0 && (
        <Card className="space-y-3">
          <div className="flex items-center gap-2">
            <CalendarCheck className="h-4 w-4 text-primary" aria-hidden="true" />
            <h3 className="text-base font-semibold text-ink">
              {t.checkInTitle} ({confirmedAppts.length})
            </h3>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {confirmedAppts.map((appt) => (
              <div
                key={appt.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-canvas p-3"
              >
                <div>
                  <div className="font-mono text-sm font-semibold text-ink">
                    {appt.appointment_number} • {appt.patient_name}
                  </div>
                  <div className="text-xs text-muted">
                    {appt.uhid} • {appt.doctor_name} • {appt.visit_type}
                  </div>
                </div>
                <Button
                  type="button"
                  disabled={checkingInId === appt.id}
                  onClick={() => void handleCheckInAppt(appt)}
                >
                  {checkingInId === appt.id ? t.checkingInAction : t.checkInAction}
                </Button>
              </div>
            ))}
          </div>
        </Card>
      )}

      {linkTarget && (
        <Card className="space-y-3 border-primary">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-ink">
              {t.linkEncounterTitle} — {linkTarget.display_token}
            </h3>
            <Button
              type="button"
              variant="secondary"
              onClick={() => setLinkTarget(null)}
            >
              {t.closeButton}
            </Button>
          </div>
          <form
            onSubmit={(e) => void handleConfirmLinkEncounter(e)}
            className="grid grid-cols-1 gap-3 md:grid-cols-3"
          >
            <FormField id="que-link-doctor" label={t.assignedDoctorLabel} required>
              <select
                id="que-link-doctor"
                value={linkDoctorId}
                disabled={Boolean(linkTarget.doctor_id)}
                onChange={(e) => setLinkDoctorId(e.target.value)}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink disabled:opacity-60"
              >
                {doctors
                  .filter((d) => d.department_id === linkTarget.department_id)
                  .map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.display_name} ({d.department_code})
                    </option>
                  ))}
              </select>
            </FormField>

            <FormField id="que-link-visit-type" label={t.visitTypeLabel}>
              <select
                id="que-link-visit-type"
                value={linkVisitType}
                onChange={(e) =>
                  setLinkVisitType(
                    e.target.value as "new" | "follow_up" | "urgent",
                  )
                }
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
              >
                <option value="new">{t.visitNew}</option>
                <option value="follow_up">{t.visitFollowUp}</option>
                <option value="urgent">{t.visitUrgent}</option>
              </select>
            </FormField>

            <FormField id="que-link-reason" label={t.operationalReasonLabel}>
              <input
                id="que-link-reason"
                type="text"
                maxLength={300}
                value={linkReason}
                onChange={(e) => setLinkReason(e.target.value)}
                placeholder="Walk-in chief complaint summary"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
              />
            </FormField>

            <div className="md:col-span-3 flex justify-end">
              <Button type="submit" disabled={linkingEncounter}>
                {linkingEncounter ? t.linkingButton : t.linkEncounterSubmit}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {skipTarget && (
        <Card className="space-y-3 border-amber-300">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-ink">
              {t.skipTitle} {skipTarget.display_token}
            </h3>
            <Button type="button" variant="secondary" onClick={() => setSkipTarget(null)}>
              {t.closeButton}
            </Button>
          </div>
          <form onSubmit={(e) => void handleConfirmSkip(e)} className="space-y-3">
            <FormField id="que-skip-reason" label={t.skipReasonLabel} required>
              <input
                id="que-skip-reason"
                type="text"
                value={skipReason}
                onChange={(e) => setSkipReason(e.target.value)}
                placeholder="Reason token was skipped"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
              />
            </FormField>
            <div className="flex justify-end">
              <Button type="submit">{t.skipConfirm}</Button>
            </div>
          </form>
        </Card>
      )}

      {cancelTarget && (
        <Card className="space-y-3 border-red-300">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-ink">
              {t.cancelTitle} — {cancelTarget.display_token}
            </h3>
            <Button type="button" variant="secondary" onClick={() => setCancelTarget(null)}>
              {t.closeButton}
            </Button>
          </div>
          <form onSubmit={(e) => void handleConfirmCancel(e)} className="space-y-3">
            <FormField id="que-cancel-reason" label={t.cancelReasonLabel} required>
              <input
                id="que-cancel-reason"
                type="text"
                maxLength={300}
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
                placeholder="Patient requested cancellation / left OPD"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
              />
            </FormField>
            <div className="flex justify-end">
              <Button type="submit">{t.cancelConfirm}</Button>
            </div>
          </form>
        </Card>
      )}

      {priorityTarget && (
        <Card className="space-y-3 border-primary">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-ink">
              {t.priorityTitle} — {priorityTarget.display_token}
            </h3>
            <Button type="button" variant="secondary" onClick={() => setPriorityTarget(null)}>
              {t.closeButton}
            </Button>
          </div>
          <form
            onSubmit={(e) => void handleConfirmPriority(e)}
            className="grid grid-cols-1 gap-3 md:grid-cols-2"
          >
            <FormField id="que-priority-edit" label={t.priorityLabel} required>
              <select
                id="que-priority-edit"
                value={priorityDraft}
                onChange={(e) => setPriorityDraft(Number(e.target.value))}
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
              >
                <option value={1}>{prioMap[1]}</option>
                <option value={2}>{prioMap[2]}</option>
                <option value={3}>{prioMap[3]}</option>
                <option value={4}>{prioMap[4]}</option>
                <option value={5}>{prioMap[5]}</option>
              </select>
            </FormField>
            <FormField id="que-priority-reason" label={t.priorityReasonLabel}>
              <input
                id="que-priority-reason"
                type="text"
                maxLength={300}
                value={priorityReason}
                onChange={(e) => setPriorityReason(e.target.value)}
                placeholder="Clinical triage urgency upgrade"
                className="w-full rounded-lg border border-line bg-canvas px-3 py-2 text-sm text-ink"
              />
            </FormField>
            <div className="md:col-span-2 flex justify-end">
              <Button type="submit">{t.priorityConfirm}</Button>
            </div>
          </form>
        </Card>
      )}

      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-base font-semibold text-ink">
            {t.tokensTitle} ({totalCount})
          </h3>
          <div className="flex flex-wrap items-center gap-2">
            <input
              id="que-search"
              type="search"
              aria-label={t.searchPlaceholder}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder={t.searchPlaceholder}
              className="rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
            />
            <input
              aria-label={t.dateFilter}
              type="date"
              value={queueDateFilter}
              onChange={(e) => setQueueDateFilter(e.target.value)}
              className="rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-sm text-ink"
            />
            <Button
              type="button"
              variant="secondary"
              onClick={() =>
                setQueueDateFilter((prev) => (prev ? "" : todayIstIso()))
              }
            >
              {queueDateFilter ? t.allDatesOpt : t.todayIstOpt}
            </Button>
            <select
              aria-label={t.statusFilter}
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm text-ink"
            >
              <option value="">{t.allStatuses}</option>
              <option value="waiting">{t.waitingOpt}</option>
              <option value="called">{t.calledOpt}</option>
              <option value="recalled">{t.recalledOpt}</option>
              <option value="skipped">{t.skippedOpt}</option>
              <option value="in_service">{t.inServiceOpt}</option>
              <option value="completed">{t.completedOpt}</option>
              <option value="cancelled">{t.cancelledOpt}</option>
            </select>
            <label className="inline-flex items-center gap-1.5 text-xs font-medium text-ink">
              <input
                type="checkbox"
                checked={activeOnly}
                onChange={(e) => setActiveOnly(e.target.checked)}
              />
              {t.activeOnlyLabel}
            </label>
            <Button type="button" variant="secondary" onClick={() => void loadQueueAndBoard()}>
              <RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" />
              {t.refreshButton}
            </Button>
          </div>
        </div>

        {loadingQueue ? (
          <LoadingState message={t.refreshingQueue} />
        ) : tokens.length === 0 ? (
          <EmptyState title={t.noTokensTitle} description={t.noTokensDesc} />
        ) : (
          <DataTable
            rows={tokens}
            rowKey={(r) => r.id}
            columns={[
              {
                key: "token",
                header: t.colToken,
                render: (r) => <span className="font-mono font-semibold">{r.display_token}</span>,
              },
              {
                key: "priority",
                header: t.colPriority,
                render: (r) => (
                  <StatusBadge label={`P${r.priority}`} tone={priorityTone(r.priority)} />
                ),
              },
              {
                key: "patient",
                header: t.colPatient,
                render: (r) => (
                  <div>
                    <div className="font-medium text-ink">{r.patient_name}</div>
                    <div className="text-xs text-muted">{r.uhid}</div>
                  </div>
                ),
              },
              {
                key: "counter",
                header: t.colDoctorCounter,
                render: (r) => (
                  <div>
                    <div className="text-xs font-medium text-ink">{r.doctor_name || t.unassignedDoctor}</div>
                    <div className="text-xs text-muted">{r.counter_label || "—"}</div>
                  </div>
                ),
              },
              {
                key: "status",
                header: t.colStatus,
                render: (r) => (
                  <div className="flex flex-col gap-1">
                    <StatusBadge label={r.status} tone={tokenTone(r.status)} />
                    {r.encounter_id && (
                      <span className="text-[11px] font-medium text-emerald-700 dark:text-emerald-300">
                        {t.encounterLinked}
                      </span>
                    )}
                  </div>
                ),
              },
              {
                key: "actions",
                header: t.colActions,
                render: (r) => (
                  <div className="flex flex-wrap gap-2">
                    {!r.encounter_id &&
                      r.status !== "completed" &&
                      r.status !== "cancelled" && (
                        <Button
                          type="button"
                          variant="default"
                          onClick={() => handleOpenLinkEncounter(r)}
                        >
                          <Link2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                          {t.linkEncounterAction}
                        </Button>
                      )}
                    {r.status === "waiting" && (
                      <Button type="button" variant="secondary" onClick={() => void handleCall(r)}>
                        <Volume2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                        {t.callAction}
                      </Button>
                    )}
                    {(r.status === "called" || r.status === "skipped") && (
                      <Button type="button" variant="secondary" onClick={() => void handleRecall(r)}>
                        {t.recallAction}
                      </Button>
                    )}
                    {(r.status === "waiting" || r.status === "called" || r.status === "recalled") && (
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() => {
                          setSkipTarget(r);
                          setSkipReason("");
                        }}
                      >
                        <SkipForward className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                        {t.skipAction}
                      </Button>
                    )}
                    {(r.status === "waiting" ||
                      r.status === "called" ||
                      r.status === "recalled" ||
                      r.status === "skipped") && (
                      <>
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => {
                            setPriorityTarget(r);
                            setPriorityDraft(r.priority);
                            setPriorityReason("");
                          }}
                        >
                          <ArrowUpDown className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                          {t.priorityAction}
                        </Button>
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => {
                            setCancelTarget(r);
                            setCancelReason("");
                          }}
                        >
                          <XCircle className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                          {t.cancelAction}
                        </Button>
                      </>
                    )}
                  </div>
                ),
              },
            ]}
          />
        )}
      </Card>

      <Card className="space-y-3" aria-label={t.boardTitle}>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Monitor className="h-4 w-4 text-primary" aria-hidden="true" />
            <h3 className="text-base font-semibold text-ink">{t.boardTitle}</h3>
          </div>
          {board && <span className="text-xs text-muted">{board.department_name}</span>}
        </div>
        <p className="text-xs text-muted">{t.boardNote}</p>

        {!board || board.tokens.length === 0 ? (
          <p className="text-sm text-muted">{t.noBoardTokens}</p>
        ) : (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3">
            {board.tokens.map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between rounded-xl border border-line bg-canvas p-3"
              >
                <div>
                  <div className="font-mono text-base font-bold text-ink">
                    {item.display_token}
                  </div>
                  <div className="text-xs text-muted">
                    {item.counter_label || t.generalQueue}
                  </div>
                </div>
                <div className="flex items-center gap-1.5">
                  <StatusBadge label={`P${item.priority}`} tone={priorityTone(item.priority)} />
                  <StatusBadge label={item.status} tone={tokenTone(item.status)} />
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
