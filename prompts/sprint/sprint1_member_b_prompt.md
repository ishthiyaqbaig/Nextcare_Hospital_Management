# Sprint 1 Prompt — Member B (Frontend & Design Lead)

**Branch (create from approved `main` only):** `feat/b-reception-doctor-ui`  
**Scope:** V4 Reception Workspace (`FR-PAT`, `FR-APT`, `FR-QUE` — consuming the `20` finalized operations in `sprint1_reception_contracts.md`) + Doctor Workspace Foundation (queue/patient-banner view)

Read before editing:
- [AGENTS.md](../../AGENTS.md) and [MEMBER_B.md](../../MEMBER_B.md)
- [contracts/openapi/sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md)
- [docs/runbooks/sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md) (14-stage mandatory sprint gate)
- [docs/design/nextcare_v4.html](../../docs/design/nextcare_v4.html) and [docs/specifications/04_ui_ux_design_system.md](../../docs/specifications/04_ui_ux_design_system.md) §§8–10, §20

## Owned Files (Non-Overlapping)
- `frontend/src/features/clinical/` (Reception & Doctor workspace components, forms, hooks, tests)
- `frontend/src/mocks/receptionFixtures.ts` (synthetic fixtures matching `sprint1_reception_contracts.md` for parallel development before Member A merges)
- `frontend/src/features/iam/WorkspaceView.tsx` (wire Reception & Doctor portal tabs cleanly to `frontend/src/features/clinical/`)

## Acceptance Requirements
1. Preserve **NextCare V4** design tokens, typography, card/table layouts, `Pause motion`, `Theme`, and Telugu/English heading patterns. Do not redesign V4 or add V4.1 elements.
2. **Reception Workspace (`/portal/reception`):**
   - Patient Search & Directory (`DataTable`, `SearchInput`, loading/empty/error states).
   - Patient Registration form allowing submission **without mobile number or email**, supporting DOB or approximate age, preferred language (`en`/`te`), and displaying duplicate candidate warnings clearly without silent merges.
   - Appointment Booking interface (select patient, department, doctor, date, available slots, handle `409` slot conflict cleanly).
   - Queue & Token Desk (generate token, call/recall/skip with reason, plus privacy-safe Public Token Display view showing only token numbers and statuses — zero patient names/diagnoses).
3. **Doctor Workspace Foundation (`/portal/doctor`):**
   - Today's doctor queue worklist (`waiting` / `called` / `in_service`) + `PatientIdentityBanner` for selected patient + clearly labeled consultation/Rx placeholders for Sprint 2.
4. Reuse shared components in `frontend/src/components/shared/`; do not duplicate primitives or store fake sessions in `localStorage`.
5. Run `npm run lint`, `npx tsc -b --noEmit`, `npm test` (Vitest tests for form validation, optional phone/email, conflict/error states, and zero-PHI public display), and `npm run build` before requesting Member A review.
