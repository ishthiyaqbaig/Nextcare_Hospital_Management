# API contract reconciliation

## Contract sources

- Canonical API prefix: `/api/v1`; OpenAPI source: `contracts/openapi/nextcare-v1.yaml`.
- Frontend client: `frontend/src/lib/api/client.ts`; feature services live beside their workspaces.
- Authentication API: `/auth/portals/`, `/auth/unified-login/`, `/auth/login/`, `/auth/me/`, `/auth/workspaces/`, `/auth/workspaces/select/`, `/auth/logout/`.
- API route declarations and serializers in each `backend/apps/<domain>/` package are authoritative for actual method and schema.

## Reconciliation findings

| Area | Frontend contract | Backend contract | Result |
|---|---|---|---|
| Session | `AuthContext` primes CSRF, then calls `/auth/me/` and `/auth/workspaces/`; login sends identifier/password | Django session + `UserSession`, active `WorkspaceGrant`, CSRF-protected writes | Connected by implementation; full browser persistence acceptance remains NOT VERIFIED. |
| Connected workspace features | Feature wrappers use `/api/v1` resource families with `credentials: include` | Domain DRF apps validate session, workspace and scoped permission | Connected where `MODULE_IMPLEMENTATION_MATRIX.md` says API; individual action acceptance remains NOT VERIFIED. |
| Demo-only module screens | Local browser synthetic data | Backend APIs exist for many corresponding domains | No request is made by those screens; NOT INTEGRATED. |
| Partial modules | API for the connected portion; synthetic or unavailable areas disclosed | Backend capability may exceed UI coverage | PARTIALLY INTEGRATED; details in `docs/frontend/BACKEND_INTEGRATION_BLOCKERS.md`. |
| Public WEB | Public display routes | Public website endpoints/content | Frozen by user instruction; this task does not change WEB. |

No contract mismatch is declared without an observed failing request/response pair. No API method or payload is inferred from an endpoint family name. The module matrix identifies endpoint prefixes and the relevant backend app; exact action-level method, handler, model and permission must be captured from OpenAPI/route declarations during each action-level test. Thus this report records **no proven contract mismatches**, not a claim that all contracts were exhaustively executed.

## Error and mock behavior

`frontend/src/services/mock/provider.ts` selects mock mode only when `VITE_API_MODE === "mock"`. Existing integration notes state that API-backed screens do not silently fall back to local rows on request failure. Mock-only dashboards are explicitly preview workflows and are not evidence of API persistence.

## Corrections in this work

No endpoint, serializer, or request payload was changed because the frontend specification and business acceptance source are missing and the current tests did not establish a contract defect. Do not remove these blockers by fabricating policy or success responses. A route-by-route request/response capture is still required before final contract reconciliation.
