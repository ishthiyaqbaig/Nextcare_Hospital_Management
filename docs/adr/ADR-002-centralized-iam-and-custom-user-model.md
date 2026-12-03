# ADR-002: Centralized IAM, V4 Department-Specific Logins, and Pre-Migration Custom User Model

- **Status:** Accepted (Task 01A)
- **Date:** 2026-12-03
- **References:** `AGENTS.md`, `docs/specifications/01_architecture_and_db.md` §6.8, `02_api_and_socket_specs.md` §4 & §42, `03_roles_and_workflows.md` §§2–4, ADR-001

## Context

`nextcare_v4.html` presents 24 portal cards with department-specific login interfaces, while `AGENTS.md` and the source architecture mandate one centralized identity, server-enforced role/department/action/patient scope, and separate patient/public entry. Additionally, Django's `AUTH_USER_MODEL` must be established and reviewed before running the initial database migration.

## Decision

1. **V4 Login UX + Centralized Django IAM Backend:**
   - Staff portals keep V4's department-specific login interfaces (e.g., Reception login, Doctor login, Laboratory login, Pharmacy login, Billing login, Administration login).
   - **Every staff portal authenticates against the single centralized Django IAM service and single `iam_users` PostgreSQL table** (`POST /api/v1/auth/login/`).
   - The login request includes the requested `workspace_slug` (portal identifier). The backend verifies credentials, confirms the user's `account_state == 'active'`, and checks `iam_user_roles` + `iam_workspace_grants` + department scope.
   - If the authenticated user lacks an active grant for the requested portal, the backend returns HTTP **`403`** and logs an audit event.
   - Multi-portal users may switch authorized workspaces (`POST /api/v1/auth/workspaces/select/`) without creating duplicate accounts or bypassing scope.
2. **Session, CSRF & Security:**
   - Same-origin `HttpOnly` session cookies + Django CSRF protection; session rotation on login; server-side session revocation (`iam_user_sessions`); login attempt lockout tracking; append-only `audit_events`.
   - Prototype credentials (`demo0@nextcare.test` / `Demo123!`) and simulated client-side `allowedPatients()` must **never** be used as real security. Frontend route guards improve UX only; backend authorization is mandatory on every endpoint and WebSocket consumer.
3. **Separate Patient & Public Entry:**
   - `FR-POR` (Patient Portal) uses separate patient authentication/enrolment and strict self-record scope.
   - `FR-WEB` (Public Website) is anonymous and requires no workspace grant.
4. **Pre-Migration Gate:**
   - `backend/apps/iam/models.py` (`iam.User` with `UUID` primary key, `Role`, `Permission`, `RolePermission`, `UserRole`, `Workspace`, `WorkspaceGrant`, `UserSession`) and its initial migration `0001_initial.py` must be jointly reviewed by Member A and Member B **before** `manage.py migrate` is executed.
