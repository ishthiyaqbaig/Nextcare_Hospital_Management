# NextCare — API and WebSocket Contract Specification

> **V4 Baseline Reconciliation (`ADR-001` / `ADR-002`):** The project owner selected **NextCare V4** ([nextcare_v4.html](../design/nextcare_v4.html)) as the final UI/UX baseline. All V4 department-specific staff login routes submit `workspace_slug` to centralized `POST /api/v1/auth/login/` using `HttpOnly` session cookies and CSRF, returning `403` when the user lacks an active workspace/department grant. Patient (`FR-POR`) and public (`FR-WEB`) entries remain separate. Historical V2/V3.2 notes below remain preserved for auditability.

| Document property | Value |
|---|---|
| Project | NextCare — Hospital Management & Enterprise Resource Planning System |
| Client | Lakshmi Kishore Super Speciality Hospital |
| Technology partner | Technext |
| Source baseline | `TN-LKSH-NC-BRD-FRD-001`, Version 1.0 |
| File | `02_api_and_socket_specs.md` |
| Specification version | 2.0 |
| Status | Implementation baseline; hospital/provider confirmations remain subject to the gates recorded below |
| Deployment scope | Single hospital |
| Locale | India; INR; Asia/Kolkata |
| API root | `/api/v1/` |
| Backend | Python, Django, Django REST Framework, Django Channels, Celery |
| Data and messaging | PostgreSQL and Redis |
| Frontend | React, TypeScript, Vite |

> **Specification convention & Coverage Matrix (`Task 04B.2-G2-F` `CR-01` / `OD-08` / `G2-F01` Reconciled):** “Source requirement” identifies behavior explicitly present in the supplied BRD/FRD/SRS. “Implementation contract” is the detailed API design required to implement that behavior consistently. See [api_coverage_matrix.md](../../contracts/openapi/api_coverage_matrix.md), [canonical_api_mapping_register.md](../../contracts/openapi/canonical_api_mapping_register.md), and binding Owner Decisions (**`OD-02`, `OD-03`, `OD-05`, `OD-08`, `G2-F01`–`G2-F06`**) in [hospital_policy_register.md](../requirements/hospital_policy_register.md) §§3–4 for verified counts (**`483` unique backticked Spec `02` ops / `501` expanded** with `18` §42 L1666–1690 rows vs `8` implemented in [nextcare-v1.yaml](../../contracts/openapi/nextcare-v1.yaml); Sprint 1 reconciles `20` Dev B [`CON-DRAFT`] + `24` Dev A [`CON-DRAFT`] = `52` mutually disjoint mapped ops into **`498` backticked / `514` expanded canonical inventory unions**, neither final prior to Phases `2–8` `G2` reviews). Drafted Sprint 1 contracts (`CON-DRAFT`) live in [sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md) and [sprint1_admin_billing_contracts.md](../../contracts/openapi/sprint1_admin_billing_contracts.md). Historical horizontal `Member A` / `Member B` tags in section headings below are superseded by **Task 03E-R Domain-Based Full-Stack Ownership (`22` A ERP+Shared / `22` B Clinical HMS+Shared UI)**. Planned entries are not treated as implemented APIs.

---


> **V2 authority and scope:** The approved direction is one integrated application with 24 portal experiences (22 staff workspaces, one patient portal and one anonymous public website), not 24 databases or independent authentication systems. The V3.2 HTML is a visual reference, not a production security or workflow implementation. The original BRD/FRD/SRS remains authoritative. V2 provisions supersede conflicting V1 implementation conventions; source requirements remain unchanged. Portal eligibility below is a proposed mapping, not an automatic permission grant. Hospital approval is required for specialist roles, MFA exceptions, clinical rules and final branding.

### V2 canonical workspace registry

| Workspace | Owner | Candidate role eligibility | Functional scope | Accent |
|---|---|---|---|---|
| Administration | Shared | R-01/R-15/R-16 | Configuration, IAM, audit, backup | #102D43 |
| Management | A+B | R-02 | Authorized clinical and enterprise reports | #087F80 |
| Reception | A | R-05 | Registration, appointments, queue, rural assistance | #087F80 |
| Doctor | A | R-03 | OPD, EMR, prescriptions, orders, telemedicine | #087F80 |
| Emergency | A | R-03/R-04/R-05 scoped | Triage, emergency encounters, ambulance | #B42335 |
| Nursing | A | R-04 | Care tasks, observations, medication administration | #2563EB |
| IPD | A | R-03/R-04/R-05 scoped | Admissions, wards, beds, discharge | #2563EB |
| ICU | A | R-03/R-04 scoped | Critical care and observations | #4756A8 |
| Operation Theatre | A | R-03/R-04 scoped | Surgery scheduling and checklists | #52638C |
| Maternity | A | R-03/R-04 scoped | Maternal and newborn care | #A34778 |
| Laboratory | A | R-07/R-08 | Orders, samples, verification, release | #7C3AED |
| Radiology | A | R-09 | Imaging orders and reports | #6755A5 |
| Blood Bank | A | Approved qualified role mapping | Requests, compatibility, units and issue | #B42335 |
| Pharmacy | B | R-06 | Dispensing, returns, medicine batches | #15803D |
| Billing | B | R-10 | Invoices, payments, refunds | #087F80 |
| Insurance | B | R-10/R-11 scoped | TPA, claims, schemes | #4656A0 |
| Finance | B | R-11 | Accounting, reconciliation, financial reporting | #4338CA |
| HRMS | B | R-12 | Employees, attendance, payroll | #52638C |
| Supply Chain | B | R-13 | Procurement, inventory | #15803D |
| Facilities | B | Approved operational role mapping | Assets, housekeeping, dietary, CSSD | #526879 |
| Medical Records | A | Approved records role mapping | Authorized records, disclosure, mortuary workflow | #087F80 |
| Quality | B | Approved quality role mapping | Incidents, complaints, corrective actions | #087F80 |
| Patient | B | R-14 | Own appointments, released reports, bills, telemedicine entry | #087F80 |
| Public Website | B | Anonymous | Public information and appointment requests | #087F80 |

Communication is a cross-cutting service owned by B; clinical reporting A and enterprise reporting B share a reporting contract. Rural assistance and mortuary remain A-owned. Telemedicine clinical services remain A-owned; B owns patient-facing entry. No new FRD module is created by a workspace. Porter/internal transport is an unconfirmed extension, not an additional baseline FRD module. Use FRD section numbers 9–52 for traceability; confirm canonical patient-portal identifier before implementation.


## 1. Purpose and scope

This document defines the versioned REST API and real-time WebSocket contracts for NextCare. It is the interface agreement for Member A (clinical domains), Member B (enterprise domains), and the shared platform owner.

The supplied requirements call for one integrated hospital application, centralized patient identity, modular business functionality, shared authentication and authorization, consistent APIs, transactional integrity, secure document management, background processing, and REST APIs for frontend, backend services, and approved external integrations.

The supplied SRS explicitly lists the following REST endpoints:

| Method | Endpoint | Purpose stated in source |
|---|---|---|
| POST | `/api/v1/auth/login/` | User authentication |
| POST | `/api/v1/auth/logout/` | End session |
| GET | `/api/v1/patients/` | Authorized patient search |
| POST | `/api/v1/patients/` | Register patient |
| GET | `/api/v1/patients/{id}/` | Patient details |
| POST | `/api/v1/appointments/` | Create appointment |
| POST | `/api/v1/queue/tokens/` | Generate token |
| POST | `/api/v1/encounters/` | Create clinical encounter |
| POST | `/api/v1/prescriptions/` | Create prescription |
| POST | `/api/v1/admissions/` | Create admission |
| GET | `/api/v1/beds/availability/` | Bed availability |
| POST | `/api/v1/nursing/observations/` | Record observation |
| POST | `/api/v1/lab/orders/` | Create laboratory order |
| POST | `/api/v1/lab/results/` | Record laboratory result |
| POST | `/api/v1/radiology/orders/` | Create imaging order |
| POST | `/api/v1/pharmacy/dispensations/` | Dispense medicine |
| POST | `/api/v1/billing/invoices/` | Generate invoice *(canonical namespace; supersedes §1 `/api/v1/invoices/`) * |
| POST | `/api/v1/payments/` | Record payment |
| POST | `/api/v1/refunds/` | Request refund |
| POST | `/api/v1/insurance/claims/` | Create claim |
| POST | `/api/v1/procurement/orders/` | Create purchase order |
| GET | `/api/v1/inventory/stock/` | View authorized stock |
| GET | `/api/v1/reports/dashboard/` | Dashboard information |

The detailed routes in this specification preserve all those paths and add the read, update, approval, cancellation, reconciliation, and history operations required to implement the FRD workflows. Added routes are implementation elaborations unless the source explicitly names the operation.

### 1.1 In scope

- Staff authentication, session lifecycle, user profile and permission-aware navigation.
- Patient identity, registration, search, duplicate review, temporary emergency identity, and identity reconciliation.
- Appointments, doctor schedules, queue tokens, OPD encounters, EMR, diagnoses, notes, allergies, observations, and prescriptions.
- Emergency, admissions, beds, nursing, ICU, OT, maternity/newborn, laboratory, radiology, blood bank, and medical records.
- Pharmacy, billing, payments, refunds, insurance, government schemes, finance, HR, attendance, payroll, procurement, inventory, assets, facilities, CSSD, ambulance, mortuary, patient portal, communications, rural workflows, quality, reporting, website content, administration and audit.
- Real-time queue, bed, emergency, critical laboratory, pharmacy/inventory, notification and system-status events.
- Approved external integration boundaries.

### 1.2 Out of scope unless separately approved

The source document explicitly identifies the following as requiring separate confirmation or technical assessment: native Android/iOS applications; multi-hospital commercial platform management; proprietary medical equipment interfaces; external insurance and government portal integrations; biometric device integrations; automated diagnosis or autonomous clinical decision-making; advanced AI; external accounting system integration; advanced offline synchronization between multiple servers; and historical migration beyond agreed sources.

No API in this specification silently activates those integrations. A provider, device, credential, legal basis, data-sharing agreement, test environment, and acceptance owner must be confirmed before implementation.

---

## 2. Architecture and ownership contract

### 2.1 Runtime request path

1. React/Vite sends HTTPS JSON requests to Nginx.
2. Nginx routes REST requests to Django REST Framework through the configured application server and routes WebSocket upgrades to the Django Channels ASGI process.
3. DRF authenticates the request, resolves the user, applies role/department/patient scope, validates input, and invokes the owning domain application service.
4. Domain services perform transactional business operations in PostgreSQL.
5. Domain events are written to a transactional outbox in the same database transaction as the business change.
6. Celery/outbox dispatch publishes eligible events to Redis Channels groups and processes asynchronous notifications, reports, and approved scheduled work.
7. Channels sends only authorized, minimal event envelopes to connected clients.
8. Clients use REST to retrieve authoritative current state after receiving an event, reconnecting, or detecting a sequence gap.

PostgreSQL remains the authoritative source of business state. Redis is a delivery/cache layer and is not the source of truth for patient, clinical, financial, inventory, or bed records.

### 2.2 Ownership and route responsibility (`Task 03E-R`)

> **Active Option B Execution Split (`Task 03E-R` Domain-Based Full-Stack Parallel):** Developer A (`@ishthiyaqbaig`) owns the 22 ERP & Shared Platform modules full-stack plus shared backend infrastructure (`backend/config/`, `iam`, `audit`, `integration`, migrations review); Developer B (`@Abhiramtshetty`) owns the 22 Clinical HMS, Diagnostics, Pharmacy, Portal & Public modules full-stack plus shared frontend foundation (`app/`, `components/`, `styles/`, `lib/`). Producer/consumer service boundaries and non-direct-write rules remain strictly enforced across domain boundaries; see [AGENTS.md](../../AGENTS.md) and [contracts/events/integration_register.md](../../contracts/events/integration_register.md).

| Area | Primary owner | Contract responsibility |
|---|---|---|
| Shared IAM (`FR-IAM`), Administration (`FR-ADM`), System (`FR-SYS`), API infra, Audit & Outbox, Shared Documents | Developer A (Shared Backend Lead) | Login/logout, RBAC, hospital/service masters, API envelopes, outbox dispatch, upload security |
| Shared V4 Frontend Shell, UI Kit & API/WS Client | Developer B (Shared Frontend Lead) | V4 layout shell, shared components, typed `apiClient`/WebSocket client consumed by both devs |
| Patient (`FR-PAT`), Appointment (`FR-APT`), Queue (`FR-QUE`), OPD (`FR-OPD`), EMR (`FR-EMR`), Rx (`FR-RX`), ER, IPD, Bed, Nursing, ICU, OT, Maternity, Lab (`FR-LAB`), Radiology (`FR-RAD`), Pharmacy (`FR-PHM`), Blood Bank (`FR-BBK`), Portal (`FR-POR`), Telemedicine (`FR-TEL`), Rural (`FR-RUR`), MRD (`FR-MRD`), Public Web (`FR-WEB`) | Developer B (full-stack; A reviews migrations/shared boundaries) | Clinical, diagnostic, pharmacy, portal, and public endpoints, UI, and domain events |
| Billing (`FR-BIL`), Payments (`FR-PAY`), Insurance (`FR-INS`), Schemes (`FR-GOV`), Finance (`FR-FIN`), HR (`FR-HR`, `FR-ATT`), Payroll (`FR-PRL`), Procurement (`FR-PRO`), Inventory (`FR-INV`), Assets (`FR-AST`), Housekeeping/Diet/CSSD (`FR-HSK`, `FR-DIE`, `FR-CSSD`), Ambulance (`FR-AMB`), Mortuary (`FR-MOR`), Communications (`FR-COM`), Quality (`FR-QLT`), Reporting (`FR-RPT`) | Developer A (full-stack; B reviews shared UI usage) | ERP, revenue, support, communications, quality, and reporting endpoints, UI, and events |
| `FR-RPT` (Enterprise, Clinical & Operational Reporting) | Developer A (consumes clinical read contracts from B) | KPIs, statutory, financial, and clinical operational reports across domains |
| Cross-domain charge posting (`billing.charge_requested.v1`) | Developer B clinical services originate; Developer A owns billing ledger | B emits chargeable source event; A validates tariff and posts invoice line; B never writes billing tables |
| Identity and patient scope | Shared IAM (`A`); Developer B owns `FR-PAT` record | All modules reference canonical patient UUID and enforce server-side scope |
| Employee identity | Shared stable identifier contract; Developer A owns `FR-HR` master | B may reference employee/doctor UUID read-only via IAM/HR contract |

### 2.3 Cross-domain service rules

- A module may call another module only through its published application-service contract or versioned API/event contract ([contracts/events/integration_register.md](../../contracts/events/integration_register.md)).
- Do not import another domain's private ORM models, serializers, querysets, or internal utility modules.
- No direct writes across domain-owned tables.
- No circular app dependencies.
- Cross-domain events carry stable UUID references and a schema version.
- Synchronous service calls are reserved for decisions that must be known before committing the originating operation. Durable notifications and downstream work use the outbox.
- Developer B clinical/diagnostic/pharmacy services may request a billable service posting using the shared charge-posting contract. Developer A (`FR-BIL`) validates the service code, tariff, payer context, and duplicate source reference before creating a billing record.
- Developer A ERP services must not infer clinical completion solely from a payment or invoice event.
- Shared backend changes (`config/`, `iam`, `common`, `integration`) require Developer A approval; shared frontend changes (`app/`, `components/`, `styles/`, `lib/`) require Developer B approval; `/contracts/` changes require both owners' review before merge.

---

## 3. API conventions

### 3.1 Transport and serialization

| Concern | Contract |
|---|---|
| Protocol | HTTPS in all non-local environments |
| Base path | `/api/v1/` |
| Content type | `application/json; charset=utf-8` |
| Response type | JSON, except authorized file download and explicitly documented export streams |
| Character encoding | UTF-8 |
| Date | ISO 8601 calendar date `YYYY-MM-DD` |
| Timestamp | ISO 8601 with explicit UTC offset; persist timezone-aware timestamps |
| Hospital timezone | `Asia/Kolkata`; display local time, retain timezone-aware server values |
| Currency | INR; decimal strings in API payloads for monetary values |
| Identifiers | UUID strings unless an externally mandated identifier format applies |
| Boolean | JSON boolean |
| Nullability | Explicit; absent and null are not interchangeable |
| API version | URL version; breaking changes require a new major path |
| Unknown fields | Reject or explicitly ignore according to endpoint schema; never silently accept unvalidated business fields |
| Decimal precision | Decimal strings; never use binary floating-point for money |
| Search | Explicit allow-listed query parameters |
| Pagination | Cursor or page-number contract documented per collection; default and maximum limits enforced |
| Sorting | Allow-listed field names and direction only |

### 3.2 Success response envelope

All JSON success responses use the following conceptual shape:

| Field | Type | Requirement | Meaning |
|---|---|---|---|
| `data` | Object or array | Required | Resource, collection, or action result |
| `meta` | Object | Required | Request and pagination metadata |
| `meta.request_id` | String | Required | Correlation identifier for support and logs |
| `meta.timestamp` | Timestamp | Required | Response generation time |
| `meta.pagination` | Object/null | Collection responses | Current page/cursor, page size, next/previous indicators, and total only when safely available |
| `links` | Object/null | Optional | Canonical self/related links where useful |

### 3.3 Error response envelope

| Field | Type | Requirement | Meaning |
|---|---|---|---|
| `error.code` | String | Required | Stable machine-readable code |
| `error.message` | String | Required | Safe user-facing summary |
| `error.details` | Array/object | Optional | Field-level validation or safe domain detail |
| `error.request_id` | String | Required | Correlation ID |
| `error.retryable` | Boolean | Required | Whether retry may be appropriate |
| `error.field_errors` | Object | Optional | Form field errors |
| `error.conflict_resource` | Object | Optional | Safe identifier/status of conflicting resource |

Never return stack traces, SQL, internal file paths, secrets, access tokens, raw clinical notes, or another patient's details in an error.

### 3.4 HTTP status mapping

| Status | Use |
|---|---|
| 200 | Successful read, update, or action with immediate result |
| 201 | Resource created |
| 202 | Accepted asynchronous processing |
| 204 | Successful operation with no response body |
| 400 | Malformed request or business validation failure |
| 401 | Missing, invalid, expired, or revoked authentication |
| 403 | Authenticated user lacks role, department, patient, or action scope |
| 404 | Resource not found within caller's authorized visibility |
| 405 | Method not supported |
| 409 | Duplicate, invalid state transition, version conflict, allocation conflict, or idempotency conflict |
| 413 | Payload too large |
| 415 | Unsupported media type |
| 422 | Structurally valid request that violates a domain rule, where the API uses this distinction consistently |
| 429 | Rate limit exceeded |
| 500 | Unexpected server failure; response must not expose internals |
| 503 | Temporarily unavailable dependency or maintenance condition |

### 3.5 Standard query parameters

| Parameter | Type | Meaning |
|---|---|---|
| `page` | Positive integer | Page number where page pagination is used |
| `page_size` | Positive integer | Requested page size, capped by server |
| `cursor` | Opaque string | Cursor where cursor pagination is used |
| `search` | String | Domain-approved search expression |
| `ordering` | String | Allow-listed field, optional `-` descending prefix |
| `status` | Repeated or comma-separated string | Allow-listed statuses |
| `from` | Date/timestamp | Inclusive lower bound |
| `to` | Date/timestamp | Inclusive or exclusive upper bound documented by endpoint; default inclusive date range |
| `department_id` | UUID | Department filter if user has access |
| `doctor_id` | UUID | Doctor filter if user has access |
| `patient_id` | UUID | Patient filter only when caller has patient scope |
| `include` | String list | Explicit allow-listed expansions only |

### 3.6 Idempotency

Required for payment capture/recording, refund requests, pharmacy dispensing, stock receipts/issues/adjustments, charge posting, invoice generation from source events, bed allocation, blood issue, and other operations that must not duplicate on retry.

| Header | Contract |
|---|---|
| `Idempotency-Key` | Required for designated POST action endpoints; client-generated high-entropy key |
| Key scope | Authenticated principal + endpoint operation + key |
| Retention | Configurable; financial keys retained according to approved audit/retention policy |
| Same key, same payload | Return the original result without repeating the side effect |
| Same key, different payload | Return 409 `IDEMPOTENCY_PAYLOAD_CONFLICT` *(reconciles draft alias `IDEMPOTENCY_KEY_REUSED`)* |
| Concurrent same key | One operation executes (`in_progress` claim); concurrent identical callers return deterministic `409 IDEMPOTENCY_REQUEST_IN_PROGRESS` (`retryable: true`) |
| Client timeout | Client retries with the same key, never a new key for the same intended operation |

### 3.7 Optimistic concurrency

Mutable resources that can be edited concurrently expose `version` or an `ETag`. Update requests include `If-Match` or `expected_version`. A stale update returns 409 `VERSION_CONFLICT` with a safe refresh instruction. Clinical finalized records and posted financial records are not edited in place; they use amendment, reversal, credit/debit adjustment, or other approved correction workflows.

### 3.8 Audit and request tracing

Every authenticated request receives a request ID. Important reads and all sensitive writes record user, role snapshot, action, resource reference, timestamp, outcome, reason where required, source IP/device/session context where permitted, and correlation ID. Clinical-record access, financial transactions, permission changes, data exports, login history, and administrative configuration changes must be auditable, matching FR-SYS.

---

## 4. Authentication, identity and access APIs

### 4.1 Authentication endpoints

| Method | Endpoint | Purpose | Owner |
|---|---|---|---|
| POST | `/auth/login/` | Authenticate user | Shared |
| POST | `/auth/logout/` | End session | Shared |
| POST | `/auth/refresh/` | Refresh session/credential where configured | Shared — proposed |
| GET | `/auth/me/` | Current user profile and permitted context | Shared — proposed |
| GET | `/auth/permissions/` | Effective permissions and permitted navigation | Shared — proposed |
| POST | `/auth/password/change/` | Change password | Shared — proposed |
| POST | `/auth/password/reset/request/` | Initiate approved reset flow | Shared — proposed |
| POST | `/auth/password/reset/confirm/` | Complete approved reset flow | Shared — proposed |
| GET | `/auth/sessions/` | View own active sessions | Shared — proposed |
| DELETE | `/auth/sessions/{session_id}/` | Revoke own session, subject to policy | Shared — proposed |

### 4.2 Login request and response

| Field | Type | Required | Notes |
|---|---|---|---|
| `username` | String | Yes | Hospital-issued username or approved login identifier |
| `password` | String | Yes | Never logged |
| `device_label` | String | No | Human-readable device label |
| `mfa_challenge` | String | Conditional | Required only if MFA challenge is enabled |

Successful response includes user ID, display name, role assignments, department context, session expiry, and configured credential/session data. Do not return password hashes, internal permission tables, or privileged secrets.

Authentication requirements:
- Shared IAM owns account lockout, session invalidation, password policy, MFA policy and login history.
- Privileged accounts must follow the approved stronger authentication policy.
- Permission changes invalidate or refresh affected permission caches.
- Logout revokes the server-side session/refresh credential and records an audit event.
- A user with no permitted department/patient scope receives no broader access by default.
- Login failures must not reveal whether a username exists.

### 4.3 User administration endpoints

| Method | Endpoint | Purpose | Owner |
|---|---|---|---|
| GET | `/users/` | Search users | Shared |
| POST | `/users/` | Create user | Shared |
| GET | `/users/{id}/` | User details | Shared |
| PATCH | `/users/{id}/` | Update allowed profile/account fields | Shared |
| POST | `/users/{id}/activate/` | Activate account | Shared |
| POST | `/users/{id}/deactivate/` | Deactivate account | Shared |
| GET | `/iam/roles/` | List roles *(canonical; supersedes `/roles/`)* | Shared (`A`) |
| GET | `/iam/permissions/` | List permission catalogue *(canonical; supersedes `/permissions/`)* | Shared (`A`) |
| PUT | `/users/{id}/roles/` | Assign approved roles | Shared |
| GET | `/users/{id}/access-history/` | Authorized access history | Shared |
| POST | `/access/break-glass/` | Request emergency access | Shared |
| POST | `/access/break-glass/{id}/close/` | Close/review emergency access | Shared |

Only authorized administrators may manage users and roles. IT administration does not automatically grant unrestricted clinical record access. Break-glass access requires a reason, narrow scope, expiry, prominent indication, and retrospective review.

---

## 5. Patient identity and registration APIs — Member A

### 5.1 Patient endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/patients/` | Authorized patient search |
| POST | `/patients/` | Register patient (**mandatory `Idempotency-Key` for all callers incl. direct API clients `G2-F03`**) |
| GET | `/patients/{id}/` | Patient details |
| PATCH | `/patients/{id}/` | Update permitted demographic/contact fields |
| GET | `/patients/{id}/identifiers/` | Identifiers and aliases |
| POST | `/patients/{id}/identifiers/` | Add verified identifier |
| GET | `/patients/{id}/contacts/` | Guardian/attendant/contact details |
| POST | `/patients/{id}/contacts/` | Add contact/guardian |
| GET | `/patients/{id}/consents/` | Consent history |
| POST | `/patients/{id}/consents/` | Record consent |
| GET | `/patients/{id}/timeline/` | Authorized patient timeline |
| GET | `/patients/duplicate-candidates/` | Search possible duplicate records |
| POST | `/patients/{id}/merge-requests/` | Request duplicate merge |
| POST | `/patient-merge-requests/{id}/approve/` | Approve merge under segregation of duties |
| POST | `/patients/{id}/temporary-identifiers/` | Create temporary identity for emergency workflow |
| POST | `/temporary-identifiers/{id}/reconcile/` | Reconcile temporary identity to canonical patient |

### 5.2 Patient registration contract

Minimum payload categories:
- Patient name and demographic details as collected by hospital policy.
- Date of birth or age representation, with source/accuracy indicator where exact date is unknown.
- Sex/gender fields as approved by hospital policy and applicable forms.
- Mobile/email when available; absence of mobile/email must not prevent registration where the workflow permits.
- Address, guardian/attendant details, emergency contact, and relevant communication preferences.
- Consent records and identity evidence metadata where required.
- Registration channel and registering staff attribution.

The API must not invent mandatory email/mobile requirements. Rural and assisted workflows must support a patient without a smartphone or email address.

### 5.3 Duplicate and merge safety

- Search supports approved combinations of UHID, name, phone, date of birth/age, and other approved identifiers.
- Candidate matching is advisory; it must not automatically merge patients.
- A merge requires authorized review, reason, source/target selection, and an auditable decision.
- Preserve prior UHID/identifier aliases and references.
- Repoint relationships through a controlled transaction or durable merge mapping; do not destroy clinical history.
- A merge must be reversible through a governed correction process where technically and legally possible.
- Emergency treatment must not be blocked while routine identity reconciliation is pending.

---

## 6. Appointment, schedule and queue APIs — Member A

### 6.1 Appointment and schedule endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/doctors/` | Search authorized doctor directory |
| GET | `/doctors/{id}/` | Doctor profile |
| GET | `/doctors/{id}/schedules/` | View configured schedule |
| POST | `/doctor-schedules/` | Create schedule |
| PATCH | `/doctor-schedules/{id}/` | Update schedule |
| GET | `/appointments/` | Search appointments |
| POST | `/appointments/` | Create appointment |
| GET | `/appointments/{id}/` | Appointment details |
| PATCH | `/appointments/{id}/` | Update allowed appointment fields |
| POST | `/appointments/{id}/confirm/` | Confirm appointment |
| POST | `/appointments/{id}/reschedule/` | Reschedule |
| POST | `/appointments/{id}/cancel/` | Cancel with reason (**mandatory `Idempotency-Key` for all callers incl. direct API clients `G2-F04`**) |
| POST | `/appointments/{id}/check-in/` | Patient arrival/check-in |
| POST | `/appointments/{id}/complete/` | Mark completed |
| GET | `/appointments/availability/` | Search available slots |

### 6.2 Queue endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/queue/boards/` | Authorized queue boards |
| GET | `/queue/tokens/` | Search tokens |
| POST | `/queue/tokens/` | Generate token |
| GET | `/queue/tokens/{id}/` | Token details |
| POST | `/queue/tokens/{id}/call/` | Call patient |
| POST | `/queue/tokens/{id}/recall/` | Recall token |
| POST | `/queue/tokens/{id}/start/` | Start service |
| POST | `/queue/tokens/{id}/hold/` | Hold token |
| POST | `/queue/tokens/{id}/complete/` | Complete token |
| POST | `/queue/tokens/{id}/skip/` | Skip with reason |
| POST | `/queue/tokens/{id}/transfer/` | Transfer to another queue |
| GET | `/queue/boards/{department_id}/display/` | Public-safe display projection *(canonical param; supersedes `{id}`)* |

Queue status values are implementation-controlled and must be documented in the state machine. Proposed values: `waiting`, `called`, `recalled`, `in_service`, `on_hold`, `skipped`, `transferred`, `completed`, `cancelled`, and `no_show`. `display_token` MUST be server-generated from approved `QueueSequence`, and optional `counter_label` on `/call/`, `/recall/`, or `/queue/tokens/` MUST match an authorized, configured hospital room/counter allow-list for the token's department & caller scope (`400 VALIDATION_ERROR` with zero echo of rejected patient strings; regex/`maxLength` alone does not prove zero PHI). Public display projections must not reveal diagnosis, phone number, full patient name, or other confidential information.

### 6.3 Concurrency

- Slot booking must lock or otherwise atomically reserve the slot.
- Prevent double booking of a doctor/slot where the configured scheduling rule disallows it.
- Token generation must be atomic and unique within the configured queue/date/sequence scope.
- Queue actions must validate the current state transition and user department assignment.
- Repeated actions with the same idempotency key must not create duplicate tokens or duplicate state transitions.

---

## 7. OPD, encounter and EMR APIs — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/encounters/` | Search encounters |
| POST | `/encounters/` | Create clinical encounter |
| GET | `/encounters/{id}/` | Encounter details |
| PATCH | `/encounters/{id}/` | Update permitted draft fields |
| POST | `/encounters/{id}/start/` | Start consultation |
| POST | `/encounters/{id}/complete/` | Complete encounter |
| GET | `/encounters/{id}/diagnoses/` | Encounter diagnoses |
| POST | `/encounters/{id}/diagnoses/` | Add diagnosis |
| PATCH | `/diagnoses/{id}/` | Update draft diagnosis |
| GET | `/patients/{id}/clinical-summary/` | Authorized clinical summary |
| GET | `/patients/{id}/allergies/` | Allergy list |
| POST | `/patients/{id}/allergies/` | Record allergy |
| PATCH | `/allergies/{id}/` | Correct/update allergy under audit |
| GET | `/encounters/{id}/notes/` | Clinical notes |
| POST | `/encounters/{id}/notes/` | Create clinical note |
| POST | `/clinical-notes/{id}/finalize/` | Finalize note |
| POST | `/clinical-notes/{id}/amendments/` | Add amendment without overwriting final note |
| GET | `/clinical-notes/{id}/versions/` | Version history |
| GET | `/patients/{id}/observations/` | Authorized observations |
| POST | `/nursing/observations/` | Record nursing observation (canonical route in §11 `FR-NUR`; linked here for OPD review) |
| POST | `/encounters/{id}/observations/` | Record encounter observation |
| GET | `/patients/{id}/problem-list/` | Authorized problem list |

### 7.1 Encounter request fields

| Field | Type | Required | Notes |
|---|---|---|---|
| `patient_id` | UUID | Yes | Canonical patient reference |
| `appointment_id` | UUID/null | No | Link to appointment if applicable |
| `department_id` | UUID | Yes | Must be within user scope |
| `doctor_id` | UUID | Conditional | Required according to encounter workflow |
| `encounter_type` | String | Yes | Approved type such as OPD, emergency, inpatient review |
| `started_at` | Timestamp | Server/controlled | Server timestamp preferred |
| `reason_for_visit` | String | Workflow dependent | Clinical text; protect in logs |
| `source_reference` | String/null | No | External or originating workflow reference |

### 7.2 Clinical finalization

- Draft notes may be edited by authorized authors.
- Finalized notes are immutable.
- Corrections use an amendment resource with reason, author, timestamp, and reference to the original version.
- Preserve original content and version chain.
- Do not silently overwrite signed/finalized prescriptions, diagnoses, results, or discharge summaries.
- A clinical amendment must not rewrite an already posted invoice or payment; billing correction follows Member B adjustment rules.

---

## 8. Prescription APIs — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/prescriptions/` | Search prescriptions |
| POST | `/prescriptions/` | Create prescription (source endpoint) |
| GET | `/prescriptions/{id}/` | Prescription detail |
| PATCH | `/prescriptions/{id}/` | Edit draft prescription only |
| POST | `/prescriptions/{id}/authorize/` | Prescriber authorization |
| POST | `/prescriptions/{id}/finalize/` | Finalize prescription |
| POST | `/prescriptions/{id}/cancel/` | Cancel with reason |
| POST | `/prescriptions/{id}/amendments/` | Controlled amendment |
| GET | `/prescriptions/{id}/print/` | Authorized printable representation |
| GET | `/prescriptions/{id}/dispensing-status/` | Dispensing status from pharmacy contract |

Prescription item fields include medicine reference/name, strength, dosage, route, frequency, duration, quantity, special instructions, prescriber and prescription date. Allergy warning display and clinician-approved medication alerts are required. The system must not independently prescribe or replace professional clinical judgment. Only authorized prescribers may finalize prescriptions; pharmacy receives the approved prescription with correct patient and encounter references.

---

## 9. Emergency and casualty APIs — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/emergency/encounters/` | Search emergency encounters |
| POST | `/emergency/encounters/` | Create emergency encounter |
| GET | `/emergency/encounters/{id}/` | Encounter detail |
| POST | `/emergency/encounters/{id}/triage/` | Record triage |
| POST | `/emergency/encounters/{id}/observations/` | Record emergency observations |
| POST | `/emergency/encounters/{id}/orders/` | Record approved emergency order |
| POST | `/emergency/encounters/{id}/disposition/` | Record admission/referral/transfer/discharge decision |
| POST | `/emergency/encounters/{id}/identity-reconciliation/` | Link temporary identity to canonical patient |
| GET | `/emergency/boards/` | Authorized emergency board |

Emergency workflows support temporary patient identification, arrival/referral information, triage priority, assessment, vitals, medication/investigation orders, procedures, medico-legal documentation where applicable, emergency bed management, disposition and identity reconciliation. Unidentified emergency patients must be eligible for an encounter without waiting for routine registration or payment completion.

Triage categories, clinical escalation thresholds, and emergency priority semantics require hospital clinical approval. The API must store the value and the recording professional; it must not independently make triage or treatment decisions.

---

## 10. Inpatient, ward and bed APIs — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/admissions/` | Search admissions |
| POST | `/admissions/` | Create admission (source endpoint) |
| GET | `/admissions/{id}/` | Admission detail |
| PATCH | `/admissions/{id}/` | Update permitted draft admission data |
| POST | `/admissions/{id}/approve/` | Approve admission |
| POST | `/admissions/{id}/transfer/` | Transfer patient |
| POST | `/admissions/{id}/discharge-initiation/` | Initiate discharge |
| POST | `/admissions/{id}/discharge/` | Complete clinical discharge workflow |
| POST | `/admissions/{id}/administrative-close/` | Close after required financial/admin checks |
| GET | `/wards/` | List wards |
| GET | `/rooms/` | List rooms |
| GET | `/beds/` | Search beds |
| GET | `/beds/availability/` | Bed availability (source endpoint) |
| GET | `/beds/{id}/` | Bed detail |
| POST | `/beds/{id}/reserve/` | Reserve bed |
| POST | `/beds/{id}/allocate/` | Allocate bed |
| POST | `/beds/{id}/release/` | Release bed after required checks |
| POST | `/beds/{id}/block/` | Block for cleaning/maintenance/isolation |
| POST | `/beds/{id}/unblock/` | Unblock with authorization |
| GET | `/admissions/{id}/bed-history/` | Bed allocation history |

Admission statuses explicitly identified in the source: `requested`, `admitted`, `transferred`, `discharge initiated`, `discharged`, `cancelled`, and `deceased` where applicable. Bed statuses explicitly identified in the source: `available`, `reserved`, `occupied`, `cleaning`, `isolation-blocked`, and `maintenance-blocked`.

Bed allocation is a high-contention operation:
- Use a database transaction and row-level locking or equivalent atomic reservation.
- Verify bed status, active allocation, ward restrictions, isolation constraints, and admission status within the transaction.
- Enforce one active patient allocation per bed.
- A conflict returns 409 `BED_NOT_AVAILABLE` with no patient data leakage.
- A transfer must not leave both old and new beds active for the same admission unless the hospital explicitly models temporary dual occupancy.
- Release only after required clinical/administrative checks and cleaning-state transition rules.

---

## 11. Nursing and ICU APIs — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/nursing/assignments/` | Assigned patient list |
| GET | `/nursing/patients/{patient_id}/dashboard/` | Authorized nursing view |
| POST | `/nursing/assessments/` | Initial nursing assessment |
| POST | `/nursing/observations/` | Record observations |
| GET | `/nursing/observations/` | Search observations |
| POST | `/nursing/care-plans/` | Create care plan |
| PATCH | `/nursing/care-plans/{id}/` | Update permitted care plan |
| POST | `/nursing/medication-administrations/` | Record medication administration |
| POST | `/nursing/intake-output/` | Record intake/output |
| POST | `/nursing/pain-assessments/` | Record pain assessment |
| POST | `/nursing/fall-risk-assessments/` | Record fall-risk assessment |
| POST | `/nursing/handovers/` | Record handover |
| POST | `/nursing/shift-notes/` | Record shift note |
| POST | `/nursing/escalations/` | Escalate to treating doctor |
| POST | `/nursing/discharge-checklists/` | Record discharge checklist |
| GET | `/icu/board/` | Authorized ICU dashboard |
| POST | `/icu/observations/` | Record ICU observations |
| POST | `/icu/progress-notes/` | Record ICU progress note |
| POST | `/icu/support-records/` | Record ventilation/oxygen support documentation |
| POST | `/icu/infusions/` | Record medication/infusion documentation |
| POST | `/icu/critical-events/` | Record critical event |
| POST | `/icu/handovers/` | Record ICU handover |
| POST | `/icu/transfers/` | Record ICU transfer/discharge workflow |

Observation fields must support the source-required temperature, pulse, respiratory rate, blood pressure, oxygen saturation, weight and other hospital-approved observations. Each observation records patient, encounter/admission, author, timestamp, units, value, and source where relevant. Device integration and automated clinical alerts are not assumed; source says these require separate clinical and technical validation.

---

## 12. OT, maternity and newborn APIs — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/ot/theatres/` | List theatres |
| GET | `/ot/availability/` | Theatre availability |
| GET | `/ot/schedules/` | Surgery schedule search |
| POST | `/ot/schedules/` | Schedule surgery |
| PATCH | `/ot/schedules/{id}/` | Update draft schedule |
| POST | `/ot/schedules/{id}/confirm/` | Confirm schedule |
| POST | `/ot/schedules/{id}/cancel/` | Cancel with reason |
| POST | `/ot/schedules/{id}/checklists/` | Record surgical checklist |
| POST | `/ot/procedures/` | Record procedure |
| POST | `/ot/procedures/{id}/finalize/` | Finalize procedure record |
| GET | `/maternity/episodes/` | Search maternity episodes |
| POST | `/maternity/episodes/` | Create maternity episode |
| GET | `/maternity/episodes/{id}/` | Maternity detail |
| POST | `/maternity/episodes/{id}/assessments/` | Record assessment |
| POST | `/maternity/episodes/{id}/delivery-records/` | Record delivery |
| POST | `/newborns/` | Register newborn |
| GET | `/newborns/{id}/` | Newborn record |
| POST | `/newborns/{id}/observations/` | Record newborn observations |
| POST | `/newborns/{id}/mother-links/` | Link newborn to mother under identity checks |

The source identifies surgery scheduling, theatre availability, surgeon/assistant allocation, anaesthetist allocation, and maternity/newborn management. Clinical checklists, delivery record fields, newborn identity and mother-link validation require approval by the hospital's clinical leads before production use.

---

## 13. Laboratory Information System APIs — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/lab/tests/` | Search test catalogue |
| POST | `/lab/tests/` | Create/configure test catalogue entry |
| PATCH | `/lab/tests/{id}/` | Update approved catalogue fields |
| GET | `/lab/orders/` | Search laboratory orders |
| POST | `/lab/orders/` | Create laboratory order (source endpoint) |
| GET | `/lab/orders/{id}/` | Order detail |
| POST | `/lab/orders/{id}/collect/` | Record sample collection |
| POST | `/lab/orders/{id}/receive/` | Record sample receipt |
| POST | `/lab/orders/{id}/reject-sample/` | Reject sample with reason |
| GET | `/lab/samples/` | Search samples |
| GET | `/lab/samples/{id}/` | Sample details |
| POST | `/lab/results/` | Record laboratory result (source endpoint) |
| GET | `/lab/results/{id}/` | Result detail |
| PATCH | `/lab/results/{id}/` | Edit draft result only |
| POST | `/lab/results/{id}/verify/` | Authorized verification |
| POST | `/lab/results/{id}/approve/` | Authorized approval/release |
| POST | `/lab/results/{id}/amendments/` | Controlled post-release amendment |
| GET | `/lab/orders/{id}/report/` | Authorized report |
| GET | `/lab/worklists/` | Department worklist |

The source requires test volumes, pending investigations and turnaround reporting; sample and result handling; and prevention of unapproved result release. A result is not released until the configured authorized verification/approval process completes. Critical-result notification must identify only the authorized recipient and must not expose values in a public queue event.

---

## 14. Radiology APIs — Member A (`FR-RAD`, Complete Scope: Sprint 3 Option B)

> **Task 03D Reconciliation:** Full request/response contracts, JPEG/PNG/PDF security validation rules, ReportLab PDF rendering, DICOM/PACS adapter boundary, and `FR-EMR`/`FR-POR`/`FR-BIL` linkages are specified in [07_diagnostic_imaging_and_radiology.md](07_diagnostic_imaging_and_radiology.md) §5–§7 and [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md).

| Method | Endpoint | Purpose |
|---|---|---|
| GET, POST, PATCH | `/radiology/modalities/` | List and configure modalities (`XRAY`, `US`, `CT`, `MRI`, custom) |
| GET, POST, PATCH | `/radiology/services/` | Configure imaging services, `INR` catalog link, and patient prep instructions |
| GET | `/radiology/orders/` | Search imaging orders |
| POST | `/radiology/orders/` | Create imaging order (`encounter_id` / `admission_id` + prep snapshot) |
| GET | `/radiology/orders/{id}/` | Order detail with prep instructions and status timeline |
| POST | `/radiology/orders/{id}/schedule/` | Schedule study slot/room |
| POST | `/radiology/orders/{id}/perform/` | Record `in_progress` / `performed` completion |
| POST | `/radiology/orders/{id}/cancel/` | Cancel order prior to `performed` with reason |
| POST | `/radiology/reports/` | Create draft findings & impression (`R-09`) |
| PATCH | `/radiology/reports/{id}/` | Edit draft report |
| POST | `/radiology/reports/{id}/approve/` | Approve & release (`final`, sets `approved_at` & `released_at`; `/finalize/` alias) |
| POST, GET | `/radiology/reports/{id}/amendments/` | Issue immutable corrected version (`amended`) & inspect version history |
| GET | `/radiology/reports/{id}/print/` | Stream ReportLab PDF (`DRAFT` watermark if internal unapproved) |
| GET | `/radiology/orders/{id}/attachments/` | Authorized attachment metadata (multiple files per order) |
| POST | `/radiology/orders/{id}/attachments/` | Upload JPEG/PNG/PDF attachment through quarantined `document_files` service |
| GET | `/radiology/attachments/{id}/preview/` | Authorized `inline` preview stream (RBAC, scan-clean, patient-release gated) |
| GET | `/radiology/attachments/{id}/download/` | Authorized `attachment` download stream + audit event |

PACS/DICOM integration is subject to available infrastructure and approved scope (`NullPACSAdapter` default; optional `Orthanc`/`DICOMweb`/`OHIF` boundary). The API must not claim a live PACS integration until the vendor, endpoint, DICOM workflow, network/security controls, and test evidence are confirmed.

---

## 15. Blood bank APIs — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/blood-bank/donors/` | Search donors |
| POST | `/blood-bank/donors/` | Register donor |
| POST | `/blood-bank/donations/` | Record donation |
| POST | `/blood-bank/tests/` | Record screening/testing |
| GET | `/blood-bank/units/` | Search component inventory |
| POST | `/blood-bank/units/` | Register blood component unit |
| GET | `/blood-bank/requests/` | Search requests |
| POST | `/blood-bank/requests/` | Create blood request |
| POST | `/blood-bank/requests/{id}/crossmatch/` | Record cross-match documentation |
| POST | `/blood-bank/requests/{id}/authorize-issue/` | Record authorized issue approval |
| POST | `/blood-bank/requests/{id}/issue/` | Issue component |
| POST | `/blood-bank/units/{id}/return/` | Record return |
| POST | `/blood-bank/units/{id}/dispose/` | Record disposal |
| POST | `/blood-bank/transfusions/` | Record transfusion documentation |

This domain is conditional on the hospital's licensed blood bank or blood storage operations. Unit traceability is required from receipt/collection through issue, transfusion, return or disposal. Compatibility decisions remain with authorized professionals under approved procedures; the software records decisions and controls workflow, not clinical compatibility judgment.

---

## 16. Pharmacy APIs — Member B

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/pharmacy/medicines/` | Search medicine master |
| POST | `/pharmacy/medicines/` | Create medicine master |
| GET | `/pharmacy/medicines/{id}/` | Medicine detail |
| PATCH | `/pharmacy/medicines/{id}/` | Update permitted master fields |
| GET | `/pharmacy/batches/` | Search batches |
| POST | `/pharmacy/receipts/` | Receive medicine stock |
| GET | `/pharmacy/stock/` | Authorized stock view |
| POST | `/pharmacy/dispensations/` | Dispense medicine (source endpoint) |
| GET | `/pharmacy/dispensations/{id}/` | Dispensing detail |
| POST | `/pharmacy/dispensations/{id}/partial/` | Record partial dispensing |
| POST | `/pharmacy/returns/` | Record medicine return |
| POST | `/pharmacy/stock-adjustments/` | Request stock adjustment |
| POST | `/pharmacy/stock-adjustments/{id}/approve/` | Approve adjustment |
| POST | `/pharmacy/batches/{id}/quarantine/` | Quarantine/recall batch |
| POST | `/pharmacy/batches/{id}/release/` | Release quarantine with approval |
| GET | `/pharmacy/alerts/` | Low-stock, near-expiry, expired alerts |
| GET | `/pharmacy/reports/sales/` | Sales report |
| GET | `/pharmacy/reports/stock/` | Stock/expiry/movement report |

Medicine master fields from the source: medicine code, generic name, brand name, strength, dosage form, manufacturer, category, unit, batch number, expiry date, purchase price, selling price, applicable tax and stock quantity.

Rules:
- Do not dispense expired, recalled, quarantined, or otherwise ineligible stock.
- Maintain batch-level traceability.
- Support prescription-based dispensing, partial dispensing, inpatient issue, returns, approved adjustments, low-stock alerts, near-expiry alerts, expired-stock segregation, recall/quarantine, pharmacy billing and valuation.
- Use FEFO where approved by hospital pharmacy policy; make the batch-selection rule configurable and auditable.
- Dispensing is idempotent and transactionally reserves/decrements batch quantities.
- Validate prescription authorization and patient identity before dispensing where the workflow requires a prescription.

---

## 17. Billing and invoicing APIs — Member B

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/admin/tariffs/` | View authorized tariff catalogue *(canonical `FR-ADM`; supersedes `/billing/tariffs/`)* |
| GET | `/admin/tariffs/resolve/` | Authoritative active tariff lookup (`INR`) |
| POST | `/admin/tariffs/` | Configure tariff with approval *(canonical `FR-ADM`; supersedes `/billing/tariffs/`)* |
| PATCH | `/admin/tariffs/{id}/` | Update effective-dated tariff *(canonical `FR-ADM`; supersedes `/billing/tariffs/{id}/`)* |
| GET | `/billing/invoices/` | Search invoices *(canonical namespace; supersedes `/invoices/`)* |
| POST | `/billing/invoices/` | Generate invoice from charges *(canonical namespace; supersedes `/invoices/`)* |
| GET | `/billing/invoices/{id}/` | Invoice detail *(canonical namespace; supersedes `/invoices/{id}/`)* |
| GET | `/billing/invoices/{id}/items/` | Invoice lines *(canonical namespace; supersedes `/invoices/{id}/items/`)* |
| POST | `/billing/invoices/{id}/items/` | Add permitted draft line *(canonical namespace; supersedes `/invoices/{id}/items/`)* |
| POST | `/billing/invoices/{id}/finalize/` | Finalize invoice *(canonical namespace; supersedes `/invoices/{id}/finalize/`)* |
| POST | `/billing/invoices/{id}/cancel/` | Cancel only under approval and policy *(canonical namespace; supersedes `/invoices/{id}/cancel/`)* |
| POST | `/billing/invoices/{id}/credit-notes/` | Create credit adjustment *(canonical namespace; supersedes `/invoices/{id}/credit-notes/`)* |
| POST | `/billing/invoices/{id}/debit-notes/` | Create debit adjustment *(canonical namespace; supersedes `/invoices/{id}/debit-notes/`)* |
| GET | `/billing/invoices/{id}/print/` | Printable invoice *(canonical namespace; supersedes `/invoices/{id}/print/`)* |
| GET | `/billing/charges/` | List/filter billing charge requests *(supports `?status=pending`; consolidates `/billing/charges/pending/`)* |
| POST | `/billing/charges/` | Authorized manual billing charge intake (`Idempotency-Key`) |
| GET | `/billing/reconciliation/rejected/` | List failed/rejected DLQ inbox charge events |
| POST | `/billing/reconciliation/inbox/{inbox_id}/replay/` | Reconcile/replay rejected charge event *(canonical; supersedes `/billing/charges/{source_event_id}/reconcile/`)* |
| GET | `/billing/discounts/` | Search discount requests |
| POST | `/billing/discounts/` | Request discount |
| POST | `/billing/discounts/{id}/approve/` | Approve discount |
| POST | `/billing/discounts/{id}/reject/` | Reject discount |

Invoice fields required by source: invoice number, patient ID, encounter/admission ID, billing date, service items, quantity, unit price, gross amount, discounts, applicable taxes, net amount, paid amount, payer allocation and outstanding balance.

Calculation contract:
- Gross amount = sum of quantity multiplied by applicable unit price.
- Net invoice amount = gross amount minus approved discounts plus applicable taxes and charges.
- Outstanding balance = net invoice amount minus valid payment and credit allocations.

Billing requirements:
- Support OPD, IPD, laboratory, radiology, pharmacy, procedure/surgery, room/bed, nursing/service, package and emergency billing.
- Support consolidated patient invoices, advance adjustment, discounts/concessions, applicable tax, invoice cancellation, credit/debit adjustments, printing and outstanding tracking.
- Prevent duplicate billing for the same source service event.
- Finalized invoices are not silently edited or deleted.
- Member A sends a charge event with unique source reference; Member B validates tariff and posts or queues for reconciliation.
- Never create an invoice line solely because a client UI submits a price. Server tariff and authorization are authoritative.

---

## 18. Payment and refund APIs — Member B

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/payments/` | Search payments |
| POST | `/payments/` | Record payment (source endpoint) |
| GET | `/payments/{id}/` | Payment detail |
| POST | `/payments/{id}/allocate/` | Allocate payment to invoice(s) |
| POST | `/payments/{id}/reverse/` | Controlled reversal |
| GET | `/payments/{id}/receipt/` | Payment receipt |
| POST | `/refunds/` | Request refund (source endpoint) |
| GET | `/refunds/{id}/` | Refund detail |
| POST | `/refunds/{id}/approve/` | Approve refund |
| POST | `/refunds/{id}/reject/` | Reject refund |
| POST | `/refunds/{id}/process/` | Process approved refund |
| GET | `/cash-counters/` | Authorized counter list |
| POST | `/cash-counters/{id}/open-session/` | Open cashier session |
| POST | `/cash-counters/{id}/close-session/` | Close cashier session |
| GET | `/payments/reconciliation/` | Payment reconciliation queue |

Supported methods from source: cash, UPI, card, bank transfer, cheque, insurance settlement and approved credit arrangements. Full/partial payments, multiple methods, advances and receipts are required.

Financial safety:
- Require `Idempotency-Key` for payment and refund writes.
- A gateway callback must be signature-verified and deduplicated by provider transaction reference.
- A pending gateway transaction must be reconciled before creating a replacement charge.
- Payment allocation must not exceed valid allocatable amount.
- Refunds require approval and must not exceed eligible unrefunded captured value.
- Keep immutable payment ledger entries; corrections use reversal/adjustment entries, not destructive edits.
- Do not expose payment gateway secrets or full card data.
- Gateway/provider onboarding and supported payment flows require confirmation.

---

## 19. Insurance and government scheme APIs — Member B

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/insurance/insurers/` | Search insurers/TPAs |
| POST | `/insurance/insurers/` | Configure approved insurer |
| GET | `/insurance/policies/` | Search policy records |
| POST | `/insurance/policies/` | Record policy |
| GET | `/insurance/claims/` | Search claims |
| POST | `/insurance/claims/` | Create claim (source endpoint) |
| GET | `/insurance/claims/{id}/` | Claim detail |
| POST | `/insurance/claims/{id}/authorizations/` | Record authorization request/response |
| POST | `/insurance/claims/{id}/documents/` | Attach authorized claim documents |
| POST | `/insurance/claims/{id}/submit/` | Submit via approved channel |
| POST | `/insurance/claims/{id}/settlements/` | Record settlement |
| POST | `/insurance/claims/{id}/reconcile/` | Reconcile claim and payment |
| GET | `/schemes/` | List configured government schemes |
| POST | `/schemes/eligibility-checks/` | Record eligibility assessment |
| POST | `/schemes/benefit-authorizations/` | Record approved benefit authorization |
| GET | `/schemes/claims/` | Search scheme claims |

External insurer and government portal integration is subject to approved interfaces and onboarding. Where no integration exists, support controlled manual status and reference recording; do not represent manual recording as live portal connectivity.

---

## 20. Finance and accounting APIs — Member B

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/finance/accounts/` | Chart of accounts |
| POST | `/finance/accounts/` | Create account with approval |
| GET | `/finance/journals/` | Search journals |
| POST | `/finance/journals/` | Create draft journal |
| GET | `/finance/journals/{id}/` | Journal detail |
| POST | `/finance/journals/{id}/post/` | Post balanced journal |
| POST | `/finance/journals/{id}/reverse/` | Reverse posted journal |
| GET | `/finance/periods/` | Financial periods |
| POST | `/finance/periods/{id}/close/` | Close period with checks |
| GET | `/finance/ledger/` | Authorized ledger view |
| GET | `/finance/trial-balance/` | Trial balance |
| GET | `/finance/profit-loss/` | Profit and loss report |
| GET | `/finance/receivables/` | Receivables |
| GET | `/finance/payables/` | Payables |
| GET | `/finance/expenses/` | Expense search |
| POST | `/finance/expenses/` | Record expense |

Journal posting must balance debits and credits within the configured currency and accounting period. Posted journals are immutable; corrections use reversal and replacement entries. The exact chart of accounts, accounting periods, tax configuration and statutory mappings require approval by hospital finance leadership/accounting professionals.

---

## 21. HR, attendance and payroll APIs — Member B

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/hr/employees/` | Search employees |
| POST | `/hr/employees/` | Create employee |
| GET | `/hr/employees/{id}/` | Employee detail |
| PATCH | `/hr/employees/{id}/` | Update authorized employee fields |
| GET | `/admin/departments/` | Departments *(canonical `FR-ADM` master; supersedes `/hr/departments/`)* |
| GET | `/hr/designations/` | Designations |
| GET | `/hr/shifts/` | Shift definitions |
| POST | `/hr/shifts/` | Configure shift |
| GET | `/attendance/records/` | Search attendance |
| POST | `/attendance/records/` | Record attendance |
| POST | `/attendance/corrections/` | Request attendance correction |
| POST | `/attendance/corrections/{id}/approve/` | Approve correction |
| GET | `/hr/leaves/` | Search leave requests |
| POST | `/hr/leaves/` | Apply for leave |
| POST | `/hr/leaves/{id}/approve/` | Approve leave |
| POST | `/hr/leaves/{id}/reject/` | Reject leave |
| GET | `/payroll/structures/` | Salary structures |
| POST | `/payroll/structures/` | Configure effective-dated salary structure |
| POST | `/payroll/runs/` | Create payroll run |
| GET | `/payroll/runs/{id}/` | Payroll run detail |
| POST | `/payroll/runs/{id}/calculate/` | Calculate draft payroll |
| POST | `/payroll/runs/{id}/review/` | Submit for review |
| POST | `/payroll/runs/{id}/approve/` | Approve payroll |
| POST | `/payroll/runs/{id}/finalize/` | Finalize payroll |
| GET | `/payroll/payslips/` | Authorized payslip list |
| GET | `/payroll/payslips/{id}/` | Employee payslip |

Payroll statutory rules must be effective-dated, configurable and reviewed by a qualified payroll professional for the applicable state and period. Do not hardcode universal PF, ESI, professional tax, TDS, gratuity, bonus, overtime or leave-encashment rates. Payroll and employee data require restricted access and export auditing.

---

## 22. Procurement, inventory and asset APIs — Member B

### 22.1 Procurement

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/procurement/suppliers/` | Search suppliers |
| POST | `/procurement/suppliers/` | Create supplier |
| GET | `/procurement/requests/` | Search purchase requests |
| POST | `/procurement/requests/` | Create purchase request |
| POST | `/procurement/requests/{id}/approve/` | Approve request |
| GET | `/procurement/orders/` | Search purchase orders |
| POST | `/procurement/orders/` | Create purchase order (source endpoint) |
| GET | `/procurement/orders/{id}/` | Purchase order detail |
| POST | `/procurement/orders/{id}/approve/` | Approve purchase order |
| POST | `/procurement/orders/{id}/cancel/` | Cancel order |
| POST | `/procurement/goods-receipts/` | Record goods receipt |
| GET | `/procurement/goods-receipts/{id}/` | Goods receipt detail |

### 22.2 Inventory

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/inventory/items/` | Search item master |
| POST | `/inventory/items/` | Create item |
| GET | `/inventory/stores/` | List stores |
| GET | `/inventory/stock/` | View authorized stock (source endpoint) |
| GET | `/inventory/stock-movements/` | Search movements |
| POST | `/inventory/receipts/` | Receive stock |
| POST | `/inventory/issues/` | Issue stock |
| POST | `/inventory/transfers/` | Transfer stock |
| POST | `/inventory/adjustments/` | Request stock adjustment |
| POST | `/inventory/adjustments/{id}/approve/` | Approve adjustment |
| GET | `/inventory/alerts/` | Low stock and expiry alerts |
| GET | `/inventory/valuation/` | Stock valuation report |

### 22.3 Assets and facilities

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/assets/` | Search assets |
| POST | `/assets/` | Register asset |
| GET | `/assets/{id}/` | Asset detail |
| POST | `/assets/{id}/maintenance/` | Record maintenance |
| POST | `/assets/{id}/calibrations/` | Record calibration |
| GET | `/facilities/cleaning-tasks/` | Search cleaning tasks |
| POST | `/facilities/cleaning-tasks/` | Create cleaning task |
| POST | `/facilities/cleaning-tasks/{id}/complete/` | Complete task |
| GET | `/facilities/laundry/` | Laundry records |
| POST | `/facilities/laundry/` | Record laundry activity |
| GET | `/dietary/orders/` | Diet orders |
| POST | `/dietary/orders/` | Create diet order |
| GET | `/cssd/batches/` | Sterilization batches |
| POST | `/cssd/batches/` | Create batch record |
| POST | `/cssd/batches/{id}/release/` | Release batch after approved checks |

All stock movements must be traceable to source, destination, quantity, unit, batch where applicable, actor, timestamp, and approval. Stock receipt, issue, transfer, adjustment, and pharmacy dispensing must be transactionally safe and duplicate-resistant.

---

## 23. Ambulance, mortuary, patient portal and telemedicine APIs

### 23.1 Ambulance and mortuary — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/ambulance/vehicles/` | List authorized vehicles |
| POST | `/ambulance/requests/` | Create ambulance request |
| GET | `/ambulance/requests/{id}/` | Request detail |
| POST | `/ambulance/requests/{id}/assign/` | Assign vehicle/crew |
| POST | `/ambulance/requests/{id}/status/` | Update dispatch/status |
| POST | `/ambulance/requests/{id}/complete/` | Complete transport |
| GET | `/mortuary/records/` | Search mortuary records |
| POST | `/mortuary/records/` | Create record |
| POST | `/mortuary/records/{id}/release/` | Record authorized release |
| GET | `/mortuary/records/{id}/chain-of-custody/` | Authorized custody history |

### 23.2 Patient portal — Member B

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/portal/enrolments/` | Enrol patient after identity verification |
| GET | `/portal/profile/` | Patient's own profile |
| GET | `/portal/appointments/` | Own appointments |
| POST | `/portal/appointments/` | Request appointment |
| GET | `/portal/reports/` | Own released reports |
| GET | `/portal/prescriptions/` | Own authorized prescriptions |
| GET | `/portal/invoices/` | Own invoices |
| GET | `/portal/payments/` | Own payment history |
| GET | `/portal/communications/` | Own communications |
| POST | `/portal/consents/` | Record portal consent |
| POST | `/portal/access-delegations/` | Request/record guardian delegation under policy |

Patient portal access is limited to the authenticated patient's own authorized records and valid delegated access. A portal identity must not gain staff privileges. Sensitive reports (`FR-LAB`, `FR-RAD`) are exposed only when `report_status IN ('final', 'amended') AND released_at IS NOT NULL`, and attachments require `is_patient_visible = TRUE` and `scan_status = 'clean'`.

### 23.3 Telemedicine — Member A

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/telemedicine/sessions/` | Search authorized sessions |
| POST | `/telemedicine/sessions/` | Schedule session |
| GET | `/telemedicine/sessions/{id}/` | Session detail |
| POST | `/telemedicine/sessions/{id}/confirm/` | Confirm session |
| POST | `/telemedicine/sessions/{id}/join/` | Issue approved join authorization |
| POST | `/telemedicine/sessions/{id}/complete/` | Complete session |
| POST | `/telemedicine/sessions/{id}/cancel/` | Cancel with reason |
| POST | `/telemedicine/sessions/{id}/follow-up/` | Record follow-up plan |

The source supports assisted telemedicine where approved. Video provider, consent, recording policy, clinical documentation, security, and legal/regulatory requirements require separate approval. Do not store meeting secrets in client-visible records.

---

## 24. Communication, rural access, MRD and quality APIs — Member B, with clinical references

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/communications/templates/` | List authorized templates |
| POST | `/communications/templates/` | Create template |
| PATCH | `/communications/templates/{id}/` | Update template |
| POST | `/communications/send/` | Queue approved communication |
| GET | `/communications/deliveries/` | Delivery status |
| POST | `/communications/webhooks/{provider}/` | Verified provider callback |
| GET | `/rural/assisted-workflows/` | Search assisted workflows |
| POST | `/rural/assisted-workflows/` | Create assisted workflow record |
| POST | `/rural/follow-ups/` | Record follow-up |
| GET | `/medical-records/index/` | Search authorized medical record index |
| GET | `/medical-records/requests/` | Search record requests |
| POST | `/medical-records/requests/` | Create request |
| POST | `/medical-records/requests/{id}/approve/` | Approve release |
| POST | `/medical-records/requests/{id}/release/` | Release authorized records |
| POST | `/medical-records/documents/` | Upload/index scanned document |
| GET | `/quality/feedback/` | Search feedback |
| POST | `/quality/feedback/` | Record feedback |
| GET | `/quality/complaints/` | Search complaints |
| POST | `/quality/complaints/` | Register complaint |
| POST | `/quality/complaints/{id}/assign/` | Assign grievance |
| GET | `/quality/incidents/` | Search incidents |
| POST | `/quality/incidents/` | Report incident |
| POST | `/quality/incidents/{id}/investigations/` | Record investigation |
| POST | `/quality/incidents/{id}/corrective-actions/` | Create corrective/preventive action |
| POST | `/quality/corrective-actions/{id}/close/` | Close after review |
| GET | `/quality/audits/` | Quality audit checklists |
| POST | `/quality/audits/` | Create audit |

Rural and assisted workflows must support low-bandwidth use, no smartphone/email requirement, government scheme information, follow-up through approved channels, and hospital-approved downtime procedures. The system must not assume that every patient has personal internet access or an email account.

---

## 25. Reports, website and administration APIs

### 25.1 Reports — FR-RPT split ownership

| Method | Endpoint | Purpose | Owner |
|---|---|---|---|
| GET | `/reports/dashboard/` | Dashboard information (source endpoint) | Shared route; A/B metric ownership |
| GET | `/reports/catalog/` | Authorized report catalogue | Shared |
| POST | `/reports/jobs/` | Queue report generation | Shared |
| GET | `/reports/jobs/{id}/` | Report job status | Shared |
| GET | `/reports/jobs/{id}/download/` | Authorized generated file | Shared |
| GET | `/reports/patients/` | Registration report | A |
| GET | `/reports/appointments/` | Appointment report | A |
| GET | `/reports/queues/` | Queue report | A |
| GET | `/reports/opd/` | Doctor/department/consultation report | A |
| GET | `/reports/ipd/` | Admission/discharge/transfer/occupancy | A |
| GET | `/reports/nursing/` | Nursing observations and medication records | A |
| GET | `/reports/emergency/` | Emergency encounter/disposition | A |
| GET | `/reports/ot/` | Surgery schedules/theatre utilization | A |
| GET | `/reports/laboratory/` | Test volumes/pending/turnaround | A |
| GET | `/reports/radiology/` | Investigation/report status | A |
| GET | `/reports/pharmacy/` | Sales/stock/expiry/movement | B |
| GET | `/reports/billing/` | Invoice/discount/payment/refund | B |
| GET | `/reports/finance/` | Ledger/trial balance/P&L/receivables/payables | B |
| GET | `/reports/insurance/` | Claim status/settlement | B |
| GET | `/reports/hr/` | Employee/attendance/leave/payroll | B |
| GET | `/reports/inventory/` | Purchase/stock movement/valuation | B |
| GET | `/reports/assets/` | Maintenance/calibration/equipment status | B |
| GET | `/reports/quality/` | Incident/grievance/corrective action | B |
| GET | `/reports/executive/` | Consolidated operational/financial reports | A+B |

Reports support date range, department, doctor and status filters, search, sorting, pagination, PDF export, Excel export and printing. Management reports must reconcile with underlying operational and financial records and respect user permissions.

Export rules:
- Export permissions are separately checked.
- Record requester, purpose where required, filters, data scope, format, creation time and download event.
- Large exports run asynchronously through Celery.
- Files are stored securely and expire according to configured policy.
- Do not expose cross-department or patient data through unscoped report parameters.
- Report totals must state the applied date/time range and filter scope.

### 25.2 Hospital website — Member B

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/public/site/home/` | Public home page content |
| GET | `/public/site/departments/` | Public departments |
| GET | `/public/site/doctors/` | Public doctor profiles |
| GET | `/public/site/services/` | Public services |
| GET | `/public/site/packages/` | Public health packages |
| GET | `/public/site/announcements/` | Public announcements |
| GET | `/public/site/faqs/` | Public FAQs |
| POST | `/public/site/appointment-requests/` | Public appointment request |
| GET | `/cms/pages/` | Authorized CMS page search |
| POST | `/cms/pages/` | Create draft page |
| PATCH | `/cms/pages/{id}/` | Edit draft |
| POST | `/cms/pages/{id}/publish/` | Publish approved content |
| POST | `/cms/pages/{id}/unpublish/` | Unpublish content |

Public website content management must not provide access to confidential clinical records. Public forms require abuse protection and must not expose internal patient search.

### 25.3 Administration, audit, backup and health — Shared

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/admin/configurations/` | Read authorized configuration |
| PATCH | `/admin/configurations/{key}/` | Change approved configuration |
| GET | `/admin/configuration-history/` | Configuration audit |
| GET | `/audit/events/` | Search audit events |
| GET | `/audit/login-history/` | Login history |
| GET | `/audit/clinical-access/` | Clinical record access audit |
| GET | `/audit/financial-transactions/` | Financial transaction audit |
| GET | `/audit/permission-changes/` | Permission change audit |
| GET | `/audit/exports/` | Data export audit |
| GET | `/system/health/` | Restricted health status |
| GET | `/system/metrics/` | Restricted operational metrics |
| GET | `/system/backups/` | Backup record list |
| POST | `/system/backups/` | Trigger approved backup operation |
| POST | `/system/backups/{id}/verify/` | Verify backup |
| POST | `/system/restores/` | Request controlled restore |
| POST | `/system/restores/{id}/approve/` | Approve restore under change control |

Restore operations must never be exposed as an ordinary administrator convenience action. They require restricted infrastructure privileges, approval, maintenance planning, audit, validation, and a recovery runbook.

---

## 26. Cross-domain charge-posting contract

### 26.1 Purpose

Clinical and operational modules may create chargeable services. Billing and invoicing remain owned by Member B. Member A must never write invoice, invoice-line, discount, payment, or ledger tables directly.

### 26.2 Source event contract

| Field | Type | Required | Description |
|---|---|---|---|
| `event_id` | UUID | Yes | Globally unique event identifier |
| `event_type` | String | Yes | `billing.charge_requested.v1` (canonical schema in `contracts/events/billing.charge_requested.v1.schema.json`; reconciles `billing.charge.requested`) |
| `schema_version` | Integer | Yes | Contract version |
| `occurred_at` | Timestamp | Yes | Source event time |
| `source_module` | String | Yes | Originating module |
| `source_record_type` | String | Yes | Service/order/procedure/admission reference type |
| `source_record_id` | UUID | Yes | Stable source record ID |
| `patient_id` | UUID | Yes | Canonical patient reference |
| `encounter_id` | UUID/null | Conditional | Encounter reference |
| `admission_id` | UUID/null | Conditional | Admission reference |
| `service_code` | String | Yes | Approved billable service code |
| `quantity` | Decimal string | Yes | Positive quantity |
| `unit` | String | Yes | Configured unit |
| `requested_by` | UUID | Yes | User/service actor |
| `department_id` | UUID | Yes | Origin department |
| `effective_at` | Timestamp | Yes | Service effective time |
| `correlation_id` | UUID/string | Yes | End-to-end trace |

The source event does not set a trusted selling price. Member B resolves the active approved tariff and payer rules.

### 26.3 Billing response states

| State | Meaning |
|---|---|
| `accepted` | Event passed validation and is queued/posted |
| `posted` | Invoice line created |
| `duplicate` | Same source event already processed; return existing outcome |
| `rejected` | Invalid service code, missing reference, invalid state, or authorization issue |
| `reconciliation_required` | Manual tariff/payer/source review needed |

Member B must retain source event ID as a unique idempotency reference. Member A receives status through a durable event or reconciliation endpoint. A retry must not create another invoice line.

---

## 27. WebSocket architecture

### 27.1 Connection contract

- WebSocket path: `/ws/v1/`.
- Secure WebSocket (`wss`) required outside local development.
- Authenticate during connection establishment using the approved session/cookie or short-lived WebSocket ticket mechanism.
- Do not place long-lived access tokens in URL query strings.
- The connection is authorized for each subscribed group based on user, role, department, patient scope, and current session state.
- Redis Channels is the fan-out layer; PostgreSQL/outbox remains authoritative.
- A socket is a notification channel, not a replacement for REST.
- No clinical narrative, full patient identity, financial account detail, or sensitive result value is broadcast to broad groups.
- Revoke or close connections when the session is invalidated or permissions are materially reduced.
- Heartbeat/ping and idle timeout values are deployment configuration, not a hard-coded clinical rule.
- On reconnect, client refreshes authoritative state through REST.

### 27.2 Event envelope

| Field | Type | Required | Meaning |
|---|---|---|---|
| `event_id` | UUID | Yes | Unique event identifier |
| `event_type` | String | Yes | Stable namespaced event name |
| `schema_version` | Integer | Yes | Payload schema version |
| `occurred_at` | Timestamp | Yes | Business event time |
| `published_at` | Timestamp | Yes | Delivery publication time |
| `sequence` | Integer/string | Yes | Monotonic sequence within declared stream/group where supported |
| `tenant_id` | UUID/string | Single-hospital deployment | Hospital scope; retain abstraction only if needed for future |
| `department_id` | UUID/null | Conditional | Department scope |
| `resource_type` | String | Yes | Resource type |
| `resource_id` | UUID/string | Yes | Stable resource reference |
| `correlation_id` | String/UUID | Yes | Trace related work |
| `causation_id` | String/UUID/null | No | Triggering event |
| `visibility` | String | Yes | `user`, `department`, `role`, `public_projection` |
| `payload` | Object | Yes | Minimal authorized event data |

Events must be additive within a schema version. Breaking payload changes require a new schema version and coordinated client/server release. Clients ignore unknown optional fields and reject unsupported major schema versions safely.

### 27.3 Event delivery semantics

- At-least-once delivery is assumed; clients must deduplicate by `event_id`.
- Ordering is guaranteed only within a defined aggregate/group sequence where explicitly implemented.
- A missed sequence, reconnect, or stale state causes REST refresh.
- Events are emitted only after the business transaction commits.
- Transactional outbox rows are committed atomically with the domain write.
- Outbox dispatch is retryable and idempotent.
- Dead-letter handling and operator visibility are required for repeated failures.
- Redis restart does not lose authoritative business data; clients recover by REST refresh.
- A user may receive an event only if authorized at delivery time.
- A broad display event contains a display-safe token/queue reference, not a full patient identity.

---

## 28. WebSocket channels and groups

Group names are generated server-side; clients never choose arbitrary group names.

| Group pattern | Audience | Use | Owner |
|---|---|---|---|
| `user.{user_uuid}` | One authenticated user | Personal notifications and workflow updates | Shared |
| `department.{department_uuid}.queue` | Authorized department staff | Queue changes | A |
| `department.{department_uuid}.queue_display` | Approved public display client | Sanitized token display | A |
| `department.{department_uuid}.beds` | Authorized bed/ward staff | Bed availability/status | A |
| `department.{department_uuid}.emergency` | Authorized emergency staff | Emergency board changes | A |
| `department.{department_uuid}.lab_worklist` | Authorized lab staff | Lab worklist changes | A |
| `user.{user_uuid}.critical_results` | Authorized responsible clinician | Critical result notification | A |
| `department.{department_uuid}.pharmacy` | Authorized pharmacy staff | Dispensing/work queue changes | B |
| `department.{department_uuid}.inventory` | Authorized inventory staff | Low stock/stock movement alerts | B |
| `department.{department_uuid}.billing` | Authorized billing staff | Charge reconciliation and billing work queue | B |
| `user.{user_uuid}.notifications` | User | Notification status | Shared/B |
| `role.{role_code}.announcements` | Authorized role group | Approved operational announcements | Shared |
| `system.status` | Restricted administrators | System status | Shared |

The server must verify department membership and resource scope before group membership. Patient-specific groups, if later required, must be server-generated and limited to explicitly authorized care-team members; they are not enabled by default in this baseline.

---

## 29. WebSocket event catalogue

### 29.1 Queue and appointment events — Member A

| Event | Trigger | Payload fields (minimal) | Target group |
|---|---|---|---|
| `queue.token.created` | Token generated | `token_id`, `queue_id`, `display_token`, `status`, `sequence` | Department queue |
| `queue.token.called` | Token called | `token_id`, `display_token`, `status`, `counter_label` | Queue and display |
| `queue.token.recalled` | Token recalled | `token_id`, `display_token`, `status` | Queue and display |
| `queue.token.started` | Service begins | `token_id`, `status`, `updated_at` | Department queue |
| `queue.token.held` | Token held | `token_id`, `status`, `reason_code` where safe | Department queue |
| `queue.token.transferred` | Token transferred | `token_id`, `from_queue_id`, `to_queue_id`, `status` | Authorized source/destination queue |
| `queue.token.completed` | Token completed | `token_id`, `status`, `department_id` | Department queue |
| `queue.token.skipped` | Token skipped | `token_id`, `display_token`, `status`, `department_id` | Department queue and display |
| `appointment.status_changed` | Appointment status changes | `appointment_id`, `status`, `slot_start`, `doctor_id`, `department_id` only to authorized staff | Authorized appointment group |

Public display event must not include patient name, diagnosis, mobile number, or UHID. `display_token` is a server-generated `QueueSequence` identifier and `counter_label` is restricted server-side to an authorized configured room/counter allow-list (never arbitrary free-text, and regex/`maxLength` alone is never treated as proof of zero PHI).

### 29.2 Bed and admission events — Member A

| Event | Trigger | Payload fields | Target group |
|---|---|---|---|
| `bed.status_changed` | Bed status changes | `bed_id`, `ward_id`, `status`, `effective_at` | Ward beds |
| `bed.reserved` | Reservation created | `bed_id`, `ward_id`, `reservation_id`, `expires_at` | Authorized bed staff |
| `bed.allocated` | Patient allocated | `bed_id`, `ward_id`, `admission_id`, `allocation_id` | Authorized bed staff |
| `bed.released` | Bed released | `bed_id`, `ward_id`, `status` | Ward beds |
| `bed.transfer_completed` | Transfer completed | `admission_id`, `from_bed_id`, `to_bed_id` | Authorized ward staff |
| `admission.status_changed` | Admission state changes | `admission_id`, `status`, `ward_id` | Authorized IPD group |

No broad bed event includes patient name or clinical diagnosis. A user who is not authorized for the admission receives only occupancy/status projection.

### 29.3 Emergency events — Member A

| Event | Trigger | Payload fields | Target group |
|---|---|---|---|
| `emergency.encounter.created` | New emergency encounter | `emergency_encounter_id`, `triage_priority`, `arrival_at`, `temporary_identity` | Emergency staff |
| `emergency.triage.updated` | Triage updated | `emergency_encounter_id`, `triage_priority`, `updated_at` | Emergency staff |
| `emergency.disposition.updated` | Disposition recorded | `emergency_encounter_id`, `disposition`, `updated_at` | Emergency staff |
| `emergency.identity_reconciled` | Temporary identity linked | `emergency_encounter_id`, `patient_id` | Restricted authorized staff |

Emergency events are restricted to emergency staff with current scope. Do not broadcast medico-legal details, full clinical notes, or patient identity to generic hospital groups.

### 29.4 Laboratory and radiology events — Member A

| Event | Trigger | Payload fields | Target group |
|---|---|---|---|
| `lab.order.created` | Order created | `lab_order_id`, `priority`, `status`, `department_id` | Lab worklist |
| `lab.sample.collected` | Sample collected | `sample_id`, `lab_order_id`, `status` | Lab worklist |
| `lab.sample.received` | Sample received | `sample_id`, `lab_order_id`, `status` | Lab worklist |
| `lab.sample.rejected` | Sample rejected | `sample_id`, `lab_order_id`, `reason_code` | Lab worklist |
| `lab.result.recorded` | Draft result recorded | `lab_order_id`, `result_id`, `status` | Lab worklist |
| `lab.result.verified` | Result verified | `lab_order_id`, `result_id`, `status` | Lab worklist |
| `lab.result.released` | Result released | `lab_order_id`, `result_id`, `status`, `released_at` | Authorized clinical recipients |
| `lab.result.critical` | Critical result flagged under approved rule | `lab_order_id`, `result_id`, `priority`, `requires_acknowledgement` | Restricted responsible clinician |
| `radiology.order.status_changed` | Imaging order status changes | `order_id`, `status`, `scheduled_at` if authorized | Radiology worklist |
| `radiology.report.finalized` | Report finalized | `order_id`, `report_id`, `status` | Authorized clinical recipients |

A critical-result event contains no result value in broad notification payload. The recipient opens the authenticated clinical result through REST. Critical-result thresholds, acknowledgement and escalation rules require clinical approval.

### 29.5 Pharmacy and inventory events — Member B

| Event | Trigger | Payload fields | Target group |
|---|---|---|---|
| `pharmacy.dispensation.created` | Dispensation recorded | `dispensation_id`, `prescription_id`, `status` | Pharmacy |
| `pharmacy.dispensation.partial` | Partial dispensation | `dispensation_id`, `prescription_id`, `remaining_quantity` | Pharmacy |
| `pharmacy.batch.quarantined` | Batch quarantined | `batch_id`, `medicine_id`, `reason_code` | Pharmacy |
| `inventory.stock.low` | Stock falls below configured threshold | `item_id`, `store_id`, `available_quantity`, `threshold` | Inventory |
| `inventory.stock.received` | Receipt posted | `movement_id`, `item_id`, `store_id`, `quantity` | Inventory |
| `inventory.stock.issued` | Issue posted | `movement_id`, `item_id`, `store_id`, `quantity` | Inventory |
| `inventory.stock.adjusted` | Approved adjustment posted | `movement_id`, `item_id`, `store_id`, `quantity_delta` | Inventory |
| `asset.maintenance.due` | Maintenance due | `asset_id`, `due_date`, `priority` | Facilities/assets |

Do not broadcast purchase price, supplier banking details, employee details, or other sensitive procurement/finance fields to general inventory clients.

### 29.6 Billing, payment and insurance events — Member B

| Event | Trigger | Payload fields | Target group |
|---|---|---|---|
| `billing.charge.accepted` | Source charge accepted | `source_event_id`, `status`, `invoice_id` if permitted | Billing and originating module |
| `billing.charge.reconciliation_required` | Charge needs review | `source_event_id`, `reason_code`, `status` | Billing |
| `billing.invoice.finalized` | Invoice finalized | `invoice_id`, `status`, `net_amount` only to authorized billing/finance roles | Billing |
| `payment.recorded` | Payment recorded | `payment_id`, `invoice_id`, `status`, amount only to authorized finance/billing users | Billing |
| `payment.reconciliation_required` | Payment needs reconciliation | `payment_id`, `reason_code`, `status` | Finance |
| `refund.status_changed` | Refund status changes | `refund_id`, `status` | Billing/finance |
| `insurance.claim.status_changed` | Claim status changes | `claim_id`, `status`, `updated_at` | Insurance |

No financial event is broadcast to public or clinical queue groups. Amount fields are omitted from any group whose members do not have explicit financial permission.

### 29.7 Shared notifications and system events

| Event | Trigger | Payload fields | Target group |
|---|---|---|---|
| `notification.created` | Notification queued | `notification_id`, `category`, `title`, `priority`, `created_at` | User |
| `notification.delivery_updated` | Delivery state changes | `notification_id`, `channel`, `delivery_status` | User/authorized communication staff |
| `system.maintenance.started` | Approved maintenance begins | `maintenance_window_id`, `start_at`, `expected_end_at` | Authorized users |
| `system.maintenance.completed` | Maintenance ends | `maintenance_window_id`, `completed_at` | Authorized users |
| `system.dependency.degraded` | Monitored dependency degraded | `dependency`, `status`, `occurred_at` | Restricted administrators |
| `system.dependency.restored` | Dependency restored | `dependency`, `status`, `occurred_at` | Restricted administrators |

---

## 30. Client WebSocket behavior

1. Authenticate and establish the socket.
2. Receive server-authorized connection acknowledgement and allowed channel capability metadata; never accept a client-supplied arbitrary Redis group.
3. Subscribe only through approved server-side routing or server-issued subscription claims.
4. On event receipt, validate `event_id`, `event_type`, and `schema_version`.
5. Deduplicate repeated `event_id` values.
6. Update only transient UI indicators from minimal event data.
7. Fetch the authoritative record or list from REST before rendering sensitive or detailed information.
8. If a sequence gap is detected, refresh the relevant REST list.
9. On socket close, reconnect with bounded exponential backoff and jitter.
10. After reconnect, refresh all visible worklists and state; do not assume missed events will be replayed.
11. On logout, close socket and clear client-side sensitive state.
12. On permission change or 403, clear restricted data and refresh effective permissions.

### 30.1 Client reconnect policy

| Condition | Client action |
|---|---|
| Network temporarily unavailable | Retry with bounded exponential backoff |
| Authentication expired | Refresh/re-authenticate using supported flow; do not loop indefinitely |
| Permission revoked | Clear restricted screen data and stop subscribing |
| Unknown event type | Ignore safely, record non-sensitive diagnostic |
| Unsupported major schema | Stop processing that event and refresh application compatibility |
| Duplicate event | Ignore duplicate |
| Sequence gap | Fetch authoritative REST snapshot |
| Server maintenance | Show non-sensitive maintenance state and continue only when allowed |

---

## 31. Celery and asynchronous job contracts

Celery tasks are internal asynchronous work contracts, not public API endpoints. They must be idempotent, retry-safe and observable.

| Task family | Trigger | Owner | Rules |
|---|---|---|---|
| Outbox dispatch | Committed outbox row | Shared | Publish only committed events; retry; mark delivery |
| Notification delivery | Approved notification | Shared/B | Provider-specific retry; dedupe; delivery status |
| Report generation | Report job request | Shared with A/B data owners | Enforce permissions at request and download |
| Document processing | Authorized upload | Shared | Malware/format checks, metadata, secure storage |
| Payment reconciliation | Pending/ambiguous gateway transaction | B | Never create duplicate capture/payment |
| Charge reconciliation | Charge event rejected/ambiguous | A+B | Preserve source event and operator decision |
| Scheduled alerts | Configured threshold/time | Owning domain | Avoid duplicate alert storms |
| Backup verification | Approved schedule | Shared/DevOps | Record evidence and failure |
| Data retention job | Approved retention policy | Shared/domain owner | Never delete protected records without approved policy |

### 31.1 Retry classification

| Failure | Retry behavior |
|---|---|
| Temporary network/provider timeout | Retry with backoff |
| HTTP 429 from provider | Respect retry-after where available |
| Provider 5xx | Retry with bounded backoff |
| Invalid payload/schema | Do not retry automatically; dead-letter and alert |
| Permission/authorization rejection | Do not retry until authorization issue resolved |
| Duplicate callback/event | Acknowledge idempotently |
| Permanent business rejection | Record terminal failure and operator-visible status |
| Unknown outcome for payment | Reconcile provider state before retrying a financial action |

---

## 32. External integration contracts and confirmation gates

The source names these possible integration areas and explicitly makes several subject to approved provider, onboarding, consent, or technical compatibility. No provider or protocol is assumed.

| Integration | Source requirement | Contract boundary | Confirmation needed |
|---|---|---|---|
| Payment gateway | Subject to approved provider and merchant configuration | Payment initiation, signed callback, status reconciliation | Provider, merchant account, callback signature, test credentials, settlement flow |
| SMS | Approved messaging provider | Template, recipient consent/purpose, delivery callback | Provider, sender ID, DLT/template obligations as applicable, credentials |
| WhatsApp | Approved business messaging interface | Approved templates and opt-in/opt-out | Provider/BSP, business verification, templates, consent |
| Email | Secure authorized email service | Notification and delivery status | SMTP/API provider, domain authentication, retention |
| ABDM/ABHA | Subject to onboarding and consent | Approved identity/health-data workflows only | Hospital onboarding, consent model, applicable standards, credentials |
| Laboratory equipment | Subject to supported protocols | Device result interface and reconciliation | Vendor, model, protocol, test environment, mapping |
| PACS/DICOM | Subject to imaging infrastructure | Imaging study and report linkage | PACS vendor, DICOM capabilities, network, test studies |
| Biometric devices | Subject to compatibility | Attendance/identity input | Device, SDK/protocol, security, privacy and acceptance |
| Insurance systems | Subject to approved insurer interfaces | Eligibility, authorization, claim, settlement | Insurer/TPA, API specifications, credentials, test cases |
| Accounting systems | Subject to approved scope | Controlled journal/export/import | System owner, chart mapping, reconciliation and sign-off |
| Barcode printers | Subject to hardware | Label/identifier print | Model, driver, label dimensions |
| Thermal printers | Subject to hardware | Receipt/document print | Model, driver, paper width, layout |

Integration security:
- Store credentials in environment/secret management, never in source control.
- Use TLS and provider authentication/signature verification.
- Verify webhook signatures and replay windows.
- Deduplicate callbacks using provider event/transaction identifiers.
- Apply strict allow-listed callback routes and payload validation.
- Do not trust client-submitted payment status or external identifiers without verification.
- Keep provider outages from corrupting the authoritative local transaction state.
- Record request/response metadata with secrets and unnecessary personal/clinical fields redacted.

---

## 33. Role, department and patient-scope authorization matrix

This matrix is a baseline derived from the source stakeholder/role model and the previously established 16 operational roles. Final grants must be approved by hospital management and clinical leadership. “Own” means records created by or assigned to the user; it does not automatically mean all records in that domain.

| Role | Primary API scopes | Sensitive restrictions |
|---|---|---|
| Hospital Administrator | Hospital configuration, users/roles where authorized, dashboards, operational oversight | No automatic unrestricted clinical note access; privileged changes audited |
| Hospital Director | Approved executive reports and oversight | No routine clinical editing; report filters and exports scoped |
| Doctor | Assigned patients, encounters, diagnoses, notes, prescriptions, results, admissions and care workflows | Department/care-team scope; finalization and amendment audited |
| Nurse | Assigned ward/department patients, observations, care plans, medication administration, handover | No unauthorized prescription authorization or broad finance/HR access |
| Receptionist | Patient registration/search, appointments, check-in, queues | No clinical note/result access beyond minimum operational display |
| Pharmacist | Approved prescriptions, medicine master, batches, dispensing, returns and pharmacy stock | No prescription creation/finalization; no unrelated clinical note access |
| Laboratory Technician | Lab worklists, samples, draft results | Cannot approve/release unless separately granted approver role |
| Laboratory Approver | Lab verification/approval/release and relevant lab audit | Only assigned lab scope; release actions traceable |
| Radiologist | Assigned imaging orders and reports | Finalization restricted to authorized radiology scope |
| Billing Executive | Invoices, charges, discounts within limit, receipts and patient balances | Discount approval limits; no unrestricted ledger administration |
| Accountant | Payments, refunds, journals, finance reports and reconciliation | Refund/adjustment approval segregation; no clinical note access |
| HR Manager | Employee, attendance, leave and payroll administration | Restricted employee data; payroll export audit |
| Inventory Manager | Procurement, stores, stock, asset and supplier workflows | No clinical record access; stock adjustment approvals controlled |
| Patient | Own portal profile, appointments, released reports, prescriptions, invoices, payments | Own data and approved delegation only |
| Auditor | Read-only approved audit, finance and operational evidence | No write access; patient data minimized and audited |
| IT Administrator | Infrastructure, account support and system health within assigned privileges | No automatic unrestricted clinical or financial content access |

### 33.1 Permission evaluation

Every request must pass:
1. Authenticated identity and active session.
2. Role permission for the action.
3. Department or facility scope.
4. Patient/care-team scope where patient data is involved.
5. Resource state and workflow permission.
6. Separation-of-duties rule where required.
7. Additional approval or break-glass condition where applicable.

Hiding a UI button is not authorization. All checks run server-side on every endpoint and every WebSocket subscription/delivery.

---

## 34. Validation and domain error catalogue

| Error code | HTTP | Meaning | Typical handling |
|---|---:|---|---|
| `AUTH_INVALID_CREDENTIALS` | 401 | Login failed | Generic message; no account enumeration |
| `AUTH_SESSION_EXPIRED` | 401 | Session expired | Re-authenticate |
| `AUTH_PERMISSION_DENIED` | 403 | Missing permission/scope | Clear restricted state |
| `PATIENT_DUPLICATE_REVIEW_REQUIRED` | 409 | Possible duplicate | Review candidate; no auto-merge |
| `PATIENT_IDENTITY_UNRESOLVED` | 409 | Identity reconciliation needed | Continue emergency workflow with temporary identity |
| `APPOINTMENT_SLOT_UNAVAILABLE` | 409 | Slot taken | Refresh availability |
| `QUEUE_INVALID_TRANSITION` | 409 | Token state transition invalid | Refresh queue |
| `BED_NOT_AVAILABLE` | 409 | Bed allocation conflict | Refresh availability |
| `ADMISSION_INVALID_STATE` | 409 | Admission transition invalid | Review workflow |
| `CLINICAL_RECORD_FINALIZED` | 409 | Finalized record cannot be edited | Create amendment |
| `PRESCRIPTION_NOT_AUTHORIZED` | 409 | Prescription not finalized/authorized | Obtain authorized prescriber approval |
| `LAB_RESULT_NOT_APPROVED` | 409 | Result not eligible for release | Complete approval |
| `PHARMACY_BATCH_INELIGIBLE` | 409 | Expired/recalled/quarantined stock | Select eligible batch |
| `STOCK_INSUFFICIENT` | 409 | Insufficient available quantity | Reconcile stock |
| `DUPLICATE_SOURCE_CHARGE` | 409 | Source event already billed | Return existing billing reference |
| `TARIFF_NOT_CONFIGURED` | 422 | No applicable tariff | Billing review |
| `PAYMENT_DUPLICATE` | 409 | Payment reference already processed | Return original payment |
| `PAYMENT_STATUS_UNRESOLVED` | 409 | Gateway result ambiguous | Reconcile before retry |
| `REFUND_NOT_ELIGIBLE` | 422 | Refund exceeds/does not meet policy | Review eligibility |
| `DISCOUNT_APPROVAL_REQUIRED` | 403/409 | Discount requires approval | Route to approver |
| `JOURNAL_NOT_BALANCED` | 422 | Journal does not balance | Correct draft |
| `FINANCIAL_PERIOD_CLOSED` | 409 | Period closed | Use authorized adjustment process |
| `UPLOAD_UNSUPPORTED` | 415 | File type unsupported | Use allowed file type |
| `UPLOAD_TOO_LARGE` | 413 | File too large | Reduce file size |
| `REPORT_SCOPE_DENIED` | 403 | Report scope exceeds access | Narrow authorized scope |
| `VERSION_CONFLICT` | 409 | Stale update | Reload and reconcile |
| `IDEMPOTENCY_KEY_REUSED` | 409 | Same key, different payload | Investigate client behavior |
| `RATE_LIMITED` | 429 | Request limit exceeded | Backoff |
| `DEPENDENCY_UNAVAILABLE` | 503 | Provider/dependency unavailable | Retry only when safe |

---

## 35. API security and privacy controls

- Authentication and authorization apply to all non-public endpoints.
- Apply role, department and patient scope to every read, write, export and socket subscription.
- Use least privilege and separate approval rights from request rights for sensitive actions.
- Privileged accounts follow stronger authentication policy; MFA is a proposed implementation control requiring configuration approval.
- Use secure session handling, CSRF protection where cookie authentication is used, secure cookies, and appropriate CORS allow-list.
- Apply rate limits to login, public appointment requests, search, upload, report generation, and sensitive write operations.
- Validate all request fields server-side; allow-list sort/filter/include fields.
- Apply upload type/size validation, malware scanning and secure object storage.
- Redact credentials, tokens, payment secrets, clinical narratives and unnecessary personal data from logs.
- Audit clinical access, financial transactions, permission changes, exports, login history and configuration changes.
- Use encrypted transport; encryption at rest and key-management details must be approved in the deployment security plan.
- Do not expose internal IDs or data solely because the client knows a UUID.
- Return 404 where necessary to avoid revealing the existence of inaccessible patient records.
- Public website and appointment-request APIs must be isolated from staff clinical APIs.
- Webhook routes require signature validation, replay protection and idempotency.
- Avoid storing full payment card details; use approved provider tokenization/hosted collection where applicable.

---

## 36. Performance, resilience and observability

The source NFRs require support for authorized concurrent users without data-integrity compromise, responsive frequently used screens, low-bandwidth environments, consistent validation/error handling, supported browsers, transaction protection, backup/restore, maintainability, monitoring, sensitive-log protection, accessible navigation, regional language support, traceable critical record history, externalized configuration, and environment separation.

Implementation requirements:
- Add request IDs and trace IDs to logs and error responses.
- Monitor REST latency, error rates, database connection pool, Redis health, Celery queue depth, outbox lag, WebSocket connections and delivery failures.
- Use pagination and indexed search; avoid unbounded list endpoints.
- Use asynchronous generation for large PDF/Excel reports.
- Use bounded timeouts and circuit-breaker behavior for external providers.
- Apply database transactions and constraints to bed, appointment, billing, payment, pharmacy and inventory critical operations.
- Keep low-bandwidth UI payloads small; do not auto-fetch large clinical histories.
- Support safe retry only for idempotent operations.
- Maintain separate development, test/staging and production environments.
- Never include personal/clinical data in telemetry labels or high-cardinality metrics.

Proposed numerical targets must be finalized with the hospital and infrastructure owner. Do not treat an unapproved performance or recovery number as an acceptance commitment.

---

## 37. API documentation, versioning and change management

- Generate OpenAPI documentation from DRF serializers/views or the approved schema tooling.
- Publish a single canonical API specification to the repository.
- Every endpoint documents method, path, owner, purpose, permission, request schema, response schema, validation, error codes, idempotency, audit behavior, and tests.
- Swagger/OpenAPI UI is restricted in production according to security policy.
- Breaking changes require a new API version or a documented compatibility migration.
- Additive optional fields may be introduced without breaking existing clients.
- Deprecation requires notice, usage telemetry, migration guide, owner and removal approval.
- WebSocket events use namespaced event types and explicit schema versions.
- A contract change affecting both members requires review by both owners and shared platform owner.
- Do not merge a backend contract change without updating OpenAPI, shared protocol document, frontend types, and contract tests.

---

## 38. Contract testing and acceptance matrix

| Test ID | API/event behavior | Expected result | Owner |
|---|---|---|---|
| API-001 | Login with valid credentials | Authenticated session and scoped identity | Shared |
| API-002 | Login with invalid credentials | Generic 401; no account enumeration | Shared |
| API-003 | Access endpoint without permission | 403/404 according to disclosure policy | Shared |
| API-004 | Register patient without mobile/email where permitted | Registration succeeds | A |
| API-005 | Search possible duplicate patient | Candidate list; no automatic merge | A |
| API-006 | Emergency registration for unidentified patient | Temporary identity and encounter created without payment gate | A |
| API-007 | Concurrent appointment booking for same slot | At most one valid booking where policy disallows overlap | A |
| API-008 | Concurrent queue token generation | Unique token sequence | A |
| API-009 | Create OPD encounter | Correct patient/appointment references | A |
| API-010 | Finalize clinical note then PATCH it | Rejected; amendment path required | A |
| API-011 | Finalize prescription without prescriber permission | Rejected | A |
| API-012 | Record nursing observation | Correct patient/admission, author and timestamp | A |
| API-013 | Release unapproved lab result | Rejected | A |
| API-014 | Approve and release lab result | Authorized result becomes available | A |
| API-015 | Concurrent allocation of same bed | One active allocation only | A |
| API-016 | Bed transfer | Old/new allocation history consistent | A |
| API-017 | Dispense expired/recalled/quarantined batch | Rejected | B |
| API-018 | Partial medicine dispensing | Correct remaining quantity and traceability | B |
| API-019 | Repeat dispense request with same idempotency key | No duplicate stock decrement | B |
| API-020 | Duplicate source charge event | One invoice line only | A+B |
| API-021 | Charge event with no active tariff | Reconciliation/rejection; no guessed price | B |
| API-022 | Partial payment | Correct outstanding balance | B |
| API-023 | Duplicate payment callback | One payment ledger effect | B |
| API-024 | Refund above eligible amount | Rejected | B |
| API-025 | Unauthorized discount approval | Rejected | B |
| API-026 | Post unbalanced journal | Rejected | B |
| API-027 | Create purchase order | Approval and audit requirements applied | B |
| API-028 | Payroll calculation with effective-dated rules | Correct configured rule set; no hardcoded statutory rate | B |
| API-029 | Patient portal requests another patient's record | Denied | B |
| API-030 | Report export beyond user's scope | Denied and audited | Shared |
| API-031 | WebSocket user subscribes to another department | Subscription denied | Shared |
| API-032 | Duplicate WebSocket event | Client processes once | Shared |
| API-033 | WebSocket sequence gap | Client refreshes REST snapshot | Shared |
| API-034 | Redis restart | Business state remains authoritative in PostgreSQL; clients recover via REST | Shared |
| API-035 | Outbox publish retry | No duplicate downstream side effect | Shared |
| API-036 | Signed payment webhook with replay | Replay rejected/deduplicated | B |
| API-037 | Unsigned payment webhook | Rejected | B |
| API-038 | Unauthorized document download | Denied; no storage URL leak | Shared |
| API-039 | Export audit | User, scope, filter, format and download captured | Shared |
| API-040 | API request tracing | Request ID correlates API, task and event logs | Shared |
| API-041 | Downtime queue/clinical reconciliation | Reconciled with actor/time and conflict review | A+Shared |
| API-042 | Public website CMS user opens clinical API | Denied | Shared+B |

---

## 39. Member A implementation checklist

1. Implement clinical endpoints only in Member A-owned Django apps.
2. Preserve exact source endpoint paths listed in Section 1.
3. Use shared authentication, permission, audit, document, event and outbox interfaces.
4. Define serializers and domain validation inside the owning app.
5. Use canonical patient UUID; do not create a second patient identity subsystem.
6. Ensure emergency temporary identity can proceed without payment completion.
7. Implement appointment, queue, bed and sample concurrency protections.
8. Keep finalized clinical records immutable; add amendment resources.
9. Emit events through the shared outbox after transaction commit.
10. Use Member B charge-posting contract for every chargeable clinical service.
11. Never write billing, payment, finance, pharmacy stock, HR or enterprise inventory tables.
12. Publish OpenAPI, tests, event catalogue updates and migration ownership notes with each module.

## 40. Member B implementation checklist

1. Implement enterprise endpoints only in Member B-owned Django apps.
2. Preserve exact source endpoint paths listed in Section 1.
3. Own tariffs, invoice, payments, refunds, insurance, finance, HR, payroll, procurement, inventory, assets, facilities, portal, communications, quality and website content.
4. Validate every incoming clinical charge event using source ID, service code, patient reference, timestamp and active tariff.
5. Make payments, refunds, dispensing, stock movement and invoice posting idempotent.
6. Use immutable financial ledger and reversal/credit/debit correction patterns.
7. Do not hardcode statutory payroll rates or unapproved tax assumptions.
8. Keep external provider integration disabled until credentials, legal approvals, test environment and acceptance owner are confirmed.
9. Emit enterprise events through shared outbox and shared event envelope.
10. Do not access or mutate Member A private clinical ORM models.
11. Publish OpenAPI, tests, event catalogue updates and migration ownership notes with each module.

## 41. Shared platform owner checklist

1. Maintain API versioning, shared envelopes, error codes and request tracing.
2. Maintain IAM, RBAC, department/patient scope and session revocation.
3. Maintain audit schema, outbox dispatch, event schema registry and Redis Channels configuration.
4. Maintain document authorization and secure file delivery.
5. Maintain OpenAPI aggregation and contract test pipeline.
6. Maintain WebSocket authentication, group authorization, revocation and reconnect semantics.
7. Maintain system health, backup, restore and monitoring interfaces.
8. Review all cross-domain contract changes before merge.

---

## 42. Resolved Technical Gaps & Design Decisions



### V2 authentication and workspace API additions

All paths below are relative to `/api/v1/`; retain existing auth endpoints. Login accepts existing username/password plus optional `workspace_slug` as a requested context, never a role claim. Return authorized workspace summaries and session state; MFA-required response contains only a short-lived challenge, no full session. An active account never needs invitation activation. Use generic invalid credential errors; authenticated users requesting an unauthorized workspace receive 403. Browser uses same-origin secure cookies and CSRF; no tokens in URLs or local storage.

| Method | Route | Request / response and guard |
|---|---|---|
| GET | /auth/workspaces/ | Authorized grants with slug, department, expiry; no other users' grants |
| POST | /auth/workspaces/select/ | grant_id; validate current role/scope; return context and permission_version; invalidate old subscriptions |
| POST | /auth/mfa/verify/ | challenge_id, proof; single-use challenge, rate limit; issue session only on success |
| POST | /auth/mfa/enrol/ | Approved authenticated or restricted activation context; return enrollment challenge |
| POST | /auth/mfa/enrol/confirm/ | challenge_id, proof; verify before enabling device |
| POST | /iam/staff-invitations/ | employee_id, approved assignment IDs; authorized admin; 201 invitation metadata, secret delivered securely |
| POST | /iam/staff-invitations/{id}/revoke/ | reason; authorized admin; 200 revoked |
| POST | /auth/activate/ | invitation token, new password; atomic consume; 200 activation or MFA required; invalid/expired generic error |
| POST | /iam/users/{id}/suspend/ | reason; revoke sessions/grants access immediately |
| POST | /iam/users/{id}/restore/ | reason, approval; revalidate grants; no automatic old session restoration |
| POST | /iam/users/{id}/workspace-grants/ | role assignment ID, workspace slug, validity; authorized admin |
| DELETE | /iam/workspace-grants/{id}/ | revoke with audited reason via approved request contract |
| POST | /iam/users/{id}/revoke-sessions/ | reason; privileged admin; revoke sockets and sessions |

Patient enrolment remains `/portal/enrolments/`; never accept a client-selected staff role. Registration of a hospital patient is distinct from creation of a portal credential. Patient with no phone/email may receive care and assisted enrolment subject to identity policy.

### V2 departmental handoff API

| Method | Route | Contract |
|---|---|---|
| GET | /handoffs/ | Direction, state, department, patient scope, pagination; only authorized records |
| POST | /handoffs/ | task_type, source_ref, destination_department_id, patient/encounter reference when applicable, priority, due_at; Idempotency-Key; validate domain relationship; 201 |
| GET | /handoffs/{id}/ | Authorized task and history; minimal data |
| POST | /handoffs/{id}/transition/ | action, expected_version, reason if required; 200 or 409 stale version; domain-specific authorization |
| GET | /patients/{id}/journey/ | Authorized timeline of encounters, orders, handoffs and release states; cursor pagination; patient portal uses separate filtered projection |

Transition actions acknowledge, start, complete, reject, cancel; completion requires domain evidence where applicable. Reject/cancel require reason. No generic task endpoint may sign prescriptions, release lab results, allocate beds or post invoices. Source domain commands remain authoritative. Duplicate idempotency key with different body returns conflict. Audit every transition and permission change.

### V2 real-time additions

Use existing event envelope and connection route. Add `handoff.created`, `handoff.updated`, `handoff.escalated`, `iam.permissions.changed`, `iam.session.revoked` and `journey.updated` as proposed event types. Payload: event ID, resource ID, version, correlation ID, timestamp; no patient name or clinical content. Server derives user/department groups from current grants; never trust arbitrary group names. Recheck authorization on subscription and dispatch; close revoked sessions, remove old context groups on switch, refetch REST after reconnect or version gap. Notifications are persisted in existing notification service; delivery/read state is distinct from task acknowledgement. No WebSocket message constitutes a clinical command.

### V2 contract tests

Test active demo-like fixture login without activation; expired/replayed invitation; simultaneous activation; MFA challenge expiry; wrong portal; multi-role context switch; suspended user and socket revocation; patient attempting staff route; direct unauthorized handoff; duplicate command; stale transition; unauthorized journey projection; reconnect and duplicate event. Fixtures are synthetic and enabled only in development/test. Shared owns IAM and transport; A/B own their domain commands and tests.


This section records implementation decisions needed to turn the source's REST/API and integration requirements into executable contracts. These decisions do not silently imply hospital approval of external providers or clinical policies.

| Gap in source | Resolution in this specification | Approval or follow-up |
|---|---|---|
| Only a core set of REST endpoints is enumerated | Preserve all source endpoints and add resource read/update/approval/history/action routes needed by the named workflows | Review OpenAPI before sprint implementation |
| No universal response shape | Define common `data`, `meta`, `links` and error envelopes | Shared owner locks envelope |
| No consistent pagination contract | Define standard pagination/search/filter/sort parameters and caps | Shared owner publishes defaults |
| No standard request correlation | Require request ID and correlation ID propagation | DevOps and backend owners configure |
| Idempotency mentioned only for sensitive financial/stock operations | Require idempotency for payments, refunds, dispensing, stock movements, charge posting, invoice generation from source events, bed allocation and blood issue | Each owner adds replay/concurrency tests |
| Cross-domain billing source not specified | Define Member A charge event and Member B tariff validation/posting/reconciliation contract | A+B sign off service codes and payload |
| No event broker contract | Use transactional outbox and Redis Channels; publish only after commit | Shared owner implements outbox |
| WebSocket channels/events not specified | Define event envelope, groups, event catalogue, reconnect and privacy behavior | Hospital validates display-safe queue token policy |
| No WebSocket delivery guarantees | At-least-once delivery; client dedupe; REST refresh after reconnect/sequence gap | Contract tests required |
| No patient identity reconciliation API | Add temporary identity and controlled merge/reconciliation endpoints | Hospital approves identity proof and merge roles |
| No emergency identity/payment boundary in API table | Emergency encounter API must allow temporary identity and not block treatment on payment | Clinical leadership validates emergency workflow |
| No finalized clinical amendment API | Add amendment/version endpoints; prohibit silent overwrite | Medical superintendent approves amendment workflow |
| Bed race condition not addressed at API layer | Transactional allocation, unique active allocation, conflict response | A implements concurrency test |
| Appointment slot concurrency not explicit | Atomic slot reservation and duplicate booking conflict | Hospital approves scheduling rules |
| Lab result approval represented only as record endpoint | Separate draft, verify, approve/release, amendment endpoints | Lab head approves release matrix |
| Critical lab notification privacy not specified | Minimal event to restricted recipient; value retrieved via authorized REST | Lab head approves critical thresholds/escalation |
| Public queue privacy not specified | Public display receives sanitized token and status only | Hospital approves token display policy |
| Payment callback security not specified | Verify signature, replay window, dedupe, reconcile ambiguous outcomes | Payment provider details required |
| Refund approval segregation not specified | Separate request, approve/reject, process actions | Finance approves thresholds and roles |
| Posted invoice/journal correction not defined | Use cancellation only where policy permits; otherwise credit/debit notes or journal reversal | Accountant approves policy |
| Integration providers unspecified | Define adapter boundaries; keep provider integrations disabled until approved | Provider/vendor onboarding required |
| ABDM/ABHA onboarding unspecified | No live integration assumed; consent and onboarding required | Hospital compliance owner confirms |
| PACS/DICOM and lab equipment protocols unspecified | Adapter boundary only; no protocol or device assumed | Vendors and infrastructure team validate |
| External insurance/government interfaces unspecified | Support manual tracking plus approved adapter when available | Insurer/scheme API specs required |
| File upload security unspecified | Central document API, allow-list, size limits, malware scanning, access grants, audit | Security owner approves file policy |
| Export privacy/audit incomplete | Separate export permission, audit filters/scope and secure expiring downloads | Hospital approves retention and export roles |
| Role names and fine-grained scope need final confirmation | Use 16-role baseline with role + department + patient scope; server checks every request | Hospital management approves final grants |
| Patient portal delegation not fully defined | Explicit own-record scope and controlled guardian/delegate flow | Hospital approves proof and consent process |
| Telemedicine provider and recording policy unspecified | Scheduling/session contract only; no vendor, recording, or autonomous clinical features assumed | Legal/clinical approval required |
| Payroll statutory rates vary and are not in source | Effective-dated configurable payroll rules; no hardcoded rates | Payroll professional validates applicable state/period |
| NFR numeric response targets are not fully approved in source | Avoid committing unapproved numeric SLA; measure and finalize in deployment plan | Hospital/DevOps agree targets |
| WebSocket reconnect replay not specified | No guaranteed replay; REST snapshot is authoritative after reconnect | Client teams implement refresh |
| Redis durability not specified | Redis is rebuildable transport/cache; PostgreSQL is authoritative | Shared/DevOps document operations |
| Cross-module ORM access could cause ownership conflicts | Stable UUID references and published services/events only | Enforce in code review and CI |
| FR-RPT split responsibility ambiguous | A owns clinical metrics; B owns enterprise/financial metrics; shared envelope/catalog | Both owners sign metric definitions |

### 42.1 Decisions requiring explicit hospital confirmation before production

- Final role-to-permission matrix, department boundaries and break-glass policy.
- Clinical finalization, amendment, result approval and critical-result escalation policies.
- Appointment overlap, queue priority, bed reservation and discharge release rules.
- Patient identity evidence, duplicate merge approval and temporary identity reconciliation.
- Approved tariffs, discounts, tax treatment, payer allocation and invoice correction policy.
- Payment provider, merchant account, callback and settlement reconciliation.
- Insurance/TPA and government scheme integrations.
- ABDM/ABHA onboarding, consent and data exchange.
- Laboratory equipment, PACS/DICOM and medical device interfaces.
- SMS, WhatsApp and email provider, templates and consent.
- Biometric and printer models/protocols.
- Payroll statutory configurations and effective dates.
- Record retention, export retention, backup retention, RPO/RTO and disaster recovery.
- Security controls, encryption/key management, MFA and production monitoring.
- Exact numeric performance and availability targets.

---

## 43. Definition of done for API and socket contracts

An endpoint or event is not complete until all applicable items are true:

- [ ] Owning module and code owner are documented.
- [ ] Method, path/event name, purpose and version are documented.
- [ ] Request fields, types, nullability, validation and examples are defined in OpenAPI.
- [ ] Response fields and error codes are documented.
- [ ] Authentication, role, department and patient scope are enforced server-side.
- [ ] Audit requirements are implemented.
- [ ] Transaction and concurrency behavior is tested.
- [ ] Idempotency is implemented where designated.
- [ ] Cross-domain calls use published contracts only.
- [ ] Outbox event is emitted after commit where required.
- [ ] WebSocket payload is minimal and privacy-reviewed.
- [ ] Client reconnect and REST refresh behavior is implemented.
- [ ] Unit, API, permission, integration and contract tests pass.
- [ ] OpenAPI and shared protocol documentation are updated.
- [ ] No private ORM dependency or direct cross-owner database write is introduced.
- [ ] Required hospital/vendor approvals are recorded before production activation.

---

## 44. Source traceability

| Source section | Requirement area | Covered in this file |
|---|---|---|
| FR 9 | Hospital administration | User/configuration APIs and administration contract |
| FR 10 | User management and access control | Authentication, user, role and permission APIs |
| FR 11 | Patient registration and management | Patient identity, duplicate and merge APIs |
| FR 12 | Appointment management | Schedule and appointment APIs |
| FR 13 | Queue and token management | Queue APIs and queue WebSocket events |
| FR 14 | OPD | Encounter APIs |
| FR 15 | EMR | Clinical summary, notes, diagnosis, allergy, amendment APIs |
| FR 16 | Prescription management | Prescription APIs |
| FR 17 | Emergency and casualty | Emergency APIs and events |
| FR 18 | IPD | Admission/discharge APIs |
| FR 19 | Ward and bed management | Bed APIs and events |
| FR 20 | Nursing | Nursing APIs |
| FR 21 | ICU | ICU APIs |
| FR 22 | OT | OT APIs |
| FR 23 | Maternity and newborn | Maternity/newborn APIs |
| FR 24 | Laboratory | LIS APIs and events |
| FR 25 | Radiology | Radiology APIs and events |
| FR 26 | Pharmacy | Pharmacy APIs and events |
| FR 27 | Blood bank | Blood bank APIs |
| FR 28 | Billing | Billing APIs and charge-posting contract |
| FR 29 | Payments and refunds | Payment/refund APIs |
| FR 30 | Insurance and TPA | Insurance APIs |
| FR 31 | Government schemes | Scheme APIs |
| FR 32 | Finance and accounting | Finance APIs |
| FR 33–35 | HR, attendance, payroll | HR/payroll APIs |
| FR 36 | Procurement | Procurement APIs |
| FR 37 | Inventory | Inventory APIs and events |
| FR 38 | Assets/equipment | Asset APIs and events |
| FR 39–41 | Housekeeping, dietary, CSSD | Facilities APIs |
| FR 42–43 | Ambulance, mortuary | Ambulance/mortuary APIs |
| FR 44 | Patient portal | Portal APIs |
| FR 45 | Telemedicine | Telemedicine APIs |
| FR 46 | Communication/notifications | Communication APIs and notification events |
| FR 47 | Rural healthcare/accessibility | Assisted workflow APIs |
| FR 48 | Medical records department | MRD APIs |
| FR 49 | Quality and incident management | Quality APIs |
| FR 50 | Management dashboards and reports | Report catalogue and dashboard APIs |
| FR 51 | Hospital website | Public website and CMS APIs |
| FR 52 | Administration, audit and backup | Shared admin/audit/backup APIs |
| SRS 53 | Technical architecture | Runtime request path and event architecture |
| SRS 57 | API and integration requirements | Source endpoint preservation, API standards and integration boundaries |
| SRS 58–60 | NFR, security, compliance | Security, resilience and approval gates |
| SRS 62–63 | Testing and UAT | Contract test matrix |

**End of File 2 — API and WebSocket Contract Specification.**
