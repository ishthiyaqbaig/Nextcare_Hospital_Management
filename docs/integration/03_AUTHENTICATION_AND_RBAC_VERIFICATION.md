# Authentication and RBAC verification

## Implementation evidence

- Frontend unified login calls `/auth/unified-login/`; session restoration loads `/auth/me/` and workspace grants; logout calls `/auth/logout/` (`frontend/src/features/iam/AuthContext.tsx`).
- Backend login resolves username, employee code, patient UHID, email and registered phone; ambiguous identifiers fail closed (`backend/apps/iam/services.py`).
- `/auth/me/` returns the active workspace, assigned role codes, last successful login time and effective permissions scoped to the selected grant (`backend/apps/iam/views.py`). Frontend route visibility uses that effective permission response; backend permission classes remain authoritative.
- The seed command no longer deletes any role-permission bindings. Repeated-seed coverage asserts a pre-existing R-05 grant survives (`backend/apps/iam/management/commands/seed_demo.py`, `backend/apps/iam/test_security_integration.py`).

## Browser acceptance executed

Playwright ran against the Vite frontend, the rebuilt API and the existing isolated PostgreSQL service. Synthetic nursing, billing and administrator accounts were used in separate browser contexts. The focused browser checks passed on 14 Dec 2026:

| Check | Result |
|---|---|
| Anonymous `/portal/icu` access redirects to login | PASS |
| Real unified login selects authorized workspace and restores `/auth/me/` | PASS |
| Successful login timestamp persists; invalid-password attempt leaves it unchanged | PASS |
| Separate administrator context reads the account timestamp and `auth.login` audit event | PASS |
| Administrator refresh preserves the same database-backed timestamp | PASS |
| Logout invalidates the session and protected route redirects | PASS |
| Authenticated claims and pre-authorization list API reads return 200 | PASS |
| R-10 synthetic billing grant opens the Insurance workspace and reads live claim/preauth APIs | PASS |

The integration database query also confirmed a persisted `last_login_at`, a successful `auth.login` event, and all 16 baseline role codes assigned by the demo seed. The public website seed was skipped and both website page/settings tables remain empty in this isolated database.

## Remaining verification limits

- Browser authentication was exercised for synthetic R-04, R-10 and R-01 accounts; the other 13 roles have not each completed a browser login scenario.
- Session-expiration, account deactivation, permission revocation, privileged-account policy and external password-reset/MFA delivery are not covered by this browser run.
- Effective permission serialization and filtering have focused backend and frontend tests, but department-scope behavior has not been browser-tested across all workspaces.
- The complete backend suite was not rerun: only `nextcare_dev` and the standard `postgres` database exist in the current isolated project. The requested test runner creates a separate test database, which conflicts with the explicit prohibition on additional databases. No test database was created and `nextcare_dev` was not used for destructive test execution.

No credentials or authentication tokens are stored in this report.
