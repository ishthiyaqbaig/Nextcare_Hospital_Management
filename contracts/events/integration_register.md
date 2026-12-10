# NextCare Cross-Module Integration & Contract Register (`contracts/events/integration_register.md`)

> **Governance (`Task 03E-R` / `OD-01`–`OD-03`, `OD-05`):** Authoritative cross-module contract registry governing **Developer A (`ERP & Shared Backend`)** and **Developer B (`Clinical HMS & Shared Frontend`)** alongside [hospital_policy_register.md](../../docs/requirements/hospital_policy_register.md) §3.
> **Non-Negotiable Rule:** Zero direct cross-domain ORM writes or private model imports ([01_architecture_and_db.md](../../docs/specifications/01_architecture_and_db.md) §4.1). All cross-domain state transitions traverse versioned service interfaces or transactional `IntegrationOutbox` → `IntegrationInbox` contracts.

---

## 1. Implementation Status Legend & Reliability Guarantees

- **Implemented Foundation (`IMPL-BASE`):** Infrastructure primitives already present in `backend/` (`IntegrationOutbox`, `IntegrationInbox`, `AuditEvent`, `iam.User`, `NextCareSessionAuthentication`, `ServiceCatalog`, `Tariff`, `DocumentNumberSequence`, `realtime.envelope.v1` JSON schema, `billing.charge_requested.v1` JSON schema).
- **Planned Contract (`PLAN-PHASE-N`):** Domain producer/consumer handlers and module endpoints scheduled for Phases 1–8 per [traceability_matrix.md](../../docs/requirements/traceability_matrix.md) and [api_coverage_matrix.md](../openapi/api_coverage_matrix.md). Zero `PLAN-PHASE-N` domain interfaces are claimed as implemented yet.

| Standard | Contract Rule |
|---|---|
| **Outbox Delivery** | Producer writes domain row + `IntegrationOutbox` row inside the **exact same `transaction.atomic()`** block (never create `IntegrationOutbox` only after commit). Post-commit dispatch runs strictly via `transaction.on_commit()` with Celery retry sweep fallback. |
| **Idempotency (`SCH-01` Prerequisite Gate)** | Every state-mutating event/service call carries a deterministic semantic `idempotency_key`. **Blocking Phase 1 Prerequisite (`SCH-01`):** `IntegrationInbox` currently enforces `(consumer_name, event_id)` only and MUST add nullable `idempotency_key` (blank `"" -> None`), `payload_sha256`, `replayed_from_inbox_id`, durable outer-scope `attempt_count`/`last_attempt_at`, and partial unique `(consumer_name, idempotency_key)` (`idempotency_key__isnull=False & ~Q(status='rejected')`) BEFORE Phase 1 `FR-BIL` ingestion begins (`01_architecture_and_db.md` §16.E), alongside `uq_billing_active_source_charge` inside billing's `transaction.atomic()`. Reusing an active `idempotency_key` with a **conflicting `payload_sha256`** returns `409 IDEMPOTENCY_PAYLOAD_CONFLICT` / permanent `rejected` escalation (never silently overwrites). |
| **Retries, Rollback & Replay Lineage (`RC-05`)** | Billing transaction errors roll back inside an inner `transaction.atomic()` savepoint (`0` partial charges), while an outer handler durably persists `attempt_count` / `last_error` on the inbox row or DLQ (`SQLSTATE 40001`/`40P01` cleanly retried up to `3x` with jitter before recording failure). Authorized `R-10`/`R-01` replay creates a new `IntegrationInbox` row with a **distinct newly minted `event_id` (`uuid4()`)** and `replayed_from_inbox_id -> original.id` without violating `(consumer_name, event_id)`, locks original under `select_for_update()` to block concurrent double-replay, and leaves historical `rejected` rows intact. Post-posting corrections use explicit `CreditNote` + authorized re-issue (`charge_key` versioned), never silent overwrite. |
| **Auth & Scope** | Internal application-service calls validate `actor_id`, role/department permissions, and patient/tenant scope from `FR-IAM`. Cross-dev `X` boundaries require live `G6` execution — **an approved contract or mocked producer alone NEVER counts as `G6` integration acceptance** (e.g., `INV->PHM`, `HSK->BED`, `DIE<-NUR`, `CSSD->OT`, `document_files->LAB/RAD`, `FIN`, `AMB->ER`, `COM/QLT/RPT`). |
| **Zero-PHI Broadcasts (`RV-04` / `G2-F06` / `DEF-CONTRACT-03`)** | Redis/Channels `realtime.envelope.v1` broadcasts verify active `UserSession`, active `WorkspaceGrant`, department/resource room scope (rejecting cross-department leaks and closing sockets on mid-session revocation/grant expiry — **departmental events gated until `WorkspaceNotificationConsumer` upgrade lands in `P01-A-CP01`/`P01-B-CP05`**), enforce server-generated `display_token` (`QueueSequence`) and server-side allow-listed configured `counter_label` within department/workspace scope (rejecting unknown/cross-dept/patient-derived strings with `400` and zero echo — never treating regex/`maxLength` alone as proof of zero PHI), act solely as **scoped invalidation notifications**, and trigger authoritative REST refetch on reconnect (anonymous kiosk pending `[POL-08]`). |

---

## 2. Individually Traceable Cross-Module Integration Contracts (`INT-01` – `INT-15`)

### `INT-01`: `FR-PAT` (Developer B) → `FR-BIL` (Developer A) — Patient Registration & Demographics Context
- **Contract Status:** `PLAN-PHASE-1` *(uses `IMPL-BASE` `IntegrationOutbox`/`IntegrationInbox` + [billing.charge_requested.v1.schema.json](billing.charge_requested.v1.schema.json))*
- **Producer / Consumer:** `FR-PAT` (`patients`) → `FR-BIL` (`billing`)
- **Contract Type & Version:** Read-only Application Service Contract `patients.profile.v1` + Outbox `patient.registered_or_merged.v1` + optional `billing.charge_requested.v1` *(emitted ONLY when `SystemConfiguration("billing.registration_fee_enabled")` is `true`)*
- **Payload Fields (`billing.charge_requested.v1` exact schema):** `event_id`, `source_module: "FR-PAT"`, `source_record_id` (`patient_id`), `charge_key: "reg-card"` *(mandatory canonical `strip().lower()` `1..80` chars matching `^[a-z0-9][a-z0-9._:-]*$` for every Sprint 1+ producer — missing, `null`, empty, or whitespace-only values are rejected)*, `patient_id`, `encounter_id: null`, `admission_id: null`, `service_code` (`REG-OPD-CARD`), `description`, `quantity: "1.000"`, `unit_price: null` *(optional indicative snapshot only — ignored by `FR-BIL`)*, `discount_amount: "0.00"`, `tax_code: null`, `performed_at`, `ordered_by_user_id`, `approved_by_user_id: null`, `idempotency_key: "pat-reg-{patient_id}"`, `correlation_id`.
- **Validation Rules & Four Tariff States (`CR-06`):** Patient UUID must exist; `mobile` and `email` remain optional; **`FR-PAT` registration completes immediately and never blocks or rolls back if billing/tariff/worker is disabled or fails**. `FR-BIL` ignores payload `unit_price` and resolves authoritative active `FR-ADM` `INR` `Tariff`: (`a`) explicit `unit_price == "0.00"` posts cleanly as a free charge (`status="pending"`), (`b`) missing/expired tariff fails closed into `IntegrationInbox(status="rejected", reason_code="TARIFF_NOT_CONFIGURED")` — **never silently defaulted to `0.00`**, (`c`) negative/inactive tariff fails as `INVALID_TARIFF_CONFIG`, and (`d`) `rejected` inbox items appear on `/api/v1/billing/reconciliation/rejected/` until replayed. Default dev flag: `SystemConfiguration("billing.registration_fee_enabled") = {"enabled": false, "service_code": "REG-OPD-CARD"}` (`[POL-02]`).
- **Permission & Scope:** `R-05` Reception / `R-10` Billing scoped read; billing cannot mutate clinical demographics.
- **Transaction Boundary & Business Identity vs Transport Idempotency (`RV-03` / `G2-F05` / `DEF-CONTRACT-01` / `PV-01`–`PV-03`):** `FR-PAT` commits patient + UHID + same-tx `IntegrationOutbox` atomically, dispatching post-commit (producer canonicalizes `charge_key` via `strip().lower()` to `"reg-card"` before publication when `billing.registration_fee_enabled=true`). Transport idempotency (`IntegrationInbox` `(consumer_name, event_id)` + active `(consumer_name, idempotency_key)` + `payload_sha256` + `replayed_from_inbox_id` lineage) stays strictly separated from business charge identity (`uq_billing_active_source_charge (source_module, source_record_id, charge_key) WHERE is_reversed = FALSE`). Consumer validation enforces canonical lowercase `charge_key` (`1..80`, `^[a-z0-9][a-z0-9._:-]*$`) and **rejects noncanonical new Sprint 1 events** (`INVALID_CHARGE_KEY` / `400 VALIDATION_ERROR`) — missing, `null`, empty, whitespace-only, leading/trailing spaces, uppercase, `>80`, or disallowed chars — rather than silently repairing them. Unconditional missing-key normalization to `"primary"` and unconditional DB `DEFAULT 'primary'` are **prohibited** (`billing_charge_requests`: `charge_key VARCHAR(80) NOT NULL CHECK (btrim(charge_key) <> '' AND charge_key ~ '^[a-z0-9][a-z0-9._:-]*$')`). Zero legacy runtime producers exist before Phase 1, so legacy compatibility remains **inactive** (future legacy normalization is allowed ONLY through an explicitly recognized legacy producer path — missing `charge_key` alone NEVER establishes legacy status). Because [billing.charge_requested.v1.schema.json](billing.charge_requested.v1.schema.json) makes `charge_key` required & non-null and makes `unit_price` optional, it is rolled out in coordination with Sprint 1 producers/consumers and is **not** backward-compatible with older strict schema drafts. Merge events notify `FR-BIL` asynchronously without rewriting immutable posted invoices.
- **Error Handling / Retry / Idempotency:** Replay deduplicated by `pat-reg-{patient_id}`; conflicting payload for same `idempotency_key` raises `IDEMPOTENCY_PAYLOAD_CONFLICT`; missing tariff rejects to reconciliation queue (`GET /api/v1/billing/reconciliation/rejected/`).
- **Acceptance Evidence:** `TC-001`, `TC-003`, `TC-040`, `TC-S1-10..12`.

### `INT-02`: `FR-OPD` (Developer B) → `FR-BIL` (Developer A) — Outpatient Consultation Charge
- **Contract Status:** `PLAN-PHASE-2` *(intake consumer schema locked in Phase 1 `FR-BIL`; missing-service fail-closed extension added in Sprint 1; OPD producer built in Phase 2/B4)*
- **Producer / Consumer:** `FR-OPD` (`clinical`) → `FR-BIL` (`billing`)
- **Contract Type & Version:** Outbox Event `billing.charge_requested.v1` (`contracts/events/billing.charge_requested.v1.schema.json`)
- **Payload Fields (Schema-Aligned):** `event_id`, `source_module: "FR-OPD"`, `source_record_id` (`encounter_id`), `charge_key: "opd-consult"` *(mandatory canonical `1..80` key matching `^[a-z0-9][a-z0-9._:-]*$`)*, `patient_id`, `encounter_id`, `admission_id: null`, `service_code` (e.g., `"CONS-OPD-GEN"`, or explicit `null` **strictly** when `FR-OPD` consultation completes without a configured `DoctorProfile.default_service`), `description`, `quantity: "1.000"`, `unit_price` *(optional producer snapshot — ignored by `FR-BIL`)*, `discount_amount: "0.00"`, `tax_code`, `performed_at`, `ordered_by_user_id`, `approved_by_user_id: null`, `idempotency_key: "opd-enc-{encounter_id}"`, `correlation_id`.
- **Validation Rules & Unresolved Service Exception (`SERVICE_NOT_CONFIGURED`):** Valid active `service_code` (`FR-ADM`), non-cancelled encounter, decimal `quantity > 0`. `FR-BIL` resolves authoritative `Tariff.unit_price` (`INR`, `NUMERIC(14,2)`) under `FR-ADM` (incl. `0.00` free tariffs). When an `FR-OPD` encounter has no configured `DoctorProfile.default_service`, OPD may emit `service_code: null` **only** alongside canonical OPD identity (`source_module="FR-OPD"`, `charge_key="opd-consult"`, non-null `encounter_id == source_record_id`, valid `patient_id`/`encounter_id` UUIDs, and `idempotency_key="opd-enc-{encounter_id}"`). `FR-BIL` fails closed into `IntegrationInbox(status="rejected", reason_code="SERVICE_NOT_CONFIGURED")` with `0` `BillingChargeRequest` created and terminal `IntegrationOutbox(status="dead", last_error_code="SERVICE_NOT_CONFIGURED")` (no endless outbox retry); missing `service_code` key, blank/whitespace strings, or `service_code: null` from any other `source_module` or invalid OPD charge identity remain `400 VALIDATION_ERROR`.
- **Permission & Scope:** Initiated on authorized `R-03`/`R-05` consultation check-in/completion.
- **Transaction Boundary:** `FR-OPD` commits encounter state + outbox row atomically; `FR-BIL` consumes via `SCH-01` `IntegrationInbox` + `BillingChargeRequest` inside one atomic tx.
- **Error Handling / Retry / Idempotency:** Missing/inactive service (`SERVICE_NOT_CONFIGURED` / `INVALID_TARIFF_CONFIG`) or missing tariff (`TARIFF_NOT_CONFIGURED`) routes event to `rejected` reconciliation queue (`GET /api/v1/billing/reconciliation/rejected/` + `billing.charge.reconciliation_required` realtime notification; never fails clinical save); authorized `R-10`/`R-01` replay via `POST /api/v1/billing/reconciliation/inbox/{inbox_id}/replay/` requires a valid active `override_service_code` when `service_code` was `null` (replay without valid override stays `422 SERVICE_NOT_CONFIGURED`) and deduplicates cleanly via `opd-enc-{encounter_id}` + `uq_billing_active_source_charge`.
- **Acceptance Evidence:** `TC-006`, `TC-017`.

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
- **Exact Payload Schema / Fields:** `event_id` (`uuid`), `event_type` (`"communications.notification_requested.v1"`), `schema_version` (`1`), `template_code` (`"apt_confirmed" | "apt_rescheduled" | "apt_cancelled" | "apt_reminder"`), `recipient_user_id` (`uuid|null`), `patient_id` (`uuid`), `preferred_channel` (`"in_app" | "sms" | "whatsapp" | "email"` — `[COND]` external channels disabled in Sprint 1 dev), `language` (`"en" | "te"`), `safe_variables` (`{"appointment_number": str, "scheduled_date_ist": "YYYY-MM-DD", "scheduled_time_ist": "HH:MM", "department_name": str, "doctor_display_name": str, "token_number": str|null}` — strictly zero clinical narrative/diagnosis), `occurred_at` (`ISO UTC`), `idempotency_key`, `correlation_id` (`uuid`).
- **Exact Sample Payload:**
  ```json
  {
    "event_id": "a1b2c3d4-0000-4111-8222-333344445555",
    "event_type": "communications.notification_requested.v1",
    "schema_version": 1,
    "template_code": "apt_cancelled",
    "recipient_user_id": null,
    "patient_id": "7f6b19a1-3f93-4a91-b36c-7f10a913b202",
    "preferred_channel": "in_app",
    "language": "te",
    "safe_variables": {
      "appointment_number": "APT-2026-000042",
      "scheduled_date_ist": "2026-12-06",
      "scheduled_time_ist": "10:15",
      "department_name": "General Medicine",
      "doctor_display_name": "Dr. Demo Physician",
      "token_number": null
    },
    "occurred_at": "2026-12-04T11:30:00Z",
    "idempotency_key": "apt-notif-44444444-apt_cancelled-2",
    "correlation_id": "9a8b7c6d-1234-4321-8888-abcdefabcdef"
  }
  ```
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
