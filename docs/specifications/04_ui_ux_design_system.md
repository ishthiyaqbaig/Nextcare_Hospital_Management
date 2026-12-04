# V4 alignment addendum (authoritative for conflicts — confirmed by ADR-001)

> **V4 Baseline Confirmed (`ADR-001` / `ADR-002` / `Task 03E-R`):** **NextCare V4** ([nextcare_v4.html](../design/nextcare_v4.html) historical baseline; [nextcare_v4_revised.html](../design/nextcare_v4_revised.html) revised baseline removing only the `Pause motion` button and toggle handler while keeping `prefers-reduced-motion`; and [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md)) is the final selected design baseline. Proposed V4.1 and V5 consolidation are rejected (`ADR-001`, `ADR-003`). Staff portals preserve V4 department-specific login screens backed by one centralized Django IAM service (`ADR-002`). Canonical §44 module ID is **`FR-POR`**. Historical V2/V3.2 notes below are retained for reference.

Use #F8FAFC light background, #087F80 primary, #102D43 secondary, #16A34A success, #F59E0B warning, #DC2626 error. Inter or accessible equivalent. Distinguish semantic severity from portal accents. Limit motion in clinical screens; provide reduced-motion control. Add searchable registers, identity/allergy banners, print layouts, approved Telugu translations and per-screen accessibility tests. V4 traceability report maps all 44 sections; preview coverage is not implementation coverage.

See NextCare_V4_traceability.md for prototype limitations.

---

# NextCare --- UI/UX Design System

**File 04 \| Version 2.0 \| Confidential \| Implementation baseline**

Client: Lakshmi Kishore Super Speciality Hospital. Source: TN-LKSH-NC-BRD-FRD-001, version 1.0, especially FRD §§9--52 and SRS §55. This specification complements files 01--03. Source requirements are distinguished from proposed implementation conventions; hospital approval is required for final branding and clinical workflows.


> **V2 authority and scope:** The approved direction is one integrated application with 24 portal experiences (22 staff workspaces, one patient portal and one anonymous public website), not 24 databases or independent authentication systems. The V3.2 HTML is a visual reference, not a production security or workflow implementation. The original BRD/FRD/SRS remains authoritative. V2 provisions supersede conflicting V1 implementation conventions; source requirements remain unchanged. Portal eligibility below is a proposed mapping, not an automatic permission grant. Hospital approval is required for specialist roles, MFA exceptions, clinical rules and final branding.

### V2 canonical workspace registry

| Workspace | Owner | Candidate role eligibility | Functional scope | Accent |
|---|---|---|---|---|
| Administration | Shared | R-01/R-15/R-16 | Configuration, IAM, audit, backup | #102D43 |
| Management | A+B | R-02 | Authorized clinical and enterprise reports | #087F80 |
| Reception | A | R-05 | Registration, appointments, queue, rural assistance | #087F80 |
| Doctor | A | R-03 | OPD, EMR, prescriptions, orders, telemedicine | #087F80 |
| Emergency | A | R-03/R-04/R-05 scoped | Triage, emergency encounters, ambulance | #B42335 |
| Nursing | A | R-04 | Care tasks, observations, medication administration | #2563EB |
| IPD | A | R-03/R-04/R-05 scoped | Admissions, wards, beds, discharge | #2563EB |
| ICU | A | R-03/R-04 scoped | Critical care and observations | #4756A8 |
| Operation Theatre | A | R-03/R-04 scoped | Surgery scheduling and checklists | #52638C |
| Maternity | A | R-03/R-04 scoped | Maternal and newborn care | #A34778 |
| Laboratory | A | R-07/R-08 | Orders, samples, verification, release | #7C3AED |
| Radiology | A | R-09 | Imaging orders and reports | #6755A5 |
| Blood Bank | A | Approved qualified role mapping | Requests, compatibility, units and issue | #B42335 |
| Pharmacy | B | R-06 | Dispensing, returns, medicine batches | #15803D |
| Billing | B | R-10 | Invoices, payments, refunds | #087F80 |
| Insurance | B | R-10/R-11 scoped | TPA, claims, schemes | #4656A0 |
| Finance | B | R-11 | Accounting, reconciliation, financial reporting | #4338CA |
| HRMS | B | R-12 | Employees, attendance, payroll | #52638C |
| Supply Chain | B | R-13 | Procurement, inventory | #15803D |
| Facilities | B | Approved operational role mapping | Assets, housekeeping, dietary, CSSD, mortuary UI host (`FR-MOR` Portal 19; custody A) | #526879 |
| Medical Records | A | Approved records role mapping | Authorized records, disclosure, mortuary custody oversight (`FR-MOR` Portal 19 vs 20 pending hospital confirm) | #087F80 |
| Quality | B | Approved quality role mapping | Incidents, complaints, corrective actions | #087F80 |
| Patient | B | R-14 | Own appointments, released reports, bills, telemedicine entry | #087F80 |
| Public Website | B | Anonymous | Public information and appointment requests | #087F80 |

Communication is a cross-cutting service owned by B; clinical reporting A and enterprise reporting B share a reporting contract. Rural assistance and mortuary remain A-owned. Telemedicine clinical services remain A-owned; B owns patient-facing entry. No new FRD module is created by a workspace. Porter/internal transport is an unconfirmed extension, not an additional baseline FRD module. Use FRD section numbers 9–52 for traceability; confirm canonical patient-portal identifier before implementation.


## 1. Purpose and scope

Build a consistent, responsive hospital ERP for a single hospital, with staff workspaces, a patient portal and a public website. Use React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide and Recharts. Django REST is authoritative; Channels provides live updates. Use INR and IST. Member A owns clinical features, Member B enterprise features, and both coordinate shared foundations. This is a specification, not an implemented or clinically validated interface.

## 2. Design principles

-   Prioritize correct patient identification, clinical safety and accurate transactions over visual novelty.
-   Minimize repetitive entry; support keyboard-first workflows and clear next actions.
-   Preserve context across departmental handoffs without exposing unauthorized data.
-   Show explicit status, timestamps, provenance and actionable errors.
-   Support desktop and tablet workstations, mobile browsers, regional languages and low-bandwidth use.
-   Never use color alone to convey severity or state.

## 3. Brand foundation and design tokens

The following palette is source-defined proposed branding. Final logo and identity require hospital approval.

  Token        Value                            Usage
  ------------ -------------------------------- -----------------------------------
  Primary      #087F80                          Main actions, selected navigation
  Secondary    #102D43                          Navigation and headings
  Background   #F8FAFC                          Application canvas
  Success      #16A34A                          Completed/verified states
  Warning      #F59E0B                          Caution and pending review
  Error        #DC2626                          Errors and critical states
  Font         Inter or accessible equivalent   Interface typography

Implementation proposals:

  Token           Proposed value
  --------------- ---------------------------------
  Surface         #FFFFFF
  Main text       #102D43
  Muted text      #475569
  Border          #CBD5E1
  Focus           #087F80 with contrasting offset
  Spacing         4, 8, 12, 16, 24, 32, 48 px
  Radius          4, 8, 12 px
  Page title      24--28 px, semibold
  Section title   18--20 px, semibold
  Card title      16 px, semibold
  Body            14--16 px
  Labels          14 px
  Helper text     12--13 px
  Dense table     13--14 px

Define semantic tokens centrally, not per feature. Verify every foreground/background combination against WCAG 2.2 AA; brand colors are not automatically suitable for small text or white-text buttons. Use darker semantic variants where necessary. Prefer restrained shadows and clear borders. Use centrally registered workspace accents; no independent feature palettes or arbitrary font stacks.

## 4. Application shell and navigation

Staff shell: workspace-specific permission-filtered sidebar, top bar, breadcrumbs, page title, workspace and contextual actions. Top bar provides authorized patient search, department context, notifications and account/session controls. Keep patient context separate from global search.

  Navigation group   Destinations
  ------------------ ------------------------------------------------------
  Overview           Dashboard
  Front office       Patients, Appointments, Queue, Doctors
  Clinical           OPD, IPD, Emergency, Nursing, ICU, Operation Theatre
  Diagnostics        Laboratory, Radiology, Blood Bank
  Revenue            Pharmacy, Billing, Insurance, Finance
  Workforce          HRMS, Attendance, Payroll
  Operations         Procurement, Inventory, Assets, Facilities
  Governance         Reports, Quality, Medical Records, Settings

Maternity, ambulance, mortuary, telemedicine, rural assistance, government schemes, CSSD, dietary, housekeeping and communication appear in relevant authorized groups. Patient portal and public website use separate shells. Direct routes must enforce authorization independently of menu visibility. Preserve filters on back navigation where safe; clear patient-sensitive state on logout or identity switch.

## 5. Responsive behavior

  ------------------------------------------------------------------------------------------------------------
  Proposed viewport                   Behavior
  ----------------------------------- ------------------------------------------------------------------------
  Below 640 px                        Single-column forms, drawer navigation, stacked actions

  640--767 px                         Compact mobile/tablet layouts

  768--1023 px                        Tablet layout, collapsible sidebar, two-column forms where appropriate

  1024--1439 px                       Full workstation shell and split panes

  1440 px and above                   Wider clinical workspaces without excessive text line length
  ------------------------------------------------------------------------------------------------------------

Never hide essential patient identifiers or critical alerts. Allow horizontal scrolling for genuinely tabular clinical data; provide labeled summaries rather than silently dropping columns. Verify touch targets and keyboard access. High-risk workflows on small devices require usability validation before rollout.

## 6. Common page templates

  -----------------------------------------------------------------------------------------------------------------------
  Template                            Required structure
  ----------------------------------- -----------------------------------------------------------------------------------
  List/work queue                     Heading, primary action, filters, table, pagination, state indicators

  Record detail                       Identity/reference, status, permitted actions, sections, audit history

  Create/edit                         Labeled fields, grouped sections, validation, save/cancel, unsaved-change guard

  Clinical workspace                  Persistent patient context, encounter context, alerts, documentation, review/sign

  Transaction                         Line items, quantities, totals, approval status, confirmation, receipt

  Dashboard                           Scope, date range, KPI definitions, freshness, drill-down

  Approval                            Original record, proposed change, reason, approver action, history

  Public display                      Minimal approved token information; no clinical identifiers

  Print preview                       Document identity, version, approved data, print/export action
  -----------------------------------------------------------------------------------------------------------------------

## 7. Shared component registry

Shared components have one canonical implementation and one designated maintainer. Member A and B must agree on interface changes before merging.

  --------------------------------------------------------------------------------------------------------------------
  Component                                Contract and behavior
  ---------------------------------------- ---------------------------------------------------------------------------
  AppShell / Sidebar / TopBar              Permission-aware routes, responsive layout, session controls

  Breadcrumbs / PageHeader                 Consistent location, title and action slots

  PatientSearch                            Authorized lookup, disambiguation, explicit selection; no automatic merge

  PatientIdentityBanner                    UHID, name, approved secondary identifiers, encounter context

  ClinicalAlertPanel                       Allergy/critical flags, source, time, acknowledgment where required

  StatusBadge                              Domain status mapping with text and optional icon

  DataTable / Pagination                   Typed columns, server pagination, sorting, empty/loading/error states

  FilterBar / SearchInput                  Debounced search, reset, accessible labels, URL-safe filters

  FormField / DateTimeField                Label, required indicator, help, error, accessible association

  CurrencyDisplay                          INR formatting; authoritative backend totals

  ConfirmDialog                            Explicit action and consequence, safe default focus

  EmptyState / LoadingState / ErrorState   Distinguish no records, loading, failure and denied access

  Toast / InlineAlert                      Nonblocking feedback; persistent errors for critical failures

  FileUpload                               Allowed type/size, progress, server validation, failure recovery

  PrintLayout                              Consistent document headers, page breaks and confidentiality

  AuditTimeline                            Actor, action, time, reason, authorized version history

  ChartPanel                               Metric definition, units, freshness, accessible table alternative
  --------------------------------------------------------------------------------------------------------------------

Shared owns primitives, shell, tokens and contracts. A owns clinical compositions; B owns enterprise compositions. Do not copy a shared component into a feature folder. Propose extensions via shared review.

## 8. Forms and validation

Use visible labels, required markers with text, explicit units and examples where useful. Distinguish unknown, not recorded and not applicable. Do not assume a patient has a phone or email. Support approved guardian and assisted-registration workflows. Preserve non-sensitive draft values on recoverable failures. Show field-level errors and a summary; focus the first invalid field. Backend validation is authoritative. Disable duplicate submission while pending, but do not claim success until confirmed. For irreversible actions, show the exact record, consequence and required reason. Finalized clinical records use amendments rather than silent edits. Financial corrections use approved adjustment workflows.

## 9. Tables, filters and work queues

Use server-side pagination, stable sort, filter chips and explicit reset. Show record count when available; do not invent totals. Display loading, no results, permission denied and failed states distinctly. Bulk actions require explicit selection, scope and confirmation; prohibit unsafe bulk clinical finalization. Keep export filters aligned with visible query scope. Do not include patient names or identifiers in URLs or analytics logs. Provide keyboard-accessible row actions. Live updates must not reorder a row being edited without warning.

## 10. Patient identity and clinical safety

-   Show the patient banner on every patient-specific clinical screen; include approved identifiers and current encounter/admission.
-   Confirm identity before medication administration, specimen collection, blood issue, surgery and other high-risk actions according to hospital policy.
-   Display allergies, critical findings and relevant alerts prominently; unknown allergy status is not equivalent to no known allergies.
-   Clearly mark temporary emergency identifiers; preserve continuity during approved identity reconciliation.
-   Distinguish draft, signed, released and amended records. Show author, timestamp and version.
-   Never silently overwrite another clinician's changes. On conflict, preserve the draft and require review.
-   Show stale data and disconnected states; do not present a stale bed or stock allocation as guaranteed.
-   Clinical alerts, thresholds and acknowledgment requirements must be approved by the hospital; the design system does not define treatment rules.

## 11. Status, feedback and errors

  --------------------------------------------------------------------------------------------------------
  Domain                              Example status labels (proposed; align with API enums)
  ----------------------------------- --------------------------------------------------------------------
  Appointment                         Booked, Arrived, In queue, Completed, Cancelled, No-show

  Laboratory                          Ordered, Collected, Processing, Draft, Verified, Released, Amended

  Bed                                 Available, Reserved, Occupied, Cleaning, Maintenance, Blocked

  Invoice                             Draft, Issued, Partially paid, Paid, Adjusted

  Payment                             Pending, Confirmed, Failed, Refunded, Reversed

  Procurement                         Requested, Approved, Ordered, Partially received, Received, Closed
  --------------------------------------------------------------------------------------------------------

Use explicit labels and icons, not color alone. Pending payment must not be shown as paid. Provide actionable errors for validation, expired sessions, access denial, conflict, throttling and service failure. For uncertain transaction outcomes, retrieve authoritative status before retry. Critical errors remain visible until resolved; toasts are supplementary.

## 12. Dashboards and data visualization

  ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Workspace                           Proposed metrics and drill-down
  ----------------------------------- ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Reception                           Registrations, appointments, queue, waiting patients

  Doctor/OPD                          Assigned visits, pending consultations, follow-ups

  Ward/nursing                        Occupancy, assigned patients, pending observations and tasks

  Emergency/ICU                       Triage queue, critical alerts, capacity, pending tasks

  Lab/radiology                       Orders, collection, pending verification, turnaround

  Pharmacy                            Pending prescriptions, low stock, expiry, dispensing

  Billing                             Open invoices, collections, outstanding balances

  Finance                             Revenue, expenses, receivables, claims and reconciliation

  HR                                  Attendance, shift coverage, leave and payroll status

  Inventory/procurement               Stock alerts, pending orders, receipts

  Quality/facilities                  Incidents, complaints, maintenance and overdue actions

  Executive                           Patient volumes, OPD/IPD, occupancy, emergency, investigations, pharmacy sales, collections, revenue/expenses, receivables, claims, attendance, stock, maintenance and feedback
  ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

Use Recharts for appropriate trends and comparisons. Label units, denominators, time period and data freshness. Avoid misleading truncated bar axes and unnecessary 3D charts. Provide tabular equivalents. Reports support date range, department, doctor and status filters where applicable, search, sort, pagination, PDF/Excel export and print. Enforce permissions for every drill-down and export. Define KPI formulas and refresh expectations with hospital stakeholders.

## 13. Localization

Use English and approved regional languages; Telugu is a candidate requiring approval. Externalize labels, messages and patient instructions. Preserve original clinical text rather than silently machine-translating it. Validate translations with qualified reviewers. Use IST for display, timezone-aware API timestamps, consistent date formats (proposed DD MMM YYYY), INR with Indian digit grouping, and explicit clinical units. Avoid ambiguous numeric dates. Test regional scripts, font fallback, wrapping and print rendering.

## 14. Print and document design

  -----------------------------------------------------------------------------------------------------------------
  Artifact                            Required contextual content
  ----------------------------------- -----------------------------------------------------------------------------
  Patient card                        Approved identifiers and hospital identity

  Prescription                        Patient/encounter, prescriber, approved medication instructions, issue date

  Lab/radiology report                Patient/order, results, verification, version and issuer

  Discharge summary                   Admission context, approved summary, author and sign-off

  Invoice/receipt                     Reference, line items or allocation, INR totals, payment status

  Administrative report               Filters, period, generated time, authorized issuer
  -----------------------------------------------------------------------------------------------------------------

Use approved logo, title, document reference, date/time, page numbers, signature/approval and confidentiality marking as applicable. Print only authorized finalized data unless a draft watermark is explicitly permitted. Use server-generated authoritative PDFs (ReportLab) and Excel exports (openpyxl); preview must not recompute financial totals. Validate A4 and any approved receipt/card formats, pagination, fonts and regional scripts.

## 15. Accessibility

Target WCAG 2.2 AA. Test keyboard-only navigation, visible focus, logical focus order, dialog focus restoration, semantic headings, accessible names, table headers, error announcements, zoom/reflow and contrast. Provide text alternatives to charts and icons. Avoid flashing and unnecessary motion; respect reduced-motion preferences. Do not rely on hover. Test screen readers and touch interactions with representative users. Automated checks supplement manual testing.

## 16. Low-bandwidth and resilient interaction

Lazy-load feature routes, paginate large datasets, compress assets and avoid unnecessary polling. Use WebSocket events as scoped invalidation signals; fetch authoritative REST data on reconnect, version gaps or uncertain state. Display last successful refresh and connection status where operationally relevant. Avoid persistent browser caching of clinical records. Baseline excludes offline write synchronization; use hospital-approved downtime forms and audited reconciliation. Never silently replay high-risk transactions.

## 17. Security and privacy

Permission-aware UI is not authorization. Backend enforces role, department and patient scope on every request. Handle session expiry without leaking data; clear sensitive caches on logout. Use separate portal and public access contexts. Public queue displays expose only approved tokens and service information. Mask sensitive fields where policy requires. Avoid PHI in logs, telemetry, screenshots, test fixtures, notifications and browser storage. Show break-glass reason and audit warning; do not grant unrestricted access through UI. Restrict exports and audit downloads. Use synthetic data in development and demonstrations.

## 18. Frontend architecture and ownership

  ------------------------------------------------------------------------------------------------
  Proposed path                       Owner / responsibility
  ----------------------------------- ------------------------------------------------------------
  frontend/src/app                    Shared; providers, routing, shell

  frontend/src/components/ui          Shared; shadcn primitives

  frontend/src/components/shared      Shared; reusable domain-neutral compositions

  frontend/src/styles                 Shared; tokens and global styles

  frontend/src/lib/api                Shared; authentication, transport, errors, typed contracts

  frontend/src/lib/realtime           Shared; connection lifecycle and invalidation

> **Reconciled Frontend Ownership & Folder Layout (`ADR-001` / `Task 03E-R` Domain-Based Full-Stack Parallel / Actual `frontend/src/`):** Implemented directories in `frontend/src/features/` are `administration`, `billing`, `clinical`, `diagnostics`, `iam`, `pharmacy`, `portal`, and `public` (plus `mocks/`). Under **Domain-Based Full-Stack Development (`Task 03E-R`)**, **Developer B (`@Abhiramtshetty`)** owns the shared frontend foundation (`app/`, `components/`, `styles/`, `lib/`), V4 shell, navigation, routing, API/WS client, `npm` deps, plus all UI screens for B's 22 Clinical HMS modules. **Developer A (`@ishthiyaqbaig`)** implements the React screens for A's 22 ERP/admin/support modules using Developer B's shared components and V4 design tokens (`B` reviews shared UI/accessibility changes). Note `Supply Chain` (`index: 18`) is `P2` in `portals.ts` while core `FR-INV` batch/stock enforcement (`P0`) integrates into Pharmacy/Billing flows.

  frontend/src/features/clinical      Developer B (full-stack Clinical HMS: PAT, APT, QUE, OPD, EMR, RX, ER, IPD, BED, NUR, ICU, OT, MAT)

  frontend/src/features/diagnostics   Developer B (full-stack Diagnostics: LAB, RAD, BBK)

  frontend/src/features/pharmacy      Developer B (full-stack PHM dispensing & expiry)

  frontend/src/features/billing       Developer A (full-stack ERP: BIL, PAY, INS, GOV, FIN, HR, ATT, PRL, PRO, INV, AST, HSK, DIE, CSSD, AMB, MOR, COM, QLT, RPT; B reviews shared UI usage)

  frontend/src/features/administration Developer A (full-stack ADM, IAM, SYS; B reviews shared UI/shell changes)

  frontend/src/features/portal        Developer B (full-stack patient portal FR-POR, FR-TEL)

  frontend/src/features/public        Developer B (full-stack public website FR-WEB, FR-RUR, FR-MRD UI routes)
  ------------------------------------------------------------------------------------------------

Paths are proposed and must be reconciled with the repository before implementation. Use strict TypeScript, typed API contracts, feature-local state and explicit shared interfaces. Do not introduce competing component libraries. Keep business rules on the backend; frontend checks improve usability but cannot replace server enforcement. A and B review shared changes together. Use Lucide icons with accessible names; use Recharts only where a chart is useful.

## 19. Testing and quality gates

  ----------------------------------------------------------------------------------------------------------------------------------
  Gate                                Acceptance
  ----------------------------------- ----------------------------------------------------------------------------------------------
  Component                           Loading, empty, error, disabled and permission states tested

  Form                                Required/optional fields, invalid input, duplicate submit, conflict and recovery tested

  Accessibility                       Automated checks plus keyboard and screen-reader review

  Responsive                          Representative mobile, tablet and desktop sizes tested

  Integration                         Typed API contract, authorization, WebSocket reconnect and stale state tested

  Safety                              Wrong-patient prevention, critical alerts, finalized records and allocation conflicts tested

  Financial                           Pending/failed payment, duplicate callback outcome, totals and corrections tested

  Print                               Approved layout, pagination, fonts, data and permissions verified

  UAT                                 Department representative approves workflow using synthetic or approved test data
  ----------------------------------------------------------------------------------------------------------------------------------

No screen is done solely because its happy path renders. Require lint, type checking, tests, peer review and documented acceptance. Do not claim compliance before validation.

## 20. Module screen inventory

The following proposed screens map the 44 FRD modules. Note: historical `Owner` values (`A`/`B`) in the table below reflect legacy File 05 domain accountability; under approved **`Task 03E-R` Domain-Based Full-Stack Parallel**, see [docs/module_register.csv](../module_register.csv) and [traceability_matrix.md](../requirements/traceability_matrix.md) for the authoritative `22` Developer A (ERP + Shared) / `22` Developer B (Clinical HMS + Shared UI) full-stack ownership split. They are a minimum implementation inventory, not a replacement for the full functional requirements. Every screen inherits the shared loading, empty, error, authorization, accessibility and audit conventions.

  ------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  FRD section / ID   Owner             Screens and principal actions                                                 Key UI acceptance
  ------------------ ----------------- ----------------------------------------------------------------------------- -----------------------------------------------------
  9 / FR-ADM         Shared            Hospital profile; departments; services; tariffs; master data                 Effective dates and authorized changes visible

  10 / FR-IAM        Shared            Login; users; roles; permissions; sessions; access review                     Denied routes and privileged changes handled

  11 / FR-PAT        A                 Patient search; registration; profile; identifiers; duplicate review; merge   No mandatory mobile/email; identity confirmed

  12 / FR-APT        A                 Calendar; doctor availability; booking; reschedule; cancellation              Slot conflicts recover safely

  13 / FR-QUE        A                 Token desk; department queue; call/recall; public display                     No PHI on public display

  14 / FR-OPD        A                 Doctor worklist; encounter; diagnosis; orders; follow-up                      Persistent encounter context

  15 / FR-EMR        A                 Longitudinal record; allergies; notes; documents; amendments                  Signed versions preserved

  16 / FR-RX         A                 Prescription editor; review; sign; print; history                             Medication units and status explicit

  17 / FR-ER         A                 Emergency registration; triage board; treatment; disposition                  Temporary identity and critical priority visible

  18 / FR-IPD        A                 Admission; inpatient census; transfer; discharge                              Admission and discharge status consistent

  19 / FR-BED        A                 Ward map; bed list; reserve; allocate; transfer; cleaning                     Concurrent allocation conflict handled

  20 / FR-NUR        A                 Patient assignments; observations; care plans; medication tasks; handover     Patient and task timestamps visible

  21 / FR-ICU        A                 ICU census; monitoring; observations; critical alerts                         Freshness and severity explicit

  22 / FR-OT         A                 Theatre calendar; surgery booking; checklist; operative record                Checklist and scheduling conflicts visible

  23 / FR-MAT        A                 Maternity encounter; delivery; newborn registration; linkage                  Mother/newborn identities distinct

  24 / FR-LAB        A                 Order queue; collection; sample tracking; results; verification; report       Unapproved results cannot be released

  25 / FR-RAD        A                 Imaging worklist; scheduling; report editor; verification; attachments        Report version and release state visible

  26 / FR-PHM        B                 Prescription queue; batch selection; dispensing; returns; stock alerts        Expired/insufficient stock blocked by API

  27 / FR-BBK        A                 Blood inventory; requests; compatibility; issue; traceability                 Approved checks and unit identity visible

  28 / FR-BIL        B                 Charge review; estimate; invoice; discount; adjustment                        Authoritative totals and approval status

  29 / FR-PAY        B                 Cash counter; payment; allocation; receipt; refund; reconciliation            Pending is never paid

  30 / FR-INS        B                 Insurer/policy; authorization; claim; settlement; rejection                   Claim status and supporting documents

  31 / FR-GOV        B                 Scheme eligibility; package; authorization; claim tracking                    Eligibility source and approval shown

  32 / FR-FIN        B                 Accounts; journals; expenses; ledger; period close; statements                Posted entries immutable; adjustments traceable

  33 / FR-HR         B                 Employee directory; profile; documents; leave                                 Sensitive HR fields restricted

  34 / FR-ATT        B                 Shift roster; attendance; exceptions; approvals                               Date and shift context clear

  35 / FR-PRL        B                 Salary structure; payroll run; review; payslip                                Effective rules and approval visible

  36 / FR-PRO        B                 Supplier; request; approval; purchase order; receipt; matching                Partial receipt and discrepancies visible

  37 / FR-INV        B                 Item/store; batches; stock movements; transfer; adjustments                   Quantity, unit and expiry explicit

  38 / FR-AST        B                 Asset register; maintenance; calibration; service history                     Due dates and equipment status clear

  39 / FR-HSK        B                 Cleaning tasks; room readiness; laundry tracking                              Cleaning completion does not bypass bed rules

  40 / FR-DIE        B                 Diet orders; kitchen worklist; meal delivery                                  Approved restrictions and patient context

  41 / FR-CSSD       B                 Instrument tracking; sterilization batch; release; issue                      Release and traceability visible

  42 / FR-AMB        A                 Ambulance availability; dispatch; transport record                            Dispatch and handoff status clear

  43 / FR-MOR        A                 Mortuary register; allocation; release; documentation                         Restricted access and identity verification

  44 / FR-POR        B                 Patient login; appointments; approved reports; bills; profile                 Patient/proxy scope and release policy enforced

  45 / FR-TEL        A                 Teleconsultation booking; waiting room; encounter; follow-up                  Consent and connection state visible

  46 / FR-COM        B                 Templates; notifications; delivery log; preferences                           Consent and delivery outcome explicit

  47 / FR-RUR        A                 Assisted registration; rural access; language support; referral               No phone/email assumption; accessible instructions

  48 / FR-MRD        A                 Record search; authorized requests; release; amendment history                Disclosure audit and scope enforced

  49 / FR-QLT        B                 Incident; complaint; investigation; corrective action                         Confidentiality and closure approval

  50 / FR-RPT        A+B               Clinical reports (A); enterprise/executive reports (B)                        Shared filters, KPI definitions and export contract

  51 / FR-WEB        B                 Public pages; services; doctors; contact; appointment entry                   No private data exposed

  52 / FR-SYS        Shared            Audit search; configuration; backup status; restore review                    Restricted operations and audit history
  ------------------------------------------------------------------------------------------------------------------------------------------------------------------------

**Identifier note:** `FR-POR` is the canonical module ID for section 44 (earlier drafts provisionally wrote `FR-PORTAL`). Section numbers are the stable traceability anchors. Total: 44 modules, including three shared modules and one split reporting module.

## 21. Resolved Technical Gaps & Design Decisions



### V2 portal-specific experience and authentication

Replace the universal all-module sidebar with a workspace gateway and dedicated shell. Landing page shows public information and sign-in entry; authenticated workspace chooser shows only authorized grants. Each portal has its own title, accent, graphic and navigation. Use shared authentication form and separate activation route; active staff sign in directly. Demo shortcut is development-only and absent from production. Patient registration and staff activation are separate. Show MFA challenge, expired invitation, denied workspace, session timeout and account recovery states. Never disclose whether an unknown staff account exists. Admin accounts screen supports invite, grant assignment, suspension, restoration and session revocation with confirmation and audit history.

| Portal | Primary dashboard composition |
|---|---|
| Administration | Account lifecycle, access reviews, audit, system status |
| Management | Executive KPIs, trends, authorized drill-down |
| Reception | Registration, appointment calendar, token queue |
| Doctor | Consultation worklist, patient banner, orders, results, clinical timeline |
| Emergency | Triage priority board, capacity, assessment requests, elapsed time |
| Nursing | Assigned patient cards, care tasks, observations, shift handover |
| IPD | Ward/bed map, admissions, transfers, discharge |
| ICU | Census, observation trends, critical alerts and freshness |
| Operation Theatre | Schedule, readiness checklist, procedure status |
| Maternity | Maternal worklist, delivery and newborn identity linkage |
| Laboratory | Order/sample pipeline, verification and release queue |
| Radiology | Imaging schedule, reporting worklist |
| Blood Bank | Unit inventory, compatibility and issue requests |
| Pharmacy | Prescription queue, batch/expiry and dispensing |
| Billing | Charge reconciliation, invoices, payments |
| Insurance | Authorization and claims pipeline |
| Finance | Ledger, reconciliation and financial trends |
| HRMS | Employee lifecycle, roster, payroll review |
| Supply Chain | Stock levels, purchase and receiving worklists |
| Facilities | Cleaning, assets, dietary and CSSD tasks |
| Medical Records | Record requests, disclosure and version history |
| Quality | Incident and corrective-action board |
| Patient | Large accessible appointment, report and bill cards |
| Public Website | Services, doctors, contact and appointment request |

### V2 graphics, themes and motion

Use V3.2 as visual reference: teal/navy base, workspace accent registry, gradient hero/login backgrounds, embedded vector illustrations, orbital and floating decorative elements, card reveal, hover/press feedback and progress transitions. Production uses shared CSS/SVG and existing locked stack; Motion/Lottie are optional proposals requiring dependency review, not required. Use static illustrations on high-risk clinical screens by default. ECG-inspired decoration must never resemble actual patient monitoring data. No flashing or animated critical severity indicators. Keep semantic success/warning/error colors independent of workspace accent. Light/dark themes use semantic surface/text/border tokens with tested contrast; print remains light. Store only non-sensitive theme/motion preference locally.

| Motion token | Proposed duration / behavior |
|---|---|
| Press/hover | 120–180 ms; no layout shift |
| Panel reveal | 180–300 ms; no delay to interaction |
| Decorative floating/orbit | 4–20 seconds; landing/login only by default |
| Reduced motion | Disable nonessential motion and reveal delays via `@media (prefers-reduced-motion: reduce)` (`nextcare_v4_revised.html` removes manual `Pause motion` toggle button/JS handler) |

> **Implemented Components Note (`frontend/src/components/shared/` & `features/iam/`):** Current shared primitives are `AppShell`, `Sidebar`, `Topbar`, `PortalCard`, `DataTable`, `PatientIdentityBanner`, `CurrencyDisplay`, `FormField`, `SearchInput`, `LoadingState`, `EmptyState`, `ErrorState`, `ConfirmDialog`, `StatusBadge`, plus IAM views `PortalGateway`, `PortalLogin`, `WorkspaceView`, `PortalArt`, and `AuthContext`. Remaining future components below (`ActivationForm`, `MfaChallenge`, `AccountLifecyclePanel`, `HandoffInbox`, `JourneyTimeline`, `NotificationCenter`) belong to Option B Phases 4–9.

Add shared PortalGateway, WorkspaceSwitcher, PortalShell, PortalHero, AuthForm, ActivationForm, MfaChallenge, AccountLifecyclePanel, HandoffInbox, HandoffComposer, JourneyTimeline, NotificationCenter and ThemeToggle (no manual `MotionToggle` — motion reduction uses OS `@media (prefers-reduced-motion: reduce)` per `nextcare_v4_revised.html`). Shared owns primitives and IAM UI; A/B own domain compositions per Task 03E-R. Handoff inbox displays source, destination, state, priority, age, allowed actions and record link; patient context is permission-filtered. Journey timeline shows authoritative events, not invented progress percentages. Notifications are scoped and do not expose PHI on lock screens. On context switch clear sensitive cached data and resubscribe to authorized events.

### V2 visual acceptance

Test every portal login and active-account redirection, invitation route, multi-workspace switch, responsive layout, keyboard focus, dark/light contrast, OS `prefers-reduced-motion` reduced-motion behavior, stale state and handoff error recovery. Validate specialist dashboard workflows with actual department representatives. V3.2/V4 HTML files are simulated references only: local JS demo arrays, no real backend authentication. Do not claim that prototype behavior proves production readiness.


  ---------------------------------------------------------------------------------------------------------------------------------------------------
  Gap                                     Proposed resolution                                                 Verification / approval
  --------------------------------------- ------------------------------------------------------------------- ---------------------------------------
  Inconsistent UI across two developers   Shared token and component registry; one canonical implementation   Both developers review shared changes

  Brand contrast                          Semantic variants derived from source palette                       WCAG contrast testing

  Patient misidentification               Persistent banner and approved identity checks                      Clinical UAT

  Emergency identity reconciliation       Temporary identity badge, review and alias history                  Registration and emergency UAT

  Finalized record editing                Read-only finalized view and explicit amendment action              Clinical governance approval

  Concurrent allocations                  Conflict state and authoritative refresh                            Integration concurrency tests

  Real-time stale data                    Connection status, scoped invalidation, REST refresh                Disconnect/reconnect tests

  Duplicate financial actions             Pending state, idempotency and reconciliation UX                    Billing UAT

  Regional language                       Externalized strings and reviewed translations                      Hospital language approval

  Offline writes                          Excluded from baseline; controlled downtime reconciliation          Hospital continuity approval

  Public/portal privacy                   Separate shells and access scopes; minimal public display           Security testing

  Reporting ambiguity                     Metric definitions, scope and freshness                             Management approval

  Print inconsistency                     Authoritative server documents and shared preview conventions       Department sign-off

  UI permission assumptions               Independent API authorization                                       Direct API negative tests
  ---------------------------------------------------------------------------------------------------------------------------------------------------

These decisions are implementation proposals unless already locked in the project architecture. They do not represent hospital approval.

## 22. Hospital inputs before sign-off

-   Approved logo, brand identity, device inventory, supported browsers and printer formats.
-   Language list, translation reviewers, regional font requirements and accessibility participants.
-   Approved patient identifiers, allergy/critical alert policies, clinical forms and signature rules.
-   Department workflows, role/department scope, portal identity verification and proxy consent.
-   KPI formulas, reporting freshness, export permissions and retention policy.
-   Notification wording, consent, downtime procedures and escalation contacts.
-   Payroll, insurance, financial and statutory document formats.

## 23. Design system change control

Record component name, owner, affected modules, rationale, accessibility impact, migration steps and screenshots using synthetic data. Shared changes require both developers' review before merge. Clinical safety or financial workflow changes require relevant stakeholder review. Update this specification and component registry together. Deprecate components with a documented migration plan; do not create parallel replacements without approval.

### Release checklist

-   [ ] Source branding and hospital logo approved.
-   [ ] All 44 module screen inventories reconciled with functional specifications.
-   [ ] Shared components registered and ownership agreed.
-   [ ] API enums, permissions and realtime contracts verified.
-   [ ] Clinical safety and financial edge cases tested.
-   [ ] Accessibility, localization, responsive and print checks passed.
-   [ ] Department UAT and outstanding design decisions documented.

**End of File 04.**

---

## 24. Phase 0 Design, Portal Navigation & Visualization Audit Addendum (`Task 04A.1`)

### 24.1 Design Discrepancy & Rectification Register

| ID | Area | Discrepancy Observed (`nextcare_v4_revised.html` vs React) | Severity | Phase 0 Action / Status |
|---|---|---|---|---|
| `UX-01` | `Pause motion` control | `App.tsx`, `Topbar.tsx`, `tokens.css` still exposed `motionOff`/`Pause motion` button & `.motion-off` CSS | `High` | **Fixed (`Task 04A.1`):** Removed `motionOff`, `toggleMotion`, button, and `.motion-off` CSS; preserved `@media (prefers-reduced-motion: reduce)` |
| `UX-02` | Active tab navigation & dialog Escape | `Sidebar.tsx` lacked `aria-current="page"`; `WorkspaceView.tsx` kept prior portal's `activeTab` across route changes; `ConfirmDialog` lacked Escape close | `Medium` | **Fixed (`Task 04A.1`):** Added `aria-current`, guarded `safeActiveTab`, added `Escape` close on `ConfirmDialog` (`StateViews.tsx`) |
| `UX-03` | Hardcoded synthetic Billing sample & stale copy | `WorkspaceView.tsx` referenced `"Task 03+"` and rendered Billing sample row without explicit synthetic disclaimer | `Medium` | **Fixed (`Task 04A.1`):** Updated copy to `Phase 1+` and labeled Billing table `Synthetic development foundation sample (not live billing data)` |
| `UX-04` | Token draft vs V4 HTML | Legacy `04` §3 lists muted `#475569`/focus `#087F80`; actual V4 `tokens.css` uses `#526879`/focus `#e6a52b` | `Low` | **Documented:** Keep V4 HTML tokens (`tokens.css` authoritative under `ADR-001`) |
| `UX-05` | Font loading (`Inter`) | `frontend/index.html` falls back to `system-ui, sans-serif` (no local/CDN font bundled; `NextCare_V4_traceability.md` §54) | `Low` | **Accepted Fallback:** Do not add CDN or font packages without dependency approval |
| `UX-06` | `FR-INV`, `FR-MOR`, `FR-RAD` Portal/Role Decisions | `FR-INV` `P0` vs Portal `18` `P2`; `FR-MOR` Portal `19` vs `20`; no `Radiology Tech` in `16` baseline roles | `Medium` | **Recommended Decisions for Owner/Hospital (`Task 04A.2`):**<br>1) Place `FR-MOR` operational nav under Portal `19` (`Facilities`) with scoped `FR-MRD` (`20`) legal disclosure visibility.<br>2) Separate `FR-INV` (`P0` stock core for `FR-PHM`) from Portal `18` (`Supply Chain` `P2` UI backlog).<br>3) Preserve `16` baseline roles; express radiology technologist/coordinator duties via approved scoped `FR-IAM` permission bundles. |
| `UX-07` | Missing `/favicon.ico` & StrictMode `401`x2 | Browser console shows `404 /favicon.ico` (`frontend/public/` empty) & StrictMode double `401` on `/api/v1/auth/me/` | `Low` | **Deferred / Expected (`Task 04A.2`):** Do NOT weaken `401` auth or remove StrictMode; propose minimal `✚` `#087F80` SVG favicon for owner approval. |

### 24.2 Complete Visualization, KPI, Table & Worklist Design Register (`All V4 Portals`)

Recharts (`^2.15.0`) is present in `frontend/package.json` for Phase 1–8 charts; **zero Recharts charts are mounted yet**. All planned metrics distinguish `Implemented (IMPL)`, `Synthetic Preview (SYNTH-PREV)`, and `Planned (PLAN-PHASE-N)` cleanly without fake operational numbers or invented clinical thresholds:

| Portal (`0..23`) | Metric / Chart / Worklist Name | Req Ref | Source Module & Data Source | Calculation Formula & Unit | Time Range | Role & Data Scope | Refresh | Empty & Error Behavior | Status / Phase | Acceptance Test |
|---|---|---|---|---|---|---|---|---|---|---|
| `0` Admin | User/Grant Directory & Administration Masters (`Departments`, `ServiceCatalog`, `Tariffs`, `Sequences`) + Immutable Audit Table | `FR-ADM`, `FR-IAM`, `FR-SYS` | `departments`, `service_catalog`, `tariffs`, `iam_users`, `audit_events` | Count & tabular rows (`count`, `rows`, `INR`) | Current + rolling audit window | `R-01, R-15, R-16` (`HOSPITAL`) | On load + mutation reload | `LoadingState` / `EmptyState` / `403` `ErrorState` | `PLAN-PHASE-1` (`portals` auth `IMPL`) | `TC-036`, `TC-040` |
| `1` Management | OPD Visits, IPD Bed Occupancy %, Lab/Rad TAT, Daily Collections (Recharts) | `FR-RPT` §50 | `OPD, IPD, LAB, RAD, BIL, FIN` ledgers | Approved KPI aggregates matching DB/GL 1:1 (`count`, `%`, `min`, `INR`) | Configurable IST day/month/FY | `R-02` + dept heads (`scoped`) | Celery snapshot + live refresh | `EmptyState` + `ErrorState` retry | `PLAN-PHASE-8` (`[POL]` formulas) | `TC-032` |
| `2` Reception | Patient Search Table, Slot Availability Picker, Token Desk & Zero-PHI Public Board (`Patients`, `Appointments`, `Queue`) | `FR-PAT`, `FR-APT`, `FR-QUE`, `FR-RUR` | `patients`, `appointments`, `queue_tokens` | `COUNT(waiting/called/recalled/in_service/skipped)` + slot list (`count`, `slots`) | Current IST day | `R-05` (`HOSPITAL` desk), `R-03`; Zero-PHI public display | WS `realtime.envelope.v1` + REST reconnect resync | `"No tokens"` `EmptyState`; `409 APPOINTMENT_SLOT_UNAVAILABLE` | `PLAN-PHASE-1` (`FR-RUR` `PHASE-6`) | `TC-001`..`005` |
| `3` Doctor | **`Overview` tab:** Sprint 1 Doctor Queue Worklist (`PatientIdentityBanner` + `Call/Recall/Start/Complete/Skip`); **`Patients`/`Consultations`/`Orders`:** Phase 2 clinical tabs (explicitly badged Planned Ph 2) | `FR-QUE` (S1); `FR-OPD`, `FR-EMR`, `FR-RX` (Ph 2); `FR-TEL` (Ph 7) | `queue_tokens` (S1); `encounters`, `clinical_notes`, `prescriptions` (Ph 2) | Live queue counts (`S1`); visit timeline (`Ph 2`) | Current IST day | `R-03` (`DEPARTMENT` assigned scope) | WS `workspace/doctor/` + REST resync | `PatientIdentityBanner` visible; `"No queued patients"` `EmptyState`; zero dead nav tabs | `S1 QUE` -> `PH2 OPD/EMR/RX` | `TC-005`..`007` |
| `4` Emergency | Emergency Triage Severity Summary & Ambulance Dispatch Board | `FR-ER` §17, `FR-AMB` | `emergency_encounters`, `triage_records`, `ambulance_trips` | Count by configurable hospital triage tier (`count`, `min`) | Live shift / real-time | `R-03..05` ER grant (`BRL-013`) | Channels `emergency.*` WS | Zero payment-block alert; `ErrorState` | `PLAN-PHASE-4` (`AMB` `PHASE-7`) | `TC-010` |
| `5` Nursing | Ward Care Task Checklist & MAR Due Worklist | `FR-NUR` §20 | `care_plans`, `medication_administrations` | Due/overdue/administered task counts (`count`) | Active nursing shift (IST) | `R-04` assigned ward scope | Polling / WS handoff refresh | `"No pending tasks"` `EmptyState` | `PLAN-PHASE-4` | `TC-013`, `TC-031` |
| `6` IPD | Ward/Bed Occupancy Map & Admission/Discharge Worklist (Recharts + Grid) | `FR-IPD`, `FR-BED` | `beds`, `bed_allocations`, `admissions` | `occupied / total_beds * 100` (`%`, `count`) | Real-time | `R-03..05` IPD scope | Channels `bed.*` WS + REST | Cleaning-pending badge; `409` conflict | `PLAN-PHASE-4` | `TC-011`, `TC-012` |
| `7` ICU | Critical Patient Census & Flowsheet Vitals Trends (Recharts) | `FR-ICU` §21 | `icu_observations` | Verified vitals time-series (`units per param`, unverified flagged) | Configurable 1h–24h window | `R-03, R-04` ICU grant | Periodic refresh + critical alert | Non-final monitor warning badge | `PLAN-PHASE-5` (`[COND]` monitor) | `TC-030` |
| `8` OT | Daily Theatre Utilization & WHO Checklist Status Table | `FR-OT` §22 | `ot_schedules`, `surgical_checklists` | Scheduled vs completed surgeries & sterile readiness (`count`, `%`) | Current IST day/week | `R-03, R-04` OT scope | REST + CSSD validation | `409` room conflict & CSSD block alert | `PLAN-PHASE-5` | `TC-024` |
| `9` Maternity | Active Labour Census & Delivery/Newborn Register | `FR-MAT` §23 | `maternity_records`, `newborn_records` | Active maternal census & live-linked UHID count (`count`) | Current shift / cumulative | `R-03, R-04` Maternity scope | On load + manual refresh | Mother-newborn link validation error | `PLAN-PHASE-5` | `TC-MAT` (`03` §7.9) |
| `10` Laboratory | Sample Worklist, Pending Verification & TAT Summary | `FR-LAB` §24 | `lab_orders`, `lab_samples`, `lab_results` | Pending collect/draft/approve counts (`count`, `min`) | Current IST day | `R-07` process / `R-08` release | Channels `lab.*` WS + REST | Draft vs released gate; `403` block | `PLAN-PHASE-3` | `TC-008`, `TC-038` |
| `11` Radiology | Modality Order Worklist, Prep Checklist & Report Approval Queue | `FR-RAD` §25 | `radiology_orders`, `radiology_reports` | Orders by modality (`XRAY/US/CT/MRI`) & pending `R-09` signoff (`count`) | Current IST day | `R-09` + configured rad staff | Channels `radiology.orders` WS | Draft watermark & quarantine lock | `PLAN-PHASE-3` (Spec 07) | `TC-RAD-001`..`010` |
| `12` Blood Bank | Blood Group Stock Units & Expiring/Crossmatch Queue (Recharts Bar + Table) | `FR-BBK` §27 | `blood_units`, `blood_requests`, `blood_issues` | Available units by ABO/Rh group (`units`) | Real-time / FIFO expiry | Qualified BBK roles (`[POL]`) | On load + issue mutation | Expired/unmatched unit block (`422`) | `PLAN-PHASE-5` | `03` §7.10 |
| `13` Pharmacy | Prescription Dispense Queue & Near-Expiry FEFO Batch Alerts | `FR-PHM` §26 | `medicines`, `medicine_batches`, `dispensing_records` | `qty_available` & batches expiring within `[POL]` days (`units`, `INR`) | Real-time FEFO | `R-06` assigned store scope | Post-dispense REST refresh | Block expired/quarantined batch (`422`) | `PLAN-PHASE-3` | `TC-009`, `TC-014`..`016` |
| `14` Billing | Synthetic Sample Table (`SYNTH-PREV`) + Invoices, Collections & Cash Counter (`PLAN`) | `FR-BIL`, `FR-PAY` | `invoices`, `payments`, `cash_counters` | Literal `"500.00"` (`SYNTH-PREV`); Sum(billed/collected/refunded) (`INR`) | Static (`SYNTH`); Shift/Day (`PLAN`) | `R-10`, `R-11` (`billing` workspace) | Static (`SYNTH`); On action (`PLAN`) | Explicit `"Synthetic... not live"` banner | `SYNTH-PREV` -> `PLAN-PHASE-1/2` | `TC-017`..`022` |
| `15` Insurance | Pre-Auth Pipeline & Claim Aging Summary (Recharts + Table) | `FR-INS`, `FR-GOV` | `pre_authorizations`, `claims`, `scheme_claims` | Pending/approved/settled claim totals (`count`, `INR`) | Rolling 30/60/90 days | `R-10, R-11` insurance scope | On load + claim transition | Unverified eligibility blocked | `PLAN-PHASE-4` | `TC-021` |
| `16` Finance | Trial Balance, P&L / Balance Sheet & Unbalanced Guard Table | `FR-FIN` §32 | `accounts`, `journals`, `journal_lines`, `financial_periods` | `SUM(debit) - SUM(credit) == 0.00` (`INR`) | Fiscal period / date range | `R-11` Accountant only | Manual refresh + period close | Reject unbalanced post (`400`) | `PLAN-PHASE-4/6` | `TC-023` |
| `17` HRMS | Headcount, Shift Coverage, Attendance & Payroll Run Summary | `FR-HR`, `FR-ATT`, `FR-PRL` | `employees`, `attendance_logs`, `payroll_runs` | Active staff, attendance exceptions & gross/net payroll (`count`, `INR`) | Monthly pay cycle / shift | `R-12` HR (`R-11/02` payroll appr) | On run calc + refresh | Payroll privacy denied (`403`) | `PLAN-PHASE-6` | `TC-025` |
| `18` Supply Chain | Store Stock Valuation & Reorder / PO Three-Way Match Queue | `FR-INV`, `FR-PRO` | `stock_batches`, `purchase_orders`, `goods_receipts` | `SUM(qty * rate)` & items below reorder (`units`, `INR`) | Real-time / PO cycle | `R-13`, `R-11` store scope | On GRN/issue refresh | QC-hold blocks stock issue | `PLAN-PHASE-3` | `TC-024` |
| `19` Facilities | Assets Calibration Due, Bed-Cleaning Turnaround, Diet/NPO & CSSD Batches | `FR-AST`, `HSK`, `DIE`, `CSSD`, `MOR` | `assets`, `cleaning_tasks`, `diet_orders`, `sterilization_batches` | Open tasks & overdue calibrations/cleanings (`count`, `min`) | Live shift / rolling | Facilities / CSSD / Diet (`[POL]`) | Task event + REST refresh | Food allergy/NPO & CSSD failure alerts | `PLAN-PHASE-5/7` | `TC-024` |
| `20` MRD | Incomplete Chart & Authorized Disclosure Request Register | `FR-MRD` §48 | `medical_record_requests`, `medical_record_index` | Open requests & pending coding counts (`count`) | Rolling / retention cycle | MRD custodian (`[POL]`) | On load + export action | Purpose-logged audited release (`CTL-21`) | `PLAN-PHASE-6` | `TC-026` |
| `21` Quality | Incident Severity Trend & CAPA Closure Rate (Recharts) | `FR-QLT` §49 | `incidents`, `complaints`, `corrective_actions` | `closed_on_time / total_capa * 100` (`%`, `count`) | Rolling month/quarter | Quality role / `R-02` | Async / manual refresh | Scope-filtered privacy guard | `PLAN-PHASE-8` | `[POL]` NABH |
| `22` Patient | Own Appointments, Released Reports & Invoice/Receipt List | `FR-POR` §44 | `patients`, `appointments`, `lab`/`rad` (released), `invoices` | Self-scoped record lists (`count`, `INR`) | Historical + upcoming | `R-14` (`patient_id == self` only) | On load (`released_at IS NOT NULL`) | Hide unapproved reports (`0` leak) | `PLAN-PHASE-7` (`auth` `IMPL`) | `TC-027`, `TC-RAD-006` |
| `23` Public Website | Gateway P0/P1/P2 Badges (`IMPL`) + Public Service Catalogue (`SYNTH`/`PLAN`) | `FR-WEB` §51, `ADR-003` | `portals.ts` (`IMPL`); `website_pages`, `health_packages` (`PLAN`) | Portal count (`24` cards) & public service summary (`0` PHI) | Static (`IMPL`); CMS (`PLAN`) | Anonymous (`requiresGrant: false`) | Static (`IMPL`); Public GET (`PLAN`) | Zero staff sidebar / zero PHI (`0` leaks) | `SHELL IMPL` -> `PLAN-PHASE-7` | `App.test.tsx` (`chrome` verified) |

**End of File 04 (Updated Task 04A.1 / 04A.2).**
