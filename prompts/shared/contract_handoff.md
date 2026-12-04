# Contract-First Pre-Checkpoint Handoff Protocol (`Task 03E-R`)

**Rule:** Under **Domain-Based Full-Stack Development (`Task 03E-R`)**, the module domain owner (`Developer A` for ERP/Shared modules; `Developer B` for Clinical HMS/Portal modules) drafts the REST/API/outbox/UI contract for each cross-module boundary or shared touchpoint ([integration_register.md](../../contracts/events/integration_register.md)), and **both developers approve any contract change before checkpoint coding begins** (`AGENTS.md`). Neither side alters shared contracts or dependency tables silently.

Before implementing any phase checkpoint (`P<N>-<A|B>-CP<XX>`), verify and record all **18 contract-first items**:
1. **Requirement IDs:** Exact `TN-LKSH-NC-BRD-FRD-001` §/requirement IDs + `docs/requirements/traceability_matrix.md` tags (`[ORIG]`/`[DER]`/`[POL]`/`[COND]`).
2. **Module, Owner & Portal Mapping:** Canonical `FR-*` ID, full-stack domain owner (`A` or `B` per `docs/module_register.csv`), and V4 portal index (`0..23`).
3. **Page Inventory:** V4 screen names (`nextcare_v4_revised.html` baseline), forms, tables, modals, print views, and `P0`/`P1`/`P2` badge rules.
4. **API Method & Path:** Exact REST route(s) matching `02_api_and_socket_specs.md` & `contracts/openapi/`.
5. **Request & Response Schema:** Standard envelope (`data`, `meta.request_id/timestamp/pagination`, `links`, `error`) and field types.
6. **Required & Optional Fields:** Explicit optionality rules (e.g., `FR-PAT` mobile/email **must stay optional**).
7. **Validation & Error Formats:** Field validation errors (`400`), auth/perm (`401`/`403`), missing (`404`), slot/bed/stock concurrency conflict (`409`).
8. **Authentication Requirements:** Centralized `NextCareSessionAuthentication` + CSRF + patient vs staff portal isolation.
9. **Role & Access Scope:** Allowed `R-01`..`R-16` role codes, department scope, workspace grant, and patient-self scope.
10. **Business Rules:** Domain invariants enforced server-side (`BRL-*`, `CTL-*`) without inventing unresolved hospital policies.
11. **Database Constraints:** PostgreSQL PK/FK/UNIQUE/`CHECK` rules, `NUMERIC(14,2)` INR, UTC timestamps (`Asia/Kolkata` display), and migration review notes (`A` reviews B migrations).
12. **Status Transitions:** Permitted state machine edges and explicit rejected transitions (`409`).
13. **Pagination & Filtering:** Query params (`page`, `page_size`, `search`, status/date/department filters) using `NextCarePageNumberPagination`.
14. **Audit Requirements:** `AuditEvent` actions, target resource types, outcome (`success`/`denied`/`failure`), redacted before/after snapshots.
15. **Event Contracts:** `contracts/events/billing.charge_requested.v1.schema.json`, `realtime.envelope.v1.schema.json`, and `INT-01`–`INT-15` in [integration_register.md](../../contracts/events/integration_register.md) (zero-PHI WS broadcasts; post-commit outbox).
16. **Dependency Requirements:** Upstream module/checkpoint prerequisites, cross-domain service interfaces (zero cross-app direct ORM writes).
17. **Acceptance Criteria:** Explicit positive, negative (`401`/`403`/`404`/`409`), concurrency, and idempotency `TC-*` checks (both `pytest` & `vitest`).
18. **Synthetic Test Fixtures:** Non-PHI synthetic payloads aligned 1:1 with the schema for `frontend/src/mocks/` & `backend/*/tests/` (live API/PG verification required before checkpoint sign-off).
