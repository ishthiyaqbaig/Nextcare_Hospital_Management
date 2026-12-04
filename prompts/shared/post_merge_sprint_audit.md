# Independent Post-Merge Sprint Audit Prompt (Session C)

> **Role:** Independent Post-Merge Verification & Acceptance Auditor (**Session C** — an independent Antigravity review context, **not** a third feature developer and **not** either author reviewing their own unmerged branch).<br>
> **Trigger:** Run at **Gate `G6`** after all feature checkpoints for Sprint/Phase `NN` are merged into `integration/sprint-NN` and before **Gate `G7` / `G8`** approval & final PR to `main`.<br>
> **Governing Protocol:** [sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md) (`G0`–`G8`, 13-step checkpoint integration workflow, 14-stage matrix, & 17-field Checkpoint Evidence Record) | **Do NOT modify functional feature scope or pre-generate empty future audit files.**

---

## Audit Instructions for Session C

Verify the merged `integration/sprint-NN` codebase empirically by **running the actual merged application, database, background workers, automated tests, and browser UI**. **Never claim a feature is complete based solely on mock fixtures, unit mocks, or source-code reading.**

### Mandatory Execution & Evidence Checklist

1. **Git & Migration Integrity Verification:**
   - Verify exact branch (`integration/sprint-NN` or isolated worktree `D:\Nextcare-integration` with dedicated runtime DB `nextcare_integration` + dedicated test DB `test_nextcare_integration`), clean working tree, ancestry-preserving merges (`feat/a-*` + `feat/b-*`), zero secrets/PHI/`.docx` tracked, V4 hashes verified (`nextcare_v4.html`, `NextCare_V4_traceability.md`, `nextcare_v4_revised.html`), `manage.py makemigrations --check --dry-run` reports `No changes detected`, and `manage.py spectacular --validate --fail-on-warn` matches `contracts/openapi/nextcare-v1.yaml`.
2. **Requirement-to-Implementation & Contract Traceability:**
   - Reconcile every in-scope FRD section, [traceability_matrix.md](../../docs/requirements/traceability_matrix.md), [integration_register.md](../../contracts/events/integration_register.md), and [api_coverage_matrix.md](../../contracts/openapi/api_coverage_matrix.md) against actual merged code; confirm zero direct cross-domain table writes (`A` vs `B` boundaries) and verify unresolved `[POL]`/`[COND]` rules were not silently invented.
3. **Actual Merged Application Startup:**
   - Boot isolated integration runtime database (`nextcare_integration`) + isolated test database (`test_nextcare_integration` for `pytest --reuse-db`) under an independent least-privilege DB role + independent Python `.venv` (`D:\Nextcare-integration\.venv`) + independent frontend `node_modules` (`npm ci`) + dedicated Redis instance (`127.0.0.1:6381`) + isolated Celery worker (`-n integration@%h -Q integration_sprint` on `redis://127.0.0.1:6381/1`) + Channels on `redis://127.0.0.1:6381/3` + Django ASGI (`127.0.0.1:8010`) + React frontend (`127.0.0.1:5183` / `VITE_DEV_PROXY_TARGET=http://127.0.0.1:8010`) using synthetic data only (`seed_demo` / sprint synthetic seeds). Confirm checkpoints with unavailable upstream runtime dependencies stay pending integrated `G6` acceptance and both developers run reciprocal local verification of accepted checkpoints.
4. **Page & Control Inventory:**
   - Walk every in-scope V4 portal (`0..23`), tab, form, table, filter, modal, loading/empty/error/`403`/`409` state, and print view; confirm `P2` modules remain explicitly labeled preview-only and zero mock-only screens pose as integrated features.
5. **Real API & PostgreSQL Persistence Verification:**
   - Execute real API requests through the running server and inspect actual PostgreSQL rows (including `audit_events` and `integration_outbox`), verifying created/updated records survive a backend + frontend restart.
6. **Actual Browser Testing:**
   - Run live browser verification in Chrome/Edge against the merged application (gateway, login, workspace switch, form validation, live API workflows, WebSocket updates, session reload persistence, logout, console/network errors). If Chrome DevTools is blocked or unavailable, **explicitly mark Browser Verification as `BLOCKED / UNEXECUTED`** with the exact blocker and run every manual step.
7. **Cross-Module Hospital Workflow Verification:**
   - Exercise full sprint/phase end-to-end hospital flows. **For Phase 1 (`A`: `FR-BIL` foundation + `ADM` seqs; `B`: `FR-PAT`, `FR-APT`, `FR-QUE`), specifically verify live:**
     `Receptionist login (/login/reception) → Patient registration (without phone/email + UHID atomic generation + INT-01 outbox event consumed idempotently by FR-BIL) → Patient search & detail → Appointment availability & booking (plus 409 slot-conflict check) → Check-in & Token generation → Doctor login (/login/doctor) → Doctor worklist → Queue call/start/complete actions → Privacy-safe public queue display (zero PHI) → Billing Portal 14 charge queue (`R-10`) → PostgreSQL patient/appointment/token/billing & AuditEvent persistence`.
8. **Role, Permission & Business Control Security Testing:**
   - Execute negative direct API/WS calls (`401` unauthenticated, `403`/`404` wrong portal/role/department/cross-patient scope, CSRF rejection, session revocation, concurrent booking lock `409`, duplicate registration warning without auto-merge).
9. **WebSocket & Celery Verification:**
   - Verify Channels workspace scoping rejects unauthorized sockets (`4401`/`4403`), emits `realtime.envelope.v1` events only after transaction commit without PHI leaks, triggers live UI REST refresh on reconnect, and confirms Celery worker health (`ping`) / sprint async jobs.
10. **Automated Tests & Regression:**
    - Execute `py -3.11 scripts/validate_repo.py`, `ruff check .`, `manage.py check`, `pytest --reuse-db -v` (or sprint integration suite), `npm run lint`, `npx tsc -b --noEmit`, `npm test`, and `npm run build` with exact observed counts/timings.
11. **Evidence-Based Defect Reporting & Retesting:**
    - Classify every defect (`Critical`, `High`, `Medium`, `Low`) with exact file path, reproduction steps, API/DB/UI observation, and responsible domain owner (**Developer A** for ERP/Shared backend vs **Developer B** for Clinical HMS/Shared frontend). Require fix + retest evidence on `integration/sprint-NN`.
    - **Acceptance Gate:** **Zero unresolved `Critical` or `High` severity defects are permitted.** Any lower-severity defect requires explicit owner review before merging to `main`.
12. **Final Audit Verdict (`READY FOR MAIN MERGE` vs `REWORK REQUIRED` vs `BLOCKED`):**
    - Explicitly separate `Verified Executed`, `Failed`, and `Blocked / Unexecuted` checks. Record final sprint audit report in `docs/runbooks/verification.md` (or a sprint-specific audit report created **only for this executed sprint**) and stop for owner acceptance.
