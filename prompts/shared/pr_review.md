# Pull Request Review Prompt

Review the diff against exact source requirement IDs, `AGENTS.md`, `ADR-001..003`, and V4 design boundaries:
- Check for missing server-side authorization (`401`/`403`/`404`), portal-grant bypass, or cross-patient leaks.
- Check for missing audit events, mutable finalized clinical notes/lab results/invoices, payment/dispense double-processing, or bed/slot races.
- Check migrations for custom user model integrity, PostgreSQL constraints, and non-overlapping ownership.
- Verify no credentials, `.env`, `.docx`, or real patient data appear in code, fixtures, or logs.
- Verify P2 preview screens do not claim functional completion.
- Verify in-scope 14-stage [sprint_audit_protocol.md](../../docs/runbooks/sprint_audit_protocol.md) evidence (page audit, DB persistence, server business controls, negative security tests, browser QA).
- Rank findings by severity (`Critical`, `High`, `Medium`, `Low`) with exact file paths, reproduction, and fix. Do not self-approve or merge with failing checks.
