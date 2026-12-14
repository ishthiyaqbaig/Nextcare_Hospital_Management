# System integration audit

**Audit baseline:** `integration/full-stack-44-modules` at `fb3a5f7b3983eb4d82571e7f3f8a52375747d76b` (14 Dec 2026), with this integration increment on local `codex/full-stack-integration`. The public website is approved and frozen; no public-facing source or content is in scope for changes.

## Requirements and evidence

The repository contains OpenAPI, domain workflow notes, frontend route/permission registers, a 44-module matrix, a pending-policy register, backend applications and tests. The consolidated `NextCare_Frontend_UX_and_Role_Dashboards` document is now supplied and was reviewed. The original BRD/FRD/SRS containing the detailed BRL and TC-001–TC-040 acceptance definitions was not among the supplied files. Undocumented clinical, financial and operational behavior remains outside safe implementation assumptions.

## Architecture observed

- React + TypeScript + Vite frontend with one API client and an explicit opt-in mock provider.
- Django REST Framework backend with PostgreSQL persistence, Django session authentication, custom workspace grants/RBAC, Redis/Celery configuration, OpenAPI contract, audit and domain applications.
- Compose defines a separate database and Redis for local isolated mode. Verification uses project name `nextcare-codex-integration` and a dedicated named volume.
- Frontend feature/API wrappers exist for connected modules; 13 module dashboards still use local synthetic previews. API-backed routes do not silently replace API errors with preview data.

## Module-level initial classification

The consistent inventory is the 44 functional-module codes in `docs/frontend/MODULE_IMPLEMENTATION_MATRIX.md`. Since the audit baseline, ICU, Insurance and RPT have moved to partial live API connection, and MOR is retained as backend-only with no frontend navigation. The current inventory therefore contains 21 API-connected routes, 9 partial routes, 12 demo-only routes, 1 frozen public route and 1 backend-only module. **Zero modules are counted FULLY INTEGRATED**; the browser tests cover auth/account activity, read-only insurance access and aggregate reporting, not every workflow. Lack of workflow evidence is tracked as NOT VERIFIED.

## Deficiencies and severity

| Severity | Finding | Evidence / consequence |
|---|---|---|
| Critical release blocker | Original BRD/FRD/SRS and TC-001–TC-040 definitions are absent; UX direction is available | Detailed functional requirements and SRS scenarios cannot be traced or accepted. |
| High | ER, IPD, BED, OT, MAT, GOV, PRO, INV, TEL, RUR, MRD and QLT remain synthetic local previews | These 12 screens do not persist to PostgreSQL or synchronize to related workspaces. |
| High | Browser verification covers authentication/activity, not complete multi-role workflows | Database-backed login and audit visibility are proven for one staff/admin pair; module-to-dependent-workspace workflows remain NOT VERIFIED. |
| Resolved in this increment | Effective grant-scoped module/action permissions now load from `/auth/me/` and gate frontend routes | Backend authorization remains authoritative; department scope has not been browser-tested across all roles. |
| High | PHM dispense/inventory UI and BBK unit-level release policy/workflow are incomplete | Dispensing is not connected; blood release needs approved screening/quarantine/compatibility policies. |
| High | INS claim mutations, GOV workflows and FIN workflows remain incomplete | Insurance claims and pre-authorizations now read canonical APIs, but submit/review/settlement UI and payer connection remain; scheme mapping/approval and financial posting UI are also incomplete. |
| Medium | HSK laundry, COM template management, SYS backup/restore and WEB administration have incomplete UI capabilities | Existing service APIs or public content do not imply full administration workflows. |
| Medium | AMB workspace mismatch | Backend requires Facilities grant while design register places it under Emergency. Current UI follows backend grant. |

## Dependency analysis

Authentication and active workspace grant precede every protected route. Canonical patient identity precedes appointment/queue/encounter workflows. Encounters precede linked prescriptions and investigation orders. Billing/payment flows require their approved accounting and payer mappings. Blood unit release requires clinical/laboratory/blood-bank policy decisions. The unresolved owner decisions are listed in `docs/pending-policy-register.md`.

Detailed screen/action inventory and validation evidence are in `FRONTEND_BACKEND_INTEGRATION_MATRIX.md` and the remaining reports in this directory. No source implementation is labelled integrated solely because an endpoint or screen exists.
