# Sprint 1 API & WebSocket Contracts (`FR-PAT`, `FR-APT`, `FR-QUE`)

**Owner (Backend):** Member A (`feat/a-patient-appointment-queue`)  
**Owner (Frontend):** Member B (`feat/b-reception-doctor-ui`)  
**Scope Count:** **`20`** finalized core REST operations (`5 FR-PAT` + `7 FR-APT` + `8 FR-QUE`) + scoped WebSocket channels (`/ws/v1/workspace/reception/`, `/ws/v1/workspace/doctor/`). Remaining `18` planned operations in `02_api_and_socket_specs.md` §§5–6 (merges, consents, schedules admin, no-show, queue hold/transfer) follow in subsequent slices.  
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
| `POST` | `/api/v1/appointments/` | `R-05` | Supports `Idempotency-Key`. Locks slot row atomically (`select_for_update`) to prevent double booking (`409 SLOT_CONFLICT`). Status starts `confirmed` (or `requested`). |
| `POST` | `/api/v1/appointments/{id}/check-in/` | `R-05` | Transitions `confirmed` → `checked_in` and optionally triggers queue token creation. Invalid transition returns `409`. |
| `POST` | `/api/v1/appointments/{id}/reschedule/` | `R-05` | Atomic release of old slot + lock of new slot. |
| `POST` | `/api/v1/appointments/{id}/cancel/` | `R-05` | Requires `reason`. Frees slot availability without deleting appointment row. |

**Statuses:** `requested`, `confirmed`, `checked_in`, `waiting`, `in_consultation`, `completed`, `cancelled`, `no_show`.

---

## 3. Queue & Token Management (`FR-QUE`)

| Method | Path | Permitted Roles / Scope | Contract Rules |
|---|---|---|---|
| `GET` | `/api/v1/queue/tokens/` | `R-05` (Reception), `R-03` (own doctor/dept queue) | Filter by `department_id`, `doctor_id`, `queue_date`, `status`. |
| `POST` | `/api/v1/queue/tokens/` | `R-05` | Supports `Idempotency-Key`. Generates atomic per-department/date token number (`Q-OPD-001`) for checked-in appointment or walk-in. Emits outbox/Channels event after commit. |
| `POST` | `/api/v1/queue/tokens/{id}/call/` | `R-05`, `R-03` | `waiting` → `called`. |
| `POST` | `/api/v1/queue/tokens/{id}/recall/` | `R-05`, `R-03` | `called` / `skipped` → `recalled`. |
| `POST` | `/api/v1/queue/tokens/{id}/start/` | `R-03` | `called` / `recalled` → `in_service`. |
| `POST` | `/api/v1/queue/tokens/{id}/complete/` | `R-03` | `in_service` → `completed`. |
| `POST` | `/api/v1/queue/tokens/{id}/skip/` | `R-05`, `R-03` | Requires `reason`. |
| `GET` | `/api/v1/queue/boards/{department_id}/display/` | `R-05`, `R-03` (or approved display token) | **Privacy rule:** returns ONLY `token_number`, `status`, `department_name`, `counter_label`, `updated_at` — **never patient name, diagnosis, or phone**. |

**WebSocket Channel (`/ws/v1/workspace/reception/` & `/ws/v1/workspace/doctor/`):**
- Emits minimal `realtime.envelope.v1` (`event_type`: `queue.token_updated`, `resource_id`, `display_token`, `status`, zero PHI). Frontend refetches authoritative REST queue list upon receiving an event or reconnecting.
