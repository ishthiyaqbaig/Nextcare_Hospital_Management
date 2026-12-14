# Authentication and RBAC verification

## Implementation evidence

- Frontend unified login calls `/auth/unified-login/`; session restoration loads `/auth/me/` and workspace grants; logout calls `/auth/logout/` (`frontend/src/features/iam/AuthContext.tsx`, `PortalGateway.tsx`).
- Backend `backend/apps/iam/services.py` validates account state, login lockout, identity audience, workspace grant, persists login time/session and emits audit records. `backend/apps/iam/authentication.py` validates session state. Scoped permissions are enforced by backend permission classes and domain handlers.
- Login/logout, session restoration, lockout, account deactivation/session revocation, permission denial, audit redaction and session administration tests exist in `backend/apps/iam/test_security_integration.py` and `backend/apps/audit/tests.py`.

## Acceptance result

The repository tests exercise backend API clients and database-backed fixtures. A browser-driven login that proves the frontend-selected workspace, PostgreSQL `last_login_at`, audit visibility in a second administrator browser context, refresh persistence and invalidated-cookie rejection has **not been executed**. Do not call the full mandatory 16-step scenario passed until that run is recorded.

| Check | Code/test evidence | Status in this verification |
|---|---|---|
| Real login API and correct workspace selection | Auth service and IAM API tests | Backend tests execute; browser flow NOT VERIFIED |
| Persistent login timestamp and session | `authenticate_portal_login`; IAM database tests | Backend tests execute; browser-to-DB flow NOT VERIFIED |
| Audit login/failure events | IAM service + audit tests | Backend tests execute; administrator cross-session UI NOT VERIFIED |
| Failed password handling/lockout | IAM security integration tests | Backend test coverage present; full suite had 421/427 passes and all six initial failures passed focused reruns (see test report) |
| Logout/session revocation | IAM security integration tests | Backend test coverage present; real browser cookie flow NOT VERIFIED |
| Deactivation/revocation | IAM security integration tests | Backend test coverage present; real browser flow NOT VERIFIED |
| All 16 roles | `BASELINE_ROLES`, seeded grant policy and API permission tests | Not separately authenticated and tested across 16 browser contexts; NOT VERIFIED |
| Effective UI module/action permissions | Workspace grant summary available; no effective module/action list in current frontend contract | BLOCKED / incomplete UI capability; backend checks stay authoritative |
| Password reset/MFA/external OTP or email | Provider configuration and approved source policy not established here | NOT VERIFIED; no external delivery claimed |

No demo credential is embedded or created by this report. Use only synthetic accounts in an isolated local database with an operator-configured development password; never commit that password.
