> **[HISTORICAL — SUPERSEDED AFTER SPRINT 1]** Preserved historical Sprint 1 demo plan. Sprint 1 closed and merged into `main` on 2026-12-07; see [README.md](../../README.md) and [verification.md](../runbooks/verification.md).

# Accelerated Sprint Plan — December 7–8, 2026 Demo

**Target Demo Date:** December 7, 2026 (Contingency: December 8, 2026) *(Preserved Unchanged)*<br>
**Design Baseline:** NextCare V4 (`ADR-001` — [nextcare_v4.html](../../docs/design/nextcare_v4.html) & revised [nextcare_v4_revised.html](../../docs/design/nextcare_v4_revised.html); proposed V5 rejected)<br>
**Demo Scope:** `Portal Gateway → Authorized Staff Login → Patient Registration → Appointment → Queue → Doctor Consultation → Prescription → Laboratory → Pharmacy → Billing → Simulated Payment` (plus P1 Patient Portal / Public Website if time permits, and clearly labeled P2 visual previews for remaining modules).

> **Important (`Task 03E-R` Methodology & Feasibility Note):** While this target date remains preserved unchanged for owner planning, active project execution now follows **Domain-Based Full-Stack Development (`Task 03E-R`)**: **Developer A** owns ERP & Shared Backend (`22` modules) and **Developer B** owns Clinical HMS & Shared Frontend (`22` modules). All 44 modules remain preserved in `docs/module_register.csv` under **Phases 0–9** ([option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md)), which also contains the separate **Engineering Capacity & Realistic Deadline Assessment (§4)** evaluating full-stack velocity risks against December 7–8 without altering the target date. All work follows the 14-stage [sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md).

## Schedule & Milestones

### Day 1 Evening (2026-12-03) — Task 01A Repo Foundation (Complete) & Task 01B Approval
- Complete folder organization, ADRs, 44-module register, `.env.example`, contracts/prompts placeholders, and scaffolding plan.
- Wait for explicit approval to begin Task 01B (Django + React initialization).

### Day 2 (2026-12-04) — Phase 0: Core Scaffolds, Custom User Model, Auth & Masters
- **Morning (~4 hrs):**
  - **Member A:** Initialize `backend/` (Django 5.2 LTS, DRF, Channels, Celery, `psycopg[binary]`, `drf-spectacular`), design `iam.User` + RBAC + Department + WorkspaceGrant + `AuditEvent` models (`0001_initial.py`).
  - **Joint Gate:** Review `iam` models and `0001_initial.py` **before** running `manage.py migrate` on PostgreSQL `nextcare_dev`.
  - **Member B:** Initialize `frontend/` (Vite, React, TypeScript, Tailwind CSS, shadcn/ui, Lucide, Recharts, Vitest), implement V4 CSS tokens, `PortalGateway` (24 portals), and `DepartmentLoginForm` with synthetic mock API.
- **Afternoon (~4 hrs):**
  - **Member A:** Implement `/api/health/`, `/api/ready/`, `/api/v1/auth/login/` (validating `workspace_slug` grant -> `403` on unauthorized portal), `/auth/logout/`, `/auth/me/`, `/auth/workspaces/select/`, `FR-ADM` masters (hospital, departments, services, tariffs, UHID/invoice sequences), `seed_demo` synthetic command, and RBAC negative tests. Verify Celery worker in Linux container / WSL + Channels ASGI on `nextcare-redis`.
  - **Member B:** Build V4 `AppShell`, `PatientIdentityBanner`, `StatusBadge`, `CurrencyDisplay`, `DataTable`, `Loading/Empty/ErrorState`, and wire `DepartmentLoginForm` + `PortalGateway` to live Django session/CSRF auth.
  - **Checkpoint 1:** Staff logs into authorized portal (and gets `403` on unauthorized portal); audit event recorded.

### Day 3 (2026-12-05) — P0 Clinical Spine Part 1 (`FR-PAT`, `FR-APT`, `FR-QUE`, `FR-OPD`, `FR-EMR`, `FR-RX`)
- **Member A:**
  - `patients`: UHID atomic sequence, registration without mandatory phone/email, allergies, duplicate warning.
  - `appointments` + `queue`: slot booking concurrency check, token generation, `/ws/v1/` Channels live queue update (no PHI on public display).
  - `clinical` + `prescriptions`: OPD encounter, vitals, clinical note finalize (immutable), signed Rx + `prescription.ready.v1`.
  - Publish OpenAPI + synthetic payloads early for B.
- **Member B:**
  - Reception Portal UI: Patient Directory & Registration (no phone/email required), Appointment Booking, Token Desk & Privacy-Safe Public Token Display.
  - Doctor Portal UI: Consultation Queue, `PatientIdentityBanner` + Allergy Banner, Vitals & Clinical Notes (read-only once finalized), Prescription Editor, Lab Order entry.
  - **Checkpoint 2:** Synthetic patient registered → booked → token called live → consulted → Rx & Lab order signed.

### Day 4 (2026-12-06) — P0 Clinical-to-Revenue Spine Part 2 (`FR-LAB`, `FR-PHM`, `FR-INV`, `FR-BIL`, `FR-PAY`)
- **Member A:**
  - `laboratory`: sample collection, technician draft result vs approver verification/release gate (`403` if tech tries to release), ReportLab PDF lab report, emits `billing.charge_requested.v1`.
  - `pharmacy` & `inventory` core: `MedicineBatch` expiry/stock enforcement, idempotent dispense → emits `billing.charge_requested.v1`.
  - `billing` & `payments` core: idempotent charge consumer → `Invoice` + `InvoiceItem` (INR) + ReportLab PDF invoice; idempotent simulated payment (`SIMULATED` gateway label) + receipt.
- **Member B:**
  - Laboratory Portal UI (Orders, Samples, Draft Entry, Approver Release, Print/Download PDF).
  - Pharmacy Portal UI (Prescription Queue, Batch/Expiry Picker, Dispense).
  - Billing Portal UI (Charge Review, Invoice Generation, Simulated Payment Counter, Receipt Print/PDF).
  - If ahead of schedule (**P1**): Patient Portal (`FR-POR` own released lab reports & paid invoices) + Public Website (`FR-WEB` hospital info) + clearly labeled **P2** preview tabs for remaining 29 modules.
  - **Checkpoint 3:** Full demo spine runs end-to-end with real PostgreSQL persistence and PDF outputs.

### Day 5 (2026-12-07) — Integration, Security/Negative Tests & Demo Rehearsal
- Run full `pytest` (positive workflow + negative RBAC/dept/patient scope + unapproved lab release + expired batch + duplicate payment idempotency).
- Run `npm run lint`, `tsc --noEmit`, Vitest, Vite production build, and Playwright end-to-end smoke.
- Verify Docker Compose (`web`, `asgi`, `celery-worker`, `nginx`) alongside native/hybrid mode.
- Execute scripted synthetic demo walkthrough and record verification evidence in [verification.md](../../docs/runbooks/verification.md) and [setup.md](../../docs/runbooks/setup.md) (for complete post-demo delivery across all 44 modules, see [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md)).

### Contingency Day (2026-12-08)
- Resolve any defects surfaced during Day 5 rehearsal, re-run CI checks, and lock demo snapshot.
