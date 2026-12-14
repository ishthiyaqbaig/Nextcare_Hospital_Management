# Dashboard integration report

The application defines 24 authenticated V4 workspace portals and a separate public WEB experience. Portal definitions are in `frontend/src/features/iam/portals.ts` and `backend/apps/iam/constants.py`. The inventory of 44 functional-module codes is in `docs/frontend/MODULE_IMPLEMENTATION_MATRIX.md`.

## Changes verified in this integration increment

| Area | Implementation | Verification |
|---|---|---|
| IAM / shared navigation | Unified login accepts username, employee code, UHID, email or phone; `/auth/me/` returns selected-grant roles, `last_login_at` and effective permissions; role routes are filtered by backend-resolved view permission. | 127 frontend tests passed; real browser login, direct-route protection, invalid-login timestamp stability, separate administrator account-activity view, audit lookup, refresh and logout passed. |
| ICU | New API client and workspace use live ICU stays, occupancy, worklist summaries, stay details, flowsheets, escalation, notes and device-reading endpoints. Flowsheet creation requests nursing synchronization and refreshes live data. | ICU component tests passed as part of the frontend suite. Authenticated multi-department clinical workflow persistence was not browser-verified. |
| Demo accounts / seed | Added synthetic users and grants for R-02 Director, R-09 Radiologist, R-15 Auditor and R-16 IT Administrator; removed the legacy R-05 permission deletion. Website seeding was explicitly skipped. | Isolated database query confirmed R-01 through R-16 assignments, zero website pages/settings, and seed rerun completed without failure. |
| Mortuary | Retained the module code in the 44-module inventory as backend-only; removed its Facilities directory card and blocked direct frontend module routes. | Registry unit test verifies the code remains inventoried but is not navigable or authorized as a frontend workspace. Backend implementation is untouched. |
| Insurance | Replaced the local synthetic claims workspace with canonical claims and pre-authorization list/detail reads; added live loading/error/empty states and localized backend record details. Added an insurance workspace grant to the synthetic R-10 billing account; no existing user grant or permission was changed. | Insurance component tests pass; authenticated Playwright signs in as the synthetic billing account, opens INS, reads both canonical APIs and displays the live empty state. Claim mutation UI, payer connection and persisted lifecycle were not verified. |
| RPT Management reporting | Replaced hard-coded sample metrics with the role-scoped aggregate reporting API; filtered identifiers and patient-like fields from rendered summaries and did not call patient drilldown. | Component tests pass; authenticated Administrator Playwright opened RPT, received aggregate-only report data and verified no patient drilldown request. |
| Frozen public website | No public-facing components, page content or website records were changed or seeded. | Public source files are absent from the change list; isolated website page/settings counts are both zero. |

## Remaining module status

ICU, Insurance, RPT and the previously partial dashboards remain only partially integrated; Mortuary remains backend-only under the supplied scope decision. Twelve modules remain mock-only in the frontend: ER, IPD, BED, OT, MAT, GOV, PRO, INV, TEL, RUR, MRD and QLT. Further partial API workflows also remain short of complete browser-to-database and downstream acceptance; see `FRONTEND_BACKEND_INTEGRATION_MATRIX.md` and `08_REMAINING_BLOCKERS.md`.

The Management portal's top-level Overview, Performance and Reports tabs still render hard-coded preview metrics from `ManagementWorkspace.tsx`; the API-backed RPT module is a separate route and does not replace those tabs yet.

The current tests do not prove all 43 in-scope frontend modules are integrated, all 16 roles have browser coverage, or cross-department downstream synchronization is complete. No dashboard is reported as fully integrated on the basis of rendering or demo data alone.
