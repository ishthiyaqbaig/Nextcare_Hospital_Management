# Phase 1 Prompt — Developer A (`@ishthiyaqbaig`, ERP & Shared Backend Lead)

**Domain Feature Branch:** `feat/a-billing-foundation` *(supersedes old horizontal branch `feat/a-patient-appointment-queue`; integrate via PR into `integration/sprint-01`)*<br>
**Checkpoint Integration Target:** `integration/sprint-01` (ancestry-preserving `--no-ff` merges; final Sprint/Phase 1 PR → `main` only after Session C audit)<br>
**Scope (`Task 03E-R` Phase 1):** Full-stack **`FR-BIL` (§28 Billing Foundation)** + **`FR-ADM`/`FR-IAM` Shared Foundation Completeness** + **`INT-01`/`INT-02` `billing.charge_requested.v1` Consumer** + **Migration/Contract Review of Developer B's Clinical Phase 1 (`FR-PAT`, `FR-APT`, `FR-QUE`)**.

Read before editing:
- [AGENTS.md](../../AGENTS.md), [MEMBER_A.md](../../MEMBER_A.md), and [option_b_master_implementation_plan.md](option_b_master_implementation_plan.md)
- [contract_handoff.md](../shared/contract_handoff.md), [integration_register.md](../../contracts/events/integration_register.md) (`INT-01`, `INT-02`, `INT-13`)
- [sprint1_admin_billing_contracts.md](../../contracts/openapi/sprint1_admin_billing_contracts.md), [sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md) & [sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md)
- [01_architecture_and_db.md](../../docs/specifications/01_architecture_and_db.md) §§4, 7.1–7.9, 8.7–8.10, 16.E; [02_api_and_socket_specs.md](../../docs/specifications/02_api_and_socket_specs.md) §§4.3, 17, 25.3; [03_roles_and_workflows.md](../../docs/specifications/03_roles_and_workflows.md) §11

---

## Owned Files (Phase 1)
- `backend/apps/billing/` (models `Invoice`, `InvoiceItem`, `ChargeRequest` / `IntegrationInbox` consumer, migrations, services, serializers, views, urls, ReportLab draft invoice stub, tests)
- `backend/apps/administration/` & `backend/apps/iam/` (shared `ServiceCatalog`/`Tariff`/`DocumentNumberSequence` CRUD APIs needed by Phase 1 reception/billing)
- `backend/apps/integration/` (transactional `IntegrationOutbox` → `IntegrationInbox` dispatch helpers for `billing.charge_requested.v1`)
- `frontend/src/features/billing/` & `frontend/src/features/administration/` (V4 Portal `14` Billing Charge Intake / Draft Invoice view + Portal `0` Service/Tariff master view consuming Developer B's shared UI kit)
- `contracts/openapi/nextcare-v1.yaml` (jointly exported after `FR-PAT`/`FR-APT`/`FR-QUE`/`FR-BIL` checks pass `manage.py spectacular --validate --fail-on-warn`)

---

## Phase 1 Checkpoints (`P01-A-CP01`–`P01-A-CP05`) — Developer A Full-Stack Deliverables

| Checkpoint | Reqs & Module | Full-Stack Deliverables (Backend + V4 UI) | Cross-Module / DB Dependencies | Acceptance Tests & Review Gate |
|---|---|---|---|---|
| **P01-A-CP01:** Shared masters & IAM prereqs | `FR-ADM` §9, `FR-IAM` §10, `FR-SYS` §52 | Expose `/api/v1/admin/{departments,specializations,service-catalog,tariffs,tariffs/resolve,document-sequences}/` & `/api/v1/iam/{roles,permissions}/` + `PortalPermission` + fix `R-05` `ScopeType.HOSPITAL` desk bindings in `seed_demo` + verify `next_sequence()` lock (`UHID`, `INV`) + same-tx `IntegrationOutbox` post-commit dispatcher | `iam.User`, `administration.*`, `audit.AuditEvent` | Concurrent `DocumentNumberSequence` test; Portal `0` Admin Masters UI + Vitest; `403` denied `AuditEvent` check |
| **P01-A-CP02:** `SCH-01` fix + `billing` schema & charge consumer *(BLOCKER GUARD)* | `FR-BIL` §28, `FR-SYS` (`INT-01`, `INT-02`, `CTL-16`, `SCH-01`) | **Mandatory Prerequisite (`SCH-01`):** Add nullable `idempotency_key`, `payload_sha256`, `replayed_from_inbox_id`, durable outer `attempt_count`/`last_attempt_at`, and partial `UniqueConstraint` `(consumer_name, idempotency_key)` (`~Q(status='rejected')`) on `integration.IntegrationInbox` (`0002` migration) BEFORE enabling billing ingestion; then build `billing` initial migration (`BillingChargeRequest`, `Invoice`, `InvoiceItem`, `uq_billing_active_source_charge`, authoritative `FR-ADM` tariff resolution ignoring payload price) inside single `transaction.atomic()` | `integration.IntegrationInbox`, `administration.Tariff` | `pytest`: `test_integration_idempotency.py` (**all 10 cases**: same `event_id`, different `event_id`+same key, concurrent race, rollback+retry, `rejected` replay lineage, legitimate repeated keys, sync+async dup, migration compat, multi-consumer isolation, conflicting payload `409`); missing-tariff audit |
| **P01-A-CP03:** Billing charge review APIs & Portal 14 UI | `FR-BIL` §28 (`R-10`) | `GET/POST /api/v1/billing/charges/`, `GET/POST /api/v1/billing/reconciliation/{rejected,inbox/{id}/replay}/`, `GET/POST /api/v1/billing/invoices/` (`Idempotency-Key` + draft assembly, `R-10` only); V4 Portal `14` (`Billing` Charge Queue & Draft Invoice tab using B's `DataTable`/`CurrencyDisplay`, replacing `SYNTH-PREV`) | Developer B `patients.profile.v1` contract (`INT-01`) | `TC-017`; rejected-event replay auth (`403` non-`R-10`/`R-01`); `403` when `R-05` or `R-14` calls `/api/v1/billing/*`; Vitest Portal 14 |
| **P01-A-CP04:** Cross-domain review & reciprocal sync (`FR-PAT`, `FR-APT`, `FR-QUE`) | `FR-PAT`, `FR-APT`, `FR-QUE` | Review B's `patients` & `appointments` Django migrations (`btree_gist` non-superuser check, `QueueSequence`), `401`/`403`/`404`/`409` enforcement, zero-PHI WS payload, and `INT-01` emission before `--no-ff` merge into `integration/sprint-01`; **pull and locally verify Developer B's accepted checkpoints** (`13-step checkpoint workflow`) | Developer B PRs (`feat/b-patient-appointment-queue`) | Verify B never writes to `billing.*` or mutates `iam.*`; confirm clean `makemigrations --check --dry-run` and 17-field checkpoint evidence |
| **P01-A-CP05:** Phase 1 integrated verification & OpenAPI export | All Phase 1 (`FR-ADM`, `FR-BIL`, `FR-PAT`, `FR-APT`, `FR-QUE`) | Re-export `nextcare-v1.yaml` via `spectacular --validate --fail-on-warn`, verify live PG persistence on `PAT -> BIL` optional card fee, support Session C audit ([post_merge_sprint_audit.md](../shared/post_merge_sprint_audit.md)) | Full `integration/sprint-01` stack | Zero unresolved `Critical`/`High` defects; owner acceptance recorded before `integration/sprint-01` → `main` |

*Boundary Rule:* Never edit Developer B's clinical models/UI directly; never bypass PR review for shared `config/` or `iam/` changes; keep all local testing on your own PG instance and verify integrated work in `D:\Nextcare-integration`.
