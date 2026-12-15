# Cross-module workflow verification

## Existing connected boundaries

The frontend integration register identifies these API-backed chains:

| Workflow | Source → destination | Current implementation | Verification status |
|---|---|---|---|
| Outpatient | APT booking/check-in → QUE → OPD → EMR → RX → PHM queue | Canonical appointments, queue, encounter and prescription APIs; EMR is encounter-scoped; pharmacy queue reads prescription API and calls the FEFO dispense endpoint with persisted issue history and billing outbox handoff | Backend 429-test regression and Pharmacy component tests pass; role browser smoke tests use fixtures; inventory DB state and downstream billing consumption remain NOT VERIFIED in a live browser workflow. |
| Diagnostics | OPD/EMR order → LAB or RAD → report review/release | Domain endpoints and encounter linkage exist | Backend domain coverage exists; browser handoff and cross-dashboard refresh NOT VERIFIED. |
| Inpatient bed turnover | IPD discharge → housekeeping bed-cleaning request | Discharge emits a validated cleaning request through the event/outbox boundary | Focused handoff test and reused 429-test backend suite pass; browser/dependent-workspace refresh remains NOT VERIFIED. |
| ICU admission / observation | IPD/ER source → ICU stays, census, flowsheets and nursing synchronization | New `IcuWorkspace` and `features/icu/api.ts` read live stays, occupancy, worklist and detail; flowsheet write sends `sync_to_nursing: true` | Focused ICU occupancy test and full backend suite pass; authenticated cross-department persistence and a nursing workspace read remain NOT VERIFIED. |
| Billing | Clinical charges → BIL invoice → PAY collection/refund → FIN | Billing/payment APIs; finance UI has partial collection/refund scope | Full accounting/ledger/settlement parity NOT VERIFIED; required mappings/approvals remain. |
| Workforce | HR employee → ATT → PRL | API-backed workspaces and domain apps | End-to-end role switching and persisted dashboard synchronization NOT VERIFIED. |
| Facilities | AST / HSK / DIE / CSSD; AMB under Facilities grant | Existing API-backed screens; AMB follows backend grant requirement | Each complete operational chain NOT VERIFIED; HSK laundry parity is incomplete. |
| Patient | Authenticated PAT/POR resources → patient-scoped appointments, reports and invoices | Patient endpoints use signed-in identity | Cross-user access and browser persistence scenario NOT VERIFIED in this run. |

## Disconnected workflows

ER, IPD, BED, OT, MAT, GOV, PRO, INV, TEL, RUR, MRD and QLT now use live collection APIs and bounded permission-gated actions; they remain partial because full linked lifecycles and dependent reads are not verified. Insurance claim and pre-authorization actions and Finance journal draft/posting controls are connected to canonical APIs, subject to backend validation and owner policy. RPT reads the role-scoped aggregate dashboard API and does not call patient drilldown. MOR remains backend-only and hidden from authenticated frontend navigation. The Management root tabs still contain preview metrics.

## Policy-gated boundaries

Blood component reservation/issue requires approved screening, quarantine, compatibility, identity-check and release policies. Payer and government-scheme claims depend on insurer/scheme agreements, mapping and response contracts. Payment posting and account mapping require finance-owner approval. These dependencies remain in `docs/pending-policy-register.md`; no workflow is enabled by invented policy.

No workflow in this table is marked FULLY INTEGRATED until a frontend action, persisted record, audit/event and authorized dependent-workspace read are verified together. The 429-test backend regression and focused ICU/clinical-handoff tests passed in the isolated pytest database. The 16-role browser suite passed using fixture API responses, while direct login and role resolution passed 16/16 using APIClient against the temporary database. Live cross-portal browser workflows remain unverified.
