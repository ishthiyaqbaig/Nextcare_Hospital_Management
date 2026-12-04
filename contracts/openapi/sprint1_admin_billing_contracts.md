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
- **Shared `common.RequestIdempotency` (Dev A `P01-A-CP01` Prerequisite, `OD-02`):** Shared table `request_idempotency` keyed by `UQ(scope, actor_user_id, idempotency_key)` storing `request_sha256 CHAR(64)`, `status` (`in_progress | completed | failed_rolled_back`), **`lease_token UUID` (`RV-02` fencing token)**, `lock_expires_at` (`now + 30s`), `response_status`, minimal redacted `response_body`, and `expires_at` (`SystemConfiguration("sys.idempotency_retention_days")`, dev default `30` days [`POL-13`]). Enforces:
  1. Re-checks caller auth/session/`WorkspaceGrant`/scope **before** returning cached response (`401`/`403` if revoked).
  2. Returns `409 IDEMPOTENCY_REQUEST_IN_PROGRESS` (`Retry-After: 1`, `retryable: true`) if concurrent request matches `request_sha256` while `status == 'in_progress'` before `lock_expires_at`.
  3. **Stale-Lock Reclaim & Dual-Commit Fencing (`RV-02`):** If `now > lock_expires_at`, Request 2 reclaims atomically with a new `lease_token = uuid4()`. Before Request 1 commits its transaction, it performs a conditional fenced update `UPDATE request_idempotency SET status='completed', ... WHERE id=:id AND status='in_progress' AND lease_token=:T1` (alongside domain unique constraints); `0` updated rows raises a conflict error and **rolls back 100% of Request 1's business effects**, guaranteeing slow Request 1 and reclaimed Request 2 cannot both commit. *(Note: `30s` default lease vs slow upstream HTTP timeouts remains subject to Dev B `G2` confirmation.)*
  4. Returns `409 IDEMPOTENCY_PAYLOAD_CONFLICT` if canonical payload differs for the same key.
  5. Releases/marks `failed_rolled_back` on validation/domain failure so client retry with the same `Idempotency-Key` succeeds safely.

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
5. **Business Identity, Null-Key Guard & Event Compatibility (`RV-03`):** Zero runtime billing producers/consumers exist prior to Phase 1 implementation; removing `unit_price` from `required` in `billing.charge_requested.v1.schema.json` is coordinated exclusively with unimplemented Phase 1 consumers and is not compatible with hypothetical pre-`CR-06` strict consumers without explicit `"unit_price": null`. All Sprint 1 producers MUST emit a non-empty `charge_key`; `FR-BIL` consumer normalizes missing/empty `charge_key` safely to `"primary"` and enforces `charge_key VARCHAR(80) NOT NULL DEFAULT 'primary' CHECK (charge_key <> '')` so PostgreSQL `NULL != NULL` can **never** bypass `uq_billing_active_source_charge (source_module, source_record_id, charge_key) WHERE is_reversed = FALSE` across retries or rejected-event replay.

| # | Method & Path | Roles & Scope | Search / Filter / Ordering Allow-List | Request Schema & Header | Response (`data`) | Status & Errors | Idempotency & Tx |
|---:|---|---|---|---|---|---|---|---|
| 18 | `GET /api/v1/billing/charges/` | **`R-10` (`billing`)**, `R-11`/`R-15` read (`403` `R-05`/`R-03`/`R-14`) | Filters: `status` (`pending\|invoiced\|reversed\|on_hold_tariff`), `patient_id`, `source_module`, `charge_key`; `ordering` (`-performed_at`, `-created_at`) | Query params | Paginated `{id, patient_id, uhid_label, source_module, source_record_id, charge_key, service_code, quantity, unit_price, net_amount, currency, status, performed_at}` | `200`, `401`, `403` | Read-only (`patients.profile.v1` UHID only; zero notes) |
| 19 | `POST /api/v1/billing/charges/` | **`R-10` (`billing`)** only (`403` others) | N/A | **Header:** `Idempotency-Key` (`<=120`, Req). **Req:** `patient_id` (`uuid`), `source_module` (`<=40`), `source_record_id` (`uuid`), `charge_key` (`<=80`), `service_code` (`<=60`), `quantity` (`decimal >0`), `performed_at` (`ISO`). **Opt:** `encounter_id`, `admission_id`, `description` | `BillingChargeRequest` (`unit_price` forced from `FR-ADM`) | `201`, `200` (replay), `400`, `401`, `403`, `404`, `409`, `422` | `common.RequestIdempotency` + `uq_billing_active_source_charge`; `AuditEvent` |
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
