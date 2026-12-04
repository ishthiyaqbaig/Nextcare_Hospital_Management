# Sprint 1 Administration, IAM & Billing Foundation API Contracts (`FR-ADM`, `FR-IAM`, `FR-BIL`)

> **Status:** Draft (`Task 04B.2-G-R` Reconciled `CON-DRAFT` — Planned Unimplemented Sprint 1 Contract; Pending Joint `G2` Review)<br>
> **Full-Stack Domain Owner:** Developer A (`@ishthiyaqbaig`, branch `feat/a-billing-foundation` → target `integration/sprint-01`)<br>
> **Canonical Checkpoints:** `P01-A-CP01` (`15 FR-ADM` + `2 FR-IAM` + `common.RequestIdempotency` + `seed_demo` `R-05` fix), `P01-A-CP02` (`SCH-01` + `billing` schema/consumer gate), `P01-A-CP03` (`7 FR-BIL` APIs + Portal 14 UI), `P01-A-CP05` (OpenAPI export)<br>
> **Verified Operation Count:** **`24`** explicit HTTP draft operations (**`15 FR-ADM`** + **`2 FR-IAM`** + **`7 FR-BIL`**) + `1` internal `PortalPermission` guard (`0` overlap with `8` implemented ops in `nextcare-v1.yaml` or `20` Dev B ops; mapped in [canonical_api_mapping_register.md](canonical_api_mapping_register.md))<br>
> **Companion Artifacts:** [canonical_api_mapping_register.md](canonical_api_mapping_register.md) | [sprint1_reception_contracts.md](sprint1_reception_contracts.md) | [integration_register.md](../events/integration_register.md) | [hospital_policy_register.md](../../docs/requirements/hospital_policy_register.md) *(Binding Owner Decisions `OD-02`, `OD-03`, `OD-05`, `OD-07`, `OD-08`)*

All endpoints enforce standard NextCare envelopes (`{"data": ..., "meta": {"request_id", "timestamp", "pagination"}, "links": ...}` or `{"error": {"code", "message", "details", "request_id", "retryable", "field_errors"}}`), `NextCareSessionAuthentication` (`HttpOnly` `nextcare_sessionid` + `X-CSRFToken`), active `WorkspaceGrant`, and immutable `AuditEvent` logging on mutations and permission denials. Monetary amounts use decimal strings (`NUMERIC(14,2)`, `INR`); timestamps persist UTC and render in `Asia/Kolkata`. Unimplemented operations below **must NOT be added to [nextcare-v1.yaml](nextcare-v1.yaml)** until implemented and verified.

---

## 1. Shared Envelopes, Standard Errors, Pagination & `common.RequestIdempotency` Contract (`CR-04`)

- **Pagination (`NextCarePageNumberPagination`):** Query params `page` (`int >= 1`, default `1`), `page_size` (`int 1..100`, default `20`). Collection responses populate `meta.pagination = {"count": int, "page": int, "page_size": int, "total_pages": int}` and `links = {"next": str|null, "previous": str|null}`.
- **Standard Error Codes:**
  - `400 VALIDATION_ERROR` (`field_errors` map), `400 IDEMPOTENCY_KEY_REQUIRED`, `400 IDEMPOTENCY_KEY_INVALID`
  - `401 AUTH_UNAUTHENTICATED` (missing/expired/revoked session)
  - `403 AUTH_PERMISSION_DENIED` (missing role, department, workspace grant, or action scope)
  - `404 RESOURCE_NOT_FOUND`
  - `409 IDEMPOTENCY_PAYLOAD_CONFLICT`, `409 IDEMPOTENCY_REQUEST_IN_PROGRESS` (`Retry-After: 1`, `retryable: true`), `409 DUPLICATE_SOURCE_CHARGE`, `409 CHARGE_ALREADY_INVOICED`, `409 INVALID_REPLAY_STATE`
  - `422 TARIFF_NOT_CONFIGURED`, `422 INVALID_TARIFF_CONFIG`
- **Shared `common.RequestIdempotency` (Dev A `P01-A-CP01` Prerequisite, `OD-02` / `G2-F02` / `DEF-CONTRACT-02` / `PV-04`–`PV-05`):** Shared table `request_idempotency` keyed by `UQ(scope, actor_user_id, idempotency_key)` storing `request_sha256 CHAR(64)`, `status` (`in_progress | completed | failed_rolled_back`), **`lease_token UUID` (`RV-02` fencing token)**, `lock_expires_at` (`now + configured lease`, **configurable `30`-second development lease** via `SystemConfiguration("sys.idempotency_lease_seconds")`, default `30`, `[POL-13]`), `response_status`, minimal redacted `response_body`, and `expires_at` (`SystemConfiguration("sys.idempotency_retention_days")`, dev default `30` days `[POL-13]`). Enforces:
  1. **Header Format & Pre-Replay Auth (`PV-04`):** `Idempotency-Key` accepts trimmed visible ASCII keys of length `1..120` chars with zero whitespace/control characters; missing header returns `400 IDEMPOTENCY_KEY_REQUIRED`, while blank, oversized (`>120`), or malformed header returns `400 IDEMPOTENCY_KEY_INVALID`. Caller auth/session/`WorkspaceGrant`/scope is ALWAYS re-checked **before** returning a cached response (`401`/`403` if revoked).
  2. Returns `409 IDEMPOTENCY_REQUEST_IN_PROGRESS` (`Retry-After: 1`, `retryable: true`) if concurrent request matches `request_sha256` while `status == 'in_progress'` before `lock_expires_at`.
  3. **Executable Two-Phase PostgreSQL Lease Acquisition, Same-Tx Fencing & Zero Pre-Commit Side Effects (`PV-05`):** Do **not** assume a proxy timeout aborts an in-flight Django worker. (**Tx 1 — Short Acquisition / Reclaim:**) Acquire initial `lease_token = T1` (or reclaim expired `now > lock_expires_at` / `failed_rolled_back` row atomically with `T2 != T1`) in a short, immediately committed DB transaction — **no long idempotency-row lock is held across the business operation**, so expired leases can always be reclaimed. (**Tx 2 — Business Transaction:**) Execute domain row locks in deterministic ascending lock order, business writes, transactional `IntegrationOutbox` inserts, AND the conditional completion fence `UPDATE request_idempotency SET status='completed', response_status=..., response_body=... WHERE id=:id AND status='in_progress' AND lease_token=:token` inside the **exact same `transaction.atomic()` block**. Irreversible external side effects (broker dispatches, Celery enqueueing, WebSocket emissions, emails/SMS, webhooks, external calls) are **strictly prohibited before fence completion (`rowcount == 1`) AND PostgreSQL commit** (async effects MUST use `IntegrationOutbox` + `transaction.on_commit()`). If `rowcount == 0`, raise a fence conflict to roll back 100% of business and outbox writes.
  4. Returns `409 IDEMPOTENCY_PAYLOAD_CONFLICT` if canonical payload differs for the same key.
  5. **Fenced Failure Cleanup (`Tx 3`):** On business/validation failure, cleanup executes `UPDATE request_idempotency SET status='failed_rolled_back', ... WHERE id=:id AND status='in_progress' AND lease_token=:token` so a stale failed Request 1 can **never** release or overwrite another request's newer reclaimed lease `T2`.
  6. **Mandatory `P01-A-CP01` Stale-Lease Concurrency Acceptance Scenario (Real Concurrent PostgreSQL Transactions — Never Mocked Fence Checks Only):**
     - **A.** Request 1 acquires lease token `T1`.
     - **B.** Request 1 is suspended or delayed beyond its configurable `30`-second lease expiry (`lock_expires_at` elapses).
     - **C.** Request 2 safely reclaims the expired lease atomically using new lease token `T2` (`T2 != T1`).
     - **D.** Request 1 resumes and attempts completion with stale token `T1`.
     - **E.** The conditional completion fence (`WHERE ... AND lease_token = :T1`) updates **zero rows** because `T1` no longer owns the lease.
     - **F.** Request 1's entire business transaction (including any business records and `IntegrationOutbox` rows) **rolls back**.
     - **G.** Request 1 cannot publish an event or perform an irreversible external side effect (`on_commit` never fires on rollback).
     - **H.** Request 2 completes successfully using `T2`.
     - **I.** **Exactly one** business effect is committed to PostgreSQL.
     - **J.** Subsequent authorized retries with the same `Idempotency-Key` and payload receive the documented stored result (after caller auth/scope recheck).

---

## 2. Administration Master Contracts (`FR-ADM` — `P01-A-CP01`, `15` HTTP Operations)

### 2.1 Master Field-Level Summary (`15` Ops)

| # | Method & Path | Roles & Scope | Search / Filter / Ordering Allow-List | Request Schema (`required` / `optional`) & `PATCH` Allow-List | Response (`data`) | Status & Error Codes | Idempotency & Audit |
|---:|---|---|---|---|---|---|---|
| 1 | `GET /api/v1/admin/departments/` | `R-01, R-16` (`HOSPITAL`), scoped read `R-05, R-03, R-10, R-12` (`FR-HR` read only; `403` `R-14`) | `search` (`code`, `name`); filters: `is_clinical`, `allows_appointments`, `active_only` (`bool`); `ordering` (`code`, `name`, `-name`) | Query params only (`page`, `page_size`) | `{id, code, name, is_clinical, allows_appointments, specializations[], is_active}` | `200`, `401`, `403` | Read-only (`departments`; preserves §21 HR read without `R-12` write access) |
| 2 | `POST /api/v1/admin/departments/` | `R-01, R-16` (`HOSPITAL`) only | N/A | **Req:** `code` (`str <=30`), `name` (`str <=120`). **Opt:** `is_clinical` (`bool=true`), `allows_appointments` (`bool=true`), `specialization_ids` (`uuid[]`), `is_active` (`bool=true`) | `Department` object | `201`, `400` dup `code`, `401`, `403` | Atomic `full_clean()`; `AuditEvent` |
| 3 | `PATCH /api/v1/admin/departments/{id}/` | `R-01, R-16` (`HOSPITAL`) only | N/A | **PATCH allow-list:** `name`, `is_clinical`, `allows_appointments`, `specialization_ids`, `is_active` (`code` immutable) | Updated `Department` | `200`, `400`, `401`, `403`, `404` | Single tx; `AuditEvent` before/after |
| 4 | `GET /api/v1/admin/specializations/` | `R-01, R-16, R-05, R-03` (`403` `R-14`) | `search` (`code`, `name`); filters: `active_only`; `ordering` (`code`, `name`) | Query params | `{id, code, name, is_active}` | `200`, `401`, `403` | Read-only (`specializations`) |
| 5 | `POST /api/v1/admin/specializations/` | `R-01, R-16` (`HOSPITAL`) only | N/A | **Req:** `code` (`<=30`), `name` (`<=120`). **Opt:** `is_active` (`true`) | `Specialization` object | `201`, `400`, `401`, `403` | Single tx; `AuditEvent` |
| 6 | `GET /api/v1/admin/service-catalog/` | `R-01, R-16, R-10, R-05, R-03` (`403` `R-14`) | `search` (`service_code`, `name`); filters: `service_category`, `department_id`, `active_only`; `ordering` (`service_code`, `name`) | Query params | `{id, service_code, name, service_category, department_id, tax_code, is_active}` | `200`, `401`, `403` | Read-only (`service_catalog`) |
| 7 | `POST /api/v1/admin/service-catalog/` | `R-01, R-16` (`HOSPITAL`) only | N/A | **Req:** `service_code` (`<=60`), `name` (`<=200`), `service_category` (`<=40`). **Opt:** `department_id` (`uuid|null`), `tax_code` (`<=40`), `is_active` (`true`) | `ServiceCatalog` object | `201`, `400`, `401`, `403` | Atomic `full_clean()`; `AuditEvent` |
| 8 | `PATCH /api/v1/admin/service-catalog/{id}/` | `R-01, R-16` (`HOSPITAL`) only | N/A | **PATCH allow-list:** `name`, `service_category`, `department_id`, `tax_code`, `is_active` (`service_code` immutable) | Updated `ServiceCatalog` | `200`, `400`, `401`, `403`, `404` | Single tx; `AuditEvent` before/after |
| 9 | `GET /api/v1/admin/tariffs/` | `R-01, R-10, R-11` (`R-05` fee preview `[POL-03]`; `R-14` `403`) | `search` (`service__service_code`); filters: `service_code`, `payer_category`, `active_only`; `ordering` (`-effective_from`, `unit_price`) | Query params *(Canonical path superseding legacy `GET /billing/tariffs/`)* | `{id, service_id, service_code, payer_category, unit_price, currency, effective_from, effective_to, is_active}` | `200`, `401`, `403` | Read-only (`tariffs`) |
| 10 | `GET /api/v1/admin/tariffs/resolve/` | `R-01, R-10, R-11` (`403` `R-05`/`R-14`) | N/A (exact lookup) | **Query Req:** `service_code`. **Opt:** `payer_category` (default `SELF_PAY`), `at` (UTC ISO default `now()`) | `{tariff_id, service_id, service_code, payer_category, unit_price, currency: "INR", effective_from, effective_to}` | `200`, `400`, `401`, `403`, `404`, `422 TARIFF_NOT_CONFIGURED` | Authoritative `FR-ADM` lookup (`0.00` valid free price vs `422` missing) |
| 11 | `POST /api/v1/admin/tariffs/` | `R-01` (`HOSPITAL`) only | N/A | **Req:** `service_id`, `payer_category` (`<=40`), `unit_price` (`decimal >=0.00`), `effective_from` (`ISO`). **Opt:** `effective_to` (`ISO|null`), `is_active` (`true`) | `Tariff` object | `201`, `400` (`ck_tariff_non_negative`), `401`, `403` | Single tx; `AuditEvent` |
| 12 | `PATCH /api/v1/admin/tariffs/{id}/` | `R-01` (`HOSPITAL`) only | N/A | **PATCH allow-list:** `unit_price` (`>=0.00`), `effective_from`, `effective_to`, `is_active` | Updated `Tariff` | `200`, `400`, `401`, `403`, `404` | Single tx; `AuditEvent` before/after |
| 13 | `GET /api/v1/admin/document-sequences/` | `R-01, R-16` (`HOSPITAL`) only | Filters: `document_type`, `financial_year`; `ordering` (`document_type`, `financial_year`) | Query params | `{id, document_type, prefix, financial_year, current_value, padding_length}` | `200`, `401`, `403` | Internal `next_sequence()` locks via `SELECT FOR UPDATE` |
| 14 | `POST /api/v1/admin/document-sequences/` | `R-01, R-16` (`HOSPITAL`) only | N/A | **Req:** `document_type` (`<=40`), `prefix` (`<=20`). **Opt:** `financial_year` (`<=16`), `current_value` (`int >=0`), `padding_length` (`int 4..10`) | `DocumentNumberSequence` object | `201`, `400` dup `(type,fy)`, `401`, `403` | Single tx; `AuditEvent` |
| 15 | `PATCH /api/v1/admin/document-sequences/{id}/` | `R-01, R-16` (`HOSPITAL`) only | N/A | **PATCH allow-list:** `prefix`, `padding_length` (`4..10`) (`current_value` decrement/rollback **blocked**) | Updated `DocumentNumberSequence` | `200`, `400`, `401`, `403`, `404` | Single tx; `AuditEvent` before/after |

### 2.2 Selected Administration Examples
- **`GET /api/v1/admin/tariffs/resolve/?service_code=REG-OPD-CARD&payer_category=SELF_PAY` (200 OK):**
```json
{
  "data": {
    "tariff_id": "3c1b2e44-99aa-4d21-81a0-112233445566",
    "service_id": "77777777-8888-4999-8000-111111111111",
    "service_code": "REG-OPD-CARD",
    "payer_category": "SELF_PAY",
    "unit_price": "50.00",
    "currency": "INR",
    "effective_from": "2026-04-01T00:00:00Z",
    "effective_to": null
  },
  "meta": { "request_id": "2c8d1a90-4f7c-4111-9111-aaaaaaaaaaaa", "timestamp": "2026-12-04T12:00:00Z", "pagination": null },
  "links": null
}
```
- **Missing Tariff Failure (`422 TARIFF_NOT_CONFIGURED` — never treated as `0.00`):**
```json
{
  "error": {
    "code": "TARIFF_NOT_CONFIGURED",
    "message": "No active tariff exists for service_code 'REG-OPD-CARD' under payer_category 'SELF_PAY'.",
    "details": { "service_code": "REG-OPD-CARD", "payer_category": "SELF_PAY" },
    "request_id": "2c8d1a90-4f7c-4111-9111-bbbbbbbbbbbb",
    "retryable": false
  }
}
```

---

## 3. Shared IAM Permission Prerequisites (`FR-IAM` — `P01-A-CP01`, `2` HTTP Ops + Shared Guard)

- **Internal Guard (`apps.iam.permissions.PortalPermission` / `@require_portal_permission`):** Validates authenticated `User`, active non-revoked `UserSession.active_grant`, workspace slug match, and `has_scoped_permission(...)` (`HOSPITAL`, `DEPARTMENT`, or `SELF`), logging immutable `AuditEvent(outcome="denied")` on `403`.
- **Recorded Implementation Gap (`CR-05` -> Assigned to `P01-A-CP01`):** Existing [seed_demo.py](../../backend/apps/iam/management/commands/seed_demo.py#L185-L188) currently binds `R-05` (`Receptionist`) with `ScopeType.DEPARTMENT` (`REC`), which blocks scheduling/viewing clinical departments such as `OPD-GEN` and lacks `FR-PAT:update`, `FR-APT:view/update/cancel`, `FR-QUE:view/update/cancel`, and `FR-ADM:view`. `P01-A-CP01` upgrades **`R-05` resource bindings ONLY** (`FR-PAT`, `FR-APT`, `FR-QUE`, `FR-ADM:view`) to `ScopeType.HOSPITAL` (leaving `R-03` strictly `ScopeType.DEPARTMENT` and continuing to return `403` when `R-05` calls `FR-OPD` notes, `FR-BIL`, `FR-IAM`, or `FR-PAY`). *(Do NOT edit `seed_demo.py` prior to `P01-A-CP01`.)*

| # | Method & Path | Roles & Scope | Search / Filter / Ordering | Response (`data`) | Status & Errors | Acceptance Refs |
|---:|---|---|---|---|---|---|
| 16 | `GET /api/v1/iam/roles/` | `R-01, R-15, R-16` (`administration`, `HOSPITAL`); `403` others | `search` (`code`, `name`); `is_active`; `ordering` (`code`) | Paginated `{id, code, name, description, is_active}` (`16` baseline roles) | `200`, `401`, `403` (`AUTH_PERMISSION_DENIED`) | `TC-036`, `TC-040` |
| 17 | `GET /api/v1/iam/permissions/` | `R-01, R-15, R-16` (`HOSPITAL`); `403` others | Filters: `module_code`, `resource_code`, `action`; `ordering` (`module_code`) | Paginated `{id, module_code, resource_code, action, description}` | `200`, `401`, `403` | `TC-036`, `TC-040` |

---

## 4. Billing Charge Intake, Reconciliation & Draft Invoices (`FR-BIL` — `P01-A-CP02` / `P01-A-CP03`, `7` HTTP Ops)

**Mandatory Prerequisites:** `P01-A-CP01` (`common.RequestIdempotency`) + `P01-A-CP02` (`integration` `0002` **`SCH-01`** + `test_integration_idempotency.py` 10-case suite) MUST pass before activating `/api/v1/billing/*`.

**Authoritative Tariff & Four-State Semantics (`CR-06`):**
1. **Free Service (`Tariff` active with `unit_price == "0.00"`):** Posts `BillingChargeRequest(status="pending", unit_price="0.00", net_amount="0.00")` cleanly.
2. **Missing Tariff (`Tariff` absent or outside `[effective_from, effective_to]`):** Fails closed — outbox consumer sets `IntegrationInbox(status="rejected", reason_code="TARIFF_NOT_CONFIGURED")` (never posts `"0.00"`); manual `POST /billing/charges/` returns `422 TARIFF_NOT_CONFIGURED`.
3. **Invalid Tariff (`unit_price < 0`, inactive service):** Fails closed (`status="rejected"`, `INVALID_TARIFF_CONFIG` / `422`).
4. **Charge Pending Reconciliation (`status="rejected"` inbox row):** Surfaced on `GET /billing/reconciliation/rejected/` without creating `BillingChargeRequest`, resolved via `POST /billing/reconciliation/inbox/{inbox_id}/replay/` (mints new `event_id = uuid4()`, sets `replayed_from_inbox_id`).
5. **Business Charge Identity, Strict `charge_key` Validation & Coordinated Sprint 1 Rollout (`RV-03` / `G2-F05` / `DEF-CONTRACT-01` / `PV-01`–`PV-03`):**
   - **Producer Canonicalization vs Strict Consumer Rejection (`PV-01`/`PV-03`):** Every new Sprint 1+ producer MUST canonicalize `charge_key` (`strip().lower()`, `1..80` chars matching `^[a-z0-9][a-z0-9._:-]*$`) **before** publishing an outbox event (and manual `POST /api/v1/billing/charges/` callers follow the exact same canonical format). [billing.charge_requested.v1.schema.json](../events/billing.charge_requested.v1.schema.json) enforces `"charge_key"` in `"required"` with `"type": "string"`, `"minLength": 1`, `"maxLength": 80`, `"pattern": "^[a-z0-9][a-z0-9._:-]*$"`. Consumer validation rejects noncanonical new Sprint 1 events — missing, `null`, empty `""`, whitespace-only, leading/trailing spaces, uppercase, `>80` chars, or disallowed characters (`INVALID_CHARGE_KEY` / `400 VALIDATION_ERROR`) — **rather than silently repairing them**.
   - **Optional Producer `unit_price` (`PV-02`):** In [billing.charge_requested.v1.schema.json](../events/billing.charge_requested.v1.schema.json), `unit_price` is optional (may be omitted, `null`, or a valid decimal string `"^[0-9]+(\\.[0-9]{1,2})?$"`), while malformed types/strings are rejected; `FR-BIL` consumer **never** treats producer `unit_price` as authoritative and always resolves active `FR-ADM` `Tariff`.
   - **No Unconditional Fallback or Silent DB Default:** Unconditional missing-key normalization to `"primary"` and any unconditional database `DEFAULT 'primary'` on `billing_charge_requests` are **prohibited**. The persistence contract enforces `charge_key VARCHAR(80) NOT NULL CHECK (btrim(charge_key) <> '' AND charge_key ~ '^[a-z0-9][a-z0-9._:-]*$')` (no default clause) so invalid/missing keys never hide silently.
   - **Inactive Legacy Compatibility Path:** Zero legacy billing producers exist in `backend/` on `main`, so legacy compatibility remains **inactive** (`enabled=false`). Future legacy normalization is permitted ONLY through an explicitly allow-listed legacy producer registration/compatibility path; missing `charge_key` alone MUST NEVER establish legacy status.
   - **Coordinated Rollout & Breaking Schema Disclosure:** Because [billing.charge_requested.v1.schema.json](../events/billing.charge_requested.v1.schema.json) adds `charge_key` to `required` (non-null) and removes `unit_price` from `required` (nullable), it is **not backward-compatible** with hypothetical prior strict schema snapshots; both producer and consumer roll out together in coordinated Sprint 1 (`P01-A-CP02` & `P01-B-CP01`).
   - **Transport Idempotency vs Business Charge Identity & Replay Lineage:** Transport deduplication (`IntegrationInbox` `(consumer_name, event_id)`, active `(consumer_name, idempotency_key)`, `payload_sha256`, `replayed_from_inbox_id`) remains distinct from business charge identity (`uq_billing_active_source_charge (source_module, source_record_id, charge_key) WHERE is_reversed = FALSE`). Replaying a `rejected` row preserves the exact business identity while minting a new `event_id = uuid4()` and linking `replayed_from_inbox_id`. Authoritative `FR-ADM` tariff lookup preserves explicit `"0.00"` free services vs missing/expired tariff rejection (`TARIFF_NOT_CONFIGURED`).
   - **Required `P01-A-CP02` Acceptance Cases:** (1) valid `charge_key` (`1..80` canonical) accepted; (2) missing `charge_key` rejected; (3) `null` `charge_key` rejected; (4) empty `""` `charge_key` rejected; (5) whitespace-only `"   "` / uppercase / leading-trailing space / `>80` / invalid-char `charge_key` rejected (not repaired); (6) two distinct `charge_key` values for the same `source_record_id` preserved independently; (7) duplicate transport `idempotency_key` / `event_id` creates zero duplicate charge; (8) replay preserves same business identity & `replayed_from_inbox_id`; (9) explicit `"0.00"` tariff accepted; (10) missing tariff rejected (`422`) / routed to `rejected` reconciliation queue.

| # | Method & Path | Roles & Scope | Search / Filter / Ordering Allow-List | Request Schema & Header | Response (`data`) | Status & Errors | Idempotency & Tx |
|---:|---|---|---|---|---|---|---|---|
| 18 | `GET /api/v1/billing/charges/` | **`R-10` (`billing`)**, `R-11`/`R-15` read (`403` `R-05`/`R-03`/`R-14`) | Filters: `status` (`pending\|invoiced\|reversed\|on_hold_tariff`), `patient_id`, `source_module`, `charge_key`; `ordering` (`-performed_at`, `-created_at`) | Query params | Paginated `{id, patient_id, uhid_label, source_module, source_record_id, charge_key, service_code, quantity, unit_price, net_amount, currency, status, performed_at}` | `200`, `401`, `403` | Read-only (`patients.profile.v1` UHID only; zero notes) |
| 19 | `POST /api/v1/billing/charges/` | **`R-10` (`billing`)** only (`403` others) | N/A | **Header:** `Idempotency-Key` (`<=120`, Req). **Req:** `patient_id` (`uuid`), `source_module` (`<=40`), `source_record_id` (`uuid`), `charge_key` (`1..80`, non-blank canonical `^[a-z0-9][a-z0-9._:-]*$`, **no default**), `service_code` (`<=60`), `quantity` (`decimal >0`), `performed_at` (`ISO`). **Opt:** `encounter_id`, `admission_id`, `description` | `BillingChargeRequest` (`unit_price` forced from `FR-ADM`) | `201`, `200` (replay), `400` (incl. missing/null/blank `charge_key`), `401`, `403`, `404`, `409`, `422` | `common.RequestIdempotency` + `uq_billing_active_source_charge`; `AuditEvent` |
| 20 | `GET /api/v1/billing/reconciliation/rejected/` | **`R-10`**, **`R-01`** (`HOSPITAL`) only | Filters: `consumer_name`, `event_type`, `source_module`; `ordering` (`-received_at`, `attempt_count`) | Query params | Paginated `{inbox_id, event_id, event_type, consumer_name, attempt_count, failure_reason, payload, received_at, last_attempt_at}` | `200`, `401`, `403` | Read-only DLQ surface |
| 21 | `POST /api/v1/billing/reconciliation/inbox/{inbox_id}/replay/` | **`R-10`**, **`R-01`** only (`403` others) | N/A | **Header:** `Idempotency-Key` (`<=120`, Req). **Opt:** `{override_service_code?: str <=60}` | `{replayed_inbox_id, new_event_id, replayed_from_inbox_id, charge_request}` | `200`, `400`, `401`, `403`, `404`, `409 INVALID_REPLAY_STATE` / `DUPLICATE_SOURCE_CHARGE`, `422` | Locks original `rejected` under `select_for_update()`; mints `uuid4()`; retries `40001`/`40P01` (`<=3x`); `AuditEvent` |
| 22 | `GET /api/v1/billing/invoices/` | **`R-10`**, `R-11`/`R-15` read (`403` `R-05`/`R-14`) | Filters: `patient_id` (`uuid`), `status` (`draft\|final\|part_paid\|paid\|cancelled\|adjusted`), `invoice_type` (`OPD\|OTHER`), `from`, `to`; `ordering` (`-created_at`, `invoice_number`) | Query params *(Supersedes legacy `GET /invoices/`)* | Paginated `{id, invoice_number, patient_id, encounter_id, invoice_type, gross_amount, discount_amount, tax_amount, net_amount, balance_due, currency, status, created_at}` | `200`, `401`, `403` | Read-only |
| 23 | `GET /api/v1/billing/invoices/{id}/` | **`R-10`**, `R-11`/`R-15` read (`403` `R-05`/`R-14`) | N/A | Path `id` (`uuid`) *(Supersedes legacy `GET /invoices/{id}/`)* | `Invoice` + `items[]` | `200`, `401`, `403`, `404` | Read-only |
| 24 | `POST /api/v1/billing/invoices/` | **`R-10`** only (`403` others) | N/A | **Header:** `Idempotency-Key` (`<=120`, Req). **Req:** `patient_id` (`uuid`), `invoice_type` (`OPD\|OTHER`), `charge_request_ids` (`uuid[]`, `min 1`). **Opt:** `encounter_id`, `admission_id` | Draft `Invoice` (`INV-...`) + `items[]` | `201`, `200` (replay), `400`, `401`, `403`, `404`, `409 CHARGE_ALREADY_INVOICED` | `RequestIdempotency` + `select_for_update()` on selected charges + `next_sequence("INVOICE")` + `AuditEvent` |

### 4.1 `FR-BIL` Success & Failure Examples
- **`POST /api/v1/billing/invoices/` (201 Created):**
```json
{
  "data": {
    "id": "aa11bb22-33cc-44dd-88ee-ff0011223344",
    "invoice_number": "INV-2026-000001",
    "patient_id": "7f6b19a1-3f93-4a91-b36c-7f10a913b202",
    "invoice_type": "OPD",
    "status": "draft",
    "currency": "INR",
    "gross_amount": "50.00",
    "discount_amount": "0.00",
    "tax_amount": "0.00",
    "net_amount": "50.00",
    "balance_due": "50.00",
    "items": [
      { "line_number": 1, "service_code": "REG-OPD-CARD", "quantity": "1.000", "unit_price": "50.00", "net_amount": "50.00" }
    ]
  },
  "meta": { "request_id": "f1e2d3c4-1111-4222-8333-444455556666", "timestamp": "2026-12-04T12:05:00Z", "pagination": null },
  "links": null
}
```
- **Unauthorized Reception Access to `GET /api/v1/billing/invoices/` (`403 AUTH_PERMISSION_DENIED`):**
```json
{
  "error": {
    "code": "AUTH_PERMISSION_DENIED",
    "message": "Active role 'R-05' lacks 'FR-BIL' access.",
    "request_id": "f1e2d3c4-1111-4222-8333-777788889999",
    "retryable": false
  }
}
```

---

## 5. Schema-Validated Sample Event Payloads

### 5.1 Valid `billing.charge_requested.v1` Payload ([schema](../events/billing.charge_requested.v1.schema.json))
```json
{
  "event_id": "2c9d5c84-51db-45be-9a4a-5d648832c401",
  "source_module": "FR-PAT",
  "source_record_id": "7f6b19a1-3f93-4a91-b36c-7f10a913b202",
  "charge_key": "reg-card",
  "patient_id": "7f6b19a1-3f93-4a91-b36c-7f10a913b202",
  "encounter_id": null,
  "admission_id": null,
  "service_code": "REG-OPD-CARD",
  "description": "Synthetic New Patient Registration Card Fee",
  "quantity": "1.000",
  "unit_price": null,
  "discount_amount": "0.00",
  "tax_code": null,
  "performed_at": "2026-12-04T10:00:00+05:30",
  "ordered_by_user_id": "11111111-1111-4111-8111-111111111111",
  "approved_by_user_id": null,
  "idempotency_key": "pat-reg-7f6b19a1-3f93-4a91-b36c-7f10a913b202",
  "correlation_id": "9a8b7c6d-1234-4321-8888-abcdefabcdef"
}
```
*(Note: `FR-PAT` emits `INT-01` registration fee ONLY when `SystemConfiguration("billing.registration_fee_enabled")` `enabled` is `true` [dev default `false`, `POL-02`]. When disabled or if billing fails downstream, patient registration stays committed.)*

### 5.2 Valid `realtime.envelope.v1` Payload ([schema](../events/realtime.envelope.v1.schema.json))
```json
{
  "event_id": "8e1f0d32-99c1-44f2-a111-223344556677",
  "event_type": "queue.token.called",
  "schema_version": 1,
  "resource_type": "queue_token",
  "resource_id": "55555555-6666-4777-8888-999999999999",
  "version": 2,
  "occurred_at": "2026-12-04T10:05:12Z",
  "correlation_id": "9a8b7c6d-1234-4321-8888-abcdefabcdef",
  "department_id": "33333333-4444-4555-8666-777777777777",
  "display_token": "Q-OPD-001",
  "status": "called",
  "counter_label": "OPD Room 1"
}
```
