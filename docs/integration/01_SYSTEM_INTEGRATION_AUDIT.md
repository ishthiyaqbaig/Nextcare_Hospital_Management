# System integration audit

**Audit baseline:** `integration/full-stack-44-modules` at `fb3a5f7b3983eb4d82571e7f3f8a52375747d76b` (14 Dec 2026), with this integration increment on local `codex/full-stack-integration`. The public website is approved and frozen; no public-facing source or content is in scope for changes.

## Requirements and evidence

The repository contains OpenAPI, domain workflow notes, frontend route/permission registers, a 44-module matrix, a pending-policy register, backend applications and tests. The user supplied `LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx` with the BRD/FRD/SRS, and the consolidated UX document was also reviewed. Source availability does not mean all requirements are implemented or verified. Undocumented clinical, financial and operational behavior remains outside safe implementation assumptions.

## Architecture observed

- React + TypeScript + Vite frontend with one API client and an explicit opt-in mock provider.
- Django REST Framework backend with PostgreSQL persistence, Django session authentication, custom workspace grants/RBAC, Redis/Celery configuration, OpenAPI contract, audit and domain applications.
- Compose defines a separate database and Redis for local isolated mode. Verification uses project name `nextcare-codex-integration` and a dedicated named volume.
- Frontend feature/API wrappers exist for connected modules. The 12 formerly local-only module previews now read live collection APIs and expose bounded, permission-gated creates; API errors do not silently fall back to sample data.

## Module-level initial classification

The consistent inventory is the 44 functional-module codes in `docs/frontend/MODULE_IMPLEMENTATION_MATRIX.md`. The former 12 preview-only workspaces now have live API collection reads and bounded create actions, but remain partial until their required workflows are connected and verified. ICU, Insurance and RPT are also partial; MOR remains backend-only with no frontend navigation. **Zero modules are counted FULLY INTEGRATED**; focused component tests and a production build do not prove role-specific persistence or downstream synchronization. Lack of workflow evidence is tracked as NOT VERIFIED.

## Deficiencies and severity

| Severity | Finding | Evidence / consequence |
|---|---|---|
| Resolved source gap | BRD/FRD/SRS is supplied in `LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx`; UX direction is also available | Trace requirements to code and actual execution evidence; do not infer that any TC passed. |
| High | ER, IPD, BED, OT, MAT, GOV, PRO, INV, TEL, RUR, MRD and QLT have live reads, bounded permission-gated creates, and selected confirmed transitions (ER triage, IPD discharge, BED status, MAT delivery outcome, GOV decisions, procurement approvals, INV requisition issue/rejection, TEL booking approval, MRD decisions/release, QLT incident review), but not full workflows | New focused component tests cover action permissions and payloads. Role-specific write persistence, remaining linked-record workflows and downstream synchronization are not yet browser-verified. |
| High | Browser verification covers authentication/activity, not complete multi-role workflows | Database-backed login and audit visibility are proven for one staff/admin pair; module-to-dependent-workspace workflows remain NOT VERIFIED. |
| Resolved in this increment | Effective grant-scoped module/action permissions now load from `/auth/me/` and gate frontend routes | Backend authorization remains authoritative; department scope has not been browser-tested across all roles. |
| High | PHM return and cross-workspace inventory persistence, plus BBK unit-level release policy/workflow, are incomplete | FEFO dispensing, issue history and inventory handoff are connected with component coverage; real database persistence remains unverified. Blood release still needs approved screening/quarantine/compatibility policies. |
| High | INS claim mutations, GOV workflows and FIN workflows remain incomplete | Insurance claims and pre-authorizations now read canonical APIs, but submit/review/settlement UI and payer connection remain; scheme mapping/approval and financial posting UI are also incomplete. |
| Medium | HSK laundry, COM template management, SYS backup/restore and WEB administration have incomplete UI capabilities | Existing service APIs or public content do not imply full administration workflows. |
| Medium | AMB workspace mismatch | Backend requires Facilities grant while design register places it under Emergency. Current UI follows backend grant. |

## Dependency analysis

Authentication and active workspace grant precede every protected route. Canonical patient identity precedes appointment/queue/encounter workflows. Encounters precede linked prescriptions and investigation orders. Billing/payment flows require their approved accounting and payer mappings. Blood unit release requires clinical/laboratory/blood-bank policy decisions. The unresolved owner decisions are listed in `docs/pending-policy-register.md`.

Detailed screen/action inventory and validation evidence are in `FRONTEND_BACKEND_INTEGRATION_MATRIX.md` and the remaining reports in this directory. No source implementation is labelled integrated solely because an endpoint or screen exists.
