# System integration audit

**Audit baseline:** `integration/full-stack-44-modules` at `ce74402fb7dc39a719b129487d586123d58f9b4d` (14 Dec 2026). Work was performed in an isolated worktree on a temporary local branch based on that commit. The public website is approved and frozen; no public website source is in scope for changes.

## Requirements and evidence

The repository contains OpenAPI, domain workflow notes, frontend route/permission registers, a 44-module frontend matrix, a pending-policy register, backend applications and tests. A repository-wide search did not find the referenced BRD, FRD, SRS, `NextCare_Frontend_UX_and_Role_Dashboards.md`, or source acceptance scenarios TC-001–TC-040. README and frontend integration notes also identify these requirements as unavailable. This means undocumented clinical, financial, and operational behavior cannot be safely invented.

## Architecture observed

- React + TypeScript + Vite frontend with one API client and an explicit opt-in mock provider.
- Django REST Framework backend with PostgreSQL persistence, Django session authentication, custom workspace grants/RBAC, Redis/Celery configuration, OpenAPI contract, audit and domain applications.
- Compose defines a separate database and Redis for local isolated mode. Verification uses project name `nextcare-codex-integration` and a dedicated named volume.
- Frontend feature/API wrappers exist for connected modules; 16 module dashboards still use local synthetic previews. API-backed routes do not silently replace API errors with preview data.

## Module-level initial classification

The consistent inventory is the 44 functional-module codes in `docs/frontend/MODULE_IMPLEMENTATION_MATRIX.md` (not a count of individual buttons or acceptance requirements). Its connectivity statuses are: 21 API routes, 6 partial routes, 16 demo-only routes, and 1 public route. Since no full stack workflow had yet been executed at baseline, **zero modules are counted FULLY INTEGRATED**. For the required audit categories this maps to 27 PARTIALLY INTEGRATED (21 API-connected but not end-to-end verified, plus 6 declared partial), 16 MOCK ONLY, 1 NOT APPLICABLE to private API integration (frozen public WEB), 0 proven contract mismatches, and 0 proven authorization/data-integrity failures. Lack of evidence is tracked separately as NOT VERIFIED rather than reported as defect counts.

## Deficiencies and severity

| Severity | Finding | Evidence / consequence |
|---|---|---|
| Critical release blocker | BRD/FRD/SRS and role-dashboard source UX/acceptance criteria are absent | Functional requirements and TC-001–TC-040 cannot be traced or accepted. |
| High | ER, IPD, BED, ICU, OT, MAT, INS, GOV, PRO, INV, MOR, TEL, RUR, MRD, QLT and RPT are synthetic local previews | They do not persist to PostgreSQL or synchronize to related workspaces. |
| High | No complete browser multi-role/database persistence scenario has yet been executed | Unit/API tests and a successful build do not establish end-to-end behavior. |
| High | Role UI has workspace grants but no effective module/action permission list | Server-side permission checks remain authoritative; hiding UI entries is not authorization. |
| High | PHM dispense/inventory UI and BBK unit-level release policy/workflow are incomplete | Dispensing is not connected; blood release needs approved screening/quarantine/compatibility policies. |
| High | INS/GOV/FIN workflow connections are incomplete | Payer/scheme integration and mapping approvals remain; financial posting and settlement UI are incomplete. |
| Medium | HSK laundry, COM template management, SYS backup/restore and WEB administration have incomplete UI capabilities | Existing service APIs or public content do not imply full administration workflows. |
| Medium | AMB workspace mismatch | Backend requires Facilities grant while design register places it under Emergency. Current UI follows backend grant. |

## Dependency analysis

Authentication and active workspace grant precede every protected route. Canonical patient identity precedes appointment/queue/encounter workflows. Encounters precede linked prescriptions and investigation orders. Billing/payment flows require their approved accounting and payer mappings. Blood unit release requires clinical/laboratory/blood-bank policy decisions. The unresolved owner decisions are listed in `docs/pending-policy-register.md`.

Detailed screen/action inventory and validation evidence are in `FRONTEND_BACKEND_INTEGRATION_MATRIX.md` and the remaining reports in this directory. No source implementation is labelled integrated solely because an endpoint or screen exists.
