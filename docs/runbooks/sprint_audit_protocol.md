# Permanent Sprint-Wise Audit & Verification Protocol

> **Authority:** Mandatory quality gate for every Option B sprint (`Sprints 0–12`) and Dec 7–8 demonstration slice (`AGENTS.md`).  
> **Rule:** **Do NOT pre-create empty audit reports for future sprints.** Generate actual evidence inside [verification.md](verification.md) (or a linked sprint audit record) only as each sprint executes.

---

## Mandatory 14-Stage Sprint Lifecycle Gate

Every sprint must execute and record verified evidence for all 14 stages below before owner acceptance or PR merge to `main`:

1. **Pre-Sprint Requirements Verification** — Confirm exact authoritative FRD section numbers, requirement IDs (`TN-LKSH-NC-BRD-FRD-001` & [traceability_matrix.md](../requirements/traceability_matrix.md)), and identify `[ORIG]` vs `[DER]` vs `[POL]` vs `[COND]`; stop on unapproved clinical/financial rules.
2. **Page Inventory** — Enumerate every V4 portal (`0..23`), tab, form, table, modal, print view, and negative/loading/empty/error state in scope per [04_ui_ux_design_system.md](../specifications/04_ui_ux_design_system.md) & [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md).
3. **API & Database Contract Verification** — Review [01_architecture_and_db.md](../specifications/01_architecture_and_db.md), [02_api_and_socket_specs.md](../specifications/02_api_and_socket_specs.md), and [api_coverage_matrix.md](../../contracts/openapi/api_coverage_matrix.md); publish finalized sprint contract specs + event schemas (`contracts/openapi/`, `contracts/events/`) and run pre-migration joint review before `migrate`.
4. **Dependency Verification** — Confirm upstream sprint deliverables/shared contracts are live; verify zero unapproved packages added to `requirements*.txt`, `package*.json`, or `docker-compose.yml` without owner sign-off.
5. **Individual Implementation** — Member A builds backend models/migrations/services/APIs/tests on `feat/a-*`; Member B builds V4 UI/shared component compositions/Vitest tests using labeled mocks (`frontend/src/mocks/`) on `feat/b-*`. No direct cross-domain table writes.
6. **Actual Frontend-Backend Integration** — Replace temporary mock fixtures on completed sprint flows with live Django REST + CSRF session + scoped WebSocket integration; verify `spectacular --validate --fail-on-warn` and clean TypeScript client typing.
7. **Page-by-Page Functional Audit** — Walk every page in the sprint's Page Inventory against functional requirements, edge cases, loading/empty/error states, and zero-PHI rules (`P2` screens explicitly marked preview-only).
8. **Business Control Verification** — Verify server/DB enforcement (never UI-only!) of every in-scope `CTL-*` rule (`03_roles_and_workflows.md` §14.2: atomic UHID/tokens, `409` slot/bed locks, immutable signed clinical/billing records, idempotent charges/payments, no pre-pay ER block).
9. **Security & Permission Testing** — Execute negative tests via direct API & WebSocket requests: `401` unauthenticated, `403`/`404` wrong portal/role/department/cross-patient scope, CSRF rejection, session revocation, unapproved report release denial, malformed upload rejection.
10. **PostgreSQL Persistence Verification** — Confirm created/updated domain rows, version chains, and `audit_events` rows persist in PostgreSQL across full backend + frontend process restarts (`pytest --reuse-db` + live ASGI check).
11. **Browser Verification** — Exercise live rendered flows in Chrome/Edge against running Django ASGI + Vite/Nginx covering portal gateway, login, workspace switch, form validation, data tables, logout, responsive viewport, and console/network cleanliness (never claim browser verification without executing it).
12. **Regression Testing** — Run `py -3.11 scripts/validate_repo.py`, `ruff check .`, `manage.py check`, `manage.py makemigrations --check --dry-run`, `manage.py spectacular --validate --fail-on-warn`, `pytest --reuse-db -v`, `npm run lint`, `npx tsc -b --noEmit`, `npm test`, and `npm run build` with **zero ignored failures**.
13. **Defect Correction** — Log every functional, security, UI, or contract defect surfaced in Stages 7–12, fix in scope with regression tests, and re-run affected checks.
14. **Owner Acceptance** — Summarize exact source IDs, changed files, real test outputs, V4 compliance, unresolved `[POL]`/`[COND]` boundaries, and open PR to `main` for peer review + CI + project owner acceptance (**dev complete ≠ hospital production UAT**).
