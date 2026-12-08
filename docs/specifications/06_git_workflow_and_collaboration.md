# 06 — Git workflow and collaboration protocol

**NextCare | Lakshmi Kishore Super Speciality Hospital | NextCare V4 baseline (`ADR-001`)**

> **V4 Reconciliation Note (`ADR-001` / `ADR-002` / `ADR-003`):** The project owner selected **NextCare V4** (`docs/design/nextcare_v4.html` and `docs/design/NextCare_V4_traceability.md`) as the final UI/UX baseline. V4.1 is removed as an active requirement. V4 department-specific login interfaces authenticate against one centralized Django IAM backend (`ADR-002`). See [accelerated_dec7_sprint_plan.md](../archive/accelerated_dec7_sprint_plan.md) for the temporary Dec 7–8 demo allocation; File 05/06 long-term ownership remains preserved below.

## 1. Authority and scope

Source: TN-LKSH-NC-BRD-FRD-001, §§1–67; Files 01–04; File 05 team implementation plan; V4 HTML (`docs/design/nextcare_v4.html`) and V4 traceability report (`docs/design/NextCare_V4_traceability.md`); `ADR-001..003`. The original hospital document controls functional, clinical, financial, design and acceptance requirements. Files 01–05 are companion implementation specifications; the HTML is a visual reference, not an authorization or functional specification. Resolve discrepancies through an issue and approved change record before coding. This file proposes Git practices, not hospital-mandated branch names. Preserve all 44 modules, 16 baseline roles and 24 portal experiences. No new stack or deployment scope is authorized here.

## 2. Repository initialization and ownership

Use one private GitHub repository for the modular monolith. Confirm repository owner, name, access and existing history before initialization. Do not overwrite the reference repository or force-push existing history. A initializes the repository skeleton, custom user model and CI; B reviews and creates the frontend shell. Both clone the same remote, configure their own Git identity and SSH or credential manager, enable account MFA, and verify a clean checkout. Never share GitHub accounts or personal access tokens. Use least privilege; designate an organization owner and recovery contact. Confirm GitHub plan supports required branch protections for private repositories; if not, use a documented manual gate until protection is available.

| Proposed path | Content | Accountable |
|---|---|---|
| `backend/config/` & `requirements*.txt` | Shared backend config, URLs, ASGI, Celery, Python deps, migration review | Developer A |
| `backend/apps/` (A modules) | ERP, Shared Platform (`ADM`, `IAM`, `SYS`), Revenue, HR, Inventory, Support & Reporting models, services, APIs, migrations, tests | Developer A |
| `backend/apps/` (B modules) | Clinical HMS, Diagnostics (`LAB`, `RAD`, `BBK`), Pharmacy, Portal, Telemedicine, Rural, MRD, Website models, services, APIs, migrations, tests | Developer B (A reviews migrations & shared boundaries) |
| `backend/apps/iam/`, `audit/`, `integration/` | Identity, sessions, permission policy, immutable audit, outbox/inbox | Developer A |
| `frontend/src/app/`, `components/`, `styles/`, `lib/` | Shared V4 router, shell, accessible components, design tokens, API/WS client, `package*.json` | Developer B (A security/contract review on IAM & API client) |
| `frontend/src/features/` (B modules) | Clinical, Diagnostics, Pharmacy, Portal, Telemedicine, Rural, MRD, Public screens & tests | Developer B |
| `frontend/src/features/` (A modules) | Administration, Billing, Payments, Insurance, Finance, HR, Inventory, Facilities, Quality, Reporting screens & tests | Developer A (B reviews shared UI & V4 token usage) |
| `contracts/` | OpenAPI, event schemas, cross-module integration register, fixtures | A + B (both review) |
| `docs/specifications/`, `docs/adr/`, `docs/runbooks/`, `docs/requirements/` | Architecture, traceability, ADRs, runbooks, verification logs | A + B |
| `docs/design/` | V4 historical (`nextcare_v4.html`), revised (`nextcare_v4_revised.html`), traceability, and approved assets | Developer B |
| `tests/e2e/` | Cross-module acceptance and browser tests (`Session C-A` / `Session C-B` integration) | Both |
| `infra/` & `.env.example` | Docker, Compose, Nginx, deployment config, env template | Developer A |
| `.github/` & `README.md` | Workflows, issue/PR templates, CODEOWNERS, entry points | Both |

Folder names are proposed; reconcile with File 01 before creating paths. Keep source DOCX in approved restricted storage if it contains confidential information; commit only with hospital permission. Do not commit actual patient data, exports, database dumps, uploaded files, secrets, virtual environments, node_modules, build output or local IDE state. Commit dependency lockfiles and migrations. Use synthetic fixtures only.

## 3. Branch and merge strategy

Use protected `main` as the production-clean baseline integration branch; release tags identify deployed versions. Under **Task 03E-R (Domain-Based Full-Stack Development with Contract-First Parallel Implementation and CI)**, use:
- `main` (protected final phase/sprint acceptance branch)
- `integration/sprint-NN` (or `integration/phase-NN` continuous integration branch, created after docs baseline approval)
- Developer A domain feature branches (`feat/a-<module>`, e.g. `feat/a-billing-foundation`; existing `feat/a-patient-appointment-queue` retired/reconciled on baseline transition before new domain coding)
- Developer B domain feature branches (`feat/b-<module>`, e.g. `feat/b-patient-appointment-queue` / `feat/b-clinical-reception-sprint1`; existing `feat/b-reception-doctor-ui` reconciled onto domain scope)
- Approved short-lived `fix/*` or `docs/*` branches where needed.

Feature/checkpoint PRs target **`integration/sprint-NN`** using **ancestry-preserving merges (`git merge --no-ff`)** following the **13-step Mandatory Dual Session C Checkpoint Integration Workflow** and **17-field Checkpoint Evidence Record** in [sprint_audit_protocol.md](../runbooks/sprint_audit_protocol.md) — **never repeatedly squash-merge a long-lived `feat/*` branch**, and **never merge unfinished feature work directly to `main`**. Require clean tree, current integration baseline, `G4` self-audit, passing CI (`register-and-docs`, `backend`, `frontend` triggered on both `main` and `integration/sprint-*`), recommended high-risk independent peer review (per `NC-DEC7-OWNER-GOVERNANCE-REVISION-002`, GitHub `required approvals = 0` permanently so additional collaborator approval is non-blocking, while PRs, CI, integration verification, clinical/security/financial controls, and Project Owner `G7` acceptance remain mandatory), mandatory **Dual Session C** verification against the **identical Candidate Integration Commit SHA in BOTH `Session C-A` (`D:\Nextcare-integration`) AND `Session C-B` (`C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`)** (author = integrated regression + affected deps, *never* independent acceptance; non-author = mandatory baseline/deps + independent reciprocal `G6`; zero `N/A` fields per [setup.md](../runbooks/setup.md) §3A: `nextcare_integration_user`, `nextcare_integration`/`test_nextcare_integration`, Redis `:6381`, Celery `-Q integration_sprint,celery`, ASGI `:8010`, Vite `:5183`), and **mandatory feature-branch synchronization to Accepted SHA** across Developer A and Developer B (checkpoints with unavailable runtime dependencies remain pending integrated `G6` acceptance). *(Historical note: prior wording below suggesting single-branch direct squash merges is superseded by `integration/sprint-NN` checkpoint integration.)*

## 4. Issue and task protocol

Create GitHub milestones for File 05 phases 0–6. Labels: module ID, phase, owner:A/B, backend/frontend/integration, security, clinical-safety, blocked, needs-hospital-approval. Board columns: Backlog, Ready, In progress, Review, Integration, UAT, Done. Limit each developer to one primary implementation task plus review. Issue template: source section and exact requirement IDs; objective; scope/non-scope; owner/reviewer; dependencies; affected paths; API/event/schema changes; permissions and audit; acceptance criteria; test evidence; approval needs; rollback impact. Ready requires source and contract clarity, fixtures and testable acceptance. Done requires merged code, passing checks, traceability, documentation and relevant acceptance evidence; distinguish engineering done from hospital UAT accepted.

## 5. Parallel work and handoff

A publishes reviewed OpenAPI and event contracts before B integrates. B uses synthetic fixtures matching schemas, not invented production endpoints. Contract changes require a joint PR or coordinated producer/consumer PRs with explicit merge order. Add backward-compatible fields first; do not remove or rename fields, enum values or event types without migration and compatibility plan. Use feature flags for incomplete slices, disabled by default; never use flags as permission checks. Daily sync: completed work, next issue, blocked dependency, migration intentions, PR review and contract changes. Weekly demo: tested vertical slice, traceability, outstanding risks, capacity re-estimate and next sprint. If blocked, use mocks or independent tasks; do not bypass auth or write directly into another module's tables.

## 6. Canonical module ownership

> **Active Option B Ownership (`Task 03E-R` Domain-Based Full-Stack Parallel):** The historical File 05 register rows below are superseded as an ownership assignment. Authoritative full-stack ownership (`22` Developer A / `22` Developer B) and Phase `0–9` sequencing live in [docs/module_register.csv](../module_register.csv), [traceability_matrix.md](../requirements/traceability_matrix.md), and [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md). Every sprint/phase requires the 13-step Dual Session C checkpoint execution, 14-stage [sprint_audit_protocol.md](../runbooks/sprint_audit_protocol.md), and independent [post_merge_sprint_audit.md](../../prompts/shared/post_merge_sprint_audit.md).

The following register is copied from File 05, with A/B accountable leads. B delivers UI for A-led modules; A reviews B backend, financial, stock, security and migration changes. Sections 9, 10, 52 are shared foundation (A accountable); section 50 is shared reporting (B accountable). Ownership does not grant runtime permissions.

| Source § | Module ID | Module | Phase | Lead | Dependencies | Focus |
|---|---|---|---|---|---|---|
| 9 | FR-ADM | HOSPITAL ADMINISTRATION | 0 | A | — | Configurable master data and templates |
| 10 | FR-IAM | USER MANAGEMENT AND ACCESS CONTROL | 0 | A | 9 | Centralized IAM, scoped permissions and portal validation |
| 11 | FR-PAT | PATIENT REGISTRATION AND MANAGEMENT | 1 | A | 9,10 | UHID, duplicates, consent and temporary identity |
| 12 | FR-APT | APPOINTMENT MANAGEMENT | 1 | A | 11,9 | Availability and booking concurrency |
| 13 | FR-QUE | QUEUE AND TOKEN MANAGEMENT | 1 | A | 12,11 | Token transitions and privacy-safe live display |
| 14 | FR-OPD | OUTPATIENT DEPARTMENT MANAGEMENT | 2 | A | 11–13 | Encounter lifecycle and clinical documentation |
| 15 | FR-EMR | ELECTRONIC MEDICAL RECORDS | 2 | A | 11,14 | Longitudinal record, amendments and allergies |
| 16 | FR-RX | PRESCRIPTION MANAGEMENT | 2 | A | 14,15 | Signed medication orders and pharmacy handoff |
| 17 | FR-ER | EMERGENCY AND CASUALTY MANAGEMENT | 2 | A | 11,15 | Triage and immediate care without payment gate |
| 18 | FR-IPD | INPATIENT DEPARTMENT MANAGEMENT | 3 | A | 11,14,17,19 | Admission, transfer and discharge |
| 19 | FR-BED | WARD AND BED MANAGEMENT | 3 | A | 9,11 | Atomic bed allocation and cleaning state |
| 20 | FR-NUR | NURSING MANAGEMENT | 3 | A | 18,16 | Nursing assessments, medication and handover |
| 21 | FR-ICU | INTENSIVE CARE UNIT MANAGEMENT | 4 | A | 18,20 | Critical observations and escalation |
| 22 | FR-OT | OPERATION THEATRE MANAGEMENT | 4 | A | 18,19,41 | Scheduling, checklist and sterile supplies |
| 23 | FR-MAT | MATERNITY AND NEWBORN MANAGEMENT | 4 | A | 18,20 | Mother/newborn linkage and care |
| 24 | FR-LAB | LABORATORY INFORMATION SYSTEM | 2 | A | 14,15 | Sample lifecycle, verification and critical results |
| 25 | FR-RAD | RADIOLOGY MANAGEMENT | 2 | A | 14,15 | Imaging worklist and approved report |
| 26 | FR-PHM | PHARMACY MANAGEMENT | 2 | B | 16,37 | Batch stock, expiry and dispensing |
| 27 | FR-BBK | BLOOD BANK MANAGEMENT | 4 | A | 18,24 | Compatibility, traceability and blood issue |
| 28 | FR-BIL | BILLING AND INVOICING | 1 | B | 9,11 | Charge contract first; consolidated billing across later phases |
| 29 | FR-PAY | PAYMENTS AND REFUNDS | 1 | B | 28 | Idempotent payment, refunds and reconciliation |
| 30 | FR-INS | INSURANCE AND TPA MANAGEMENT | 4 | B | 28,29 | Claims, authorization and settlement |
| 31 | FR-GOV | GOVERNMENT HEALTHCARE SCHEMES | 4 | B | 30,11 | Configurable eligibility and scheme rules |
| 32 | FR-FIN | FINANCE AND ACCOUNTING | 5 | B | 28–31,36,35 | Balanced journals, periods and reconciliation |
| 33 | FR-HR | HUMAN RESOURCE MANAGEMENT | 1 | B | 9,10 | Employee master and approved IAM lifecycle |
| 34 | FR-ATT | ATTENDANCE AND SHIFT MANAGEMENT | 3 | B | 33 | Shift and attendance validation |
| 35 | FR-PRL | PAYROLL MANAGEMENT | 5 | B | 33,34 | Approved effective-dated payroll rules |
| 36 | FR-PRO | PROCUREMENT MANAGEMENT | 3 | B | 37,9 | Purchase approval and goods receipt |
| 37 | FR-INV | INVENTORY MANAGEMENT | 1 | B | 9 | Stock ledger, batches and concurrent movement |
| 38 | FR-AST | ASSET AND EQUIPMENT MANAGEMENT | 3 | B | 9,37 | Asset maintenance and calibration |
| 39 | FR-HSK | HOUSEKEEPING AND LAUNDRY | 3 | B | 19 | Cleaning completion and bed release |
| 40 | FR-DIE | DIETARY AND KITCHEN MANAGEMENT | 3 | B | 18,20 | Diet orders and meal delivery |
| 41 | FR-CSSD | CENTRAL STERILE SERVICES DEPARTMENT | 3 | B | 37 | Sterilization traceability and issue |
| 42 | FR-AMB | AMBULANCE MANAGEMENT | 4 | A | 17,11 | Dispatch and trip handoff |
| 43 | FR-MOR | MORTUARY MANAGEMENT | 4 | A | 18,11 | Custody and authorized release |
| 44 | FR-POR | PATIENT PORTAL | 5 | B | 11,12,24,25,28,29 | Own authorized records and identity verification |
| 45 | FR-TEL | TELEMEDICINE MANAGEMENT | 5 | A | 14,15,44 | Consent and approved teleconsultation |
| 46 | FR-COM | COMMUNICATION AND NOTIFICATIONS | 1 | B | 10 | Consent-aware notification adapters |
| 47 | FR-RUR | RURAL HEALTHCARE AND ACCESSIBILITY | 1 | A | 11,12,13 | Assisted access and regional language |
| 48 | FR-MRD | MEDICAL RECORDS DEPARTMENT | 5 | A | 15,18 | Controlled disclosure and retention |
| 49 | FR-QLT | QUALITY AND INCIDENT MANAGEMENT | 5 | B | 10,18 | Incident and corrective action workflow |
| 50 | FR-RPT | MANAGEMENT DASHBOARDS AND REPORTS | 5 | B | all domain ledgers | Reconciled KPI definitions; A clinical metrics |
| 51 | FR-WEB | HOSPITAL WEBSITE | 1 | B | 9 | Public content and appointment entry |
| 52 | FR-SYS | ADMINISTRATION, AUDIT AND BACKUP | 0 | A | 10 | Audit, backup and restoration; B admin UI |

## 7. Shared file and database coordination

A maintains migration queue and schema registry. Before model changes, reserve app/table and migration slot in issue; inspect latest main and pending PRs. Custom user model must exist before first migration. Each app owns its migrations; never edit an applied migration, fake migration state, drop shared data or reset a shared database to resolve conflicts. For divergent migration heads, review dependency graph and create a reviewed merge migration only when operations are compatible; otherwise coordinate a corrective migration. Cross-app changes require both leads to review dependencies and ordering. Test migration on empty PostgreSQL and upgrade from previous release using synthetic data; check constraints, indexes, locks and rollback. Use expand/backfill/contract for breaking schema changes; batch backfills, validate counts and preserve audit history. Back up and verify restore before production destructive operations; irreversible migrations require approved recovery plan. Never assume reversing a migration restores lost data. Use separate local databases and least-privilege users; staging isolated from production. Redis is not authoritative clinical or financial storage.

Shared files (settings, dependency locks, router, design tokens, API client, IAM, event schemas, CI) require reservation and both developers' review. If conflicts occur, fetch main, inspect both changes, resolve semantically with author, rerun tests and obtain fresh approval. Never accept all incoming/current changes blindly. Use CODEOWNERS patterns with actual GitHub handles after confirmation; configure A for backend/config, IAM, migrations, infra and contracts; B for frontend shell and components; both for specifications and shared contracts. CODEOWNERS alone does not enforce two approvals: with two developers require the non-author's approval and record joint agreement on sensitive changes.

## 8. Commit and PR standards

Use Conventional Commit style: feat(patient): add assisted registration (#123); fix(iam): deny revoked workspace (#124); test(billing): cover duplicate payment; docs(api): update charge contract. Keep commits coherent; no secrets, unrelated formatting or generated noise. PR template: issue/source IDs, summary, affected modules, screenshots with synthetic data, schema/API/event changes, migration order, permissions, audit, safety/finance impact, tests executed and results, rollout/rollback, traceability and approval checklist. Reviewer verifies source behavior, negative authorization, patient scope, concurrency, idempotency, error states, accessibility, data retention and logs. Review comments distinguish blocking defects from suggestions. Author resolves and requests re-review; reviewer approves only actual evidence. Never self-approve. If peer unavailable, keep PR pending or arrange approved qualified reviewer.

## 9. CI quality gates

| Gate | Required checks |
|---|---|
| Backend | Pinned dependency install, lint/format, Django system checks, pytest, migration drift check, fresh and upgrade migrations on PostgreSQL |
| Frontend | Lockfile install, lint, TypeScript typecheck, Vitest, production Vite build |
| Contracts | OpenAPI validation and breaking-change review; event schema and producer/consumer tests |
| Security | Secret scanning, dependency audit, static analysis, scoped authorization and session revocation tests |
| Integration | PostgreSQL/Redis services, Celery and Channels smoke, HTTP/WebSocket auth, reconnect and event deduplication |
| Browser | Playwright critical workflows, responsive layout, keyboard, reduced motion, accessibility checks |
| Reports | PDF/Excel generation, permissions, reconciliation and print checks |
| Release | Image build, staging smoke, backup restore, performance and UAT evidence |

Run fast checks on every PR, heavier integration and browser tests on affected PRs and scheduled CI, full suite before release. Pin workflow actions to reviewed versions/SHAs, use minimal token permissions, avoid executing untrusted PR code with secrets. Cache dependencies safely; never cache credentials. Store sanitized test reports and screenshots with limited retention. No fake passing results, skipped critical tests or blanket lint disables. Coverage thresholds to be agreed after baseline; requirement and risk coverage matter more than arbitrary percentage. CI failure blocks merge until resolved or a documented noncritical exception approved by both; security and clinical safety failures cannot be waived by developers alone.

## 10. Integration and clinical safety gates

Preserve source-defined transitions and approvals. Test patient registration without phone/email, emergency care without payment gate, temporary identity merge, appointment and bed races, signed clinical amendments, verified lab/radiology results, medication and stock checks, OT/CSSD handoff, duplicate payment/refund, balanced ledger, patient-only portal access and audit retrieval. Clinical charges flow through agreed service/event contract, not direct billing writes. Publish events after commit, deduplicate, scope socket groups and reauthorize on reconnect; public queue displays no PHI. HR changes use approved IAM lifecycle; no self-registration for staff. V4 department-specific staff sign-in authenticates against centralized IAM and validates authorized workspace/department grants; menu hiding is not security. Test direct API and socket denial, patient proxy policy and session revocation. Use approved clinical and financial reviewers for policies; developers cannot sign off on clinical correctness alone.

## 11. Environment and secret management

Local, CI, staging/UAT and production are separate. Use environment-specific settings, database credentials, Redis namespaces, storage and notification adapters. Keep .env local and ignored; production secrets in approved secret store. Disable real SMS/email/payment integrations in development; use sandbox providers only with approval. No production data in GitHub, CI artifacts, screenshots, logs or Antigravity prompts. Rotate exposed credentials immediately, revoke tokens, investigate access and follow hospital incident process; deleting a commit alone does not remove exposure. Use TLS, secure cookies, CSRF, least privilege, restricted database network and encrypted backups. Configure IST display, INR and timezone-aware storage consistently. Lock compatible Python and Node dependencies; dependency upgrades use separate reviewed PRs and regression tests.

## 12. Release and deployment protocol

Use versioned immutable artifacts and annotated release tags (e.g. v0.1.0 for foundation; v1.0.0 only after approved production readiness). Build once and promote the same artifact from staging to production. Release notes list requirements, migrations, known limitations, approvals and rollback. A owns deployment execution; B validates UI and enterprise smoke; hospital authorizes production. Nginx routes HTTP and WebSocket traffic to compatible WSGI/ASGI services; Django Channels requires ASGI, not WSGI-only Gunicorn. Validate workers, Redis, storage, health checks, TLS, monitoring and backups. Before deploy: approved change window, restore-tested backup, migration plan, downtime procedure and rollback decision point. After deploy: auth, patient access, clinical and billing smoke, queue/worker health, audit, error rates and reconciliation. Roll back application only when schema compatible; otherwise forward fix or approved restore with downtime reconciliation. Never silently discard clinical or financial records. Source §§58,61–67 govern NFR, deployment, testing, UAT, deliverables, training, readiness and maintenance. Targets include 99.9% availability, RPO ≤1h, RTO ≤4h, routine screens ≤2s and APIs ≤1s at agreed p95 workload, WCAG 2.2 AA; validate agreed load and hospital infrastructure before claiming compliance.

## 13. Google Antigravity collaboration rules

Each developer uses a separate checkout/worktree and branch. Start each session by supplying source references, Files 01–06, assigned issue, permitted paths, contract version and synthetic fixtures. Ask agent to inspect existing code before edits, identify conflicts, propose plan, implement only assigned scope, run checks and summarize actual changes. Do not allow agent to modify shared migrations, dependencies, IAM, contracts or CI without approval. No autonomous merge, production deployment, secret access or destructive commands. Review diffs and generated tests manually; agent output is not acceptance evidence. Never send PHI or confidential hospital records to unapproved AI services.

### Reusable prompts

**Start task:** Read the approved NextCare source and companion specs. Work only on issue [ID], module [ID], branch [branch] and paths [paths]. Identify dependencies, source requirement IDs, acceptance criteria and security implications. Stop on conflicting requirements or shared changes. Propose a small implementation plan before editing.

**Contract handoff:** Compare producer and consumer contracts. Identify schema, enum, permissions, error, idempotency and event changes. Provide compatible migration and merge order, synthetic fixtures and contract tests. Do not change either side without review.

**Review:** Review the diff against source IDs and File 05 acceptance. Check patient scope, audit, clinical/financial invariants, concurrency, migration safety, accessibility and regressions. Report severity, file, evidence and remediation. Do not approve or merge automatically.

**Conflict resolution:** Inspect both branch changes and migration graph. Explain semantic conflict, affected requirements and safe resolution. Preserve both valid behaviors; request owner review and rerun affected checks. Never reset or force-push shared history.

**Release:** Produce release checklist, actual test results, migration/rollback plan, known risks, traceability and approval needs. Do not deploy or claim UAT passed without evidence.

## 14. Traceability and change control

Maintain a register with source section/requirement ID, module, issue, PR, commit/tag, screen, API/event, test, result, reviewer, UAT evidence and status. Every source requirement in File 05 must have an implementation or explicitly approved applicability decision; no deletion by portal grouping. Update register in same PR as behavior changes. Record ADRs for architecture choices and change requests for clinical, financial, regulatory or scope changes. Hospital approval required where source policy is changed or undefined. Keep historical versions archived and identify NextCare V4 (`ADR-001`) as selected design (historical V4.1 planning notes are retained for auditability). Do not treat generated addenda as overriding source. Release gate includes all 44 modules and applicable source acceptance criteria, not merely mapped screens.

## 15. Incident and support workflow

Log incidents with severity, affected modules, sanitized evidence, owner and timestamps. For suspected patient safety, privacy or financial integrity issues, notify designated hospital contact immediately, contain affected function safely, preserve audit evidence and use approved downtime process. Avoid PHI in GitHub issues. A coordinates technical containment; B verifies affected UI and communication; hospital decides clinical/operational actions. Track corrective action, regression tests, recovery verification and post-incident review. Agree support hours, escalation contacts and response targets with hospital; do not invent contractual SLA.

## 16. First-week repository checklist

- Day 1: confirm remote, access, source permission, folder structure, branch rules and module registry; create issues and milestones.
- Day 2: A creates Django/PostgreSQL skeleton and initial IAM migration; B creates React/Vite shell and SRS tokens on separate branches.
- Day 3: agree auth contract, mock fixtures, workspace routes and shared review; enable CI.
- Day 4: integrate auth, negative access tests and UI route guards; review migrations and secrets.
- Day 5: clean-clone verification on both machines, CI smoke, demo, traceability update and next sprint planning.

## 17. Resolved gaps and pending decisions

Resolved as engineering proposals: one monorepo, protected main, short branches, peer review, module ownership, migration queue, contract-first parallel work, synthetic fixtures, release tags and evidence gates. Pending: actual GitHub remote/name/handles, private repo protection entitlement, existing repository contents, exact dependency versions, approved hosting, clinical/financial reviewers, hospital source storage permission, support SLA and deployment credentials. No repository has been initialized or changed by this document. No CI or deployment has been executed. Reference repository has not been inspected in this step; reconcile existing structure before initialization. File 05's 44-week estimate is provisional. All source requirements remain in scope; this protocol does not replace detailed implementation or acceptance criteria.

**End of File 06. Next: repository initialization after remote and ownership confirmation.**
