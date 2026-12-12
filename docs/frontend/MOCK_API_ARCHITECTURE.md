# Mock API architecture

Set `VITE_API_MODE=mock` to run the frontend without Django.  In this mode the
central `apiRequest` client delegates to `src/services/mock/provider.ts`; it
never sends a network request.  `VITE_API_MODE=real` (or unset) retains the
existing API client and does not fall back to mock data after an error.

The provider owns one browser-local, synthetic store (`nextcare.mock.store.v1`)
and exposes typed list, create and lifecycle-transition operations.  Mock
workspaces use those operations rather than embedding records in components.
Resetting the demo data is available only from the mock workspace UI.

The current mock contract is provisional.  Real backend API contracts remain
in each feature's existing `api.ts` file; do not replace them with the mock
contracts during integration.

## Safety boundary

Mock permissions and state are demonstration controls only.  They are not a
security boundary and do not represent a live hospital, external vendor, PACS,
payment gateway, insurance system or clinical decision-support service.
