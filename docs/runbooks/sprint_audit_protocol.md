# Permanent Sprint-Wise Audit & Verification Protocol

> **Authority:** Mandatory quality gate for every Option B phase (`Phases 0–9`) and Dec 7–8 demonstration slice ([AGENTS.md](../../AGENTS.md)).<br>
> **Methodology:** **Domain-Based Full-Stack Development with Contract-First Parallel Implementation and CI** (`Task 03E-R`).<br>
> **Rule:** **Do NOT pre-create empty audit reports for future phases.** Record actual audit evidence inside [verification.md](verification.md) (or a phase/sprint-specific report) only when each phase/sprint executes, verified independently by Session C ([post_merge_sprint_audit.md](../../prompts/shared/post_merge_sprint_audit.md)).

---

## Part 0 — Mandatory Phase Gates (`G0`–`G8`) & Requirement Lifecycle (`Task 04A.1`)

Every Option B phase must pass all 9 sequential review gates (`G0`–`G8`) before closing:
- **`G0` — Requirements Review:** Verify exact FRD §§, requirement IDs (`TN-LKSH-NC-BRD-FRD-001` & `traceability_matrix.md`), and `[ORIG]`/`[DER]`/`[POL]`/`[COND]` tags; halt on unapproved rules.
- **`G1` — Architecture, ERD, UI & Security Review:** Approve domain entities, migration sequence, shared component usage, RBAC/scope rules, and design parity with `nextcare_v4_revised.html`.
- **`G2` — Contract Approval:** Jointly sign off on all 18 Contract-First items (`contract_handoff.md`), OpenAPI routes, and `contracts/events/integration_register.md` before domain coding.
- **`G3` — Controlled Implementation:** Execute independent (`I`) and contract-dependent (`C`) domain slices on `feat/<a|b>-<module>` without unauthorized shared edits or cross-domain table writes.
- **`G4` — Developer Self-Audit:** Run `ruff`, `manage.py check`, `makemigrations --check`, `spectacular --validate`, `pytest --reuse-db -v`, `eslint`, `tsc -b --noEmit`, `vitest`, `vite build`, and live local smoke checks.
- **`G5` — Peer Review & Passing CI:** Obtain non-author peer review + green CI (`register-and-docs`, `backend`, `frontend`) before merging via `--no-ff` into `integration/sprint-NN`.
- **`G6` — Independent Session C Integration Audit:** Execute full-stack live API, PG persistence, Redis/Celery, cross-dev (`X`) workflow, and browser verification inside `D:\Nextcare-integration` (`nextcare_integration` + `test_nextcare_integration`, Redis `:6381`, ASGI `:8010`, Vite `:5183`).
- **`G7` — Owner Acceptance:** Enforce zero unresolved `Critical`/`High` defects; any deferred `Medium`/`Low` defect requires explicit documented owner decision before acceptance.
- **`G8` — Merge & Synchronize:** Merge `integration/sprint-NN` → `main`, verify CI on `main`, and synchronize Developer A and Developer B branches before next phase.

**Canonical Requirement Status Taxonomy:** `planned` → `design approved` → `contract approved` → `implemented` → `self-tested` → `peer reviewed` → `integrated` → `audited` → `accepted` | `blocked`.
- **Foundation Acceptance vs. Module Acceptance:** Phase 0 foundation acceptance confirms clean platform architecture, IAM/RBAC, V4 shell parity (`nextcare_v4_revised.html`), and green baseline tests while explicitly recording scoped future prerequisites below. Functional module acceptance (`Phase 1`+) requires complete `G0`–`G8` verification of each delivered clinical/ERP slice.
- **Zero Silent Deferral Rule:** No current `Critical` or `High` foundation defect may be silently deferred (`G7`). Any unresolved prerequisite affecting upcoming modules MUST carry an explicit **Owner**, **Blocking Condition**, **Target Phase**, and **Acceptance Test** (for example, `SCH-01`: Developer A owns adding `IntegrationInbox` `(consumer_name, idempotency_key)` uniqueness, **blocking `FR-BIL` charge ingestion in Phase 1**, verified by `test_integration_idempotency.py`).
- Independent (`I`) slices may progress when approved; dependent (`C`) slices require approved contracts; hard (`H`) dependencies must pass before slice acceptance; cross-developer (`X`) edges require live combined Session C workflow evidence.

---

## Part I — 19-Step Permanent Checkpoint Execution Protocol

Every sprint executes cleanly across small parallel checkpoints (`S<NN>-CP<XX>`) without end-of-sprint big-bang integration:
1. Analyze authoritative source requirements (`TN-LKSH-NC-BRD-FRD-001` & [traceability_matrix.md](../requirements/traceability_matrix.md)).
2. Identify affected modules, business rules, and V4 pages/tabs/states.
3. Identify upstream/downstream dependencies and shared service/event boundaries.
4. Partition the sprint into small functional checkpoints (`S<NN>-CP01..`).
5. Draft, review, and jointly approve API, schema, permission, DB, and event contracts ([contract_handoff.md](../../prompts/shared/contract_handoff.md)).
6. Assign Domain-Based Full-Stack ownership (`22` Developer A ERP & Shared Platform / `22` Developer B Clinical HMS & Shared UI per `docs/module_register.csv`), locking cross-module contracts (`contracts/events/integration_register.md`) before coding.
7. Developer A implements full-stack checkpoint deliverables for A-owned ERP/shared modules on `feat/a-*` (following shared backend/migration checks).
8. Developer B implements full-stack checkpoint deliverables for B-owned Clinical HMS modules on `feat/b-*` (consuming A's IAM/outbox contracts and submitting new Django migrations for A's review).
9. Both run full backend (`pytest --reuse-db`, `ruff`, `makemigrations --check`) AND frontend (`eslint`, `tsc`, `vitest`, `build`) tests for their full-stack checkpoints.
10. Review checkpoint PRs across shared boundaries (A reviews B's migrations/shared backend hooks; B reviews A's shared UI/token consumption; both verify contract compatibility and security).
11. Merge approved checkpoint PRs into **`integration/sprint-NN`** using **ancestry-preserving merges (`--no-ff`)** (do not repeatedly squash-merge long-lived feature branches).
12. Replace temporary UI mock dependencies on that checkpoint with actual Django REST API & Channels WebSocket integration.
13. Verify the real merged checkpoint feature end-to-end including PostgreSQL row & `audit_events` persistence (`post-merge checkpoint verification`).
14. Log any checkpoint defects, fix in scope, and retest before closing the checkpoint.
15. Repeat steps 5–14 for subsequent checkpoints (overlapping independent checkpoints where dependencies permit — no unnecessary idle waiting).
16. Upon completing all sprint checkpoints on `integration/sprint-NN`, execute **Independent Session C Full-Sprint Functional Audit** ([post_merge_sprint_audit.md](../../prompts/shared/post_merge_sprint_audit.md)) inside the isolated integration environment (`D:\Nextcare-integration`, `nextcare_integration` + `test_nextcare_integration`, Redis `:6381`, ASGI `:8010`, Vite `:5183`).
17. **Defect Policy & Owner Acceptance:** **Zero unresolved `Critical` or `High` severity defects are permitted for sprint acceptance.** Any lower-severity defect requires explicit owner review. Obtain explicit owner acceptance.
18. Merge the accepted `integration/sprint-NN` PR into protected **`main`**.
19. Synchronize both Member A and Member B local branches from updated `main` before starting Sprint `NN+1`.

---

## Part II — Mandatory 14-Stage Audit Verification Matrix

Every executed sprint must capture empirical evidence across all 14 stages (checked both during checkpoint integration and final Session C sprint audit):

1. **Pre-Sprint Requirements Verification** — Confirm exact authoritative FRD section numbers, requirement IDs (`TN-LKSH-NC-BRD-FRD-001` & [traceability_matrix.md](../requirements/traceability_matrix.md)), and identify `[ORIG]` vs `[DER]` vs `[POL]` vs `[COND]`; stop on unapproved clinical/financial rules.
2. **Page Inventory** — Enumerate every V4 portal (`0..23`), tab, form, table, modal, print view, and negative/loading/empty/error state in scope per [04_ui_ux_design_system.md](../specifications/04_ui_ux_design_system.md) & [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md).
3. **API & Database Contract Verification** — Review [01_architecture_and_db.md](../specifications/01_architecture_and_db.md), [02_api_and_socket_specs.md](../specifications/02_api_and_socket_specs.md), and [api_coverage_matrix.md](../../contracts/openapi/api_coverage_matrix.md); publish finalized sprint contract specs + event schemas (`contracts/openapi/`, `contracts/events/`) and run pre-migration joint review before `migrate`.
4. **Dependency Verification** — Confirm upstream sprint deliverables/shared contracts are live; verify zero unapproved packages added to `requirements*.txt`, `package*.json`, or `docker-compose.yml` without owner sign-off.
5. **Individual Domain Implementation** — Developer A builds full-stack ERP/Shared checkpoints on `feat/a-*`; Developer B builds full-stack Clinical HMS + Shared UI checkpoints on `feat/b-*`. Both use their own private local PostgreSQL instances (`nextcare_dev` / `test_nextcare_dev`), never merge local DBs, and enforce zero direct cross-domain table writes (`integration_register.md`).
6. **Cross-Module Integration (`integration/sprint-NN`)** — Replace any labeled temporary UI mocks or simulated cross-module stubs with live Django REST + CSRF session + `IntegrationOutbox`/`Inbox` + scoped WebSocket integration; verify `spectacular --validate --fail-on-warn` and clean TypeScript client typing.
7. **Page-by-Page Functional Audit** — Walk every page in the sprint's Page Inventory against functional requirements, edge cases, loading/empty/error states, and zero-PHI rules (`P2` screens explicitly marked preview-only).
8. **Business Control Verification** — Verify server/DB enforcement (never UI-only!) of every in-scope `CTL-*` rule (`03_roles_and_workflows.md` §14.2: atomic UHID/tokens, `409` slot/bed locks, immutable signed clinical/billing records, idempotent charges/payments, no pre-pay ER block).
9. **Security & Permission Testing** — Execute negative tests via direct API & WebSocket requests: `401` unauthenticated, `403`/`404` wrong portal/role/department/cross-patient scope, CSRF rejection, session revocation, unapproved report release denial, malformed upload rejection.
10. **PostgreSQL Persistence Verification** — Confirm created/updated domain rows, version chains, and `audit_events` rows persist in PostgreSQL across full backend + frontend process restarts (`pytest --reuse-db` + live ASGI check).
11. **Browser Verification** — Exercise live rendered flows in Chrome/Edge against running Django ASGI + Vite/Nginx covering portal gateway, login, workspace switch, form validation, data tables, logout, responsive viewport, and console/network cleanliness (never claim browser verification without executing it).
12. **Regression Testing** — Run `py -3.11 scripts/validate_repo.py`, `ruff check .`, `manage.py check`, `manage.py makemigrations --check --dry-run`, `manage.py spectacular --validate --fail-on-warn`, `pytest --reuse-db -v`, `npm run lint`, `npx tsc -b --noEmit`, `npm test`, and `npm run build` with **zero ignored failures**.
13. **Defect Correction** — Log every functional, security, UI, or contract defect surfaced in Stages 7–12, fix in scope with regression tests, and re-run affected checks.
14. **Owner Acceptance** — Summarize exact source IDs, changed files, real test outputs, V4 compliance, unresolved `[POL]`/`[COND]` boundaries, and open PR to `main` for peer review + CI + project owner acceptance (**dev complete ≠ hospital production UAT**).

---

## Part III — Required Phase-Wise Audit & Evidence Checklist (`Task 04A.1` §10)

Every phase audit summary (recorded in [verification.md](verification.md) at phase close) must capture:
1. Source requirement references (`FR-*`, `BRL-*`, `CTL-*`, `TC-*`).
2. Module & slice ownership (`22` A / `22` B).
3. Dependency classification (`I`, `C`, `H`, `X`) and hard-dependency status.
4. Approved ERD & OpenAPI/event contracts (`integration_register.md`).
5. UI portal & route inventory (distinguishing implemented vs planned `P2`).
6. Django model & migration inventory (`makemigrations --check --dry-run` clean).
7. Actual REST & WebSocket/Outbox interfaces exercised.
8. Security, RBAC, CSRF, patient-scope & immutable `AuditEvent` verification.
9. Individual developer self-audit evidence (`G4`).
10. Cross-domain integration evidence in `integration/sprint-NN` (`G6`).
11. Live Chrome/Edge browser verification (or exact documented blocker).
12. Severity-ranked defect register (`Critical`/`High` must equal `0`; `Medium`/`Low` owner decisions noted).
13. Full regression command results (exact exit codes & counts).
14. Formal owner acceptance decision (`G7`/`G8`).
