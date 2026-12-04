# Pull Request Review Prompt (`Task 03E-R`)

Review the diff against exact source requirement IDs, `AGENTS.md`, `ADR-001..003`, `integration_register.md`, and V4 design boundaries (`nextcare_v4_revised.html`):
- Check domain ownership boundaries (`22` A ERP/Shared vs `22` B Clinical HMS + Shared UI) — flag unauthorized edits across the other developer's modules or unreviewed shared `backend/config/`, `iam/`, `frontend/src/components/`, or `package*.json` changes.
- Check for missing server-side authorization (`401`/`403`/`404`), portal-grant bypass, or cross-patient leaks.
- Check for missing audit events, mutable finalized clinical notes/lab/rad results/invoices, payment/dispense double-processing, or bed/slot races (`select_for_update`).
- Check Django migrations for custom user model integrity, PostgreSQL constraints, zero cross-domain direct ORM writes, and developer migration review (`A` reviews `B`'s clinical migrations).
- Verify no credentials, `.env`, `.docx`, or real patient data appear in code, fixtures, or logs.
- Verify P2 preview screens do not claim functional completion and V4 `nextcare_v4_revised.html` design tokens/reduced-motion baseline are respected.
- Verify Contract-First compliance (`contracts/` & `integration_register.md` approved before coding, no silent breaking changes).
- Verify ancestry-preserving merge discipline for `integration/sprint-NN` (no repeated squash merges of long-lived feature branches).
- Verify in-scope 13-step Dual Session C checkpoint workflow, 14-stage [sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md) evidence (all 17 explicit evidence fields: Feature/Candidate/Accepted Integration SHAs, mandatory verification in **BOTH** `Session C-A` & `Session C-B` with zero `N/A` fields, author regression vs non-author independent reciprocal `G6` distinction, DB/migration persistence, server business controls, negative security tests, browser QA, active feature-branch sync to Accepted SHA, and Project Owner `G7` acceptance for final sprint merges); Dual Session C audits use [post_merge_sprint_audit.md](post_merge_sprint_audit.md).
- Rank findings by severity (`Critical`, `High`, `Medium`, `Low`) with exact file paths, reproduction, and fix. Do not self-approve or merge with failing checks.
