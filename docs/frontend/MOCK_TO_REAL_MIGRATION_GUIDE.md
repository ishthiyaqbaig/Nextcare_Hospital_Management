# Moving a demo module to a real API

1. Approve the owning module's backend contract, identity and scope rules, workflow states, and audit requirements.
2. Implement backend models, permissions, validation, transactions, notifications, and migration/tests in the owning backend app. Do not reuse browser preview records as business records.
3. Add a typed `features/{module}/api.ts` wrapper using `apiRequest`, and map API error envelopes to visible loading, error, empty, and success states.
4. Replace the module's `demo` integration with `api` or `partial` only after a live feature screen and server permission checks exist. Keep any still-missing operation explicitly partial.
5. Add tests for workspace scope, role/action checks, duplicate/replay behavior, transitions, API failures, and absence of mock fallback.
6. Remove the module's role-preview allowlist after the effective server permission contract and UI permission response are available. Backend permission checks remain authoritative.
7. Keep old synthetic browser keys isolated or provide a deliberate, explicit local-clear action. Never migrate them automatically into production records.

The dashboard registry is `frontend/src/features/modules/moduleRegistry.ts`; demo profiles/storage are in `demoWorkspace.ts`; module component mounts are in `ModuleDashboards.tsx`.
