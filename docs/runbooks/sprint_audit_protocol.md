# Permanent Sprint-Wise Audit & Verification Protocol

> **Authority:** Mandatory quality gate (`OD-09`, `OD-10` in [hospital_policy_register.md](../requirements/hospital_policy_register.md) §3) for every Option B phase (`Phases 0–9`) and Dec 7–8 demonstration slice ([AGENTS.md](../../AGENTS.md)).<br>
> **Methodology:** **Domain-Based Full-Stack Development with Contract-First Parallel Implementation and CI** (`Task 03E-R`).<br>
> **Rule:** **Do NOT pre-create empty audit reports for future phases.** Record actual audit evidence inside [verification.md](verification.md) (or a phase/sprint-specific report) only when each phase/sprint executes, verified independently under the **Dual Session C (`Session C-A` & `Session C-B`)** governance model ([post_merge_sprint_audit.md](../../prompts/shared/post_merge_sprint_audit.md)).

---

## Part 0 — Mandatory Phase Gates (`G0`–`G8`) & Requirement Lifecycle (`Task 04A.1`)

Every Option B phase must pass all 9 sequential review gates (`G0`–`G8`) before closing:
- **`G0` — Requirements Review:** Verify exact FRD §§, requirement IDs (`TN-LKSH-NC-BRD-FRD-001` & `traceability_matrix.md`), and `[ORIG]`/`[DER]`/`[POL]`/`[COND]` tags; halt on unapproved rules.
- **`G1` — Architecture, ERD, UI & Security Review:** Approve domain entities, migration sequence, shared component usage, RBAC/scope rules, and design parity with `nextcare_v4_revised.html`.
- **`G2` — Contract Approval:** Jointly sign off on all 18 Contract-First items (`contract_handoff.md`), OpenAPI routes, and `contracts/events/integration_register.md` before domain coding.
- **`G3` — Controlled Implementation:** Execute independent (`I`) and contract-dependent (`C`) domain slices on `feat/<a|b>-<module>` without unauthorized shared edits or cross-domain table writes.
- **`G4` — Developer Self-Audit:** Run `ruff`, `manage.py check`, `makemigrations --check`, `spectacular --validate`, `pytest --reuse-db -v`, `eslint`, `tsc -b --noEmit`, `vitest`, `vite build`, and live local smoke checks.
- **`G5` — Peer Review & Passing CI:** Obtain non-author peer review + green CI (`register-and-docs`, `backend`, `frontend`) before merging via `--no-ff` into `integration/sprint-NN`.
- **`G6` — Independent Dual Session C Integration Audit (`Session C-A` & `Session C-B`):** Execute mandatory verification in **BOTH** isolated integration worktrees (**`Session C-A`** on `ISHTHIYAQ`: `D:\Nextcare-integration`; **`Session C-B`** on Developer B's host: `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration` — `nextcare_integration` + `test_nextcare_integration`, `nextcare_integration_user`, Redis `:6381`, Celery `-Q integration_sprint,celery` on `:6381/1`, ASGI `:8010`, Vite `:5183` per [setup.md](setup.md) §3A) against the **exact same Candidate Integration Commit SHA** on `integration/sprint-NN`.
  - **Per-Checkpoint Role Split (Zero `N/A` Permitted):** For **every** checkpoint (`P<N>-<A|B>-CP<XX>`), the **checkpoint author's Session C** executes integrated regression + affected dependency tests (explicitly classified as *integrated regression confirmation*, **never** independent acceptance), while the **non-author's Session C** executes mandatory baseline + affected dependency tests + independent reciprocal functional, security/RBAC, PG persistence, and live browser verification (detailed exploratory cases may be cleanly divided). **Neither Session C field (`#10` or `#11`) may be marked `N/A`** for an accepted checkpoint. If fixes alter the Candidate SHA, reconcile and retest affected scope in **both** `Session C-A` and `Session C-B` before acceptance.
- **`G7` — Acceptance Authority (`Checkpoint` vs `Sprint`):**
  - **Checkpoint-Level Acceptance:** Authorized jointly via `G5` non-author peer approval + green CI + matching verified Candidate SHAs in **both** `Session C-A` and `Session C-B` (`0` unresolved `Critical`/`High` defects; `17/17` fields complete), establishing the **Accepted Integration Commit SHA**. Both developers synchronize active `feat/*` branches to the Accepted SHA before dependent work proceeds (independent `I` work continues only where no unaccepted hard prerequisite exists).
  - **Sprint-Level Owner Acceptance (`G7`):** Mandatory **both `Session C-A` and `Session C-B`** consolidated end-of-sprint verification on the identical final `integration/sprint-NN` SHA (`0` unresolved `Critical`/`High` defects; any deferred `Medium`/`Low` defect requires explicit owner decision) + explicit **Project Owner approval** before `G8`.
- **`G8` — Merge & Synchronize:** Merge `integration/sprint-NN` → `main`, verify CI on `main`, and synchronize Developer A and Developer B branches before next phase.

**Canonical Requirement Status Taxonomy:** `planned` → `design approved` → `contract approved` → `implemented` → `self-tested` → `peer reviewed` → `integrated` → `audited` → `accepted` | `blocked`.
- **Foundation Acceptance vs. Module Acceptance:** Phase 0 foundation acceptance confirms clean platform architecture, IAM/RBAC, V4 shell parity (`nextcare_v4_revised.html`), and green baseline tests while explicitly recording scoped future prerequisites below. Functional module acceptance (`Phase 1`+) requires complete `G0`–`G8` verification of each delivered clinical/ERP slice.
- **Zero Silent Deferral Rule:** No current `Critical` or `High` foundation defect may be silently deferred (`G7`). Any unresolved prerequisite affecting upcoming modules MUST carry an explicit **Owner**, **Blocking Condition**, **Target Phase**, and **Acceptance Test** (for example, `SCH-01`: Developer A owns adding `IntegrationInbox` `(consumer_name, idempotency_key)` uniqueness, **blocking `FR-BIL` charge ingestion in Phase 1**, verified by `test_integration_idempotency.py`).
- Independent (`I`) slices may progress when approved; dependent (`C`) slices require approved contracts; hard (`H`) dependencies must pass before slice acceptance; cross-developer (`X`) edges require live combined Session C workflow evidence.

---

## Part I — Mandatory 13-Step Dual Session C Checkpoint Execution Protocol

Every sprint executes cleanly across small parallel checkpoints (`P<N>-<A|B>-CP<XX>`, legacy `S<NN>-CP<XX>`) across **four strictly separated workspaces** (`Session A`: `D:\Nextcare`, `Session B`: `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare_Hospital_Management`, `Session C-A`: `D:\Nextcare-integration`, `Session C-B`: `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`) without big-bang end-of-sprint integration or unfinished merges to `main`:

### Mandatory 13-Step Checkpoint Integration Workflow (`Task 04B.2-G` Dual Session C)
1. Author completes an approved checkpoint slice in their **development workspace** (`Session A` for Developer A or `Session B` for Developer B, local `nextcare_dev`/`test_nextcare_dev`) on `feat/<a|b>-<module>` without unauthorized cross-domain edits.
2. Author executes **Gate `G4` Self-Audit** locally (`validate_repo`, `ruff`, `check`, `makemigrations --check`, `spectacular --validate`, `pytest --reuse-db -v`, `eslint`, `tsc -b --noEmit`, `vitest`, `vite build`, local smoke).
3. Author pushes the feature branch (`feat/<a|b>-<module>`) to `origin`.
4. Author opens a PR targeting the active sprint integration branch (`integration/sprint-NN`), never directly into `main`, filling author fields of the **17 Mandatory Checkpoint Evidence Fields**.
5. Non-author peer developer performs **Gate `G5` Review** (`A` reviews `B`'s Django migrations/shared backend hooks; `B` reviews `A`'s shared UI/token usage; mutual `contracts/` agreement verified).
6. Required CI checks (`register-and-docs`, `backend`, `frontend`) must pass cleanly on the PR.
7. Non-author peer reviewer approves and merges via ancestry-preserving `--no-ff` into `integration/sprint-NN`, recording the **Candidate Integration Commit SHA** (never merge unfinished feature work directly to `main`, and never repeatedly squash-merge long-lived feature branches).
8. **Mandatory Dual Integration Worktree Checkout (`G6` — Both `Session C-A` & `Session C-B`):** Both **Developer A (`Session C-A`: `D:\Nextcare-integration`)** and **Developer B (`Session C-B`: `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`)** fetch `origin` and check out the **exact same merged Candidate Integration Commit SHA** (`git fetch origin && git checkout <candidate_sha>`). Never run integration verification in `Session A` / `Session B` dev databases/ports, and never test a stale SHA.
9. **Dual Verification & Independent Reciprocal Audit (`Session C-A` + `Session C-B`, Zero `N/A`):** Inside their isolated environments ([setup.md](setup.md) §3A: `nextcare_integration`, `test_nextcare_integration`, `nextcare_integration_user`, Redis `:6381`, Celery `-Q integration_sprint,celery` with `--concurrency=2` sequential stop/start on Dev B, ASGI `:8010`, Vite `:5183`), **both** execute mandatory baseline & affected dependency suites against the identical Candidate SHA: the **author's Session C** runs integrated regression & affected dependency verification (explicitly *not* independent acceptance), while the **non-author's Session C** executes independent reciprocal functional, migration, PG persistence, RBAC (`401`/`403`/`404`/`409`), WebSocket/Celery, and browser (`Chrome`/`Edge` on `:5183`) verification (exploratory scenarios may be cleanly divided). Checkpoints with unavailable upstream dependencies must remain marked pending integrated `G6` acceptance — never accepted solely on mocks.
10. Defects discovered in Steps 5–9 are logged with the owning developer (`A` or `B`) and resolved through reviewed `--no-ff` PRs into `integration/sprint-NN`. **Any Candidate SHA change requires reconciling and retesting affected scope in BOTH `Session C-A` and `Session C-B`** against the new Candidate SHA before acceptance.
11. **Dual Confirmation & Checkpoint Acceptance Evidence (`#1`–`#17`):** Jointly complete all **17 Mandatory Checkpoint Evidence Fields** in [verification.md](verification.md) / PR evidence with **both `#10` (`Session C-A`) and `#11` (`Session C-B`) populated for the same SHA (never `N/A`)** and `0` unresolved `Critical`/`High` defects, establishing the **Accepted Integration Commit SHA** (checkpoint-level acceptance).
12. **Mandatory Feature-Branch Synchronization (`A` & `B`):** Before proceeding with any dependent work, **both developers synchronize their active feature branches (`feat/a-*`, `feat/b-*`) cleanly to the Accepted Integration Commit SHA** prior to dependent coding; independent (`I`) work may continue in parallel only where no unaccepted hard (`H`/`C`) prerequisite exists.
13. Proceed to downstream dependent checkpoints (`C`/`H`/`X`) only after prerequisite SHAs are accepted in **both** `Session C-A` and `Session C-B`; at sprint completion, both complete full end-of-sprint `G6` verification against the identical final `integration/sprint-NN` candidate SHA before **Project Owner `G7` acceptance** and the final PR `integration/sprint-NN` → `main` (`G8`).

---

## Part II — Mandatory 14-Stage Audit Verification Matrix

Every executed sprint must capture empirical evidence across all 14 stages (checked both during reciprocal checkpoint integration and final dual Session C-A / Session C-B end-of-sprint audit):

1. **Pre-Sprint Requirements Verification** — Confirm exact authoritative FRD section numbers, requirement IDs (`TN-LKSH-NC-BRD-FRD-001` & [traceability_matrix.md](../requirements/traceability_matrix.md)), and identify `[ORIG]` vs `[DER]` vs `[POL]` vs `[COND]`; stop on unapproved clinical/financial rules.
2. **Page Inventory** — Enumerate every V4 portal (`0..23`), tab, form, table, modal, print view, and negative/loading/empty/error state in scope per [04_ui_ux_design_system.md](../specifications/04_ui_ux_design_system.md) & [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md).
3. **API & Database Contract Verification** — Review [01_architecture_and_db.md](../specifications/01_architecture_and_db.md), [02_api_and_socket_specs.md](../specifications/02_api_and_socket_specs.md), and [api_coverage_matrix.md](../../contracts/openapi/api_coverage_matrix.md); publish finalized sprint contract specs + event schemas (`contracts/openapi/`, `contracts/events/`) and run pre-migration joint review before `migrate`.
4. **Dependency Verification** — Confirm upstream sprint deliverables/shared contracts are live; verify zero unapproved packages added to `requirements*.txt`, `package*.json`, or `docker-compose.yml` without owner sign-off.
5. **Individual Domain Implementation** — Developer A builds full-stack ERP/Shared checkpoints on `feat/a-*`; Developer B builds full-stack Clinical HMS + Shared UI checkpoints on `feat/b-*`. Both use their own private local PostgreSQL instances (`nextcare_dev` / `test_nextcare_dev`), never merge local DBs, and enforce zero direct cross-domain table writes (`integration_register.md`).
6. **Cross-Module Integration (`integration/sprint-NN`)** — Replace any labeled temporary UI mocks or simulated cross-module stubs with live Django REST + CSRF session + `IntegrationOutbox`/`Inbox` + scoped WebSocket integration; verify `spectacular --validate --fail-on-warn` and clean TypeScript client typing.
7. **Page-by-Page Functional Audit** — Walk every page in the sprint's Page Inventory against functional requirements, edge cases, loading/empty/error states, and zero-PHI rules (`P2` screens explicitly marked preview-only).
8. **Business Control Verification** — Verify server/DB enforcement (never UI-only!) of every in-scope `CTL-*` rule (`03_roles_and_workflows.md` §14.2: atomic UHID/tokens, `409` slot/bed locks, immutable signed clinical/billing records, idempotent charges/payments, real concurrent PostgreSQL stale-lease `RequestIdempotency` fencing & full rollback with zero pre-commit external side effects, strict canonical non-null `charge_key` validation, and no pre-pay ER block).
9. **Security & Permission Testing** — Execute negative tests via direct API & WebSocket requests: `401` unauthenticated, `403`/`404` wrong portal/role/department/cross-patient scope, CSRF rejection, session revocation, unapproved report release denial, malformed upload rejection.
10. **PostgreSQL Persistence Verification** — Confirm created/updated domain rows, version chains, and `audit_events` rows persist in PostgreSQL across full backend + frontend process restarts (`pytest --reuse-db` + live ASGI check).
11. **Browser Verification** — Exercise live rendered flows in Chrome/Edge against running Django ASGI + Vite/Nginx covering portal gateway, login, workspace switch, form validation, data tables, logout, responsive viewport, and console/network cleanliness (never claim browser verification without executing it).
12. **Regression Testing** — Run `py -3.11 scripts/validate_repo.py`, `ruff check .`, `manage.py check`, `manage.py makemigrations --check --dry-run`, `manage.py spectacular --validate --fail-on-warn`, `pytest --reuse-db -v`, `npm run lint`, `npx tsc -b --noEmit`, `npm test`, and `npm run build` with **zero ignored failures**.
13. **Defect Correction** — Log every functional, security, UI, or contract defect surfaced in Stages 7–12, fix in scope with regression tests, and re-run affected checks.
14. **Owner Acceptance** — Summarize exact source IDs, changed files, real test outputs, V4 compliance, unresolved `[POL]`/`[COND]` boundaries, and open PR to `main` for peer review + CI + project owner acceptance (**dev complete ≠ hospital production UAT**).

---

## Part III — Required Phase-Wise Audit & Evidence Checklist (`Task 04A.1` §10)

Every checkpoint & phase audit summary (recorded in [verification.md](verification.md) at execution time — never pre-created empty) must capture all **17 Mandatory Checkpoint Evidence Fields**:
1. **Checkpoint ID** (`P<N>-<A|B>-CP<XX>` or `Final Sprint NN -> main`).
2. **Module & Source Requirement IDs** (`FR-*`, `BRL-*`, `CTL-*`, `TC-*`, `INT-*`).
3. **Developer Owner (`A` or `B`) & PR Number**.
4. **Dependency Classification (`I`, `C`, `H`, `X`) & Demo Priority (`P0`/`P1`/`P2`)**.
5. **Feature Branch & Feature Commit SHA** (`feat/<a|b>-<module>`).
6. **Candidate Integration Commit SHA** (`integration/sprint-NN` `--no-ff` merge SHA entering Session C audit).
7. **Changed Files & Migration Dependencies** (`makemigrations --check --dry-run` clean).
8. **Author Self-Audit Test Results (`G4`)** (`validate_repo`, `ruff`, `check`, `spectacular --validate`, `pytest --reuse-db`, `eslint`, `tsc`, `vitest`, `vite build`).
9. **Peer Reviewer Identity, Peer-Review (`G5`) & CI Status** (`register-and-docs`, `backend`, `frontend`).
10. **Session C-A Verified Commit SHA & Environment Evidence (`D:\Nextcare-integration`):** Mandatory for **every** accepted checkpoint (never `N/A`) — records exact verified SHA (`== #6`), `nextcare_integration`/`test_nextcare_integration` (`:6381`/`:8010`/`:5183`), and role (`Independent reciprocal G6` for B's PRs & sprint end; `Integrated regression & dependency confirmation — not independent acceptance` for A's PRs).
11. **Session C-B Verified Commit SHA & Environment Evidence (`C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`):** Mandatory for **every** accepted checkpoint (never `N/A`) — records exact verified SHA (`== #6`), `nextcare_integration`/`test_nextcare_integration` (`:6381`/`:8010`/`:5183`), and role (`Independent reciprocal G6` for A's PRs & sprint end; `Integrated regression & dependency confirmation — not independent acceptance` for B's PRs).
12. **Live API, PostgreSQL Persistence & Permission Verification** (`401`/`403`/`404`/`409`, `AuditEvent`, `IntegrationOutbox`/`Inbox`).
13. **Browser Verification Evidence** (live Chrome/Edge execution against integration ASGI/Vite or explicit `BLOCKED / UNEXECUTED` with exact reason).
14. **Outstanding Runtime Prerequisites** (upstream `INT-*` / `[POL]` / `[COND]` blockers; mock stubs never satisfy `G6`).
15. **Defects Found & Retest Results** (`Critical`/`High` must equal `0`; if Candidate SHA changes on fixes, retest in both Session C-A & C-B; `Medium`/`Low` owner notes).
16. **Feature Branch Synchronization & Reciprocal Confirmation** (`A` & `B` explicitly confirm pulling/merging the Accepted Integration Commit SHA into `feat/a-*` / `feat/b-*` before dependent work, never mixing dev & integration DBs or SHAs).
17. **Accepted Integration Commit SHA & Acceptance Authority (`Checkpoint` / `G7` / `G8`)** (checkpoint-level joint peer + dual Session C SHA agreement; sprint-level explicit Project Owner `G7` approval required before `integration/sprint-NN` → `main` `G8`).
