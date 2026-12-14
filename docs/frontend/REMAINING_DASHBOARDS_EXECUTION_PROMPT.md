# Execution Prompt: Finish the Last Four Dashboards

You are continuing the NextCare Hospital Management application. Work only on branch `complete-frontend`. Your assignment is to complete the final four portal experiences and synchronize their frontend workflows with real backend APIs. This is implementation work, not a design review and not a mock-up exercise.

## Non-negotiable outcome

Deliver these four dashboards as usable, role-scoped workflows:

1. Blood Bank
2. Insurance
3. Patient Portal
4. Public Website

Then replace their temporary/mock transport with typed frontend-to-backend integration. Do not claim completion while a navigation item renders a blank page, an action is decorative, records are hard-coded inside components, or the UI invents a clinical, financial, or authorization decision the backend does not enforce.

## Branch discipline

- Start from `complete-frontend` and keep all work there.
- Fetch and rebase/merge the current remote branch before coding.
- Make small, coherent commits. Each commit must build and be explainable.
- Push only `complete-frontend`; do not push directly to `main` or overwrite someone else’s work.
- Before modifying a shared file, inspect its current state and preserve unrelated changes.

## Existing architecture: do not bypass it

- Routes: `frontend/src/app/App.tsx`
- Workspace routing and tab dispatch: `frontend/src/features/iam/WorkspaceView.tsx`
- Workspace shell, role/workspace checks, navigation, theme, and language controls are shared infrastructure. Reuse them.
- Existing mock provider: `frontend/src/services/mock/provider.ts`
- Existing handoff: `docs/frontend/REMAINING_DASHBOARDS_HANDOFF.md`
- Backend contracts: `contracts/openapi/nextcare-v1.yaml` and the corresponding Django apps under `backend/apps/`

Do not scatter unauthenticated `fetch()` calls through React components. Add or extend a typed API client/adapter layer. Components consume typed view models and action functions; API details stay in services.

## Required dashboard scope

### 1. Blood Bank

Build a role-scoped request-to-issue workflow. At minimum:

- Request queue with patient, request/reference, component, priority, requested time, compatibility/screening state, and status.
- Request detail view with an audit-friendly state timeline.
- Unit availability and allocation view with explicit states such as available, quarantined, reserved, issued, and returned.
- Actions must be stateful and validated: approve/review, reserve/allocate, issue, return/cancel. The UI must never imply a blood unit is safe or compatible based only on front-end logic.
- Prevent invalid transitions in the backend. The frontend must render backend errors clearly and leave the current record state intact.
- Patient portal may show only a released, patient-safe summary. It must not expose donor, unit, screening, compatibility, or internal workflow data.

### 2. Insurance

Build a claims workflow, not a static list. At minimum:

- Claim list with patient, insurer/TPA, pre-authorization reference, claim total, submitted date, current status, and filters.
- Claim detail view with document references, service/charge summary, status history, payer response, and resubmission reason.
- Actions: create draft, submit, record payer response, request correction, resubmit, and close. Each action must have backend validation and an audit event.
- Amounts are server-owned. Do not calculate or mutate final approved amounts in the browser.
- Patient Portal displays only the patient’s own claim status and plain-language next steps.

### 3. Patient Portal

Implement a strict self-service view bound to the authenticated patient identity. At minimum:

- Overview: upcoming appointments, recent invoices/payments, medicine-billing history, released laboratory results, released radiology reports, and approved documents.
- A patient-care timeline composed from patient-scoped backend records; use status summaries and deep links, not duplicate staff forms.
- Download/view controls only for documents explicitly released to that patient.
- No staff navigation, no other-patient search, no internal identifiers beyond what is intentionally patient-facing, and no unfiltered backend endpoint calls.
- Handle no data, pending result, rejected/expired document, and authorization failure states well.

### 4. Public Website

Build an anonymous, public-safe hospital information site. At minimum:

- Hospital identity, contact details, department/service information, visiting guidance, clinician directory only if approved for public release, and an appointment/phone-booking entry point.
- No authenticated staff shell, patient data, operational counts, internal references, or mock clinical records.
- Content comes from a public, allow-listed backend endpoint or a typed static content service. Do not import staff-only provider data.
- Responsive, accessible layout, keyboard navigation, readable contrast, and meaningful empty/error states.

## Backend/frontend synchronization contract

For each workflow, implement the vertical slice end-to-end:

1. Inspect the existing Django model, serializer, permission class, URL route, and OpenAPI contract. If no approved backend API exists, add the smallest secure API surface needed.
2. Define typed TypeScript request/response models that mirror the API contract. Do not use `any`.
3. Implement service adapters that attach the authenticated session/CSRF behavior already used by the application.
4. Map backend statuses to a single frontend status-display utility. Never independently reinterpret state transitions in multiple components.
5. Handle loading, empty, validation, permission, and network errors.
6. Add backend tests for authorization, patient scope, invalid transitions, and audit persistence.
7. Add frontend tests proving records render, actions call the adapter, success updates the visible state, and failure does not falsely report success.
8. Update `contracts/openapi/nextcare-v1.yaml` from the backend implementation and validate it.

If a safe backend capability cannot be implemented in the current scope, leave the frontend control disabled with a precise user-facing reason. Do not simulate success.

## Shared patient-data requirements

Use one patient-scoped read model/service for cross-dashboard summaries. A record must have a stable patient ID, source reference, timestamp, release/status flag, and narrow display summary. Required integrations:

- Laboratory released result -> Doctor, Medical Records, Patient Portal.
- Radiology released report -> Doctor, Medical Records, Patient Portal.
- Pharmacy dispense/bill -> Billing, Finance, Doctor medication history, Patient Portal.
- Billing/payment/refund -> Finance and Patient Portal.
- Blood and insurance -> staff workflows; only explicitly safe summaries may enter the Patient Portal.

Do not expose a full EMR payload just to populate a timeline card. Build purpose-specific, permission-scoped serializers.

## User-experience constraints

- Overview means overview. It contains a summary and navigation, not record-creation forms.
- Every navigation item must render a real workflow, an informative empty state, or a clearly stated unavailable dependency; never a blank page.
- Table actions must use an accessible actions dropdown when several operations exist. Avoid cramped button grids and text overlap at 959 px and 1280 px widths.
- Keep language support intact for English, Telugu, Hindi, and Urdu. Add new strings through the translation layer and check layout in every language.
- Use plain staff-facing language. Do not show REST, UUID, IAM, phase labels, internal source names, or raw exception strings in ordinary UI.
- Do not store actual PHI in source, test snapshots, screenshots, logs, browser storage, or error notifications.

## Verification gates: required before push

Run and fix failures for all applicable checks:

```powershell
cd frontend
npm run lint
npx tsc -b --noEmit
npm test
npm run build
```

```powershell
cd backend
..\.venv\Scripts\ruff.exe check .
..\.venv\Scripts\python.exe manage.py check --database default
..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
..\.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file NUL
..\.venv\Scripts\pytest.exe --reuse-db -v
```

Also manually verify:

- The four dashboards render without console errors.
- Each action changes visible state only after a successful response.
- Direct URLs and refreshes preserve authorized access and deny unauthorized access.
- Patient portal cannot access another patient’s resources by changing an ID in the URL.
- No blank tab, decorative action, or stale mock-only success message remains.
- At least one full workflow succeeds for each dashboard using synthetic data.

## Handoff expected at the end

Push `complete-frontend` and provide:

1. Commit SHA(s) and a short summary of each vertical slice.
2. API endpoints and OpenAPI changes added/used.
3. Database migrations and demo seed changes, if any.
4. Verification commands run and their results.
5. Any deliberately deferred capability, the reason, and the exact backend dependency blocking it.

Be exact. Do not say “complete” if the application still relies on placeholders or a workflow stops at the UI boundary.
