# Sprint 1 Administration, IAM & Billing Foundation API Contracts (`FR-ADM`, `FR-IAM`, `FR-BIL`)

> **Status:** Draft (`Task 04B.2-B-P`) — Pending Joint Review by Developer B (`@Abhiramtshetty`) & Owner `G2` Sign-Off<br>
> **Full-Stack Domain Owner:** Developer A (`@ishthiyaqbaig`, branch `feat/a-billing-foundation` → target `integration/sprint-01`)<br>
> **Canonical Checkpoints:** `P01-A-CP01` (`FR-ADM`/`FR-IAM` S1 prereqs), `P01-A-CP02` (`SCH-01` + `FR-BIL` consumer gate), `P01-A-CP03` (`FR-BIL` worklists), `P01-A-CP05` (OpenAPI export)<br>
> **Operation Count:** **`24`** explicit HTTP draft operations (`14 FR-ADM` + `2 FR-IAM` + `8 FR-BIL`) + `1` internal `PortalPermission` guard (`0` overlap with `8` implemented ops or `20` Dev B S1 ops)<br>
> **Companion Contracts:** [sprint1_reception_contracts.md](sprint1_reception_contracts.md) | [nextcare-v1.yaml](nextcare-v1.yaml) | [integration_register.md](../events/integration_register.md)

All endpoints enforce standard NextCare envelopes (`{"data": ..., "meta": {"request_id", "timestamp", "pagination"}, "links": ...}` or `{"error": {"code", "message", "details", "request_id", "retryable", "field_errors"}}`), `NextCareSessionAuthentication` (`HttpOnly` session + `X-CSRFToken`), active workspace grant validation, and immutable `AuditEvent` logging on mutations and permission denials. Monetary figures use decimal strings (`NUMERIC(14,2)`, currency `INR`); timestamps store UTC and format in `Asia/Kolkata`.

---

## 1. Administration Master Contracts (`FR-ADM` — `P01-A-CP01`, `14` HTTP Operations)

| # | Method & Path | Owner / CP | Roles & Data Scope | Pagination & Filtering | Request Schema (`application/json`) | Response (`data`) | Validation & Errors | Idempotency, Tx Boundary & Audit | Acceptance Refs |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `GET /api/v1/admin/departments/` | `A` · `P01-A-CP01` | `R-01, R-16` (`HOSPITAL`); scoped read `R-05, R-03, R-10` (`403` `R-14`) | `page`, `page_size` (`<=100`); `is_clinical`, `allows_appointments`, `active_only`, `search` | Query params | Paginated `{id, code, name, is_clinical, allows_appointments, is_active, specializations[]}` | `401`, `403 AUTH_PERMISSION_DENIED` | Read-only query on `departments` | `TC-040` |
| 2 | `POST /api/v1/admin/departments/` | `A` · `P01-A-CP01` | `R-01, R-16` (`administration`, `HOSPITAL`) only | N/A | Required: `code` (`<=30`), `name` (`<=120`); Optional: `is_clinical`, `allows_appointments`, `specialization_ids[]`, `is_active` | `201` Department | `400` dup `code`, `403` | Single tx (`full_clean()`); `AuditEvent` after | `TC-040` |
| 3 | `PATCH /api/v1/admin/departments/{id}/` | `A` · `P01-A-CP01` | `R-01, R-16` (`HOSPITAL`) only | N/A | Nullable/optional: `name`, `is_clinical`, `allows_appointments`, `specialization_ids`, `is_active` | `200` Department | `400`, `403`, `404` | Single tx; `AuditEvent` before/after | `TC-040` |
| 4 | `GET /api/v1/admin/specializations/` | `A` · `P01-A-CP01` | `R-01, R-16, R-05, R-03` (`403` `R-14`) | `page`, `page_size`, `active_only`, `search` | Query params | `{id, code, name, is_active}` | `401`, `403` | Read-only | `P01-A-CP01` |
| 5 | `POST /api/v1/admin/specializations/` | `A` · `P01-A-CP01` | `R-01, R-16` (`HOSPITAL`) only | N/A | `code` (`<=30`), `name` (`<=120`), `is_active` (`true`) | `201` Specialization | `400` dup `code`, `403` | Single tx; `AuditEvent` | `P01-A-CP01` |
| 6 | `GET /api/v1/admin/service-catalog/` | `A` · `P01-A-CP01` | `R-01, R-16, R-10, R-05, R-03` (`403` `R-14`) | `page`, `category`, `department_id`, `active_only`, `search` | Query params | `{id, service_code, name, service_category, department_id, tax_code, is_active}` | `401`, `403` | Read-only | `P01-A-CP01` |
| 7 | `POST /api/v1/admin/service-catalog/` | `A` · `P01-A-CP01` | `R-01, R-16` (`HOSPITAL`) only | N/A | `service_code`, `name`, `service_category`, optional `department_id`, `tax_code`, `is_active` | `201` ServiceCatalog | `400` dup/invalid dept, `403` | Single tx (`full_clean()`); `AuditEvent` | `P01-A-CP01` |
| 8 | `PATCH /api/v1/admin/service-catalog/{id}/` | `A` · `P01-A-CP01` | `R-01, R-16` (`HOSPITAL`) only | N/A | Optional: `name`, `service_category`, `department_id`, `tax_code`, `is_active` | `200` ServiceCatalog | `400`, `403`, `404` | Single tx; `AuditEvent` before/after | `P01-A-CP01` |
| 9 | `GET /api/v1/admin/tariffs/` | `A` · `P01-A-CP01` | `R-01, R-10, R-11` (`R-05` fee preview `[POL]`; `R-14` `403`) | `page`, `service_code`, `payer_category`, `active_only` | Query params | Paginated `{id, service_id, service_code, payer_category, unit_price, effective_from, effective_to, is_active}` | `401`, `403` | Read-only | `TC-017` |
| 10 | `GET /api/v1/admin/tariffs/resolve/` | `A` · `P01-A-CP01` | `R-01, R-10, R-11` (`R-14` `403`) | N/A | Query: `service_code`, `payer_category=SELF_PAY`, `at` (UTC ISO) | `{tariff_id, service_id, service_code, payer_category, unit_price, currency: "INR", effective_from, effective_to}` | `404` unknown code; `422 TARIFF_NOT_CONFIGURED` | Authoritative `FR-ADM` resolver shared by `FR-BIL` | `TC-017` |
| 11 | `POST /api/v1/admin/tariffs/` | `A` · `P01-A-CP01` | `R-01` (`HOSPITAL`) only | N/A | `service_id`, `payer_category`, `unit_price >= 0.00`, `effective_from`, nullable `effective_to`, `is_active` | `201` Tariff | `400` `unit_price < 0` (`ck_tariff_non_negative`), `403` | Single tx; `AuditEvent` | `TC-040` |
| 12 | `PATCH /api/v1/admin/tariffs/{id}/` | `A` · `P01-A-CP01` | `R-01` (`HOSPITAL`) only | N/A | Optional `unit_price >= 0`, `effective_from`, `effective_to`, `is_active` | `200` Tariff | `400`, `403`, `404` | Single tx; `AuditEvent` before/after | `TC-040` |
| 13 | `GET /api/v1/admin/document-sequences/` | `A` · `P01-A-CP01` | `R-01, R-16` (`HOSPITAL`) only | `page`, `document_type`, `financial_year` | Query params | `{id, document_type, prefix, financial_year, current_value, padding_length}` | `401`, `403` | Internal `next_sequence(document_type, fy)` locks via `SELECT FOR UPDATE` | `TC-S1-02` |
| 14 | `POST /api/v1/admin/document-sequences/` | `A` · `P01-A-CP01` | `R-01, R-16` (`HOSPITAL`) only | N/A | `document_type`, `prefix`, `financial_year`, `current_value`, `padding_length` | `201` DocumentNumberSequence | `400` dup `(type, fy)` or `padding_length < 4`, `403` | Single tx; `AuditEvent` | `TC-S1-02` |

---

## 2. Shared IAM Permission Prerequisites (`FR-IAM` — `P01-A-CP01`, `2` HTTP Ops + Shared Guard)

- **Internal Guard Helper (Non-HTTP):** `apps.iam.permissions.PortalPermission` / `@require_portal_permission(module_code, resource_code, action, dept_kwarg=None)` validates authenticated `User`, active non-revoked `UserSession.active_grant`, matching workspace slug, and `has_scoped_permission(...)` (`HOSPITAL`, `DEPARTMENT`, or `SELF`), emitting immutable `AuditEvent(outcome="denied")` on `403 AUTH_PERMISSION_DENIED`.

| # | Method & Path | Owner / CP | Roles & Data Scope | Request / Filter Schema | Response (`data`) & Pagination | Errors & Audit | Acceptance Refs |
|---|---|---|---|---|---|---|---|
| 15 | `GET /api/v1/iam/roles/` | `A` · `P01-A-CP01` | `R-01, R-15, R-16` (`administration`, `HOSPITAL`) (`403` others) | Query: `page`, `page_size`, `is_active` | Paginated `BASELINE_ROLES` (`16` read-only) | `401`, `403` + denial audit | `TC-036`, `TC-040` |
| 16 | `GET /api/v1/iam/permissions/` | `A` · `P01-A-CP01` | `R-01, R-15, R-16` (`HOSPITAL`) (`403` others) | Query: `page`, `module_code`, `resource_code` | Paginated granular `(module_code, resource_code, action)` rows | `401`, `403` + denial audit | `TC-036`, `TC-040` |

> **Critical Sprint 1 Scope Correction (`R-05` Reception):** Under `backend/apps/iam/services.py` (`has_scoped_permission`), binding `R-05` to `ScopeType.DEPARTMENT` against dept `REC` would block `demo.reception` when booking/viewing clinics like `OPD-GEN`. Sprint 1 `seed_demo` bindings for `R-05` (`FR-PAT`, `FR-APT`, `FR-QUE`, `FR-ADM:view`) MUST grant `ScopeType.HOSPITAL` (cross-department reception desk access without clinical notes) while keeping `R-03` Doctor encounter/queue actions `ScopeType.DEPARTMENT` (`OPD-GEN`) and denying `R-05` billing/tariff/IAM mutations (`403`).

---

## 3. Billing Charge Intake, Reconciliation & Draft Invoices (`FR-BIL` — `P01-A-CP02` / `P01-A-CP03`, `8` HTTP Ops)

**Mandatory Prerequisite:** `P01-A-CP02` (`integration` migration `0002` fixing **`SCH-01`** + `test_integration_idempotency.py` 10-case suite) MUST pass before activating any `/api/v1/billing/*` endpoint or outbox consumer.

**Authoritative Tariff & Currency Rules:**
- Even though [billing.charge_requested.v1.schema.json](../events/billing.charge_requested.v1.schema.json) includes `unit_price` and `discount_amount` fields, **caller-supplied prices in events or manual charge requests are untrusted**: `FR-BIL` **MUST** resolve the authoritative active `Tariff.unit_price` (`INR`, `NUMERIC(14,2)`) from `FR-ADM` using `(service_code, payer_category='SELF_PAY', effective_at=performed_at)`.
- Discounts on Sprint 1 draft items default to `"0.00"` (`discount_amount > 0` requires authorized `FR-BIL` discount limit/approval workflow in Phase 2; unauthorized discount attempts return `403`).

**Recommended Request Idempotency Persistence (`RC-06` — `common.RequestIdempotency`, Pending Joint `G2` Approval):**
- All state-mutating endpoints supporting `Idempotency-Key` (`POST /appointments/`, `reschedule`, `check-in`, `POST /queue/tokens/`, `POST /billing/charges/`, `POST /billing/invoices/`, `POST /billing/reconciliation/inbox/{inbox_id}/replay/`) persist claims in shared table `request_idempotency` keyed by `UQ(scope, actor_user_id, idempotency_key)` storing `request_sha256`, `status` (`in_progress|completed`), `response_status`, and `response_body` (`expires_at` = configurable `[POL]`, **SYNTHETIC DEV DEFAULT: 30 days**, while underlying domain/billing `IntegrationInbox` records retain full audit history). Conflicting `request_sha256` raises `409 IDEMPOTENCY_PAYLOAD_CONFLICT`.

| # | Method & Path | Owner / CP | Roles & Data Scope | Pagination & Filtering | Request Schema (`application/json`) | Response (`data`) | Validation & Errors | Idempotency, Tx Boundary & Audit | Acceptance Refs |
|---|---|---|---|---|---|---|---|---|---|
| 17 | `GET /api/v1/billing/charges/` | `A` · `P01-A-CP03` | **`R-10` (`billing`)**; `R-11`/`R-15` read (`403` `R-05`/`R-03`/`R-14`) | `page`, `status`, `patient_id`, `source_module`, `charge_key` | Query params | Paginated `BillingChargeRequest` + `uhid_label` (`INR`) | `401`, `403` | Read-only (`patients.profile.v1` contract; zero clinical notes) | `TC-017`, `TC-S1-07` |
| 18 | `POST /api/v1/billing/charges/` | `A` · `P01-A-CP03` | **`R-10` (`billing`)** only | N/A | Header **`Idempotency-Key`** (`<=120`). Body: `patient_id`, `source_module`, `source_record_id`, `charge_key`, `service_code`, `quantity > 0`, `performed_at`; nullable `encounter_id`, `admission_id`, `description` | `201` Created or `200` Replay (`BillingChargeRequest`) | `400`, `404`, `409 IDEMPOTENCY_PAYLOAD_CONFLICT` / `DUPLICATE_SOURCE_CHARGE`, `422 TARIFF_NOT_CONFIGURED` | Single tx: `RequestIdempotency` + `uq_billing_active_source_charge`; ignores client price (`FR-ADM` tariff); `AuditEvent` | `TC-017`, `TC-S1-10..11` |
| 19 | `GET /api/v1/billing/reconciliation/rejected/` | `A` · `P01-A-CP03` | **`R-10` (`billing`)**, **`R-01` (`HOSPITAL`)** (`403` others) | `page`, `consumer_name`, `event_type` | Query params | Paginated `IntegrationInbox` rows (`status="rejected"`, `attempt_count`, `failure_reason`, `payload`) with no `BillingChargeRequest` | `401`, `403` | Surfaces DLQ/invalid-tariff failures before charge row exists | `TC-S1-11` |
| 20 | `POST /api/v1/billing/reconciliation/inbox/{inbox_id}/replay/` | `A` · `P01-A-CP03` | **`R-10` or `R-01`** only (`403` otherwise) | N/A | Header `Idempotency-Key`; optional `{override_service_code?}` | `200` Created `BillingChargeRequest` + `replayed_inbox_id` | `404`, `409` non-rejected / concurrent replay / payload conflict, `422` missing tariff | Locks original rejected row; leaves original `rejected` (`event_id = E1`) intact; mints **new `event_id = uuid4()`** (`replayed_from_inbox_id = inbox_id`) + creates `BillingChargeRequest` inside single tx; retries `40001`/`40P01` (`<=3x`); `AuditEvent` | `TC-S1-11` |
| 21 | `GET /api/v1/billing/invoices/` | `A` · `P01-A-CP03` | **`R-10` (`billing`)**, `R-11`/`R-15` read (`403` `R-05`/`R-14`) | `page`, `status`, `patient_id` | Query params | Paginated `Invoice` summaries (`INR`, totals, `status`) | `401`, `403` | Read-only | `TC-017` |
| 22 | `GET /api/v1/billing/invoices/{id}/` | `A` · `P01-A-CP03` | **`R-10`**, `R-11`/`R-15` read | N/A | Path `id` | `Invoice` + `items[]` | `401`, `403`, `404` | Read-only | `TC-017` |
| 23 | `POST /api/v1/billing/invoices/` | `A` · `P01-A-CP03` | **`R-10` (`billing`)** only | N/A | Header **`Idempotency-Key`**. Body: `patient_id`, `invoice_type` (`OPD\|OTHER`), `charge_request_ids[]` (`min 1`); nullable `encounter_id`, `admission_id` | `201` Draft `Invoice` (`INV-2026-...`) + `items[]` | `400`, `409` charge invoiced/reversed or conflict | Single tx: `RequestIdempotency` + `select_for_update()` on selected `billing_charge_requests` + `next_sequence("INVOICE")` + `AuditEvent` | `TC-017`, `TC-S1-12` |
| 24 | `PATCH /api/v1/admin/document-sequences/{id}/` *(or sequence offset adjustment)* | `A` · `P01-A-CP01` | `R-01, R-16` (`HOSPITAL`) only | N/A | `{prefix?, padding_length?}` (`current_value` regression blocked) | `200` Updated sequence | `400`, `403`, `404` | Single tx; `AuditEvent` before/after | `TC-S1-02` |

---

## 4. Schema-Validated Sample Event Payloads *(Verified Against JSON Schemas)*

### 4.1 Valid `billing.charge_requested.v1` Payload (`contracts/events/billing.charge_requested.v1.schema.json`)
```json
{
  "event_id": "2c9d5c84-51db-45be-9a4a-5d648832c401",
  "source_module": "FR-PAT",
  "source_record_id": "7f6b19a1-3f93-4a91-b36c-7f10a913b202",
  "patient_id": "7f6b19a1-3f93-4a91-b36c-7f10a913b202",
  "encounter_id": null,
  "admission_id": null,
  "service_code": "REG-OPD-CARD",
  "description": "Synthetic New Patient Registration Card Fee",
  "quantity": "1.000",
  "unit_price": "50.00",
  "discount_amount": "0.00",
  "tax_code": null,
  "performed_at": "2026-12-04T10:00:00+05:30",
  "ordered_by_user_id": "11111111-1111-4111-8111-111111111111",
  "approved_by_user_id": null,
  "idempotency_key": "pat-reg-7f6b19a1-3f93-4a91-b36c-7f10a913b202",
  "correlation_id": "9a8b7c6d-1234-4321-8888-abcdefabcdef"
}
```
*(Note: `FR-PAT` emits `INT-01` registration fee ONLY when `SystemConfiguration("billing.registration_fee_enabled")` is `true`. When disabled, `FR-PAT` registration completes with `0` billing charge dependency.)*

### 4.2 Valid `realtime.envelope.v1` Payload (`contracts/events/realtime.envelope.v1.schema.json`)
```json
{
  "event_id": "8e1f0d32-99c1-44f2-a111-223344556677",
  "event_type": "queue.token.called",
  "schema_version": 1,
  "resource_type": "queue_token",
  "resource_id": "55555555-6666-4777-8888-999999999999",
  "version": 2,
  "occurred_at": "2026-12-04T10:05:12Z",
  "display_token": "Q-OPD-001",
  "status": "called",
  "correlation_id": "9a8b7c6d-1234-4321-8888-abcdefabcdef"
}
```
