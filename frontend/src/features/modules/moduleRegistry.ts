export type ModuleIntegration = "api" | "partial" | "demo" | "public" | "backend-only";

export interface FunctionalModule {
  code: string;
  name: string;
  description: string;
  portalSlug: string;
  screens: readonly string[];
  integration: ModuleIntegration;
  sourceNote: string;
}

export interface EffectivePermission {
  module_code: string;
  resource_code: string;
  action: string;
  scope_type: string;
}

const MODULE_PERMISSION_CODES: Readonly<Record<string, string>> = {
  PAT: "FR-PAT",
  APT: "FR-APT",
  QUE: "FR-QUE",
  OPD: "FR-OPD",
  EMR: "FR-EMR",
  RX: "FR-RX",
  PHM: "FR-PHM",
  POR: "FR-POR",
};

export function modulePermissionCode(code: string): string {
  return MODULE_PERMISSION_CODES[code.toUpperCase()] ?? `FR-${code.toUpperCase()}`;
}

export function hasEffectiveModulePermission(
  code: string,
  permissions: readonly EffectivePermission[],
): boolean {
  const permissionCode = modulePermissionCode(code);
  return permissions.some(
    (permission) => permission.module_code === permissionCode && permission.action === "view",
  );
}

// This register separates frontend connectivity from backend availability.
// "demo" means the frontend route is still a local synthetic preview; it does
// not mean the consolidated backend lacks the module/API.
export const FUNCTIONAL_MODULES: readonly FunctionalModule[] = [
  {
    code: "ADM",
    name: "Hospital Administration",
    description: "Hospital settings and department directory",
    portalSlug: "administration",
    screens: ["Hospital settings", "Department directory"],
    integration: "api",
    sourceNote: "Administration API",
  },
  {
    code: "IAM",
    name: "User Management & Access Control",
    description: "User accounts, roles and access review",
    portalSlug: "administration",
    screens: ["User accounts", "Access review"],
    integration: "api",
    sourceNote:
      "IAM and administration APIs; effective module-level permission contract is absent",
  },
  {
    code: "PAT",
    name: "Patient Registration & Management",
    description: "Patient registration and authorized directory",
    portalSlug: "reception",
    screens: ["Patient directory", "Registration"],
    integration: "api",
    sourceNote: "Patient API",
  },
  {
    code: "APT",
    name: "Appointment Management",
    description: "Appointment calendar and booking requests",
    portalSlug: "reception",
    screens: ["Appointment calendar", "Booking requests"],
    integration: "api",
    sourceNote: "Appointments API",
  },
  {
    code: "QUE",
    name: "Queue & Token Management",
    description: "Token board and waiting queue",
    portalSlug: "reception",
    screens: ["Token board", "Waiting queue"],
    integration: "api",
    sourceNote: "Queue API",
  },
  {
    code: "OPD",
    name: "Outpatient Department Management",
    description: "Consultation queue and visit workflows",
    portalSlug: "doctor",
    screens: ["Consultation queue", "Visit notes"],
    integration: "api",
    sourceNote: "OPD API",
  },
  {
    code: "EMR",
    name: "Electronic Medical Records",
    description: "Encounter history and clinical records",
    portalSlug: "doctor",
    screens: ["Clinical timeline", "Allergies"],
    integration: "api",
    sourceNote: "EMR API; record access remains encounter and role scoped",
  },
  {
    code: "RX",
    name: "Prescription Management",
    description: "Medication orders and prescription review",
    portalSlug: "doctor",
    screens: ["Prescription review", "Medication orders"],
    integration: "api",
    sourceNote: "Prescription API",
  },
  {
    code: "ER",
    name: "Emergency & Casualty Management",
    description: "Emergency triage and census",
    portalSlug: "emergency",
    screens: ["Triage board", "Emergency census"],
    integration: "demo",
    sourceNote: "Backend API exists; this frontend module remains an isolated demo preview",
  },
  {
    code: "IPD",
    name: "Inpatient Department Management",
    description: "Admissions and discharge readiness",
    portalSlug: "ipd",
    screens: ["Admission board", "Discharge readiness"],
    integration: "demo",
    sourceNote: "Backend API exists; this frontend module remains an isolated demo preview",
  },
  {
    code: "BED",
    name: "Ward & Bed Management",
    description: "Ward bed map and transfer requests",
    portalSlug: "ipd",
    screens: ["Bed map", "Transfer requests"],
    integration: "demo",
    sourceNote: "Backend API exists; this frontend module remains an isolated demo preview",
  },
  {
    code: "NUR",
    name: "Nursing Management",
    description: "Medication schedule and shift handover",
    portalSlug: "nursing",
    screens: ["Medication schedule", "Shift handover"],
    integration: "api",
    sourceNote: "Nursing API",
  },
  {
    code: "ICU",
    name: "Intensive Care Unit Management",
    description: "Critical observations and ICU census",
    portalSlug: "icu",
    screens: ["Critical observations", "ICU census"],
    integration: "partial",
    sourceNote: "ICU stays, occupancy, flowsheets, and nursing synchronization use live APIs; other workflows remain incomplete",
  },
  {
    code: "OT",
    name: "Operation Theatre Management",
    description: "Surgery schedule and safety checklist",
    portalSlug: "operation-theatre",
    screens: ["Surgery schedule", "Safety checklist"],
    integration: "demo",
    sourceNote: "Backend API exists; this frontend module remains an isolated demo preview",
  },
  {
    code: "MAT",
    name: "Maternity & Newborn Management",
    description: "Maternal census and newborn register",
    portalSlug: "maternity",
    screens: ["Maternal census", "Newborn register"],
    integration: "demo",
    sourceNote: "Backend API exists; this frontend module remains an isolated demo preview; BBK issue remains policy-gated",
  },
  {
    code: "LAB",
    name: "Laboratory Information System",
    description: "Sample tracking and verified results",
    portalSlug: "laboratory",
    screens: ["Sample tracking", "Result approval"],
    integration: "api",
    sourceNote: "Laboratory/diagnostics API",
  },
  {
    code: "RAD",
    name: "Radiology Management",
    description: "Imaging worklist and report review",
    portalSlug: "radiology",
    screens: ["Imaging worklist", "Report review"],
    integration: "api",
    sourceNote: "Radiology and EMR report APIs",
  },
  {
    code: "PHM",
    name: "Pharmacy Management",
    description: "Dispensing queue and batch expiry",
    portalSlug: "pharmacy",
    screens: ["Dispensing queue", "Batch expiry"],
    integration: "partial",
    sourceNote:
      "Finalized prescriptions, FEFO dispense, persisted issue history, and billing handoff use live APIs; returns and full downstream workflow verification remain",
  },
  {
    code: "BBK",
    name: "Blood Bank Management",
    description: "Blood requests and unit inventory",
    portalSlug: "blood-bank",
    screens: ["Blood requests", "Unit inventory"],
    integration: "partial",
    sourceNote: "Blood request API; unit management awaits approved policies",
  },
  {
    code: "BIL",
    name: "Billing & Invoicing",
    description: "Invoice register and charge review",
    portalSlug: "billing",
    screens: ["Invoice register", "Charge review"],
    integration: "api",
    sourceNote: "Billing API",
  },
  {
    code: "PAY",
    name: "Payments & Refunds",
    description: "Payment register and refund review",
    portalSlug: "billing",
    screens: ["Payment register", "Refund review"],
    integration: "api",
    sourceNote: "Payments API",
  },
  {
    code: "INS",
    name: "Insurance & TPA Management",
    description: "Claims worklist and third-party review",
    portalSlug: "insurance",
    screens: ["Claims worklist", "TPA review"],
    integration: "partial",
    sourceNote: "Claims and pre-authorizations read from canonical insurance APIs; payer connection and write-workflow UI remain incomplete",
  },
  {
    code: "GOV",
    name: "Government Healthcare Schemes",
    description: "Scheme eligibility and authorization tracking",
    portalSlug: "insurance",
    screens: ["Scheme eligibility", "Authorization"],
    integration: "demo",
    sourceNote: "Backend scheme and settlement APIs exist; this frontend module remains an isolated demo preview",
  },
  {
    code: "FIN",
    name: "Finance & Accounting",
    description: "Journal register and reconciliation",
    portalSlug: "finance",
    screens: ["Journal register", "Reconciliation"],
    integration: "partial",
    sourceNote:
      "Collections and refunds are connected; journal, settlement-mapping and reconciliation screens are not connected",
  },
  {
    code: "HR",
    name: "Human Resource Management",
    description: "Employee directory and onboarding",
    portalSlug: "hrms",
    screens: ["Employee directory", "Onboarding"],
    integration: "api",
    sourceNote: "HR API",
  },
  {
    code: "ATT",
    name: "Attendance & Shift Management",
    description: "Shift roster and attendance",
    portalSlug: "hrms",
    screens: ["Shift roster", "Attendance"],
    integration: "api",
    sourceNote: "Attendance API",
  },
  {
    code: "PRL",
    name: "Payroll Management",
    description: "Payroll review and pay statements",
    portalSlug: "hrms",
    screens: ["Payroll review", "Pay statements"],
    integration: "api",
    sourceNote: "Payroll API",
  },
  {
    code: "PRO",
    name: "Procurement Management",
    description: "Purchase orders and receiving",
    portalSlug: "supply-chain",
    screens: ["Purchase orders", "Receiving"],
    integration: "demo",
    sourceNote: "Backend procurement and AP APIs exist; this frontend module remains an isolated demo preview",
  },
  {
    code: "INV",
    name: "Inventory Management",
    description: "Stock register and reorder queue",
    portalSlug: "supply-chain",
    screens: ["Stock register", "Reorder queue"],
    integration: "demo",
    sourceNote: "Backend inventory APIs exist; this frontend module remains an isolated demo preview",
  },
  {
    code: "AST",
    name: "Asset & Equipment Management",
    description: "Equipment register and maintenance",
    portalSlug: "facilities",
    screens: ["Equipment register", "Maintenance"],
    integration: "api",
    sourceNote: "Assets API",
  },
  {
    code: "HSK",
    name: "Housekeeping & Laundry",
    description: "Cleaning board and laundry",
    portalSlug: "facilities",
    screens: ["Cleaning board", "Laundry"],
    integration: "partial",
    sourceNote:
      "Housekeeping API; laundry is not present in its backend contract",
  },
  {
    code: "DIE",
    name: "Dietary & Kitchen Management",
    description: "Meal requests and diet orders",
    portalSlug: "facilities",
    screens: ["Meal requests", "Diet orders"],
    integration: "api",
    sourceNote: "Dietary API",
  },
  {
    code: "CSSD",
    name: "Central Sterile Services Department",
    description: "Sterilization batches and issue register",
    portalSlug: "facilities",
    screens: ["Sterilization batches", "Issue register"],
    integration: "api",
    sourceNote: "CSSD API",
  },
  {
    code: "AMB",
    name: "Ambulance Management",
    description: "Dispatch and trip register",
    portalSlug: "facilities",
    screens: ["Ambulance dispatch", "Trip register"],
    integration: "api",
    sourceNote: "Ambulance API requires the Facilities workspace grant",
  },
  {
    code: "MOR",
    name: "Mortuary Management",
    description: "Mortuary register and release review",
    portalSlug: "facilities",
    screens: ["Mortuary register", "Release review"],
    integration: "backend-only",
    sourceNote: "Backend-only scope; no authenticated frontend workspace is exposed",
  },
  {
    code: "POR",
    name: "Patient Portal",
    description: "Appointments, reports and bills for the signed-in patient",
    portalSlug: "patient",
    screens: ["My appointments", "My reports", "My bills"],
    integration: "api",
    sourceNote: "Patient portal API",
  },
  {
    code: "TEL",
    name: "Telemedicine Management",
    description: "Teleconsultation schedule and visit requests",
    portalSlug: "doctor",
    screens: ["Teleconsultation schedule", "Visit requests"],
    integration: "demo",
    sourceNote: "Backend telemedicine API exists; this frontend module remains an isolated demo preview",
  },
  {
    code: "COM",
    name: "Communication & Notifications",
    description: "Notification templates and delivery log",
    portalSlug: "administration",
    screens: ["Notification templates", "Delivery log"],
    integration: "partial",
    sourceNote:
      "Notification delivery API; template administration is not available",
  },
  {
    code: "RUR",
    name: "Rural Healthcare & Accessibility",
    description: "Assisted registration and outreach requests",
    portalSlug: "reception",
    screens: ["Assisted registration", "Outreach requests"],
    integration: "demo",
    sourceNote: "Backend rural healthcare API exists; this frontend module remains an isolated demo preview",
  },
  {
    code: "MRD",
    name: "Medical Records Department",
    description: "Record requests and disclosure review",
    portalSlug: "medical-records",
    screens: ["Record requests", "Disclosure review"],
    integration: "demo",
    sourceNote:
      "Backend MRD API exists; this frontend module remains an isolated demo preview and must preserve encounter-specific clearance",
  },
  {
    code: "QLT",
    name: "Quality & Incident Management",
    description: "Incident register and corrective actions",
    portalSlug: "quality",
    screens: ["Incident register", "Corrective actions"],
    integration: "demo",
    sourceNote: "Backend incident and CAPA APIs exist; this frontend module remains an isolated demo preview",
  },
  {
    code: "RPT",
    name: "Management Dashboards & Reports",
    description: "KPI dashboard and report filters",
    portalSlug: "management",
    screens: ["KPI dashboard", "Report filters"],
    integration: "partial",
    sourceNote: "Role-scoped aggregate dashboard reads live reporting APIs; report filters, exports and department-level workflow remain incomplete",
  },
  {
    code: "WEB",
    name: "Hospital Website",
    description: "Public hospital information and contact",
    portalSlug: "public-website",
    screens: ["Hospital services", "Contact"],
    integration: "public",
    sourceNote:
      "Public website and doctor directory frontend; no website administration API",
  },
  {
    code: "SYS",
    name: "Administration, Audit & Backup",
    description: "Audit log and backup status",
    portalSlug: "administration",
    screens: ["Audit log", "Backup status"],
    integration: "partial",
    sourceNote: "Audit and backup APIs exist; backup status and operations are not connected to the frontend",
  },
];

export const MODULE_BY_CODE = new Map(
  FUNCTIONAL_MODULES.map((module) => [module.code, module]),
);
export const modulesForPortal = (portalSlug: string) =>
  FUNCTIONAL_MODULES.filter(
    (module) => module.portalSlug === portalSlug && module.integration !== "backend-only",
  );

export function moduleRouteIsAuthorized(
  code: string,
  workspaceSlug: string,
  grantedWorkspaceSlugs: readonly string[],
  effectivePermissions?: readonly EffectivePermission[],
): boolean {
  const module = MODULE_BY_CODE.get(code.toUpperCase());
  const authorized = Boolean(
    module &&
    module.integration !== "backend-only" &&
    module.portalSlug === workspaceSlug &&
    grantedWorkspaceSlugs.includes(workspaceSlug),
  );
  if (!authorized) return false;
  return effectivePermissions === undefined || hasEffectiveModulePermission(code, effectivePermissions);
}

// These allowlists only govern mock preview screens. API backed screens continue
// to rely on the server's workspace and per-action permission checks.
export const DEMO_MODULE_ROLE_ALLOWLIST: Readonly<
  Record<string, readonly string[]>
> = {
  ER: ["R-03", "R-04", "R-05", "R-15"],
  IPD: ["R-03", "R-04", "R-05", "R-15"],
  BED: ["R-04", "R-13", "R-15"],
  ICU: ["R-03", "R-04", "R-15"],
  OT: ["R-03", "R-04", "R-15"],
  MAT: ["R-03", "R-04", "R-05", "R-15"],
  INS: ["R-02", "R-10", "R-11", "R-15"],
  GOV: ["R-02", "R-10", "R-11", "R-15"],
  PRO: ["R-13", "R-15"],
  INV: ["R-13", "R-15"],
  TEL: ["R-03", "R-05", "R-14"],
  RUR: ["R-05", "R-14", "R-15"],
  MRD: ["R-01", "R-14", "R-15"],
  QLT: ["R-01", "R-02", "R-15"],
  RPT: ["R-02", "R-11", "R-15"],
  SYS: ["R-01", "R-15", "R-16"],
};

export function canOpenDemoModule(code: string, roleCode: string): boolean {
  const allowed = DEMO_MODULE_ROLE_ALLOWLIST[code];
  return !allowed || allowed.includes(roleCode);
}
