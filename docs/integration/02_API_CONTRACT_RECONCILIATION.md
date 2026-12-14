# API contract reconciliation

## Contract sources

- Canonical API prefix: `/api/v1`; OpenAPI source: `contracts/openapi/nextcare-v1.yaml`.
- Frontend client: `frontend/src/lib/api/client.ts`; feature services live beside their workspaces.
- Authentication API: `/auth/portals/`, `/auth/unified-login/`, `/auth/login/`, `/auth/me/`, `/auth/workspaces/`, `/auth/workspaces/select/`, `/auth/logout/`.
- API route declarations and serializers in each `backend/apps/<domain>/` package are authoritative for actual method and schema.

## Reconciliation findings

| Area | Frontend contract | Backend contract | Result |
|---|---|---|---|
| Session / effective identity | `AuthContext` primes CSRF, posts unified identifier/password, then loads `/auth/me/` and `/auth/workspaces/` | Django session + `UserSession`, active `WorkspaceGrant`; `/auth/me/` returns roles, last login and selected-grant effective permissions | Real frontend login, workspace selection, timestamp persistence, administrator activity/audit read, refresh and logout passed browser tests. All-role acceptance remains NOT VERIFIED. |
| Local browser security origin | Playwright uses `http://127.0.0.1:5174` and proxies API calls | Django validates CSRF trusted origin | Initial request failed with 403; isolated Compose API now trusts the Vite and Playwright origins. Browser auth rerun passes. |
| ICU clinical observations | `IcuWorkspace` uses typed stays, occupancy, worklist, detail and flowsheet API client | `/icu/` routes in `apps.icu`; flowsheet create can request nursing sync | API wrapper and component tests pass; persisted downstream nursing read remains NOT VERIFIED in browser. |
| Connected workspace features | Feature wrappers use `/api/v1` resource families with `credentials: include` | Domain DRF apps validate session, workspace and scoped permission | Connected where `MODULE_IMPLEMENTATION_MATRIX.md` says API; individual action acceptance remains NOT VERIFIED. |
| Formerly demo-only module screens | `OperationalModuleWorkspace` calls the canonical API for permission-authorized reads and bounded creates | Backend APIs enforce effective permission, workspace, role, identity and record-scope rules | Live collection and create calls are wired; they remain PARTIAL until full BRD lifecycles and persistence/synchronization are verified. |
| Partial modules | API for the connected portion; synthetic or unavailable areas disclosed | Backend capability may exceed UI coverage | PARTIALLY INTEGRATED; details in `docs/frontend/BACKEND_INTEGRATION_BLOCKERS.md`. |
| Public WEB | Public display routes | Public website endpoints/content | Frozen by user instruction; this task does not change WEB. |

No contract mismatch is declared without an observed failing request/response pair. No API method or payload is inferred from an endpoint family name. The module matrix identifies endpoint prefixes and the relevant backend app; exact action-level method, handler, model and permission must be captured from OpenAPI/route declarations during each action-level test. Thus this report records **no proven contract mismatches**, not a claim that all contracts were exhaustively executed.

## Error and mock behavior

`frontend/src/services/mock/provider.ts` selects mock mode only when `VITE_API_MODE === "mock"`. The newly connected module workspaces use `apiRequestLive`, which bypasses configured preview mode; API errors remain visible and are not replaced with local rows. No browser-local mutation fallback is used for their new actions.

## Corrections in this work

- Unified login now resolves username, employee code, UHID, email and phone, and fails closed for ambiguous identifiers (`backend/apps/iam/services.py`).
- `/auth/me/` now includes the active grant's effective permission tuples, assigned role codes and persistent login time (`backend/apps/iam/views.py`, `serializers.py`). The frontend gates module routes with that response; server authorization remains authoritative.
- The local API service now trusts the configured Playwright origin so CSRF-protected browser login works in the isolated test project.
- The ICU workspace uses its typed live API wrapper rather than the local demo provider.
- ER, IPD, BED, OT, MAT, GOV, PRO, INV, TEL, RUR, MRD and QLT no longer use the local `DemoWorkspace` store. A shared typed API reader and effective-permission-gated create form now call the matching backend collection APIs.

No clinical compatibility, blood release, payer/scheme response or financial posting policy was inferred. The supplied hospital BRD/FRD/SRS and UX documents require per-action traceability; requirement acceptance and end-to-end browser evidence remain incomplete.
