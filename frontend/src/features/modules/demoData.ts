import type { FunctionalModule } from "./moduleRegistry";

export interface DemoRecord {
  id: string;
  values: Record<string, string>;
  status: string;
  updatedAt: string;
}

export interface DemoProfile {
  columns: readonly string[];
  statuses: readonly string[];
  seed: readonly (readonly string[])[];
  actions: readonly string[];
  reusable?: boolean;
}

const PROFILES: Record<string, DemoProfile> = {
  ER: {
    columns: ["Case", "Arrival", "Triage", "Assigned area"],
    statuses: ["Arrived", "Triage review", "Clinician review", "Transferred"],
    actions: [
      "Review triage",
      "Assign clinician review",
      "Mark transfer review",
    ],
    seed: [
      ["DEMO-ER-01", "Walk-in", "Priority review", "Bay A"],
      ["DEMO-ER-02", "Referral", "Routine review", "Waiting area"],
    ],
  },
  IPD: {
    columns: ["Admission", "Ward", "Request", "Readiness"],
    statuses: ["Requested", "Under review", "Ready", "Closed"],
    actions: ["Start admission review", "Review documents", "Mark readiness"],
    seed: [
      ["DEMO-IPD-01", "Ward North", "Elective admission", "Documents pending"],
      ["DEMO-IPD-02", "Ward East", "Observation stay", "Bed review"],
    ],
  },
  BED: {
    columns: ["Bed", "Ward", "Class", "Occupancy"],
    statuses: ["Available", "Reserved", "Occupied", "Cleaning"],
    actions: [
      "Reserve demo bed",
      "Mark demo bed occupied",
      "Send demo bed to cleaning",
      "Return demo bed to available",
    ],
    reusable: true,
    seed: [
      ["DEMO-BED-01", "Ward North", "General", "Available"],
      ["DEMO-BED-02", "Ward North", "General", "Occupied"],
      ["DEMO-BED-03", "Ward East", "Step-down", "Cleaning"],
    ],
  },
  ICU: {
    columns: ["Bay", "Care area", "Observation review", "Readiness"],
    statuses: ["Available", "In use", "Review due", "Cleaning"],
    actions: [
      "Assign demo bay",
      "Open observation review",
      "Mark cleaning review",
      "Mark demo bay available",
    ],
    reusable: true,
    seed: [
      ["DEMO-ICU-01", "Critical care", "Review due", "In use"],
      ["DEMO-ICU-02", "Step-down", "No demo observation", "Available"],
    ],
  },
  OT: {
    columns: ["Session", "Theatre", "Service", "Checklist"],
    statuses: ["Proposed", "Pre-op review", "Ready for review", "Completed"],
    actions: [
      "Open checklist review",
      "Review pre-op items",
      "Mark checklist ready",
    ],
    seed: [
      ["DEMO-OT-01", "Theatre A", "General surgery", "Draft"],
      ["DEMO-OT-02", "Theatre B", "Orthopaedics", "Not started"],
    ],
  },
  MAT: {
    columns: ["Episode", "Care area", "Workflow", "Review"],
    statuses: ["Open", "Care review", "Newborn review", "Closed"],
    actions: [
      "Start maternal review",
      "Open newborn review",
      "Close demo review",
    ],
    seed: [
      ["DEMO-MAT-01", "Maternity", "Maternal review", "Pending"],
      ["DEMO-MAT-02", "Newborn", "Newborn register", "Pending"],
    ],
  },
  INS: {
    columns: ["Claim", "Payer", "Request", "Review"],
    statuses: ["Draft", "Documents review", "Submitted", "Decision recorded"],
    actions: [
      "Review claim documents",
      "Prepare demo submission",
      "Record demo decision",
    ],
    seed: [
      ["DEMO-INS-01", "Demo payer A", "Inpatient estimate", "Draft"],
      ["DEMO-INS-02", "Demo payer B", "Coverage check", "Documents review"],
    ],
  },
  GOV: {
    columns: ["Case", "Scheme", "Request", "Review"],
    statuses: [
      "Draft",
      "Eligibility review",
      "Authorization requested",
      "Decision recorded",
    ],
    actions: [
      "Review scheme eligibility",
      "Prepare demo authorization",
      "Record demo decision",
    ],
    seed: [
      ["DEMO-GOV-01", "Demo scheme A", "Eligibility check", "Draft"],
      ["DEMO-GOV-02", "Demo scheme B", "Authorization", "Eligibility review"],
    ],
  },
  PRO: {
    columns: ["Request", "Category", "Department", "Review"],
    statuses: ["Draft", "Budget review", "Quotation review", "Received"],
    actions: [
      "Submit budget review",
      "Open quotation review",
      "Mark demo receiving",
    ],
    seed: [
      ["DEMO-PRO-01", "Clinical supplies", "Demo ward", "Draft"],
      ["DEMO-PRO-02", "Facilities", "Demo services", "Budget review"],
    ],
  },
  INV: {
    columns: ["Item", "Store", "Unit", "Stock review"],
    statuses: ["In stock", "Reorder review", "On order", "Count review"],
    actions: ["Start reorder review", "Record demo order", "Open stock count"],
    seed: [
      ["DEMO-INV-01", "Demo consumable A", "pack", "In stock"],
      ["DEMO-INV-02", "Demo consumable B", "box", "Reorder review"],
    ],
  },
  MOR: {
    columns: ["Register", "Holding area", "Custody check", "Release review"],
    statuses: [
      "Received",
      "Identity review",
      "Documentation review",
      "Release review",
    ],
    actions: [
      "Open identity review",
      "Open documentation review",
      "Request second release review",
    ],
    seed: [
      [
        "DEMO-MOR-01",
        "Demo holding area A",
        "Pending second check",
        "Documents pending",
      ],
      [
        "DEMO-MOR-02",
        "Demo holding area B",
        "Pending second check",
        "Not started",
      ],
    ],
  },
  TEL: {
    columns: ["Visit", "Clinic", "Request", "Connection"],
    statuses: ["Requested", "Scheduling review", "Scheduled", "Completed"],
    actions: [
      "Review visit request",
      "Schedule demo visit",
      "Complete demo schedule",
    ],
    seed: [
      ["DEMO-TEL-01", "Demo clinic A", "Follow-up request", "Not connected"],
      ["DEMO-TEL-02", "Demo clinic B", "Consultation request", "Not connected"],
    ],
  },
  RUR: {
    columns: ["Outreach", "Service area", "Access need", "Request"],
    statuses: ["Received", "Assistance review", "Scheduled", "Completed"],
    actions: [
      "Review access request",
      "Schedule demo assistance",
      "Complete demo request",
    ],
    seed: [
      ["DEMO-RUR-01", "Demo area A", "Assisted registration", "Received"],
      [
        "DEMO-RUR-02",
        "Demo area B",
        "Accessible appointment",
        "Assistance review",
      ],
    ],
  },
  MRD: {
    columns: ["Request", "Record type", "Purpose", "Disclosure review"],
    statuses: [
      "Received",
      "Identity review",
      "Scope review",
      "Decision recorded",
    ],
    actions: [
      "Start identity review",
      "Review disclosure scope",
      "Record demo decision",
    ],
    seed: [
      ["DEMO-MRD-01", "Visit summary", "Patient access", "Identity review"],
      ["DEMO-MRD-02", "Archive record", "Authorized request", "Scope review"],
    ],
  },
  QLT: {
    columns: ["Incident", "Category", "Area", "Action review"],
    statuses: [
      "Reported",
      "Initial review",
      "Action assigned",
      "Effectiveness review",
    ],
    actions: [
      "Open initial review",
      "Assign demo action",
      "Review demo effectiveness",
    ],
    seed: [
      ["DEMO-QLT-01", "Service process", "Demo clinic", "Initial review"],
      ["DEMO-QLT-02", "Facilities", "Demo area", "Action assigned"],
    ],
  },
  RPT: {
    columns: ["Report", "Period", "Scope", "Refresh"],
    statuses: [
      "Draft",
      "Filter review",
      "Ready to preview",
      "Exported locally",
    ],
    actions: [
      "Review report filters",
      "Prepare local preview",
      "Export demo summary",
    ],
    seed: [
      [
        "DEMO-RPT-01",
        "Current demo period",
        "Appointments",
        "Ready to preview",
      ],
      ["DEMO-RPT-02", "Current demo period", "Operations", "Draft"],
    ],
  },
  SYS: {
    columns: ["Control", "Scope", "Last review", "State"],
    statuses: ["Review required", "In review", "Recorded", "Escalated"],
    actions: [
      "Start backup status review",
      "Record demo review",
      "Mark demo escalation",
    ],
    seed: [
      [
        "Backup status",
        "No provider connected",
        "No provider connected",
        "Review required",
      ],
    ],
  },
};

export function getDemoProfile(code: string): DemoProfile | undefined {
  return PROFILES[code];
}

function storageKey(code: string, scopeId = "standalone") {
  return `nextcare.demo.module.${code}.${encodeURIComponent(scopeId)}.v1`;
}

export function loadDemoRecords(
  module: FunctionalModule,
  scopeId = "standalone",
): DemoRecord[] {
  const profile = PROFILES[module.code];
  if (!profile) return [];
  try {
    const saved = localStorage.getItem(storageKey(module.code, scopeId));
    if (saved) {
      const parsed = JSON.parse(saved) as DemoRecord[];
      if (
        Array.isArray(parsed) &&
        parsed.every(
          (row) =>
            typeof row.id === "string" &&
            typeof row.status === "string" &&
            row.values &&
            typeof row.values === "object",
        )
      )
        return parsed;
    }
  } catch {
    /* Restricted storage falls back to in-memory seed data. */
  }
  return profile.seed.map((cells, index) => ({
    id: `${module.code}-seed-${index + 1}`,
    values: Object.fromEntries(
      profile.columns.map((column, i) => [column, cells[i] ?? ""]),
    ),
    status:
      module.code === "BED"
        ? (cells[profile.columns.length - 1] ?? profile.statuses[0])
        : profile.statuses[0],
    updatedAt: "Demo seed",
  }));
}

export function saveDemoRecords(
  code: string,
  rows: DemoRecord[],
  scopeId: string,
) {
  try {
    localStorage.setItem(storageKey(code, scopeId), JSON.stringify(rows));
  } catch {
    /* The UI stays usable for this session. */
  }
}
