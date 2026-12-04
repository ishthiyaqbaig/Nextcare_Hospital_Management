# Phase 1 Prompt — Developer B (`@Abhiramtshetty`, Clinical HMS & Shared Frontend Lead)

**Domain Feature Branch:** `feat/b-patient-appointment-queue` *(consolidation of `feat/b-reception-doctor-ui` for full-stack Clinical Phase 1; integrate via PR into `integration/sprint-01`)*<br>
**Checkpoint Integration Target:** `integration/sprint-01` (ancestry-preserving `--no-ff` merges; final Sprint/Phase 1 PR → `main` only after Session C audit)<br>
**Scope (`Task 03E-R` Phase 1):** **Full-Stack** delivery (PostgreSQL models, Django migrations, services, DRF APIs, Channels WS events, backend `pytest` tests + V4 React Portal `2` Reception & Portal `3` Doctor UI + Vitest tests) for **`FR-PAT` (§11)**, **`FR-APT` (§12)**, and **`FR-QUE` (§13)** + shared UI/WS client updates!

Read before editing:
- [AGENTS.md](../../AGENTS.md), [MEMBER_B.md](../../MEMBER_B.md), and [setup.md](../../docs/runbooks/setup.md) (§2A **Developer B Full-Stack Local Setup**)
- [contract_handoff.md](../shared/contract_handoff.md), [sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md), [sprint1_admin_billing_contracts.md](../../contracts/openapi/sprint1_admin_billing_contracts.md), and [integration_register.md](../../contracts/events/integration_register.md) (`INT-01`, `INT-10A`)
- [sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md) (Gates `G0`–`G8` + 19-step Checkpoint + 14-stage Audit Protocol)
- [01_architecture_and_db.md](../../docs/specifications/01_architecture_and_db.md) §§7.1–7.9, 16.E; [02_api_and_socket_specs.md](../../docs/specifications/02_api_and_socket_specs.md) §§5–6; [03_roles_and_workflows.md](../../docs/specifications/03_roles_and_workflows.md) §§6.1–6.3
- [nextcare_v4_revised.html](../../docs/design/nextcare_v4_revised.html), [NextCare_V4_traceability.md](../../docs/design/NextCare_V4_traceability.md), and [04_ui_ux_design_system.md](../../docs/specifications/04_ui_ux_design_system.md) §§8–10, §20

---

## Owned Files (Phase 1 Full-Stack + Shared Frontend)
- **Backend (`FR-PAT`, `FR-APT`, `FR-QUE`):**
  - `backend/apps/patients/` (`Patient`, `PatientIdentifier`, `PatientGuardian`, `PatientConsent`, `PatientIdentityMerge`, migrations, UHID sequence caller, duplicate similarity service, views/serializers/urls, `pytest` tests)
  - `backend/apps/appointments/` (`DoctorProfile`, `DoctorSchedule`, `Appointment`, `QueueToken`, migrations, `select_for_update()` slot/token locking, post-commit outbox → Channels WS broadcast, views/serializers/urls, `pytest` tests)
  - `backend/config/urls.py` & `backend/apps/common/consumers.py` (URL mount + WS group additions submitted for Developer A review)
- **Frontend (`V4` + Shared UI/WS):**
  - `frontend/src/features/clinical/` (Portal `2` Reception tabs + Portal `3` Doctor queue/patient banner UI + API/WS hooks + Vitest suites)
  - `frontend/src/lib/realtime/` (WebSocket subscription client wrapper around `buildWebSocketUrl` + authoritative REST refetch on reconnect)
  - `frontend/src/features/iam/WorkspaceView.tsx` (wire Portal `2` Reception & Portal `3` Doctor tabs to `features/clinical/`)
  - `frontend/src/components/shared/` (support Developer A's Portal `14`/`0` UI consumption of shared primitives)

---

## Phase 1 Checkpoints (`P01-B-CP01`–`P01-B-CP06`) — Developer B Full-Stack Deliverables

| Checkpoint | Reqs & Module | Full-Stack Deliverables (Backend + V4 UI) | Cross-Domain & Review Rules | Acceptance Tests & Evidence |
|---|---|---|---|---|
| **P01-B-CP01:** Patient registration (`FR-PAT`) | `FR-PAT-01,02,04,09,10`, `BRL-001..003` | `patients` app + `0001_initial` migration; `POST /api/v1/patients/` generating atomic UHID (`ADM` seq + `select_for_update`), optional phone/email, DOB or `approximate_age`, `duplicate_candidates`, `AuditEvent`, `INT-01` outbox event + V4 `Reception -> Patients -> Register` UI | Developer A reviews migration & `ADM`/`BIL` contract usage; never write directly to `billing.*` | `pytest`: `TC-001`, `TC-003`, 403 negative role; `vitest`: submit without phone/email succeeds & duplicate banner shows |
| **P01-B-CP02:** Patient search, detail & update (`FR-PAT`) | `FR-PAT-03,05`, `BRL-014..015` | `GET /api/v1/patients/`, `GET /api/v1/patients/{id}/`, `PATCH /api/v1/patients/{id}/`, `GET /api/v1/patients/duplicate-candidates/` with scoped RBAC + audit before/after + `SearchInput`/`DataTable`/`PatientIdentityBanner` UI | Zero unauthorized clinical leak to Reception | `pytest`: `TC-002`, `TC-026`, `TC-040`; `vitest`: search filter, detail drawer, `403`/`404` banner + PG reload persistence |
| **P01-B-CP03:** Appointment availability & booking (`FR-APT`) | `FR-APT` §12 | `appointments` models/migration (`DoctorProfile`, `DoctorSchedule`, `Appointment` with PostgreSQL `ExclusionConstraint` `tstzrange`/`btree_gist` & `DoctorProfile` lock); `GET /doctors/`, `GET /appointments/availability/` (IST normalized), `POST /appointments/` (`Idempotency-Key`, `409 APPOINTMENT_SLOT_UNAVAILABLE`) + V4 booking UI | Developer A reviews migration, `btree_gist` overlap exclusion, & `config/urls.py` wiring | `pytest`: `TC-004` + concurrent slot `409` test; `vitest`: `409` recovery banner & loading/empty states |
| **P01-B-CP04:** Appointment management (`FR-APT`) | `FR-APT` §12 | `GET /appointments/`, `POST /appointments/{id}/{check-in,reschedule,cancel}/` (canonical ascending lock order on reschedule, cancel reason mandatory, `INT-10A` same-tx outbox hook; atomic idempotent check-in + token recommendation pending joint approval) + Schedule List modals (`Check-In`, `Reschedule`, `Cancel`) | Audit trail for every cancellation/reschedule; deadlock retry coverage | `pytest`: valid/invalid transitions (`409`); `vitest`: mandatory cancel reason validation & live status update |
| **P01-B-CP05:** Queue token, Doctor worklist & real-time WS (`FR-QUE`) | `FR-QUE` §13, `BRL-014` | `QueueSequence` (IST daily rollover per dept) + `QueueToken` (optional walk-in `appointment_id=null`, active partial UQ per appointment) + `GET/POST /queue/tokens/`, `call/recall/start/complete/skip`, zero-PHI `/queue/boards/{dept_id}/display/`, same-tx outbox → post-commit `/ws/v1/workspace/{reception,doctor}/` + Reception Token Desk, **Doctor Queue Worklist in Portal `3` `Overview` tab** (no dead sidebar links), & Public Display Board + `lib/realtime/` WS reconnect REST resync client | Explicit Phase 2 marker on `Doctor` `Patients`/`Consultations`/`Orders` tabs; A reviews WS dept/revocation scope | `pytest`: `TC-005`, duplicate token race, `409` state guards, WS `4401`/`4403`/revocation, zero PHI broadcast check; `vitest`: 2-tab live WS + reconnect REST resync + zero PHI board |
| **P01-B-CP06:** Integrated verification, reciprocal sync & Session C prep | All Phase 1 V4 screens (`0`, `2`, `3`, `23`) | Remove temporary mocks from completed Phase 1 screens, verify joint `PAT -> BIL` (`INT-01`) with Developer A in `integration/sprint-01`, **pull & locally verify Developer A's accepted checkpoints**, complete 17-field checkpoint evidence, and resolve Session C findings ([post_merge_sprint_audit.md](../shared/post_merge_sprint_audit.md)) | Full CI green (`pytest`, `ruff`, `vitest`, `lint`, `tsc`, `build`) + `makemigrations --check` | Zero `Critical`/`High` defects; `nextcare_v4_revised.html` accessibility/motion rules intact |

*Full-Stack Discipline:* Always keep business rules on the Django server (`401`/`403`/`404`/`409`), never store fake sessions in `localStorage`, and never commit local DB dumps or unreviewed shared backend/dependency edits.
