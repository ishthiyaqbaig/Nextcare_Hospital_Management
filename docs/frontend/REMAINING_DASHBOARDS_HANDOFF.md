# Frontend Dashboard Completion Handoff

## Purpose

This handoff describes the current demo-front-end branch and the work still required to make the remaining dashboards coherent, functional, and ready for real API integration. The application deliberately uses synthetic data; do not treat the local mock records as clinical or financial truth.

## Branch and starting point

- Branch: `complete-frontend`
- Baseline commit: `dbf0e0d` (`feat: complete dashboard workflow previews`)
- Frontend application: `frontend/`
- Local validation command: `npx.cmd tsc --noEmit -p tsconfig.app.json`
- Development server: `npm run dev`

Do not commit secrets, real patient data, or database exports. The authoritative backend and API contracts remain in the repository root, backend apps, and `contracts/openapi/nextcare-v1.yaml`.

## What this branch already delivers

The completed screens are demonstration-quality workflow prototypes, not replacements for the backend’s clinical, IAM, or financial controls.

| Area | Current state |
|---|---|
| Administration | Department and configuration UI has usable actions and visual cleanup. |
| Management | Overview cards, details views, reports, and notification-style feedback are present. |
| Reception | Registration, directory, patient-profile route, appointment and queue actions use demo data. Reception can upload a paper prescription from a patient profile. |
| Doctor | Consultation worklist opens a separate consultation route. Orders are intentionally read-only paper-prescription history; pharmacy billing is the medicine source of truth. |
| Pharmacy and Billing | Pharmacy can choose a prescription, hand it off to Billing, edit a demo medicine bill, save, and print. Dispensing reduces the mock inventory count. |
| Finance | Refund workflow uses demo records and mutable status controls. |
| HRMS and Nursing | HR/payroll demo tabs render; Attendance and a nurse shift roster are available. |
| Facilities, Medical Records, Quality, Emergency, IPD, ICU, OT, Maternity, Laboratory | Mock data workspaces replace empty preview pages. |
| Radiology | Demo imaging orders and local report-file upload feedback are available. |

## Core architecture to preserve

- `frontend/src/app/App.tsx` defines routes.
- `frontend/src/features/iam/WorkspaceView.tsx` chooses a workspace implementation based on the portal slug and selected tab.
- `frontend/src/features/mock/MockWorkspace.tsx` is the shared data-driven surface for several remaining modules.
- `frontend/src/services/mock/provider.ts` is the in-memory mock transport, seed data, and demo account provider.
- Shared portal shell, language selector, theme controls, navigation, and authentication helpers must remain intact.

### Important routing issue to fix first

In `WorkspaceView.tsx`, the broad `portal.slug === "facilities"` condition occurs before the more-specific Assets, Cleaning, Dietary, CSSD, and Ambulance conditions. Those later conditions are unreachable. Move the specific facilities-tab routes above the generic facilities `MockWorkspace` fallback, or route by tab in a single facilities workspace.

## Remaining dashboards

### Priority 1: unfinished portal experiences

| Dashboard | Required outcome | Suggested minimum demo scope |
|---|---|---|
| Blood Bank | A usable request-to-issue view, not only a request list. | Seed compatibility request, matched unit, screening state, issue/return action, and a status timeline. Keep all clinical policy decisions server-gated in production. |
| Insurance | A claims workflow. | Seed claim list with patient, insurer, authorization, amount, status, claim detail, submit/resubmit and response history. |
| Patient Portal | Patient-friendly self-service view. | Show appointments, bills/receipts, pharmacy-billed medicines, uploaded documents, laboratory results, and radiology reports for the signed-in patient only. |
| Public Website | Public hospital information only. | Departments, clinicians, contact, visitor guidance, and a safe booking entry point. Do not expose staff routes, identifiers, or clinical data. |

### Priority 2: complete the shared mock modules

Facilities, Medical Records, Quality, Emergency, IPD, ICU, OT, Maternity, and Laboratory now render demo data, but their tabs should be reviewed one by one. Each non-overview tab needs a purpose-built workflow, meaningful empty state, and a local action that visibly updates its mock record.

Suggested workflow focus:

- Facilities: repair/cleaning/ambulance request lifecycle; Approve, Complete, and Remove should use a single actions dropdown and update status.
- Medical Records: patient search, document timeline, disclosure request and decision history.
- Quality: incident capture, ownership, corrective action, due date, and closure status.
- Emergency: triage board, current capacity, encounter handoff, and escalation markers.
- IPD and ICU: admissions, bed/census, observations, transfer/discharge status. Do not simulate clinical decision support.
- OT and Maternity: schedule/list view, checklist or delivery record, status transition, and document attachment placeholder.
- Laboratory: orders, samples, result verification, and patient-visible released result state.

## Cross-dashboard data contract: required next milestone

The highest-value missing work is a shared patient-care timeline. A patient’s activity must be discoverable wherever it is relevant, without duplicating unrelated medical detail.

### Shared events to model

| Producer | Shared record | Consumers |
|---|---|---|
| Reception | Patient, appointment, check-in, queue token | Doctor, Nursing, Billing, Pharmacy, Patient Portal |
| Laboratory | Order, sample, released result | Doctor, Reception (status only), Patient Portal, Medical Records |
| Radiology | Imaging order, uploaded/released report | Doctor, Reception (status only), Patient Portal, Medical Records |
| Pharmacy | Dispense and bill line | Billing, Finance, Patient Portal, Doctor medication history |
| Billing and Finance | Invoice, payment, receipt, refund | Patient Portal, Finance, Reception (status only) |
| Doctor and Nursing | Encounter and care-note references | Medical Records; Patient Portal only when released/appropriate |

### Implementation approach

1. Add normalized mock types in `frontend/src/services/mock/provider.ts`: `PatientCareEvent`, `LabResult`, `ImagingReport`, `MedicationDispense`, and `DocumentAttachment`.
2. Give every record a `patientId`, encounter/reference ID, timestamp, status, source dashboard, and a deliberately narrow display summary.
3. Export patient-scoped selectors, for example `getPatientCareTimeline(patientId)` and `getPatientDocuments(patientId)`.
4. Add a compact timeline card to the reception patient profile first. It should show status and deep-link to the appropriate dashboard rather than duplicate full clinical forms.
5. Reuse the same selectors in Doctor, Patient Portal, Medical Records, Laboratory, and Radiology. Filter by role and release status before rendering.
6. When backend APIs arrive, replace selectors behind the mock provider; do not scatter `fetch` calls through dashboard components.

## UX rules agreed during review

- Overview tabs are read-only snapshots. Put creation and editing in the relevant feature tab or a separate detail route.
- Prefer an actions dropdown to six cramped action buttons in tables.
- Avoid technical wording in staff-facing UI. Use `Sync`, not `REST Sync`; use plain explanatory labels instead of internal identifiers and phase references.
- No blank pages. Every navigation item needs content, a genuine empty state, or a clear disabled explanation.
- Use realistic synthetic demo records rather than empty dashboards.
- Patient profile and consultation work should open on their own routes, not expand large forms inline.
- Keep visible status changes after an action. A button must either change mock data, navigate to an implemented workflow, or state why it is disabled.
- The UI supports English, Telugu, Hindi, and Urdu. New fixed strings must be added to the translation layer; test layout in all four languages, including RTL presentation for Urdu where supported.

## High-risk boundaries

- Do not make mock front-end controls authoritative for medicines, diagnosis, identity, consent, payment, refunds, inventory, or blood issue/release.
- Preserve patient scoping and role restrictions. Patient portal data must be limited to the signed-in patient.
- Treat uploaded reports/prescriptions as local demo feedback until a backend document service provides authorization, virus scanning, storage, audit, and retention controls.
- Keep hospital name, bill number, patient name, hospital ID, phone, and email in printable medicine bill output, but never log this data to the browser console.

## Suggested delivery sequence

1. Correct facilities route ordering and check every left-navigation item for blank content.
2. Build the shared patient-care timeline and connect Laboratory, Radiology, Pharmacy, Billing, and Patient Portal to it.
3. Finish Blood Bank and Insurance as role-scoped workflows.
4. Finish Patient Portal and Public Website, with special privacy review.
5. Replace mock provider calls with typed backend adapters incrementally; preserve the component interface.
6. Add interaction tests for actions, route transitions, and language switching; run lint, TypeScript, tests, and production build before merge.

## Completion checklist for each dashboard

- Overview is informational only.
- Each navigation tab renders meaningful content.
- Demo records cover normal, empty, and action-updated states.
- All actions visibly update state or navigate to a working flow.
- Tables have responsive action menus and no text overlap at 959 px and 1280 px widths.
- English, Telugu, Hindi, and Urdu layouts are reviewed.
- Patient data is scoped to the correct patient and role.
- `npm run lint`, `npx tsc -b --noEmit`, `npm test`, and `npm run build` pass.
