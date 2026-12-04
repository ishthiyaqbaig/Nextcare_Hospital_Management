# Sprint 1 API & WebSocket Contracts (`FR-PAT`, `FR-APT`, `FR-QUE`)

> **Status:** Draft (`Task 04B.2-G2-F` Reconciled `CON-DRAFT` — Planned Unimplemented Sprint 1 Contract; Pending Joint `G2` Approval)<br>
> **Full-Stack Owner:** Developer B (`@Abhiramtshetty`, branch `feat/b-patient-appointment-queue` → target `integration/sprint-01`)<br>
> **Canonical Checkpoints:** `P01-B-CP01`..`P01-B-CP06` *(with **`QueueSequence`/`QueueToken` core allocator placed inside `P01-B-CP04`** for non-mock atomic `check-in`; `P01-A-CP01` `common.RequestIdempotency` + `R-05` `ScopeType.HOSPITAL` prereq for `CP01` accepted gate)*<br>
> **Scope Count:** **`20`** core HTTP draft operations (`5 FR-PAT` + `7 FR-APT` + `8 FR-QUE`) + scoped WS `/ws/v1/workspace/{reception,doctor}/`. Extended **`23`** operations in Spec `02` §§5–6 are mapped in [api_coverage_matrix.md](api_coverage_matrix.md) §3.1.<br>
> **Companion Artifacts:** [canonical_api_mapping_register.md](canonical_api_mapping_register.md) | [sprint1_admin_billing_contracts.md](sprint1_admin_billing_contracts.md) | [integration_register.md](../events/integration_register.md) | [hospital_policy_register.md](../../docs/requirements/hospital_policy_register.md) *(Binding Owner Decisions `OD-01`, `OD-02`, `OD-04`, `OD-05`, `OD-06` [Doctor Queue inside Portal 3 `Overview` tab; future tabs marked Phase 2 planned], `OD-07`)*

All responses use standard NextCare envelopes (`data` + `meta.request_id` + `meta.timestamp` + `meta.pagination` + `links`, or `error.{code,message,details,field_errors,request_id,retryable}`), `NextCareSessionAuthentication` (`HttpOnly` session + `X-CSRFToken`), server-side role/department/workspace grant validation (`401`/`403`/`404`/`409`), and immutable `AuditEvent` logging. Pagination uses `page` (`>=1`, default `1`) and `page_size` (`1..100`, default `20`). Unimplemented endpoints **must NOT be added to [nextcare-v1.yaml](nextcare-v1.yaml)** before live implementation.

---

## 1. Patient Registration & Management (`FR-PAT` — `P01-B-CP01`, `P01-B-CP02`, `5` HTTP Ops)

### 1.1 Contact, Guardian & Consent Authority Separation (`CR-02`)
1. **Guardian / Attendant (`patient_guardians`):** Child rows created ONLY when `guardian` (or legacy non-empty `guardian_name`) is provided. Columns: `full_name` (NN), `relationship` (**nullable** `VARCHAR(40)` — **never fabricated**), `phone` (`nullable`), `email` (`nullable`), `address` (`nullable`), `is_primary`, `is_legal_guardian` (`bool`, default `false`).
2. **Emergency Contact (`patient_emergency_contacts`):** Separate `1:N` child table (`contact_name` NN, `relationship` **nullable** — **never fabricated**, `phone` **nullable**, `priority_order`, `is_active`). **An emergency contact NEVER creates `patient_guardians` rows and NEVER grants consent authority.**
3. **Consent Authority (`patient_consents`):** Sole record of patient/surrogate legal consent (Phase 2/6 endpoints). Neither `guardian` nor `emergency_contact` silently records consent.
4. **Permanent Identity & Optional Contacts (`G2-F03` / `PV-04`):** Every registration mints a permanent UUID and atomic UHID (`ADM` `next_sequence("UHID")`, default format `NC-YYYY-NNNNNN` `[POL-01]`); **`phone` and `email` MUST stay optional**; accepts `date_of_birth` OR `approximate_age` (`0..130`); returns advisory `duplicate_candidates` (zero silent auto-merge); **no hard deletion** permitted; **`Idempotency-Key` header (`1..120` trimmed non-blank visible ASCII, zero control chars) is MANDATORY for EVERY `POST /api/v1/patients/` request, including direct API clients** (`400 IDEMPOTENCY_KEY_REQUIRED` if missing; `400 IDEMPOTENCY_KEY_INVALID` if blank/`>120`/malformed; backed by `common.RequestIdempotency` auth-first replay).

### 1.2 `FR-PAT` Endpoints (`5` Ops)

| # | Method & Path | Roles & Scope | Search / Filter / Ordering | Request Schema & Header / `PATCH` Allow-List | Response (`data`) | Status & Errors | Idempotency & Audit |
|---:|---|---|---|---|---|---|---|---|
| 1 | `GET /api/v1/patients/` | `R-05` (`HOSPITAL`), `R-03` (`DEPARTMENT`/care scope), `R-01, R-15` read | `search` (`uhid`, `first_name`, `last_name`, `phone`); `identity_status`; `ordering` (`-registered_at`, `uhid`, `first_name`) | Query params (`page`, `page_size`) | Paginated `{id, uhid, patient_type, first_name, last_name, date_of_birth, approximate_age, sex, phone, email, village, district, identity_status, registered_at}` (zero clinical notes) | `200`, `401`, `403` | Read-only scoped query |
| 2 | `POST /api/v1/patients/` | `R-05` (`HOSPITAL`) only | N/A | **Header:** `Idempotency-Key` (`1..120` trimmed printable ASCII, **MANDATORY for ALL callers incl. direct API clients**; missing -> `400 IDEMPOTENCY_KEY_REQUIRED`, blank/invalid/`>120` -> `400 IDEMPOTENCY_KEY_INVALID`). **Req:** `first_name` (`<=100`), `(date_of_birth \| approximate_age 0..130)`. **Opt:** `middle_name`, `last_name`, `sex` (`male\|female\|other\|unspecified`), `phone` (`<=20`), `email`, `preferred_language` (`en\|te`), `address_line`, `address_line_2`, `village`, `mandal`, `district`, `state`, `pin_code` (`^[0-9]{6}$`), `guardian` (`{full_name, relationship?, phone?, address?, is_legal_guardian?}`), `emergency_contact` (`{contact_name, relationship?, phone?}`) | `PatientDetail` + `duplicate_candidates[]` (`advisory_only: true`) | `201`, `200` (idempotent replay after auth recheck), `400 IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` / `VALIDATION_ERROR`, `401`, `403`, `409 IDEMPOTENCY_PAYLOAD_CONFLICT` / `IDEMPOTENCY_REQUEST_IN_PROGRESS` | `RequestIdempotency` + `next_sequence("UHID")` + `AuditEvent` + optional `INT-01` outbox (`charge_key: "reg-card"`, `registration_fee_enabled` dev default `false`) |
| 3 | `GET /api/v1/patients/{id}/` | `R-05`, `R-03` (dept scope), `R-01, R-15` | N/A | Path `id` (`uuid`) | Demographics + `guardians[]` + `emergency_contacts[]` + `identifiers[]` | `200`, `401`, `403`, `404` | Read-only (no clinical notes to `R-05`) |
| 4 | `PATCH /api/v1/patients/{id}/` | `R-05` (`HOSPITAL`) only | N/A | **PATCH allow-list:** `first_name`, `middle_name`, `last_name`, `date_of_birth`, `approximate_age`, `sex`, `phone`, `email`, `preferred_language`, `address_line`, `address_line_2`, `village`, `mandal`, `district`, `state`, `pin_code`, `guardian`, `emergency_contact` (`uhid`, `id`, `identity_status`, `merged_into_patient_id` immutable) | Updated `PatientDetail` | `200`, `400`, `401`, `403`, `404` | Single tx; `AuditEvent` before/after |
| 5 | `GET /api/v1/patients/duplicate-candidates/` | `R-05` (`HOSPITAL`) | Query: `name` (`str`), `phone` (`str`), `date_of_birth` (`YYYY-MM-DD`) (min 1 filter) | Query params (`page`, `page_size`) | `[{patient_id, uhid, full_name, date_of_birth, approximate_age, sex, phone_masked, village, district, match_score, matched_on[]}]` | `200`, `400`, `401`, `403` | Advisory read-only; zero auto-merge |

### 1.3 `FR-PAT` Sample Request, Success & Failure Payloads
- **`POST /api/v1/patients/` Request (without phone/email, distinct guardian & emergency contact):**
```json
{
  "first_name": "Ramesh",
  "last_name": "K",
  "date_of_birth": null,
  "approximate_age": 48,
  "sex": "male",
  "phone": "",
  "email": "",
  "address_line": "Village Demo",
  "village": "Demo Mandal",
  "district": "Demo District",
  "state": "Andhra Pradesh",
  "pin_code": "500001",
  "preferred_language": "te",
  "guardian": null,
  "emergency_contact": {
    "contact_name": "Lakshmi K",
    "relationship": null,
    "phone": ""
  }
}
```
- **Missing Both `date_of_birth` & `approximate_age` (`400 VALIDATION_ERROR`):**
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Either date_of_birth or approximate_age is required for regular registration.",
    "field_errors": { "date_of_birth": ["Provide date_of_birth or approximate_age."] },
    "request_id": "11111111-2222-4333-8444-555555555555",
    "retryable": false
  }
}
```

---

## 2. Appointment Management (`FR-APT` — `P01-B-CP03`, `P01-B-CP04`, `7` HTTP Ops)

- **Atomic Check-In Prerequisite (`DEP-01`):** `QueueSequence` and `QueueToken` tables + `allocate_queue_token()` service MUST land inside `appointments 0001` / `P01-B-CP04` so `POST /appointments/{id}/check-in/` (`allocate_token=true` default) persists real PostgreSQL tokens without any mock service.
- **Canonical Appointment Statuses:** `requested`, `confirmed`, `checked_in`, `waiting`, `in_consultation`, `completed`, `cancelled`, `no_show`. Active overlap-blocking statuses in PostgreSQL `ExclusionConstraint`: `confirmed`, `checked_in`, `waiting`, `in_consultation`.

| # | Method & Path | Roles & Scope | Search / Filter / Ordering | Request Schema & Header | Response (`data`) | Status & Errors | Idempotency & Tx |
|---:|---|---|---|---|---|---|---|---|
| 6 | `GET /api/v1/doctors/` | `R-05`, `R-03` | `search` (`full_name`, `registration_number`); filters: `department_id`, `specialization_id`, `available_only`; `ordering` (`full_name`) | Query params | Paginated `{id, user_id, display_name, registration_number, department_id, department_name, specialization_id, consultation_duration_minutes, consultation_room_label, is_available_for_booking}` | `200`, `401`, `403` | Read-only |
| 7 | `GET /api/v1/appointments/availability/` | `R-05`, `R-03` | N/A | **Query Req:** `doctor_id` (`uuid`), `date` (`YYYY-MM-DD` IST). **Opt:** `department_id` | `{doctor_id, department_id, date_ist, timezone: "Asia/Kolkata", slots: [{start_at, end_at, start_ist, end_ist, status: "available\|booked\|blocked", remaining_capacity}]}` | `200`, `400`, `401`, `403`, `404` | Derived from `DoctorSchedule` minus active `appointments` |
| 8 | `GET /api/v1/appointments/` | `R-05` (`HOSPITAL`), `R-03` (`DEPARTMENT`) | Filters: `date` (`YYYY-MM-DD`), `doctor_id`, `department_id`, `patient_id`, `status`; `ordering` (`start_at`, `-created_at`) | Query params (`page`, `page_size`) | Paginated `{id, appointment_number, patient_id, uhid, patient_name, doctor_id, doctor_name, department_id, start_at, end_at, appointment_type, booking_channel, status, cancel_reason}` | `200`, `401`, `403` | Read-only scoped list |
| 9 | `POST /api/v1/appointments/` | `R-05` (`HOSPITAL`) only | N/A | **Header:** `Idempotency-Key` (`<=120`, Req). **Req:** `patient_id`, `doctor_id`, `department_id`, `start_at` (`ISO UTC/IST`), `end_at` (`> start_at`, or derived from schedule slot duration). **Opt:** `appointment_type` (`new\|follow_up\|urgent`, default `new`), `booking_channel` (`counter\|phone`, default `counter`), `reason` (`<=300`) | Created `Appointment` (`status: "confirmed"`) | `201`, `200` (replay), `400`, `401`, `403`, `404`, `409 APPOINTMENT_SLOT_UNAVAILABLE` / `IDEMPOTENCY_*` | `DoctorProfile` lock + `btree_gist` `ExclusionConstraint` + `RequestIdempotency` + same-tx `INT-10A` + `AuditEvent` |
| 10 | `POST /api/v1/appointments/{id}/check-in/` | `R-05` (`HOSPITAL`) only | N/A | **Header:** `Idempotency-Key` (`<=120`, Req). **Opt Body:** `{allocate_token?: bool=true}` | `{appointment, queue_token}` (`status: "checked_in"` + live `QueueToken` when `allocate_token=true`) | `200`, `400`, `401`, `403`, `404`, `409 APPOINTMENT_INVALID_TRANSITION` / `IDEMPOTENCY_*` | Single tx calling real `allocate_queue_token()` (`QueueSequence` + `QueueToken`); same-tx `queue.token.created` + `appointment.status_changed`; `AuditEvent` |
| 11 | `POST /api/v1/appointments/{id}/reschedule/` | `R-05` (`HOSPITAL`) only | N/A | **Header:** `Idempotency-Key` (`<=120`, Req). **Req:** `new_doctor_id` (or same), `new_start_at`, `new_end_at`. **Opt:** `reason` (`<=300`) | Updated `Appointment` | `200`, `400`, `401`, `403`, `404`, `409 APPOINTMENT_SLOT_UNAVAILABLE` / `APPOINTMENT_INVALID_TRANSITION` / `IDEMPOTENCY_*` | Canonical ascending `(doctor_id, slot_start)` lock (`40001`/`40P01` `<=3x` retry) + `INT-10A` + `AuditEvent` |
| 12 | `POST /api/v1/appointments/{id}/cancel/` | `R-05` (`HOSPITAL`) only | N/A | **Header:** `Idempotency-Key` (`1..120` trimmed printable ASCII, **MANDATORY for ALL callers incl. direct API clients** `G2-F04`/`PV-04`; missing -> `400 IDEMPOTENCY_KEY_REQUIRED`, blank/invalid/`>120` -> `400 IDEMPOTENCY_KEY_INVALID`). **Req:** `reason` (non-blank string) | Cancelled `Appointment` (`status: "cancelled"`) | `200` (incl. same-key/same-payload replay after auth recheck!), `400 IDEMPOTENCY_KEY_REQUIRED` / `IDEMPOTENCY_KEY_INVALID` / blank `reason`, `401`, `403`, `404`, `409 APPOINTMENT_INVALID_TRANSITION` (repeated cancel w/ different key) / `IDEMPOTENCY_PAYLOAD_CONFLICT` / `IDEMPOTENCY_REQUEST_IN_PROGRESS` | **Mandatory Cancellation Idempotency (`G2-F04`):** `common.RequestIdempotency` prevents duplicate state transitions, duplicate `INT-10A` outbox events, and duplicate downstream effects across both same-key retries (`200`) and different-key repeats (`409` invalid transition, `0` new events) |

### 2.1 `FR-APT` Slot Conflict Failure Example (`409 APPOINTMENT_SLOT_UNAVAILABLE`)
```json
{
  "error": {
    "code": "APPOINTMENT_SLOT_UNAVAILABLE",
    "message": "Selected doctor slot overlaps an existing active booking.",
    "conflict_resource": { "doctor_id": "44444444-5555-4666-8777-888888888888", "start_at": "2026-12-05T04:00:00Z" },
    "request_id": "99999999-1111-4222-8333-444444444444",
    "retryable": false
  }
}
```

---

## 3. Queue & Token Management (`FR-QUE` — `P01-B-CP04` Core / `P01-B-CP05` Full, `8` HTTP Ops)

- **`counter_label` Trusted Allow-List & Display Token Privacy (`CR-03` / `G2-F06` / `DEF-CONTRACT-03`):** `DoctorProfile.consultation_room_label VARCHAR(40)` (nullable, e.g. `"OPD Room 1"`) provides the configured room default, and `QueueToken.counter_label VARCHAR(40)` captures the per-token snapshot. Any optional `counter_label` supplied on `/queue/tokens/`, `/call/`, or `/recall/` **MUST pass server-side allow-list validation** against authorized, configured hospital room/counter labels within the token's authorized `department_id` and caller's active workspace/department scope. Arbitrary free-text, unknown labels, cross-department labels, patient names, or UHIDs **MUST be rejected with `400 VALIDATION_ERROR` (without state mutation, outbox emission, or echoing rejected patient-derived strings into displays, WebSocket events, logs, or unsafe responses)**. `display_token` / `token_number` MUST derive **exclusively** from the approved server-side `QueueSequence`. **Regex and `maxLength` checks alone are NEVER proof of zero PHI.** Anonymous lobby kiosk access remains pending hospital policy `[POL-08]`.
- **Canonical Sprint 1 Queue Statuses & State Transitions:**
  - Non-terminal: `waiting`, `called`, `recalled`, `in_service`, `skipped` *(Phase 1 Sprint 1 scope; `on_hold` & `transferred` deferred to Phase 2 per Spec `02` §6.2)*. Terminal: `completed`, `cancelled`.
  - Valid Transitions (`else 409 QUEUE_INVALID_TRANSITION`): `waiting -> called` (`call`), `called|skipped -> recalled` (`recall`), `called|recalled -> in_service` (`start`), `in_service -> completed` (`complete`), `waiting|called|recalled -> skipped` (`skip`, non-blank `reason`).

| # | Method & Path | Roles & Scope | Filters / Ordering | Request Schema & Header | Response (`data`) | Status & Errors | Idempotency & WS Events |
|---:|---|---|---|---|---|---|---|---|
| 13 | `GET /api/v1/queue/tokens/` | `R-05` (`HOSPITAL`), `R-03` (`DEPARTMENT`) | `department_id`, `doctor_id`, `queue_date` (`YYYY-MM-DD` IST), `status`; `ordering` (`priority`, `sequence_number`, `-created_at`) | Query params (`page`, `page_size`) | Paginated `{id, token_number, queue_date, department_id, doctor_id, patient_id, uhid, patient_name, appointment_id, priority, counter_label, status, version, called_at, completed_at}` | `200`, `401`, `403` | Scoped list (authoritative REST sync after WS reconnect) |
| 14 | `POST /api/v1/queue/tokens/` | `R-05` (`HOSPITAL`) only | N/A | **Header:** `Idempotency-Key` (`<=120`, Req). **Req:** `patient_id`, `department_id`. **Opt:** `doctor_id`, `appointment_id` (`null` walk-in), `priority` (`int 1..5=3`), `counter_label` (`<=40`, **configured dept room allow-list only**) | Created `QueueToken` (server-generated `Q-{DEPT}-{NNN}`, `status: "waiting"`) | `201`, `200` (replay), `400 VALIDATION_ERROR` (incl. untrusted/cross-dept `counter_label`, zero raw string echo), `401`, `403`, `404`, `409 QUEUE_DUPLICATE_ACTIVE_TOKEN` / `IDEMPOTENCY_*` | `QueueSequence` (`ON CONFLICT DO NOTHING` + `select_for_update`) + `RequestIdempotency` + same-tx `queue.token.created` |
| 15 | `POST /api/v1/queue/tokens/{id}/call/` | `R-05` (`HOSPITAL`), `R-03` (`DEPARTMENT`) | N/A | **Opt:** `{counter_label?: str <=40 (MUST match authorized configured room/counter allow-list for token department & caller scope), expected_version?: int}` | Updated `QueueToken` (`status: "called"`) | `200`, `400 VALIDATION_ERROR` (arbitrary/unknown/cross-dept/patient-text `counter_label` rejected w/o raw echo), `401`, `403`, `404`, `409 QUEUE_INVALID_TRANSITION` / `VERSION_CONFLICT` | Sets `called_at`; allow-listed `counter_label`; outbox `queue.token.called`; `AuditEvent` |
| 16 | `POST /api/v1/queue/tokens/{id}/recall/` | `R-05` (`HOSPITAL`), `R-03` (`DEPARTMENT`) | N/A | **Opt:** `{counter_label?: str <=40 (MUST match authorized configured room/counter allow-list for token department & caller scope), expected_version?: int}` | Updated `QueueToken` (`status: "recalled"`) | `200`, `400 VALIDATION_ERROR` (arbitrary/unknown/cross-dept/patient-text `counter_label` rejected w/o raw echo), `401`, `403`, `404`, `409` | Allow-listed `counter_label`; outbox `queue.token.recalled`; `AuditEvent` |
| 17 | `POST /api/v1/queue/tokens/{id}/start/` | `R-03` (`DEPARTMENT`) only | N/A | **Opt:** `{expected_version?: int}` | Updated `QueueToken` (`status: "in_service"`) | `200`, `401`, `403`, `404`, `409` | Outbox `queue.token.started`; `AuditEvent` |
| 18 | `POST /api/v1/queue/tokens/{id}/complete/` | `R-03` (`DEPARTMENT`) only | N/A | **Opt:** `{expected_version?: int}` | Updated `QueueToken` (`status: "completed"`, updates linked `Appointment` if applicable) | `200`, `401`, `403`, `404`, `409` | Sets `completed_at`; outbox `queue.token.completed`; `AuditEvent` |
| 19 | `POST /api/v1/queue/tokens/{id}/skip/` | `R-05` (`HOSPITAL`), `R-03` (`DEPARTMENT`) | N/A | **Req:** `reason` (non-blank string `<=300`). **Opt:** `expected_version` | Updated `QueueToken` (`status: "skipped"`) | `200`, `400` blank `reason`, `401`, `403`, `404`, `409` | Outbox `queue.token.skipped`; `AuditEvent` |
| 20 | `GET /api/v1/queue/boards/{department_id}/display/` | `R-05`, `R-03` (auth staff dev default `[POL-08]`; `403` `R-14`, `401` anon) | `status` default active display | Path `department_id` (`uuid`, supersedes `{id}` alias) | `{department_id, department_name, queue_date, tokens: [{token_number, status, counter_label, updated_at}]}` (**ZERO PHI — value-enforced**) | `200`, `401`, `403`, `404` | Value check (`RV-04`): `token_number` `^[A-Z0-9-]+$`, `counter_label` configured room only — zero name, UHID, phone, or clinical text allowed in field values |

---

## 4. Field Mapping (`CR-02`/`CR-03`), Concurrency & WebSocket Prerequisites (`CR-05`)

| Module | JSON Contract Field | DB Table & Column (`01_architecture_and_db.md`) | Authoritative Rule |
|---|---|---|---|
| `FR-PAT` | `phone` / `approximate_age` / `sex` / `address_line` / `village` | `patients.{mobile_primary, age_years_estimate, sex_at_registration, address_line_1, village_or_locality}` | `phone` & `email` strictly optional; `approximate_age` allowed `0..130` when DOB null |
| `FR-PAT` | `guardian` object (`full_name`, `relationship?`, `phone?`, `address?`, `is_legal_guardian?`) | `patient_guardians` (`is_legal_guardian DEFAULT FALSE`) | Created ONLY when `guardian` provided; `relationship` nullable (never fabricated); does not infer consent |
| `FR-PAT` | `emergency_contact` object (`contact_name`, `relationship?`, `phone?`) | `patient_emergency_contacts` | Separate child table; `relationship` & `phone` nullable; **zero consent/guardian authority** |
| `FR-APT` | `status: "checked_in"` | `appointments.status` | Replaces historical Spec 01 draft `arrived` |
| `FR-QUE` | `counter_label` / `status: "in_service"` | `doctor_profiles.consultation_room_label` -> `queue_tokens.counter_label` / `status` | Snapshot from `DoctorProfile` or `/call/` body; replaces legacy `in-consultation` |

### 4.1 Real-Time WebSocket Contract, Trusted Allow-List & Recorded Prerequisite Gate (`CR-03` / `CR-05` / `G2-F06` / `DEF-CONTRACT-03`)
- **Scoped Invalidation & Server-Side Zero-PHI Guarantees (`CR-03` / `RV-04` / `G2-F06`):** `/ws/v1/workspace/{workspace_slug}/` delivers strictly zero-PHI [realtime.envelope.v1](../events/realtime.envelope.v1.schema.json) notifications (`queue.token.{created,called,recalled,started,completed,skipped}`, `appointment.status_changed`) carrying optional non-PHI `department_id` & `counter_label`. **Server-Side Guarantees:** (1) `display_token` MUST be derived exclusively from the approved server-side `QueueSequence`; (2) any optional `counter_label` on `/call/`, `/recall/`, or `/queue/tokens/` MUST match an authorized, configured hospital room/counter allow-list for the token's `department_id` & caller scope (rejecting unknown, cross-department, or patient-derived free-text values with `400 VALIDATION_ERROR` and **never echoing rejected strings into displays or WebSocket frames**); (3) **regex/maxLength validation alone is NOT treated as proof of zero PHI**; (4) **Frontend (`frontend/src/lib/realtime/`) ALWAYS performs authoritative REST refetch on notification or reconnect**, and anonymous lobby kiosk access stays disabled/pending `[POL-08]`.
- **Recorded Implementation Gap & Hard Activation Gate (`CR-05` / `RV-04` / `DEF-CONTRACT-03` — Do Not Edit `consumers.py` Now):** Existing [WorkspaceNotificationConsumer](../../backend/apps/common/consumers.py#L58-L102) checks `_is_authorized_for_workspace` ONLY inside `connect()`, lacks mid-session session-revocation & grant-expiry closure, lacks department-filtered group routing (`department.{dept_id}.queue` for `R-03`), and lacks a `workspace_event` channel handler. **Departmental/workspace events MUST NOT be enabled until these safeguards land in `P01-A-CP01` / `P01-B-CP05`** with all **`8` mandatory `P01-B-CP05` negative & privacy acceptance tests**: (1) valid configured `counter_label` (`200`); (2) unknown `counter_label` (`400 VALIDATION_ERROR`, no mutation, no echo); (3) `counter_label` belonging to another department (`400` rejected, no echo); (4) patient name supplied as `counter_label` (`400`, zero echo in displays/WS); (5) UHID supplied as `counter_label` (`400`, zero echo in displays/WS); (6) unauthorized workspace/portal access (`403` REST / `4403` WS + `R-05` blocked from `/api/v1/billing/*` and notes); (7) mid-session session revocation & `WorkspaceGrant` expiry closing active sockets; (8) zero-PHI verification across `/queue/boards/{department_id}/display/` responses and outbound WebSocket frames.
