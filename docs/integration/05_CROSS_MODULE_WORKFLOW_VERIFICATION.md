# Cross-module workflow verification

## Existing connected boundaries

The frontend integration register identifies these API-backed chains:

| Workflow | Source → destination | Current implementation | Verification status |
|---|---|---|---|
| Outpatient | APT booking/check-in → QUE → OPD → EMR → RX → PHM queue | Canonical appointments, queue, encounter and prescription APIs; EMR is encounter-scoped; pharmacy queue reads prescription API | API/domain tests exist; complete multi-role browser and downstream DB reconciliation NOT VERIFIED. PHM dispensing UI is incomplete. |
| Diagnostics | OPD/EMR order → LAB or RAD → report review/release | Domain endpoints and encounter linkage exist | Backend domain coverage exists; browser handoff and cross-dashboard refresh NOT VERIFIED. |
| Inpatient bed turnover | IPD discharge → housekeeping bed-cleaning request | Discharge emits a validated cleaning request through the event/outbox boundary | `apps.integration.test_clinical_handoffs.test_ipd_discharge_emits_valid_bed_cleaning_request` passed on focused rerun; browser/dependent-workspace refresh remains NOT VERIFIED. |
| ICU admission / observation | IPD/ER source → ICU stays, census, flowsheets and nursing synchronization | New `IcuWorkspace` and `features/icu/api.ts` read live stays, occupancy, worklist and detail; flowsheet write sends `sync_to_nursing: true` | ICU frontend API behavior passes component tests. Authenticated cross-department persistence and a nursing workspace read remain NOT VERIFIED. Earlier focused backend occupancy test passed; it was not rerun after the current changes. |
| Billing | Clinical charges → BIL invoice → PAY collection/refund → FIN | Billing/payment APIs; finance UI has partial collection/refund scope | Full accounting/ledger/settlement parity NOT VERIFIED; required mappings/approvals remain. |
| Workforce | HR employee → ATT → PRL | API-backed workspaces and domain apps | End-to-end role switching and persisted dashboard synchronization NOT VERIFIED. |
| Facilities | AST / HSK / DIE / CSSD; AMB under Facilities grant | Existing API-backed screens; AMB follows backend grant requirement | Each complete operational chain NOT VERIFIED; HSK laundry parity is incomplete. |
| Patient | Authenticated PAT/POR resources → patient-scoped appointments, reports and invoices | Patient endpoints use signed-in identity | Cross-user access and browser persistence scenario NOT VERIFIED in this run. |

## Disconnected workflows

ER, IPD, BED, OT, MAT, GOV, PRO, INV, TEL, RUR, MRD and QLT remain local synthetic previews in the current frontend registry. They do not emit backend events, create shared records or alter dependent workspace data. Insurance now reads canonical claim and pre-authorization records but has no write workflow connected yet, so it does not create or synchronize downstream records. RPT now reads the role-scoped aggregate dashboard API and intentionally does not call patient drilldown. MOR remains in the functional-module inventory and backend, but is hidden from authenticated frontend navigation under the backend-only scope decision. An existing backend app is not sufficient to classify a UI workflow as connected.

## Policy-gated boundaries

Blood component reservation/issue requires approved screening, quarantine, compatibility, identity-check and release policies. Payer and government-scheme claims depend on insurer/scheme agreements, mapping and response contracts. Payment posting and account mapping require finance-owner approval. These dependencies remain in `docs/pending-policy-register.md`; no workflow is enabled by invented policy.

No workflow in this table is marked FULLY INTEGRATED until a frontend action, persisted record, audit/event and authorized dependent-workspace read are verified together. The complete backend suite and the requested current focused ICU / clinical-handoff reruns were not executed because the only existing application database is protected from destructive test use and the task forbids creating an additional test database.
