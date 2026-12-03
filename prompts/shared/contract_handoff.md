# Contract Handoff Prompt

Compare producer and consumer contracts for `[handoff / endpoint / event]`:
1. List source FRD/SRS requirement IDs and `docs/module_register.csv` module IDs.
2. Verify OpenAPI schema in `contracts/openapi/` and event JSON schema in `contracts/events/`.
3. Check role, department, workspace grant, and patient scope enforcement, plus idempotency keys and error codes (`400`/`401`/`403`/`404`/`409`).
4. Confirm zero direct cross-domain ORM writes (e.g., Clinical/Pharmacy → Billing goes through `billing.charge_requested.v1`).
5. Verify WebSocket invalidation payload contains zero PHI and frontend refetches REST state on reconnect.
6. Produce contract tests covering success, duplicate/idempotent replay, unauthorized portal/role/patient, and stale version conflicts.
