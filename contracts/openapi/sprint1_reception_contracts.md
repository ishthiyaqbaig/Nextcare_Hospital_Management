# Sprint 1 API & WebSocket Contracts (`FR-PAT`, `FR-APT`, `FR-QUE`)

> **Task 03E-R / 04B.2-B-R Reconciliation:** Full-stack domain ownership updated from earlier horizontal `Member A/B` draft to **Domain-Based Full-Stack Development (`Developer B` owns backend + frontend)**.

**Full-Stack Owner:** Developer B (`@Abhiramtshetty`, branch `feat/b-patient-appointment-queue` → `integration/sprint-01`)<br>
**Canonical Checkpoints:** `P01-B-CP01`..`P01-B-CP06` *(legacy mapping: `S01-CP01..05` -> `P01-B-CP01..05`, `S01-CP07` -> `P01-B-CP06`)*<br>
**Companion Admin & Billing Contracts:** [sprint1_admin_billing_contracts.md](sprint1_admin_billing_contracts.md)<br>
**Scope Count:** **`20`** finalized core REST operations (`5 FR-PAT` + `7 FR-APT` + `8 FR-QUE`) + scoped WebSocket channels (`/ws/v1/workspace/reception/`, `/ws/v1/workspace/doctor/`). Remaining **`23`** extended operations (`18` after §1 deduplication) in `02_api_and_socket_specs.md` §§5–6 are assigned to Sprints 2/5/9/10 in [api_coverage_matrix.md](api_coverage_matrix.md) §3.1.<br>
**Authority:** [02_api_and_socket_specs.md](../../docs/specifications/02_api_and_socket_specs.md) §§5–6, [03_roles_and_workflows.md](../../docs/specifications/03_roles_and_workflows.md) §§6.1–6.3, [ADR-002](../../docs/adr/ADR-002-centralized-iam-and-custom-user-model.md).

All responses use standard NextCare envelopes (`data` + `meta.request_id` + `meta.timestamp` + `meta.pagination`, or `error.{code,message,field_errors,request_id}`). All endpoints enforce Django session + CSRF + server-side role/department/workspace grant checks (`401`/`403`/`404`/`409`).

---

## 1. Patient Registration & Management (`FR-PAT`)

| Method | Path | Permitted Roles / Scope | Contract Rules |
|---|---|---|---|
| `GET` | `/api/v1/patients/` | `R-05` (Reception), `R-03` (Doctor, care/dept scope), `R-01`/`R-15` (read policy) | Server pagination (`page`, `page_size`), `search` by UHID, name, or phone. Never exposes unauthorized clinical notes. |
| `POST` | `/api/v1/patients/` | `R-05` (Reception) | Generates atomic unique `UHID` (e.g. `NC-2026-001001`). **Mobile number and email MUST be optional** (`FR-PAT` acceptance criterion). Accepts `date_of_birth` OR `approximate_age`. Flags advisory `duplicate_candidates` in response without auto-merging. Records `AuditEvent`. |
| `GET` | `/api/v1/patients/{id}/` | Scoped care / Reception / Admin | Returns demographics, identifiers, emergency contact, guardian, preferred language (`en`/`te`). Returns `404`/`403` when out of scope. |
| `PATCH` | `/api/v1/patients/{id}/` | `R-05` (Reception) | Updates permitted demographic/contact fields with audit before/after snapshot. |
| `GET` | `/api/v1/patients/duplicate-candidates/` | `R-05` (Reception) | Advisory match query (`name`, `phone`, `dob`) returning possible matches; no auto-merge. |

**Minimum `POST /api/v1/patients/` Request Payload:**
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
  "guardian_name": "",
  "emergency_contact_name": "Lakshmi K",
  "emergency_contact_phone": ""
}
```

---

## 2. Appointment Management (`FR-APT`)

| Method | Path | Permitted Roles / Scope | Contract Rules |
|---|---|---|---|
| `GET` | `/api/v1/doctors/` | `R-05`, `R-03` | Lists active doctors & department linkage for scheduling. |
| `GET` | `/api/v1/appointments/availability/` | `R-05`, `R-03` | Query params: `doctor_id`, `department_id`, `date` (`YYYY-MM-DD`). Returns configured time slots and remaining capacity. |
| `GET` | `/api/v1/appointments/` | `R-05` (dept/desk), `R-03` (assigned doctor/dept) | Filter by `date`, `doctor_id`, `department_id`, `status`, `patient_id`. |
| `POST` | `/api/v1/appointments/` | `R-05` (`HOSPITAL` desk scope) | Requires `Idempotency-Key` header (backed by durable request-idempotency key). Locks doctor/schedule + uses PostgreSQL range overlap guard (`APPOINTMENT_SLOT_UNAVAILABLE`, HTTP `409`). Status starts `confirmed` (or `requested`). Records `AuditEvent`. |
| `POST` | `/api/v1/appointments/{id}/check-in/` | `R-05` (`HOSPITAL` desk scope) | Transitions `confirmed` → `checked_in`. *(Pending Joint Approval §6)* Recommended single atomic/idempotent check-in + token allocation service (`allocate_token=true` default): returns existing active token if already issued rather than duplicating; invalid transition returns `409`. |
| `POST` | `/api/v1/appointments/{id}/reschedule/` | `R-05` (`HOSPITAL` desk scope) | Locks source + target doctor/slot keys in canonical ascending UUID/timestamp order to prevent deadlocks (retries SQLSTATE `40001` cleanly up to 3x), releases old slot and claims new slot atomically (`409 APPOINTMENT_SLOT_UNAVAILABLE` if occupied). |
| `POST` | `/api/v1/appointments/{id}/cancel/` | `R-05` (`HOSPITAL` desk scope) | Requires non-empty `reason` (`400` if blank). Transitions to `cancelled`, frees slot for future booking without deleting appointment row, emits `INT-10A` outbox event, writes `AuditEvent`. |

**Canonical Appointment Statuses (`appointments.status` API & DB aligned):** `requested`, `confirmed`, `checked_in` *(replaces draft `01` `arrived`)*, `waiting`, `in_consultation`, `completed`, `cancelled`, `no_show`. Active overlap-blocking statuses: `confirmed`, `checked_in`, `waiting`, `in_consultation`.

---

## 3. Queue & Token Management (`FR-QUE` — `P01-B-CP05`)

| Method | Path | Permitted Roles / Scope | Contract Rules |
|---|---|---|---|
| `GET` | `/api/v1/queue/tokens/` | `R-05` (`HOSPITAL` desk scope), `R-03` (`DEPARTMENT` own/dept scope) | Filter by `department_id`, `doctor_id`, `queue_date` (`YYYY-MM-DD` in `Asia/Kolkata`), `status`. Paginated. |
| `POST` | `/api/v1/queue/tokens/` | `R-05` (`HOSPITAL` desk scope) | Requires `Idempotency-Key`. Atomically increments `queue_sequences` (`SELECT FOR UPDATE` on `(department_id, queue_date)` using `Asia/Kolkata` IST rollover, distinct from FY `DocumentNumberSequence`) to emit `Q-{DEPT}-{NNN}`. Walk-in (`appointment_id=null`) permitted; appointment-linked enforces single non-terminal token via partial UQ. Same-tx `IntegrationOutbox` → post-commit Channels broadcast. |
| `POST` | `/api/v1/queue/tokens/{id}/call/` | `R-05`, `R-03` (`DEPARTMENT` for `R-03`) | `waiting` → `called` (invalid transition → `409 QUEUE_INVALID_TRANSITION`). |
| `POST` | `/api/v1/queue/tokens/{id}/recall/` | `R-05`, `R-03` (`DEPARTMENT` for `R-03`) | `called` / `skipped` → `recalled`. |
| `POST` | `/api/v1/queue/tokens/{id}/start/` | `R-03` (`DEPARTMENT`) | `called` / `recalled` → `in_service` *(replaces draft `01` `in-consultation`)*. |
| `POST` | `/api/v1/queue/tokens/{id}/complete/` | `R-03` (`DEPARTMENT`) | `in_service` → `completed` (terminal). |
| `POST` | `/api/v1/queue/tokens/{id}/skip/` | `R-05`, `R-03` | `waiting` / `called` / `recalled` → `skipped`. Requires non-empty `reason` (`400` if blank). |
| `GET` | `/api/v1/queue/boards/{department_id}/display/` | `R-05`, `R-03` (`R-14`/`AllowAny` blocked unless dedicated display policy `[POL]` approved) | **Zero-PHI rule:** returns ONLY `token_number`, `status`, `department_name`, `counter_label`, `updated_at` — **never patient name, UHID, diagnosis, or phone**. |

**Canonical Queue Statuses (`queue_tokens.status` API & DB aligned):** Non-terminal (`waiting`, `called`, `recalled`, `in_service`, `skipped`); Terminal (`completed`, `cancelled`; `on_hold`/`transferred` deferred to Phase 2).

---

## 4. Reconciled API-to-Model Field Mapping (`Task 04B.2-B-R`)

| Module | API Contract Field (JSON) | DB Column (`01_architecture_and_db.md`) | Resolution & Rule |
|---|---|---|---|
| `FR-PAT` | `phone` | `patients.mobile_primary` | API uses `phone` (optional); serializer maps 1:1 to `mobile_primary` |
| `FR-PAT` | `approximate_age` | `patients.age_years_estimate` | Optional if `date_of_birth` present; integer `0..130` |
| `FR-PAT` | `sex` | `patients.sex_at_registration` | Configured code (`male\|female\|other\|unspecified`) mapped 1:1 |
| `FR-PAT` | `address_line`, `village` | `address_line_1`, `village_or_locality` | Serializer exposes short JSON keys; DB retains canonical columns |
| `FR-PAT` | `guardian_name`, `emergency_contact_*` | `patient_guardians` (`is_primary=True`) | Persisted in normalized `patient_guardians` child row inside same tx |
| `FR-APT` | `status: "checked_in"` | `appointments.status` | Replaces legacy `arrived` string in `01` §7.8 |
| `FR-QUE` | `status: "in_service"` / `"recalled"` | `queue_tokens.status` | Replaces legacy `in-consultation` string in `01` §7.9 |

---

## 5. Concurrency, Transactions & WebSocket Security Rules

1. **Appointment Slot Locking (`btree_gist` + `DoctorProfile` Lock — `RC-03`):** Do **not** rely on locking nonexistent appointment rows. Validate active `DoctorSchedule` window (`Asia/Kolkata` local wall-clock normalized to UTC `TIMESTAMPTZ`), acquire `select_for_update()` on `DoctorProfile` (canonical ascending `(doctor_id, slot_start)` sort on reschedule with bounded retry up to `3x` on `SQLSTATE 40001`/`40P01`), AND enforce PostgreSQL `ExclusionConstraint` (`btree_gist`, available as `trusted=True` extension v`1.8` on PostgreSQL `18.1` — DB owner/admin runs `CREATE EXTENSION IF NOT EXISTS btree_gist;` cleanly across dev/test/CI/integration without `SUPERUSER`) on `(doctor_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&)` `WHERE status IN ('confirmed','checked_in','waiting','in_consultation')`. Overlapping requests fail with canonical **`409 APPOINTMENT_SLOT_UNAVAILABLE`**.
2. **Daily Queue Sequence Safe Initialization (`QueueSequence` — `RC-04`):** Compute `queue_date` in `Asia/Kolkata` IST rollover (distinct from FY `DocumentNumberSequence`). Inside `transaction.atomic()`, ensure the daily row safely without first-request `IntegrityError` races via `INSERT ... ON CONFLICT (department_id, queue_date) DO NOTHING` (or savepoint `get_or_create`), immediately lock with `QueueSequence.objects.select_for_update().get(department_id=..., queue_date=...)`, increment atomically, and insert `QueueToken` inside the same tx (bounded retry on `40001`/`40P01`).
3. **Request Idempotency Persistence (`RC-06` — Pending Joint `G2` Approval):** Persist `Idempotency-Key` claims for `POST /appointments/`, `reschedule`, `check-in`, and `POST /queue/tokens/` in shared table `request_idempotency` (`UQ(scope, actor_user_id, idempotency_key)`, `request_sha256`, `status`, cached JSON response, configurable `[POL]` TTL **SYNTHETIC DEV DEFAULT: 30 days**); conflicting `request_sha256` raises `409 IDEMPOTENCY_PAYLOAD_CONFLICT`.
4. **Atomic Transactional Outbox & WebSockets (`/ws/v1/workspace/reception/` & `/ws/v1/workspace/doctor/`):**
   - Domain mutations insert `IntegrationOutbox` rows **inside the same `transaction.atomic()`**; dispatch runs strictly via `transaction.on_commit()` / Celery fallback.
   - `WorkspaceNotificationConsumer` verifies active Django session, non-revoked `UserSession`, active `WorkspaceGrant`, and department/resource scope (`4401`/`4403`), disconnects or denies upon session/grant revocation on periodic/heartbeat check, emits minimal `realtime.envelope.v1` (`queue.token.updated`, zero PHI), and frontend refetches REST `/api/v1/queue/tokens/` upon reconnect.
5. **Unresolved Contract Decisions Pending Joint B Approval:** Confirm `(a)` atomic idempotent `check-in` + token option, `(b)` `RequestIdempotency` shared table design, `(c)` `seed_demo` `DoctorProfile` + weekday schedule fixture values, `(d)` Doctor Queue Worklist placement inside Portal `3` `Overview` tab (keeping `Patients`/`Consultations`/`Orders` Phase 2 placeholders), and `(e)` `FR-ADM` + `FR-BIL` contracts in [sprint1_admin_billing_contracts.md](sprint1_admin_billing_contracts.md).
