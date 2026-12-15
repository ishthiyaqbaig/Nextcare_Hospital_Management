# System integration audit

**Audit baseline:** continued from `a3192eac9b3efbb0b92cbc0112f945c34fe9fba1` on local `codex/full-stack-integration`, targeting `integration/full-stack-44-modules` (15 Dec 2026). The public website is approved and frozen; no public-facing source or content is in scope for changes.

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
| High | Full workflow persistence and downstream synchronization are not demonstrated for all roles | OT, Maternity and Pharmacy UI now expose additional backend-supported lifecycle actions, but this local run has no E2E credential configuration; cross-workspace writes and read-after-refresh remain NOT VERIFIED. |
| High | Browser verification cannot run for all roles without test account configuration | `NEXTCARE_E2E_*` identifiers/passwords are absent from both the host shell and integration API container. The existing E2E login tests require these values. No credentials were printed or created. |
| Resolved in this increment | Effective grant-scoped module/action permissions now load from `/auth/me/` and gate frontend routes | Backend authorization remains authoritative; department scope has not been browser-tested across all roles. |
| High | BBK unit-level release and some contract-backed actions remain gated | Maternity can submit an obstetric request into BBK intake, but unit release still requires approved screening/quarantine/compatibility policy. OT consumable and charge forms are connected; execution remains subject to real inventory lot and approved tariff contracts. ICU transfer still requires a verified admission/bed handoff. |
| High | INS claim mutations, GOV workflows and FIN workflows remain incomplete | Insurance claims and pre-authorizations now read canonical APIs, but submit/review/settlement UI and payer connection remain; scheme mapping/approval and financial posting UI are also incomplete. |
| Medium | HSK laundry, COM template management, SYS backup/restore and WEB administration have incomplete UI capabilities | Existing service APIs or public content do not imply full administration workflows. |
| Medium | AMB workspace mismatch | Backend requires Facilities grant while design register places it under Emergency. Current UI follows backend grant. |

## Dependency analysis

Authentication and active workspace grant precede every protected route. Canonical patient identity precedes appointment/queue/encounter workflows. Encounters precede linked prescriptions and investigation orders. Billing/payment flows require their approved accounting and payer mappings. Blood unit release requires clinical/laboratory/blood-bank policy decisions. The unresolved owner decisions are listed in `docs/pending-policy-register.md`.

Detailed screen/action inventory and validation evidence are in `FRONTEND_BACKEND_INTEGRATION_MATRIX.md` and the remaining reports in this directory. No source implementation is labelled integrated solely because an endpoint or screen exists.

## Latest continuation run (15 Dec 2026)

- Frontend regression: **35 files, 150/150 tests passed** in 78.05s. Existing jsdom external-navigation notices are non-failing.
- Role browser acceptance: **16/16 dashboard smoke checks passed**, plus patient-to-OT deep-link denial, using the explicit Playwright API fixture. This confirms role-specific login routing and dashboard rendering; it is not live API/database browser persistence.
- Authentication/RBAC: synthetic demo accounts R-01 through R-16 were password-rotated only in the approved isolated `test_nextcare_dev` database. Django API client login and `/auth/me/` role/workspace verification passed **16/16**. Generated test password was transient, not printed, stored in reports, or committed.
- Frontend production build: `tsc -b` and Vite passed. Existing large JavaScript chunk warning remains (1,431.53 kB uncompressed).
- Backend regression: the unchanged backend suite result was reused: **429 passed, 0 failed** in 1,630.54s. No backend source changed since that run.
- Temporary DB cleanup: `test_nextcare_dev` was dropped from the existing isolated PostgreSQL container after account verification. A read-only inventory confirmed only `nextcare_dev` and standard `postgres` remain. No writes were made to regular `nextcare_dev`.
- Browser/database limitation: the existing API publishes only its normal port, configured for `nextcare_dev`; there is no browser-accessible API endpoint for `test_nextcare_dev`. No new service, container, or port binding was created. Live 16-role browser-to-database persistence remains **NOT VERIFIED**.
- Cross-dashboard persistence: the reused backend regression provides backend integration-test evidence; real role-switched browser read-after-write across departments remains **NOT VERIFIED**. The SRS TC-001–TC-040 set was not run in full.
- The frozen public website has no source changes in this continuation. MOR remains backend-only; SYS backup history remains read-only; external GOV transmission remains disabled.
