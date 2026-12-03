# Member A — Backend & Integration Task Prompt

Implement `[module ID / requirement IDs]` on branch `[branch]`.
1. Read `AGENTS.md`, `MEMBER_A.md`, `docs/specifications/01`–`07`, `ADR-001..003`, `docs/requirements/traceability_matrix.md`, `contracts/openapi/api_coverage_matrix.md`, `prompts/sprint/option_b_master_implementation_plan.md`, and `prompts/sprint/accelerated_dec7_sprint_plan.md`.
2. Design models (`UUID` PK, `NUMERIC(14,2)` INR, `TIMESTAMPTZ` / `Asia/Kolkata`), PostgreSQL constraints, and atomic transactions (`select_for_update` / idempotency keys where applicable).
3. Enforce centralized IAM (`iam.User`, `Role`, `Department`, `WorkspaceGrant`) + server-side permission/scope checks + append-only `audit_events`.
4. Never invent unapproved clinical thresholds or statutory formulas; make configurable or clearly mark synthetic demo rules.
5. Publish reviewed OpenAPI contracts and synthetic JSON examples to `contracts/` before Member B wires the UI.
6. Write positive, negative (`401`/`403`/`404`/wrong-portal/cross-patient), concurrency, and idempotency tests using `pytest` against PostgreSQL/Redis.
7. Coordinate migrations; never alter another developer's app migrations without joint review.
