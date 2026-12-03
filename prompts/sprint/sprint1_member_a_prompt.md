# Sprint 1 Prompt — Member A (Backend & Integration Lead)

**Branch (create from approved `main` only):** `feat/a-patient-appointment-queue`  
**Scope Modules:** `FR-PAT` (§11: `5` finalized core ops), `FR-APT` (§12: `7` core ops), `FR-QUE` (§13: `8` core ops) — **`20` finalized Sprint 1 REST ops** + Channels WS events (`18` extended ops in `02` §§5–6 deferred to later slices).

Read before editing:
- [AGENTS.md](../../AGENTS.md) and [MEMBER_A.md](../../MEMBER_A.md)
- [contracts/openapi/sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md)
- [docs/runbooks/sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md) (14-stage mandatory sprint gate)
- [docs/specifications/01_architecture_and_db.md](../../docs/specifications/01_architecture_and_db.md) §§7.1–7.9
- [docs/specifications/02_api_and_socket_specs.md](../../docs/specifications/02_api_and_socket_specs.md) §§5–6
- [docs/specifications/03_roles_and_workflows.md](../../docs/specifications/03_roles_and_workflows.md) §§6.1–6.3

## Owned Files (Non-Overlapping)
- `backend/apps/patients/` (new Django app: models, migrations, services, serializers, views, urls, tests)
- `backend/apps/appointments/` (new Django app covering schedules, appointments, queue tokens, Channels post-commit broadcast, tests)
- `backend/config/settings/base.py` & `backend/config/urls.py` (register `apps.patients` and `apps.appointments` only)
- `contracts/openapi/nextcare-v1.yaml` (re-export with `manage.py spectacular --validate --fail-on-warn`)

## Acceptance Requirements
1. Register patients **without mandatory phone number or email** (`TC-001`), generating atomic unique `UHID` via `DocumentNumberSequence` (`select_for_update`), supporting DOB or approximate age, and flagging duplicate candidates without auto-merging (`TC-003`).
2. Prevent double-booking of doctor slots using database transaction locking (`409 SLOT_CONFLICT`, `TC-004`).
3. Generate atomic queue tokens (`TC-005`), validate state transitions (`waiting` → `called` → `in_service` → `completed`), broadcast minimal non-PHI `realtime.envelope.v1` events after `transaction.on_commit`, and ensure public queue display exposes zero PHI.
4. Enforce centralized IAM role + department scope on every endpoint (`401`/`403`/`404`) and write append-only `AuditEvent` records.
5. Do **not** implement `FR-OPD`, `FR-RX`, `FR-LAB`, `FR-PHM`, `FR-BIL`, or `FR-PAY` in this branch.
6. Run `pytest --reuse-db -v` (positive + negative + concurrency tests), `ruff check .`, and `manage.py spectacular --validate --fail-on-warn`, reporting actual outputs before requesting Member B review.
