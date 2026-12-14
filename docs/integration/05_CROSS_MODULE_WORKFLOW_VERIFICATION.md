# Cross-module workflow verification

## Existing connected boundaries

The frontend integration register identifies these API-backed chains:

| Workflow | Source → destination | Current implementation | Verification status |
|---|---|---|---|
| Outpatient | APT booking/check-in → QUE → OPD → EMR → RX → PHM queue | Canonical appointments, queue, encounter and prescription APIs; EMR is encounter-scoped; pharmacy queue reads prescription API | API/domain tests exist; complete multi-role browser and downstream DB reconciliation NOT VERIFIED. PHM dispensing UI is incomplete. |
| Diagnostics | OPD/EMR order → LAB or RAD → report review/release | Domain endpoints and encounter linkage exist | Backend domain coverage exists; browser handoff and cross-dashboard refresh NOT VERIFIED. |
| Inpatient bed turnover | IPD discharge → housekeeping bed-cleaning request | Discharge emits a validated cleaning request through the event/outbox boundary | `apps.integration.test_clinical_handoffs.test_ipd_discharge_emits_valid_bed_cleaning_request` passed on focused rerun; browser/dependent-workspace refresh remains NOT VERIFIED. |
| ICU admission | IPD/ER source → ICU admission and bed occupancy constraint | ICU admission uses the shared bed occupancy constraints and clinical source references | `apps.icu.test_icu_admission_from_ipd_and_er_bed_occupancy_and_constraints` passed on focused rerun; browser-level synchronization remains NOT VERIFIED. |
| Billing | Clinical charges → BIL invoice → PAY collection/refund → FIN | Billing/payment APIs; finance UI has partial collection/refund scope | Full accounting/ledger/settlement parity NOT VERIFIED; required mappings/approvals remain. |
| Workforce | HR employee → ATT → PRL | API-backed workspaces and domain apps | End-to-end role switching and persisted dashboard synchronization NOT VERIFIED. |
| Facilities | AST / HSK / DIE / CSSD; AMB under Facilities grant | Existing API-backed screens; AMB follows backend grant requirement | Each complete operational chain NOT VERIFIED; HSK laundry parity is incomplete. |
| Patient | Authenticated PAT/POR resources → patient-scoped appointments, reports and invoices | Patient endpoints use signed-in identity | Cross-user access and browser persistence scenario NOT VERIFIED in this run. |

## Disconnected workflows

ER, IPD, BED, ICU, OT, MAT, INS, GOV, PRO, INV, MOR, TEL, RUR, MRD, QLT and RPT remain local synthetic previews in the current frontend registry. They do not emit backend events, create shared records or alter dependent workspace data. An existing backend app is not sufficient to classify the UI workflow as connected.

## Policy-gated boundaries

Blood component reservation/issue requires approved screening, quarantine, compatibility, identity-check and release policies. Payer and government-scheme claims depend on insurer/scheme agreements, mapping and response contracts. Payment posting and account mapping require finance-owner approval. These dependencies remain in `docs/pending-policy-register.md`; no workflow is enabled by invented policy.

No workflow in this table is marked FULLY INTEGRATED until a frontend action, persisted record, audit/event and authorized dependent-workspace read are verified together. Focused backend tests verify the two named cross-domain boundaries only.
