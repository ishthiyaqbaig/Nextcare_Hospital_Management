# NextCare Cross-Module Integration & Contract Register (`contracts/events/integration_register.md`)

> **Governance (`Task 03E-R`):** Authoritative cross-module contract registry governing **Developer A (`ERP & Shared Backend`)** and **Developer B (`Clinical HMS & Shared Frontend`)**.
> **Non-Negotiable Rule:** Zero direct cross-domain ORM writes or private model imports ([01_architecture_and_db.md](../../docs/specifications/01_architecture_and_db.md) §4.1). All cross-domain state transitions traverse versioned service interfaces or transactional `IntegrationOutbox` → `IntegrationInbox` contracts.

---

## 1. Implementation Status Legend & Reliability Guarantees

- **Implemented Foundation (`IMPL-BASE`):** Infrastructure primitives already present in `backend/` (`IntegrationOutbox`, `IntegrationInbox`, `AuditEvent`, `iam.User`, `NextCareSessionAuthentication`, `ServiceCatalog`, `Tariff`, `DocumentNumberSequence`, `realtime.envelope.v1` JSON schema, `billing.charge_requested.v1` JSON schema).
- **Planned Contract (`PLAN-PHASE-N`):** Domain producer/consumer handlers and module endpoints scheduled for Phases 1–8 of [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md). Zero `PLAN-PHASE-N` domain interfaces are claimed as implemented yet.

| Standard | Contract Rule |
|---|---|
| **Outbox Delivery** | Producer writes domain row + `IntegrationOutbox` record inside the same `transaction.atomic()` block. Post-commit dispatch publishes to Celery / in-process consumer (`on_commit`). |
| **Idempotency (`SCH-01` Prerequisite Gate)** | Every state-mutating event/service call carries a deterministic `idempotency_key`. **Blocking Phase 1 Prerequisite (`SCH-01`):** `IntegrationInbox` currently enforces `(consumer_name, event_id)` only and MUST add nullable `idempotency_key` + partial unique `(consumer_name, idempotency_key)` (`~Q(status='rejected')`) BEFORE Phase 1 `FR-BIL` ingestion begins (`01_architecture_and_db.md` §16.D), alongside business-level uniqueness on billing's own charge table inside the same `transaction.atomic()`. |
| **Retries & DLQ** | Transient consumer errors retry with exponential backoff (up to 5 attempts in Celery); permanent validation/policy errors move to `dead_letter` status + immutable `AuditEvent` alert without corrupting financial or clinical state. |
| **Auth & Scope** | Internal application-service calls still validate `actor_id`, role/department permissions, and patient/tenant scope from `FR-IAM`. No anonymous internal bypass of clinical safety gates. |
| **Zero-PHI Broadcasts** | External/public queues and Redis/Channels `realtime.envelope.v1` broadcasts carry event IDs, resource IDs, statuses, and counters only — never clinical notes, diagnoses, or patient names on public displays. |

---

## 2. Individually Traceable Cross-Module Integration Contracts (`INT-01` – `INT-15`)

### `INT-01`: `FR-PAT` (Developer B) → `FR-BIL` (Developer A) — Patient Registration & Demographics Context
- **Contract Status:** `PLAN-PHASE-1` *(uses `IMPL-BASE` `IntegrationOutbox`/`IntegrationInbox` & `billing.charge_requested.v1`)*
- **Producer / Consumer:** `FR-PAT` (`patients`) → `FR-BIL` (`billing`)
- **Contract Type & Version:** Read-only Application Service Contract `patients.profile.v1` + Outbox `patient.registered_or_merged.v1` + optional `billing.charge_requested.v1`
- **Payload Fields:** `patient_id` (UUID), `uhid`, `full_name`, `identity_status` (`permanent` | `temporary_emergency` | `merged`), `merged_into_patient_id` (nullable UUID), `optional_billing_charge_flag` (configurable card fee via `service_catalog_id`), `idempotency_key: pat-reg-{patient_id}`
- **Validation Rules:** Patient UUID must exist; `mobile` and `email` remain optional; registration card charge emitted only if hospital tariff policy `[POL]` configures a chargeable registration fee.
- **Permission & Scope:** `R-05` Reception / `R-10` Billing scoped read; billing cannot mutate clinical demographics.
- **Transaction Boundary:** `FR-PAT` commits patient + UHID atomically, then emits optional card charge via `IntegrationOutbox`. Merge events notify `FR-BIL` asynchronously so ledger display resolves aliases without rewriting immutable posted invoices.
- **Error Handling / Retry / Idempotency:** Invalid `patient_id` raises `404`/`422`; replay deduplicated by `pat-reg-{patient_id}`; merge notifications retried idempotently via `IntegrationInbox`.
- **Acceptance Evidence:** `TC-001`, `TC-003`, `TC-040` (registration with no phone/email succeeds; UHID propagated; merge leaves historical invoices auditable).

### `INT-02`: `FR-OPD` (Developer B) → `FR-BIL` (Developer A) — Outpatient Consultation Charge
- **Contract Status:** `PLAN-PHASE-2` *(contract defined alongside Phase 1 `FR-BIL` intake; OPD producer built in Phase 2)*
- **Producer / Consumer:** `FR-OPD` (`clinical`) → `FR-BIL` (`billing`)
- **Contract Type & Version:** Outbox Event `billing.charge_requested.v1` (`contracts/events/billing.charge_requested.v1.schema.json`)
- **Payload Fields:** `event_id`, `idempotency_key: opd-enc-{encounter_id}`, `source_module: "FR-OPD"`, `source_record_id` (`encounter_id`), `patient_id`, `encounter_id`, `service_catalog_id`, `quantity: 1`, `currency: "INR"`, `ordered_by_id`, `occurred_at`
- **Validation Rules:** Valid active `service_catalog_id` (`FR-ADM`), non-cancelled encounter, `quantity > 0`.
- **Permission & Scope:** Initiated on authorized `R-03`/`R-05` consultation check-in/completion; `FR-BIL` validates tariff (`NUMERIC(14,2)`) under `FR-ADM`.
- **Transaction Boundary:** `FR-OPD` commits encounter state + outbox row atomically; `FR-BIL` creates/appends unfinalized charge item in separate transaction via `IntegrationInbox`.
- **Error Handling / Retry / Idempotency:** Missing tariff routes event to `dead_letter` (never fails clinical save); replay with `opd-enc-{encounter_id}` returns existing charge item.
- **Acceptance Evidence:** `TC-006`, `TC-017` (one OPD visit posts exactly one charge line at active effective tariff).

### `INT-03A`: `FR-LAB` (Developer B) → `FR-BIL` (Developer A) — Laboratory Investigation Charge
- **Contract Status:** `PLAN-PHASE-3`
- **Producer / Consumer:** `FR-LAB` (`laboratory`) → `FR-BIL` (`billing`)
- **Contract Type & Version:** Outbox Event `billing.charge_requested.v1` (`idempotency_key: lab-order-{item_id}`)
- **Payload Fields:** `source_module: "FR-LAB"`, `lab_order_item_id`, `patient_id`, `encounter_id`, `admission_id` (nullable), `service_catalog_id`, `priority` (`routine`|`stat`), `quantity: 1`, `currency: "INR"`
- **Validation Rules / Permission / Transaction:** ER `STAT` orders never fail pre-payment (`BRL-013`). Commits on configured lab collection/verification milestone; amendments/reprints never double-bill. Cancellation before processing triggers idempotent credit reversal event (`lab-cancel-{item_id}`).
- **Acceptance Evidence:** `TC-008`, `TC-017`, ER `STAT` zero-payment-gate negative test.

### `INT-03B`: `FR-RAD` (Developer B) → `FR-BIL` (Developer A) — Radiology Imaging Charge (Spec 07)
- **Contract Status:** `PLAN-PHASE-3` *(reconciled in [07_diagnostic_imaging_and_radiology.md](../../docs/specifications/07_diagnostic_imaging_and_radiology.md) §7.2)*
- **Producer / Consumer:** `FR-RAD` (`radiology`) → `FR-BIL` (`billing`)
- **Contract Type & Version:** Outbox Event `billing.charge_requested.v1` (`idempotency_key: rad-order-{radiology_order_id}`)
- **Payload Fields:** `source_module: "FR-RAD"`, `radiology_order_id`, `patient_id`, `encounter_id`, `admission_id` (nullable), `service_catalog_id`, `priority` (`routine`|`stat`), `quantity: 1`, `currency: "INR"`
- **Validation Rules / Permission / Transaction:** Configurable trigger (`on_performed` vs `on_approved`); ER `STAT` bypasses advance payment; radiologist amendments or PDF reprints never create duplicate billing lines.
- **Acceptance Evidence:** `TC-RAD-009` (single charge posted per billable order; retries & report amendments deduplicated).

### `INT-04A`: `FR-PHM` (Developer B) → `FR-INV` (Developer A) — Synchronous FEFO Stock Deduction
- **Contract Status:** `PLAN-PHASE-3`
- **Producer / Consumer:** `FR-PHM` (`pharmacy`) → `FR-INV` (`inventory`)
- **Contract Type & Version:** Sync Service Contract `inventory.stock_reserve_deduct.v1` (`Idempotency-Key: phm-stock-{dispense_id}-{line_id}`)
- **Payload Fields:** `store_id`, `medicine_id`/`item_id`, `batch_id`, `quantity` (`NUMERIC(12,3)`), `reason: "dispense"`, `dispense_id`, `patient_id`
- **Validation Rules / Permission / Transaction:** Rejects expired batch (`expires_on < today`), quarantined/recalled batch (`quarantine_status != 'clear'`), or insufficient `quantity_available` (`CTL-12`, `CTL-13`); enforces FEFO inside a single ACID `transaction.atomic()` (`select_for_update()` on `stock_batches`). `R-06` pharmacist scoped to assigned store; cannot edit `FR-INV` valuation/cost masters.
- **Error Handling / Idempotency:** `409 INSUFFICIENT_STOCK` / `422 EXPIRED_BATCH` rolls back dispense immediately; replay rejected/deduplicated via `Idempotency-Key`.
- **Acceptance Evidence:** `TC-009`, `TC-014`–`TC-016` (concurrent dispense never drives stock negative; expired/quarantined batch returns `422`/`409`).

### `INT-04B`: `FR-PHM` (Developer B) → `FR-BIL` (Developer A) — Pharmacy Dispensing Billing & Return Credit
- **Contract Status:** `PLAN-PHASE-3`
- **Producer / Consumer:** `FR-PHM` (`pharmacy`) → `FR-BIL` (`billing`)
- **Contract Type & Version:** Outbox Event `billing.charge_requested.v1` (`phm-disp-{dispense_id}-line-{item_id}`) & `billing.credit_requested.v1` (`phm-ret-{return_id}`)
- **Payload Fields:** `dispense_id`, `patient_id`, `encounter_id`/`admission_id`, `medicine_id`, `unit_mrp`, `quantity`, `currency: "INR"`, `idempotency_key`
- **Validation Rules / Transaction / Retry:** Emitted post-commit after `INT-04A` succeeds; `FR-BIL` posts invoice items idempotently via `IntegrationInbox` with 5-attempt Celery backoff + DLQ on invalid tariff.
- **Acceptance Evidence:** `TC-009`, `TC-017` (dispense posts itemized pharmacy charge once; return issues matching credit note).

### `INT-05A`: `FR-IPD` (Developer B) → `FR-BIL` (Developer A) — Inpatient Daily Bed & Procedure Charges
- **Contract Status:** `PLAN-PHASE-4`
- **Producer / Consumer:** `FR-IPD` (`inpatient`) → `FR-BIL` (`billing`)
- **Contract Type & Version:** Outbox Event `billing.charge_requested.v1` (`ipd-bed-{allocation_id}-{charge_date}` / `ipd-proc-{id}`)
- **Validation Rules / Permission / Transaction:** Daily bed accrual Celery task + admission/procedure events emit post-commit charges; clinical discharge (`FR-IPD`) stays decoupled from settlement delays. Scheduled task retries deduplicate per `(allocation_id, charge_date)`.
- **Acceptance Evidence:** `TC-010`–`TC-012`, `TC-017` (multi-day bed accrual without double billing).

### `INT-05B`: `FR-IPD` (Developer B) → `FR-INS` (Developer A) — Inpatient Pre-Auth & Cashless Claim Context
- **Contract Status:** `PLAN-PHASE-4`
- **Producer / Consumer:** `FR-IPD` (`inpatient`) ↔ `FR-INS` (`insurance`)
- **Contract Type & Version:** Outbox `insurance.admission_status_changed.v1` + Read Contract `insurance.preauth_summary.v1`
- **Validation Rules / Permission / Transaction:** Admission/discharge notifications feed payer pre-authorization status (`R-10`/`R-11` scoped); read-only badge surfaced to `FR-IPD` without letting insurer delays halt urgent clinical care.
- **Acceptance Evidence:** `TC-021` (pre-auth & settlement totals reconcile to `FR-BIL` invoice).

### `INT-06`: `FR-BED` (Developer B) ↔ `FR-HSK` (Developer A) — Discharge Bed-Cleaning Gate & Clearance
- **Contract Status:** `PLAN-PHASE-4` (contract) / `PLAN-PHASE-5` (full HSK UI)
- **Producer / Consumer:** Bidirectional: `FR-BED` (`inpatient`) → `FR-HSK` (`facilities`) → `FR-BED` (`inpatient`)
- **Contract Type & Version:** Outbox `bed.cleaning_requested.v1` & Inbound Service `bed.cleaning_completed.v1` (`hsk-bed-{bed_id}-{cleaning_task_id}`)
- **Validation Rules / Permission / Transaction:** Vacated bed enters `cleaning_pending` (never immediately `available`). Only authorized `FR-HSK` clearance transitions `cleaning_pending -> available` under `select_for_update()` (`CTL-14`); attempting to allocate an uncleaned bed returns `409 BED_NOT_CLEAN`.
- **Acceptance Evidence:** `TC-011` + concurrent bed-allocation rejection test before cleaning clearance.

### `INT-07`: `FR-NUR` / `FR-EMR` (Developer B) → `FR-DIE` (Developer A) — Therapeutic Diet & Food Allergy/NPO Safety
- **Contract Status:** `PLAN-PHASE-4` (contract) / `PLAN-PHASE-5` (full DIE UI)
- **Producer / Consumer:** `FR-NUR` (`nursing`) / `FR-EMR` (`clinical`) → `FR-DIE` (`facilities`)
- **Contract Type & Version:** Outbox `dietary.order_or_allergy_updated.v1` + Read Contract `clinical.patient_allergies.v1`
- **Validation Rules / Permission / Transaction:** Diet order includes live `patient_allergies` & `npo_flag` (`CTL-15`). Updating an allergy or `npo_flag=True` immediately holds active kitchen meal trays; `FR-DIE` views allergies & diet category only (never full clinical progress notes).
- **Acceptance Evidence:** Kitchen board displays severe food allergy badge and blocks meal distribution when `npo_flag=True`.

### `INT-08`: `FR-OT` (Developer B) ↔ `FR-CSSD` (Developer A) — Sterile Instrument Set Traceability & Recall
- **Contract Status:** `PLAN-PHASE-4` (contract) / `PLAN-PHASE-5` (full OT/CSSD)
- **Producer / Consumer:** `FR-CSSD` (`facilities`) ↔ `FR-OT` (`ot`)
- **Contract Type & Version:** Sync Service `cssd.sterile_batch_issue.v1` + Outbox Alert `cssd.batch_recalled.v1`
- **Validation Rules / Permission / Transaction:** Failed, expired, or recalled CSSD cycle **cannot** pass OT checklist verification (`422 STERILE_BATCH_INVALID`); recall triggers immediate `AuditEvent` + OT notification (`TC-024`).
- **Acceptance Evidence:** `TC-024` (failed/recalled batch blocked on OT checklist).

### `INT-09`: `FR-AMB` (Developer A) → `FR-ER` (Developer B) & `FR-BIL` (Developer A) — Ambulance Handoff & Trip Billing
- **Contract Status:** `PLAN-PHASE-4` (contract) / `PLAN-PHASE-7` (full AMB)
- **Producer / Consumer:** `FR-AMB` (`ambulance`) → `FR-ER` (`emergency`) & `FR-BIL` (`billing`)
- **Contract Type & Version:** Outbox `emergency.ambulance_incoming.v1` + `billing.charge_requested.v1` (`amb-trip-{trip_id}`)
- **Validation Rules / Permission / Transaction:** Never blocks dispatch on patient UHID or advance payment; ER links `temporary_er_ref` upon arrival; trip completion emits single idempotent charge to `FR-BIL`.
- **Acceptance Evidence:** Urgent ambulance dispatch succeeds unblocked; completed trip bills once.

### `INT-10A`: `FR-APT` (Developer B) → `FR-COM` (Developer A) — Appointment Confirmation, Reschedule & Cancellation Reminders
- **Contract Status:** `PLAN-PHASE-2` (in-app outbox hook) / `PLAN-PHASE-8` (full `FR-COM` BSP)
- **Producer / Consumer:** `FR-APT` (`appointments`) → `FR-COM` (`communications`)
- **Contract Type & Version:** Outbox Event `communications.notification_requested.v1` (`idempotency_key: apt-notif-{appointment_id}-{event_type}-{version}`)
- **Payload Fields:** `template_code` (`apt_confirmed`|`apt_rescheduled`|`apt_cancelled`|`apt_reminder`), `recipient_user_id` or `patient_id`, `preferred_channel` (`in_app`|`sms`|`whatsapp`|`email` `[COND]`), `language` (`en`|`te`), `safe_variables` (date/time/dept/token — zero sensitive diagnosis)
- **Validation Rules / Failure / Idempotency:** Consent opt-in validated; external provider errors retry in Celery with backoff without rolling back appointment booking/cancellation.
- **Acceptance Evidence:** Confirmation/reschedule enqueues notification delivery log cleanly without blocking `POST /api/v1/appointments/`.

### `INT-10B`: `FR-LAB` / `FR-RAD` / `FR-OPD` (Developer B) → `FR-COM` (Developer A) — Diagnostic Report Release & Clinical Alerts
- **Contract Status:** `PLAN-PHASE-3` (hook) / `PLAN-PHASE-8` (full `FR-COM`)
- **Producer / Consumer:** `FR-LAB` / `FR-RAD` / `FR-OPD` → `FR-COM`
- **Contract Type & Version:** Outbox Event `communications.notification_requested.v1` (`idempotency_key: diag-rel-{module}-{report_id}-v{version}`)
- **Validation Rules / Scope:** Enforces zero sensitive narrative in external SMS/WA notifications (notifies patient that released report is ready inside `FR-POR` only AFTER `released_at IS NOT NULL`); draft results **never** notify patients.
- **Acceptance Evidence:** Draft report saves trigger zero patient alerts; approved release logs delivery without PHI narrative leakage.

### `INT-10C`: `FR-BIL` / `FR-PAY` (Developer A) → `FR-COM` (Developer A) — Invoice & Receipt Notifications
- **Contract Status:** `PLAN-PHASE-2` (hook) / `PLAN-PHASE-8` (full `FR-COM`)
- **Producer / Consumer:** `FR-BIL` / `FR-PAY` → `FR-COM` (`communications.notification_requested.v1`, `idempotency_key: pay-notif-{payment_id}`)
- **Validation Rules / Idempotency:** Emits receipt/balance notifications only after payment/invoice finalization commits; replay deduplicated cleanly.

### `INT-11A`: Clinical Modules (Developer B) → `FR-RPT` (Developer A) — Read-Only Clinical & Operational KPI Aggregates
- **Contract Status:** `PLAN-PHASE-8`
- **Producer / Consumer:** `FR-PAT, FR-APT, FR-QUE, FR-OPD, FR-ER, FR-IPD, FR-LAB, FR-RAD, FR-PHM, FR-OT, FR-BBK, FR-MAT, FR-MRD` (B) → `FR-RPT` (`executive_reporting`, A)
- **Contract Type & Version:** Read-Only Reporting Service Contract `reporting.clinical_aggregates.v1`
- **Validation Rules / Permission / Transaction:** Strict read-only queries/materialized aggregates (`FR-RPT` never mutates clinical rows); patient-identifiable drill-down requires `FR-IAM` report permission + immutable `AuditEvent`; Celery async export jobs timeout cleanly without blocking clinical endpoints.
- **Acceptance Evidence:** `TC-032` (KPIs reconcile 1:1 with authoritative clinical tables; unauthorized export returns `403`).

### `INT-11B`: Clinical Modules (Developer B) → `FR-QLT` (Developer A) — Clinical Incident, Infection & Safety Events
- **Contract Status:** `PLAN-PHASE-8`
- **Producer / Consumer:** Clinical domains (B) → `FR-QLT` (`quality`, A)
- **Contract Type & Version:** Outbox Event `quality.clinical_event_flagged.v1` (`idempotency_key: qlt-flag-{source_module}-{source_id}`)
- **Validation Rules / Permission:** Privacy-scoped incident & CAPA intake (`R-01`/Quality officer); clinical staff cannot delete or tamper with filed incident investigations.
- **Acceptance Evidence:** Incident flag creates CAPA workflow auditably with role-scoped access control.

### `INT-12`: `FR-IPD` / `FR-ER` / `FR-MRD` (Developer B) → `FR-MOR` (Developer A) — Deceased Patient Custody & Mortuary Release
- **Contract Status:** `PLAN-PHASE-7`
- **Producer / Consumer:** `FR-IPD` / `FR-ER` + `FR-MRD` → `FR-MOR` (`mortuary`)
- **Contract Type & Version:** Outbox `mortuary.case_initiated.v1` + Sync Check `mrd.legal_clearance.v1` (`idempotency_key: mor-init-{encounter_or_admission_id}`)
- **Validation Rules / Permission:** Requires verified clinical pronouncement actor (`R-03`), `mlc_flag`, mandatory recipient ID verification, and `FR-MRD` legal clearance before release (`409`/`403` on missing clearance).
- **Acceptance Evidence:** Release denied without recipient verification & MLC/MRD clearance; `AuditEvent` recorded.

### `INT-13`: `FR-IAM` / `FR-ADM` / `FR-SYS` (Developer A) → All 41 Domain Modules (Developer A & Developer B)
- **Contract Status:** **Partially `IMPL-BASE`** (`iam.User`, `NextCareSessionAuthentication`, `WorkspaceGrant`, `AuditEvent`, `HospitalProfile`, `Department`, `ServiceCatalog`, `Tariff`, `DocumentNumberSequence`, `IntegrationOutbox`, `IntegrationInbox` implemented & tested) + **`PLAN-PHASE-0/1/7/8`** (Admin CRUD APIs, MFA, Break-Glass, Backup APIs)
- **Producer / Consumer:** Shared Core (`A`) → All `A` & `B` modules
- **Contract Type & Version:** Sync Kernel (`@require_portal_permission`, `next_sequence()`, `AuditEvent.record()`, active tariff lookup) + Outbox infra
- **Validation Rules / Transaction:** Every endpoint enforces centralized server-side auth, role/dept/workspace/patient scope (`401`/`403`/`404`); `FR-HR` (`A`) creates onboarding requests only (never bypasses `FR-IAM` approval); `AuditEvent` blocks `update()`/`delete()` (`PermissionError`).
- **Acceptance Evidence:** `test_security_integration.py` (`10 passed`), `TC-026`–`TC-040`.

### `INT-14A`: `FR-BIL` / `FR-PAY` / `FR-INS` / `FR-GOV` (Developer A) → `FR-FIN` (Developer A) — Revenue Cycle GL Posting
- **Contract Status:** `PLAN-PHASE-4`
- **Producer / Consumer:** Revenue modules (`A`) → `FR-FIN` (`finance`, A)
- **Contract Type & Version:** Outbox `finance.journal_requested.v1` (`fin-rev-{source_module}-{source_id}`)
- **Validation Rules / Transaction:** Balanced double-entry (`SUM(debit) == SUM(credit)`), immutable posted journals (reversals only), closed financial periods reject writes (`CTL-19`).
- **Acceptance Evidence:** `TC-023` (unbalanced or closed-period posting returns `400`/`409`).

### `INT-14B`: `FR-PRO` (Developer A) → `FR-INV` (Developer A) & `FR-FIN` (Developer A) — Procurement GRN Stock Receipt & 3-Way AP Posting
- **Contract Status:** `PLAN-PHASE-3` (`PRO -> INV`) & `PLAN-PHASE-4` (`PRO -> FIN`)
- **Producer / Consumer:** `FR-PRO` (`procurement`) → `FR-INV` (`inventory`) & `FR-FIN` (`finance`)
- **Contract Type & Version:** Sync/Atomic Service `inventory.grn_receipt_post.v1` (`pro-grn-{grn_id}`) + Outbox `finance.journal_requested.v1` (`pro-ap-{supplier_invoice_id}`)
- **Payload Fields:** `po_id`, `grn_id`, `qc_status` (`passed`|`quarantined`), `store_id`, `items[]` (`batch_number`, `expires_on`, `qty`, `purchase_rate`), `supplier_invoice_id`, `matched_amount`
- **Validation Rules / Permission / Transaction:** PO approval thresholds enforced (`R-13`/dept approver); QC gate blocks non-passed GRN stock from entering saleable `stock_batches`; `FR-FIN` AP journal posts only after 3-way match (`PO == GRN == Supplier Invoice` within configured `[POL]` tolerance). Idempotency prevents duplicate stock receipts or duplicate AP vouchers.
- **Acceptance Evidence:** QC hold prevents pharmacy/clinical issue; duplicate GRN confirmation returns `409`; AP ledger matches `SUM(dr) == SUM(cr)`.

### `INT-14C`: `FR-PRL` (Developer A) → `FR-FIN` (Developer A) — Payroll Expense & Liability Posting
- **Contract Status:** `PLAN-PHASE-6`
- **Producer / Consumer:** `FR-PRL` (`payroll`, A) → `FR-FIN` (`finance`, A)
- **Contract Type & Version:** Outbox `finance.journal_requested.v1` (`fin-prl-{payroll_run_id}`)
- **Validation Rules:** Emits only after `payroll_run` is approved (`R-11`/`R-02`) and locked; salary breakdown remains privacy-isolated from non-authorized staff (`TC-025`).

### `INT-15`: `FR-OPD` / `FR-ER` / `FR-IPD` → `FR-LAB` / `FR-RAD` / `FR-RX` → `FR-EMR` / `FR-POR` (Developer B) — Clinical Order, Longitudinal EMR & Patient Portal Release Gate
- **Contract Status:** `PLAN-PHASE-2`..`7`
- **Producer / Consumer:** Clinical Care & Diagnostics (`B`) → `FR-EMR` / `FR-POR` (`B`)
- **Validation Rules / Permission:** Orders bind consistently to `patient_id` + `encounter_id`/`admission_id`; `FR-POR` strictly filters `patient_id == request.user.patient_profile.id` and `report_status IN ('final', 'amended') AND released_at IS NOT NULL` (`TC-027`, `TC-RAD-006`).

---

## 3. Complete `FR-PAT` Patient Identity Dependency Matrix *(All Consumers Traceable)*

Every module referencing patient identity uses the immutable canonical `patient_id` (UUID) owned by **`FR-PAT` (Developer B)** and enforces these cross-module identity guarantees:

| Consumer Module | Owner | Phase | Patient Identity Interface & Contract Rule | Error / Edge Handling |
|---|---|---|---|---|
| `FR-APT` | `B` | `1` | FK / UUID validation against active non-merged `patients`; links public web requests (`FR-WEB`) post-triage | Merged alias redirects read to canonical `patient_id` |
| `FR-QUE` | `B` | `1` | Token references `patient_id` internally while public display projects **zero PHI** | Public WS/REST masks name/phone/diagnosis |
| `FR-OPD` / `FR-EMR` / `FR-RX` | `B` | `2` | Longitudinal record keyed strictly by canonical `patient_id`; duplicate merge consolidates history auditable only by authorized roles (`no silent auto-merge`) | Unmerged candidates remain surfaced to `R-05`/`R-03` |
| `FR-LAB` / `FR-RAD` / `FR-PHM` | `B` | `3` | Orders/dispensing snapshot demographics/allergies safely; attachment downloads verify `patient_id` authorization (`TC-RAD-005`) | Cross-patient UUID access returns `403`/`404` |
| `FR-ER` | `B` | `4` | Supports `temporary_emergency` patient identity without registration/payment block (`BRL-013`), reconciled later via controlled `reconcile-patient` flow | Temporary UHID merges cleanly into permanent record |
| `FR-IPD` / `FR-BED` / `FR-NUR` / `FR-ICU` / `FR-OT` / `FR-BBK` | `B` | `4–5` | Active inpatient admission, bed lock, MAR, surgical checklist, and transfusion compatibility all assert exact `patient_id` match | Mismatched `patient_id` returns `409`/`422` (`CTL-11`) |
| `FR-MAT` | `B` | `5` | Atomic newborn `FR-PAT` UHID generation linked cleanly to `mother_patient_id` | Duplicate newborn creation prevented idempotently |
| `FR-RUR` / `FR-MRD` / `FR-POR` / `FR-TEL` / `FR-WEB` | `B` | `6–7` | Assisted registration (`FR-PAT` zero phone/email req); MRD legal index; `FR-POR` hard `patient_id == self` scope (`TC-027`) | Cross-patient portal requests return `403`/`404` |
| `FR-BIL` / `FR-PAY` / `FR-INS` / `FR-GOV` | `A` | `1–4` | Consumes `INT-01` `patients.profile.v1` + `patient.registered_or_merged.v1` read-only via UUID; billing never alters clinical demographics | Merge keeps posted immutable invoices auditable via alias |
| `FR-DIE` / `FR-AMB` / `FR-MOR` / `FR-COM` / `FR-QLT` / `FR-RPT` | `A` | `5–8` | Read-only scoped `patient_id` references (`DIE` allergy check `INT-07`; `AMB` post-ER link `INT-09`; `MOR` pronouncement/ID `INT-12`; `COM` consent filter `INT-10`; `RPT` aggregate masking `INT-11A`) | Zero raw PHI broadcast to external channels or unauthorized dashboards |
