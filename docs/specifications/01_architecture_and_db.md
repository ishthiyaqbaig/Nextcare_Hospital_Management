# 01_architecture_and_db.md

> **V4 Baseline Reconciliation (`ADR-001` / `ADR-002` / `ADR-003`):** The project owner selected **NextCare V4** ([nextcare_v4.html](../design/nextcare_v4.html) and [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md)) as the final UI/UX baseline. V4.1 and V3.2 HTML references below are historical and superseded; V4 department-specific login screens authenticate against the single centralized `iam_users` / `iam_workspace_grants` schema (`ADR-002`). Reconciled frontend paths follow `frontend/src/{app,styles,components/ui,components/shared,lib/api,lib/realtime,features/...}` (`04` §18 + `06` §2). Locked stack versions reflect verified environment: Python 3.11.9, Django 5.2 LTS, PostgreSQL 18.1, Node 24.12.0. Original hospital requirements remain unchanged.

**Project:** NextCare — Lakshmi Kishore Super Speciality Hospital<br>
**Document:** Architecture and PostgreSQL Database Specification<br>
**Version:** 2.0<br>
**Status:** Implementation baseline — subject to hospital architecture and clinical/finance sign-off<br>
**Deployment scope:** One hospital, India<br>
**Currency:** INR (₹)<br>
**Timezone:** `Asia/Kolkata`<br>
**Backend:** Python, Django, Django REST Framework, Django Channels, Celery<br>
**Frontend:** React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts, Lucide Icons<br>
**Data:** PostgreSQL, Redis<br>
**Reporting:** ReportLab, openpyxl<br>
**Infrastructure:** Docker, Docker Compose, Nginx, Gunicorn, ASGI server for Channels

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


## 1. Purpose and authority

This file is the implementation contract for the system architecture, module boundaries, cross-domain service interactions, PostgreSQL schema conventions, migration ownership, concurrency control and audit persistence.

### 1.1 Source baseline

The uploaded BRD/FRD/SRS defines:

- A centralized, modular hospital application with presentation, application, API, database, document-storage, background-processing, security and monitoring layers (SRS §53).
- The locked stack listed above (SRS §54).
- NextCare visual identity and responsive, accessible, keyboard-friendly, regional-language-capable application standards (SRS §55).
- Principal entities, relationships, constraints, transaction requirements, timestamps, user attribution, indexes, decimal financial values, controlled archival and versioned migrations (SRS §56).
- REST API, integration, request tracing and idempotency requirements (SRS §57).
- Low-bandwidth, accessibility, performance, privacy, audit and recovery requirements (SRS §§58–61).

The source lists principal entities and key relationships; it does **not** define every physical column, database type, index, constraint name, event-outbox structure or domain schema ownership. Those details in this file are explicit implementation decisions, not quotations from the SRS.

### 1.2 Design principles

1. One integrated modular monolith; do not split the hospital system into independently deployed microservices.
2. One authoritative PostgreSQL database.
3. One shared patient identity and one shared IAM authority.
4. Domain-owned Django apps and domain-owned tables.
5. No cross-domain direct ORM writes.
6. Cross-domain writes use documented application service contracts.
7. All financial arithmetic uses fixed-precision decimal columns.
8. All persisted instants use timezone-aware timestamps; display in `Asia/Kolkata`.
9. Critical clinical and financial records are corrected through traceable revisions or reversal records, not silent destructive edits.
10. All important state transitions are transactional and audited.
11. Redis is a cache and event-distribution layer, never the authoritative record store.
12. Database constraints enforce critical invariants even when application validation exists.

---

## 2. System architecture

### 2.1 Logical architecture

| Layer | Components | Responsibilities | Owner |
|---|---|---|---|
| Presentation | React, TypeScript, Vite, Tailwind, shadcn/ui | Role-specific screens, responsive layouts, forms, dashboards, public display | Shared shell; A/B domain screens |
| API | Django REST Framework | Versioned JSON endpoints, validation, authorization, pagination, OpenAPI | Shared standards; domain owners |
| Application | Django domain apps and application services | Business rules, state machines, transaction boundaries, permissions | A/B by domain |
| Realtime | Django Channels, ASGI, Redis channel layer | Queue, bed, emergency, critical-result, stock and notification events | Shared transport; domain event producers |
| Persistence | PostgreSQL, Django ORM | Authoritative transactional records, constraints, indexes and migrations | Shared database standards; A/B tables |
| Cache | Redis | Cache, ephemeral coordination where safe, Channels groups | Shared |
| Background processing | Celery workers and scheduler | Notifications, report generation, retries, scheduled tasks, outbox delivery | Shared worker platform; A/B tasks |
| Documents | Private document/object storage | Reports, scans, attachments, prescriptions, employee documents | Shared storage policy; domain metadata owners |
| Reporting | Query services, materialized aggregates where approved, ReportLab, openpyxl, Recharts | PDF/Excel exports, operational and executive dashboards | A clinical; B enterprise |
| Edge and deployment | Nginx, Gunicorn, ASGI server, Docker Compose | TLS termination, reverse proxy, HTTP/WS routing, deployment | Shared |
| Security and operations | IAM, audit, monitoring, backups, secret management | Least privilege, audit, alerting, restore and operational continuity | Shared |

### 2.2 Deployment topology

| Runtime unit | Technology | Purpose |
|---|---|---|
| `web-frontend` | Nginx static hosting or approved frontend container | Serves compiled React application |
| `api-web` | Gunicorn + Django WSGI where synchronous deployment is used | HTTP API requests |
| `realtime-asgi` | ASGI-compatible server + Django Channels | WebSocket connections and async HTTP support |
| `celery-worker-default` | Celery | General asynchronous jobs |
| `celery-worker-critical` | Celery | Priority clinical/operational notifications; queue isolation |
| `celery-beat` | Celery Beat | Scheduled jobs; exactly one active scheduler per environment |
| `postgres` | PostgreSQL | Authoritative data |
| `redis` | Redis | Cache and Channels layer |
| `nginx` | Nginx | TLS, routing, request-size controls and static assets |
| `document-storage` | Private persistent storage or approved object storage | Uploaded files and generated documents |

**Routing rule:** `/api/v1/` routes to the HTTP application; `/ws/v1/` routes to the ASGI application. Nginx must preserve WebSocket upgrade headers and enforce TLS. Gunicorn is not treated as the WebSocket server.

### 2.3 Environment separation

| Environment | Data | External integrations | Access |
|---|---|---|---|
| Local development | Synthetic data only | Mock/sandbox only | Developers |
| CI/test | Disposable synthetic database | Mock services | CI runner |
| UAT | Approved test/de-identified data | Sandbox where available | Named hospital testers |
| Production | Real patient and business data | Approved live integrations | Authorized hospital staff and restricted operations personnel |

Never copy production patient data into development or routine test environments. Production secrets must not be committed to Git.

---

## 3. Repository and code ownership boundaries

### 3.1 Full-stack domain & shared application ownership (`Task 03E-R`)

> **Active Option B Ownership (`Task 03E-R` Domain-Based Full-Stack Parallel):** Per [AGENTS.md](../../AGENTS.md), [MEMBER_A.md](../../MEMBER_A.md), [MEMBER_B.md](../../MEMBER_B.md), [docs/module_register.csv](../module_register.csv), and [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md), NextCare uses **Domain-Based Full-Stack Development with Contract-First Parallel Implementation and CI**. **Developer A (`@ishthiyaqbaig`)** owns the **22 ERP & Shared Platform modules** full-stack (Django models, migrations, APIs, business logic, React screens, tests) plus **shared backend governance** (`backend/config/`, `apps/common/`, `apps/iam/`, `apps/audit/`, `apps/integration/`, migrations review, Python dependencies, Celery/outbox, infrastructure). **Developer B (`@Abhiramtshetty`)** owns the **22 Clinical HMS, Diagnostics, Pharmacy, Portal & Public modules** full-stack (Django models, migrations, APIs, business logic, React screens, tests) plus **shared frontend governance** (shared React components, V4 app shell, routing, API/WebSocket client, TypeScript/Vite configs, `npm` dependencies). **Cross-domain isolation remains strictly binding:** modules never write directly across domain tables and communicate only via versioned REST/service/outbox contracts ([contracts/events/integration_register.md](../../contracts/events/integration_register.md)).

| Path | Owner | Boundary |
|---|---|---|
| `backend/config/` & `requirements*.txt` | Developer A (Shared Backend Lead) | Settings, root URL routing, ASGI/WSGI, Celery bootstrap, Python deps, migration review |
| `backend/apps/common/` | Developer A (B reviews shared schema changes) | Base model, shared enums, common errors, pagination, utilities |
| `backend/apps/iam/` (`FR-IAM`) | Developer A (full-stack) | User, role, permission, user-role assignments, sessions and access policy |
| `backend/apps/administration/` (`FR-ADM`) | Developer A (full-stack) | Hospital profile, departments, specialities, services, tariffs, templates and numbering |
| `backend/apps/audit/` & `FR-SYS` | Developer A (full-stack) | Immutable audit events, access logs, backups, system administration |
| `backend/apps/integration/` | Developer A (Shared Event Bus Lead) | Cross-domain contracts, outbox, inbox and reconciliation framework |
| `backend/apps/billing/` (`FR-BIL`), `payments/` (`FR-PAY`), `insurance/` (`FR-INS`), `government_schemes/` (`FR-GOV`), `finance/` (`FR-FIN`) | Developer A (full-stack) | Charges, invoices, payments, refunds, insurance, government schemes, GL/journals |
| `backend/apps/hrms/` (`FR-HR`, `FR-ATT`), `payroll/` (`FR-PRL`), `procurement/` (`FR-PRO`), `inventory/` (`FR-INV`), `assets/` (`FR-AST`) | Developer A (full-stack) | Employees, shifts, attendance, payroll, procurement, stock batches, assets |
| `backend/apps/facilities/` (`FR-HSK`, `FR-DIE`, `FR-CSSD`), `ambulance/` (`FR-AMB`), `mortuary/` (`FR-MOR`) | Developer A (full-stack) | Housekeeping, diet, CSSD sterilization, ambulance trips, mortuary records |
| `backend/apps/communications/` (`FR-COM`), `quality/` (`FR-QLT`), `executive_reporting/` (`FR-RPT`) | Developer A (full-stack) | Notifications, quality incidents/NABH, cross-system enterprise & KPI reporting |
| `backend/apps/patients/` (`FR-PAT`), `appointments/` (`FR-APT`, `FR-QUE`) | Developer B (full-stack; A reviews migrations/shared) | Patient registry, identifiers, schedules, appointments, queue tokens |
| `backend/apps/clinical/` (`FR-OPD`, `FR-EMR`), `prescriptions/` (`FR-RX`) | Developer B (full-stack; A reviews migrations/shared) | OPD encounters, EMR notes/allergies/diagnoses, prescriptions |
| `backend/apps/emergency/` (`FR-ER`), `inpatient/` (`FR-IPD`, `FR-BED`), `nursing/` (`FR-NUR`), `icu/` (`FR-ICU`), `ot/` (`FR-OT`), `maternity/` (`FR-MAT`) | Developer B (full-stack; A reviews migrations/shared) | Emergency triage, admissions, ward/bed allocation, nursing, ICU, OT, maternity |
| `backend/apps/laboratory/` (`FR-LAB`), `radiology/` (`FR-RAD`), `pharmacy/` (`FR-PHM`), `blood_bank/` (`FR-BBK`) | Developer B (full-stack; A reviews migrations/shared) | Lab LIS, imaging orders/reports, pharmacy dispensing/batches, blood bank |
| `backend/apps/patient_portal/` (`FR-POR`), `telemedicine/` (`FR-TEL`), `rural_access/` (`FR-RUR`), `mrd/` (`FR-MRD`), `hospital_website/` (`FR-WEB`) | Developer B (full-stack; A reviews migrations/shared) | Patient portal, teleconsultation, rural outreach, medical records, public website |

**Ownership note:** Under `Task 03E-R`, `FR-RPT` (50) is wholly owned full-stack by Developer A (consuming read-only clinical aggregates/events from Developer B's clinical modules); `FR-ADM`, `FR-IAM`, and `FR-SYS` are owned full-stack by Developer A with Developer B consuming shared contracts/UI shell hooks.

### 3.2 Frontend & shared UI ownership (`Task 03E-R` & `ADR-001`)

> **Baseline Layout (`ADR-001` / Actual `frontend/src/`):** Implemented root layout uses `frontend/src/app/`, `frontend/src/styles/`, `frontend/src/components/ui/`, `frontend/src/components/shared/`, `frontend/src/lib/api/`, `frontend/src/lib/realtime/`, `frontend/src/features/{administration,billing,clinical,diagnostics,iam,pharmacy,portal,public}/`, and `frontend/src/mocks/`. Under `Task 03E-R`, **Developer B (`@Abhiramtshetty`)** owns the shared frontend foundation, V4 shell, design system ([nextcare_v4_revised.html](../design/nextcare_v4_revised.html)), shared components, and all 22 clinical module UIs, while **Developer A (`@ishthiyaqbaig`)** implements the UI screens for Developer A's 22 ERP/admin modules using Developer B's shared components and V4 shell (`B` reviews shared UI/accessibility changes).

| Path | Owner | Rule |
|---|---|---|
| `frontend/src/app/`, `styles/`, `components/ui/`, `components/shared/`, `lib/` | Developer B (Shared Frontend Lead) | Root providers, router, V4 shell, tokens, reusable components, typed API/WS client |
| `frontend/src/features/clinical/`, `diagnostics/`, `pharmacy/`, `portal/`, `public/` | Developer B (full-stack domain owner) | All 22 Clinical HMS, Diagnostics, Pharmacy, Portal, Telemedicine, Rural, MRD, Public screens |
| `frontend/src/features/iam/`, `administration/`, `billing/` (plus ERP/HR/Inventory/Facilities/Quality/Reports features) | Developer A (B reviews shared V4/UI compliance) | Full-stack UI for Developer A's 22 ERP/admin/support modules consuming B's shared UI kit |

No developer may create a second shared Button, Modal, DataTable, PatientIdentityHeader, KPI card, chart wrapper or status badge. Propose additions to Developer B's shared component registry and wait for approval.

---

## 4. Domain boundaries and cross-domain service contracts

### 4.1 Direct-write prohibition vs. justified modular-monolith foreign keys (`Task 04A.2`)

NextCare is a **modular monolith backed by one PostgreSQL database** — **not** separate physical databases per service. Therefore, **foreign keys across domain modules are NOT universally banned**: they are **permitted and encouraged** where referential integrity is required and the referenced module cleanly precedes the referencing module in the migration DAG without creating circular dependencies (`on_delete=models.PROTECT`). Conversely, **cross-module ORM writes** and **circular migration FKs** remain strictly prohibited:

| Boundary Pattern | Rule (`A` ERP/Shared vs `B` Clinical HMS) | Permitted Examples & Non-Examples |
|---|---|---|
| **Cross-Module Write Ownership** | **Strictly single-owner.** Never import another domain's ORM models to `create()`, `update()`, or `delete()` its tables. | `B` clinical apps never write `billing.Invoice`/`inventory.StockBatch`; `A` ERP apps never mutate `patients.Patient`/`clinical.Encounter`. |
| **Justified Cross-Module Foreign Keys** | **Permitted (`PROTECT`)** when upstream precedes downstream acyclically in the migration DAG and DB-level integrity is vital. | `iam.UserRole.department -> administration.Department` (active); planned `appointments.Appointment.patient -> patients.Patient`, `payments.Payment.invoice -> billing.Invoice`, `tariffs.service -> administration.ServiceCatalog`. **No duplicate patient tables.** |
| **Intentional Decoupled Non-FK UUIDs** | **Reserved only** where an FK would create a circular migration dependency or bind an early kernel table to an unmigrated future app. | `common.DecoupledAuditableModel` (`created_by_id`/`updated_by_id` keeps `administration` before `iam`); `audit_events.patient_id` and `iam_break_glass_events.patient_id` (validated via contract when `patients` exists). |
| **Cross-Module Read Access** | **Permitted read-only** via published domain service contracts/queries (no private queryset coupling). | `FR-DIE` reading `FR-EMR` `patient_allergies`; `FR-RPT` reading `B` clinical aggregate service contracts (`INT-11A`). |
| **Internal Synchronous Service Calls** | **Reserved for immediate atomic invariants** (must commit/roll back together in one PostgreSQL transaction). | `FR-ADM` `next_sequence()`, `FR-PHM -> FR-INV` FEFO stock reservation/deduction (`INT-04A`), `FR-OT -> FR-CSSD` sterile validation (`INT-08`). |
| **Asynchronous Outbox Events** | **Required** for deferred/decoupled downstream state updates across domains via `IntegrationOutbox` → `IntegrationInbox`. | `billing.charge_requested.v1` (`INT-01`–`INT-05`), `bed.cleaning_requested.v1` (`INT-06`), `communications.notification_requested.v1` (`INT-10`). |

### 4.2 Clinical-to-billing charge contract

**Producer:** Developer B clinical/diagnostic/pharmacy domain service (`FR-PAT`, `FR-OPD`, `FR-ER`, `FR-IPD`, `FR-LAB`, `FR-RAD`, `FR-PHM`) or A-owned `FR-AMB`.<br>
**Consumer:** Developer A billing application service (`FR-BIL`).<br>
**Transport:** Transactional `IntegrationOutbox` → `IntegrationInbox` (guarded by `SCH-01` semantic idempotency prerequisite) plus approved synchronous pricing helpers.<br>
**Canonical event:** `billing.charge_requested.v1`.

| Field | Type | Required | Meaning |
|---|---|---:|---|
| `event_id` | UUID | Yes | Unique event identifier |
| `source_module` | VARCHAR(40) | Yes | Producing module |
| `source_record_id` | UUID | Yes | Clinical service/order reference |
| `patient_id` | UUID | Yes | Shared patient identifier |
| `encounter_id` | UUID, nullable | Conditional | OPD/clinical encounter |
| `admission_id` | UUID, nullable | Conditional | IPD admission |
| `service_code` | VARCHAR(60) | Yes | Configured service code |
| `description` | VARCHAR(240) | Yes | Invoice line description |
| `quantity` | NUMERIC(12,3) | Yes | Billable quantity |
| `unit_price` | NUMERIC(14,2) | Yes | Agreed tariff snapshot |
| `discount_amount` | NUMERIC(14,2) | Yes | Defaults to zero |
| `tax_code` | VARCHAR(40), nullable | No | Applicable configured tax code |
| `performed_at` | TIMESTAMPTZ | Yes | Service completion time |
| `ordered_by_user_id` | UUID | Yes | Ordering actor |
| `approved_by_user_id` | UUID, nullable | No | Approver if required |
| `idempotency_key` | VARCHAR(120) | Yes | Duplicate protection |
| `correlation_id` | UUID | Yes | End-to-end trace |

**Rules:**

1. A chargeable event is created only after the clinical service reaches its configured billable state.
2. The clinical transaction writes its source record and `IntegrationOutbox` event atomically inside the same `transaction.atomic()` block (never after commit).
3. The billing consumer stores and deduplicates the event in `IntegrationInbox` (event ID + active semantic `idempotency_key` + `payload_sha256` conflict check) inside one atomic transaction with `BillingChargeRequest` creation; outer retry bookkeeping persists durably on rollback.
4. Active business uniqueness on `(source_module, source_record_id, charge_key)` (`WHERE is_reversed = FALSE`) protects business charge identity separately from transport idempotency (`IntegrationInbox`). Every new Sprint 1+ producer MUST emit a valid canonical non-blank `charge_key` (`strip().lower()`, `1..80` chars, `^[a-z0-9][a-z0-9._:-]*$`); `billing_charge_requests` enforces `charge_key VARCHAR(80) NOT NULL CHECK (btrim(charge_key) <> '' AND charge_key ~ '^[a-z0-9][a-z0-9._:-]*$')` with **no unconditional `DEFAULT 'primary'`** so missing, `null`, empty, or whitespace-only keys fail closed (`INVALID_CHARGE_KEY`). Zero legacy runtime producers exist, so legacy normalization stays **inactive** (allowed only via an explicitly registered legacy compatibility path, never inferred from a missing `charge_key`).
5. Even though `unit_price`/`discount_amount` appear in `billing.charge_requested.v1.schema.json`, caller prices are untrusted: `FR-BIL` always resolves the authoritative active `Tariff.unit_price` (`INR`, `NUMERIC(14,2)`) from `FR-ADM` effective at `performed_at`.
6. Billing returns a posting reference or a structured rejection reason (`TARIFF_NOT_CONFIGURED`, `IDEMPOTENCY_PAYLOAD_CONFLICT`).
7. Rejected events having no `BillingChargeRequest` row remain visible in the integration reconciliation queue (`GET /api/v1/billing/reconciliation/rejected/`) and require explicit `R-10`/`R-01` replay approval (`replayed_from_inbox_id` lineage).
8. A source clinical record is never deleted or rolled back if billing is unavailable or unconfigured (and `FR-PAT` registration never requires an unpaid registration fee).
9. A cancellation after posting creates a formal reversal/credit note (`is_reversed=True`) plus authorized re-issue key (`charge_key` versioned); it never erases the original event.
10. Financial posting (`billing_charge_requests`, `invoices`, `invoice_items`, `payments`, `journals`) is owned exclusively by Developer A (`FR-BIL`, `FR-PAY`, `FR-FIN`).

### 4.3 Other cross-domain contracts (`Task 03E-R` / `Task 04A.2` Aligned)

| Contract | Producer | Consumer | Required behavior |
|---|---|---|---|
| `patients.profile.v1` | Developer B (`FR-PAT`) | All clinical (`B`) & `FR-BIL`/`INS`/`MOR` (`A`) | Authoritative canonical `patient_id` UUID, UHID, and scoped demographics |
| `prescription.ready.v1` | Developer B (`FR-RX`) | Developer B (`FR-PHM`) | Authorized signed prescription reference; pharmacy validates store/scope |
| `inventory.stock_reserve_deduct.v1` | Developer B (`FR-PHM`) | Developer A (`FR-INV`) | Atomic synchronous FEFO batch reservation/deduction inside single transaction |
| `billing.charge_status.v1` | Developer A (`FR-BIL`) | Developer B domains (`OPD`/`LAB`/`RAD`/`PHM`/`IPD`) | Posted/rejected reconciliation status only; no clinical state mutation |
| `payment.status.v1` | Developer A (`FR-PAY`) | `FR-POR` (`B`) / clinical summaries | Scoped payment/receipt summary only; no direct financial table writes |
| `communications.notification_requested.v1` | Any domain (`A`/`B`) | Developer A (`FR-COM`) | Template, recipient reference, opt-in consent, zero PHI in external payloads |
| `audit.record.v1` | Any domain (`A`/`B`) | Developer A (`FR-SYS` audit) | Actor, action, resource, outcome, reason, redacted snapshots, correlation |

### 4.4 Transactional outbox and inbox

The outbox is used where a committed database change must reliably cause an event. The inbox provides consumer deduplication.

- Outbox row creation occurs in the same database transaction as the source business change.
- A Celery publisher claims pending rows in bounded batches.
- Publisher retries use exponential backoff with a configured maximum delay.
- Successful publication records publication timestamp and attempt count.
- Poison events move to a dead-letter/reconciliation state; they are never silently discarded.
- Consumers use a unique event ID and business idempotency key.
- Redis delivery is at-least-once; handlers must be idempotent.
- A WebSocket event is a notification, not a command to mutate authoritative state.

---

## 5. PostgreSQL conventions

### 5.1 Naming and type standards

| Concern | Standard |
|---|---|
| Table names | Lowercase plural snake_case |
| Column names | Lowercase snake_case |
| Primary keys | UUID, generated by application/database-approved UUID generator |
| Foreign keys | UUID; explicit FK constraint |
| Money | `NUMERIC(14,2)` INR; never floating point |
| Quantity | `NUMERIC(12,3)` unless domain-specific precision is approved |
| Percentage/rate | `NUMERIC(8,4)` |
| Date of birth | `DATE`, nullable where unknown |
| Clinical event time | `TIMESTAMPTZ` |
| Hospital-local business date | `DATE`, interpreted in `Asia/Kolkata` |
| Boolean | `BOOLEAN NOT NULL` with explicit default |
| Enumerations | `VARCHAR` plus validated Django choices or lookup table; use lookup tables for administrator-configurable values |
| Free text | `TEXT` only where length is not naturally bounded |
| Short code | `VARCHAR` with explicit maximum |
| JSON | `JSONB` only for extensible metadata, not for core relational facts |
| Soft archival | `is_active`, `archived_at`, `archived_by_id` where appropriate |
| Created/updated | `created_at TIMESTAMPTZ NOT NULL`, `updated_at TIMESTAMPTZ NOT NULL` |
| Attribution | `created_by_id`, `updated_by_id` nullable only for system/import records, otherwise required |
| Tenant/hospital | `hospital_id UUID NOT NULL` for records requiring hospital scope; single-hospital deployment does not remove the column from shared operational records |

### 5.2 Standard column semantics

- **PK:** primary key.
- **FK:** foreign key.
- **UQ:** unique constraint.
- **NN:** not null.
- **IDX:** index.
- **Partial UQ:** unique only for rows meeting the specified predicate, such as active allocations.
- `created_by_id` and `updated_by_id` reference `iam_users.id` when the actor is a user. Automated system actors use a designated system account or explicit nullable attribution with a `source_system` field.
- `deleted_at` is not a routine mechanism for finalized clinical or financial records. Use archival or reversal semantics.
- All timestamps are stored as UTC instants in `TIMESTAMPTZ`; the application displays and accepts hospital-local time in `Asia/Kolkata`.

### 5.3 Standard audit columns

The following are repeated in domain tables where mutable operational records require attribution:

| Column | Type | Null | Constraint / meaning |
|---|---|---:|---|
| `created_at` | TIMESTAMPTZ | No | Insert timestamp |
| `created_by_id` | UUID | Yes for system-created only | FK `iam_users.id` |
| `updated_at` | TIMESTAMPTZ | No | Last update timestamp |
| `updated_by_id` | UUID | Yes for system-updated only | FK `iam_users.id` |
| `is_active` | BOOLEAN | No | Default true for configurable masters only |

Do not add `is_active` to immutable ledger or finalized-document tables as a substitute for cancellation/reversal.

---

## 6. Shared foundation schema

The tables below are owned by Shared Foundation. Column sets are the proposed physical schema. All PKs are UUID unless explicitly stated.

### 6.1 `hospital_profiles`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `hospital_code` | VARCHAR(30) | No | UQ |
| `hospital_name` | VARCHAR(200) | No | NN |
| `registration_number` | VARCHAR(100) | Yes | IDX |
| `address_line_1` | VARCHAR(200) | No | NN |
| `address_line_2` | VARCHAR(200) | Yes | — |
| `city` | VARCHAR(100) | No | NN |
| `district` | VARCHAR(100) | No | NN |
| `state` | VARCHAR(100) | No | Default Andhra Pradesh only after hospital confirmation |
| `country_code` | CHAR(2) | No | Default `IN` |
| `pin_code` | CHAR(6) | No | Indian PIN validation |
| `phone` | VARCHAR(20) | No | — |
| `emergency_phone` | VARCHAR(20) | Yes | — |
| `email` | VARCHAR(254) | Yes | — |
| `website_url` | VARCHAR(255) | Yes | — |
| `logo_document_id` | UUID | Yes | FK `document_files.id` |
| `gstin` | VARCHAR(15) | Yes | UQ when present; validate applicability |
| `timezone` | VARCHAR(64) | No | Default `Asia/Kolkata` |
| `currency_code` | CHAR(3) | No | Default `INR` |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

Indexes: unique `hospital_code`; unique partial `gstin` when not null.

### 6.2 `departments`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `hospital_id` | UUID | No | FK `hospital_profiles.id` |
| `department_code` | VARCHAR(30) | No | UQ with hospital |
| `name` | VARCHAR(120) | No | NN |
| `description` | TEXT | Yes | — |
| `phone_extension` | VARCHAR(20) | Yes | — |
| `is_clinical` | BOOLEAN | No | Default false |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |
| `created_by_id` | UUID | Yes | FK `iam_users.id` |
| `updated_by_id` | UUID | Yes | FK `iam_users.id` |

Constraints/indexes: UQ `(hospital_id, department_code)`; IDX `(hospital_id, name)`; IDX `(is_active)`.

### 6.3 `specializations`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `code` | VARCHAR(30) | No | UQ |
| `name` | VARCHAR(120) | No | NN |
| `description` | TEXT | Yes | — |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

Indexes: UQ `code`; IDX `(name, is_active)`.

### 6.4 `department_specializations`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `department_id` | UUID | No | FK `departments.id` |
| `specialization_id` | UUID | No | FK `specializations.id` |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |

Constraint: UQ `(department_id, specialization_id)`.

### 6.5 `service_catalog`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `service_code` | VARCHAR(60) | No | UQ |
| `service_name` | VARCHAR(180) | No | NN |
| `service_category` | VARCHAR(60) | No | IDX |
| `department_id` | UUID | Yes | FK `departments.id` |
| `description` | TEXT | Yes | — |
| `default_duration_minutes` | INTEGER | Yes | CHECK greater than zero |
| `is_billable` | BOOLEAN | No | Default true |
| `requires_clinical_order` | BOOLEAN | No | Default false |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

Indexes: UQ `service_code`; IDX `(department_id, service_category, is_active)`.

### 6.6 `tariffs`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `service_id` | UUID | No | FK `service_catalog.id` |
| `tariff_code` | VARCHAR(40) | No | UQ |
| `payer_category` | VARCHAR(40) | No | Self-pay/insurer/scheme category |
| `amount` | NUMERIC(14,2) | No | CHECK >= 0 |
| `currency_code` | CHAR(3) | No | Default INR |
| `tax_code` | VARCHAR(40) | Yes | Configured tax reference |
| `effective_from` | DATE | No | NN |
| `effective_to` | DATE | Yes | Must be >= effective_from |
| `approval_status` | VARCHAR(20) | No | Draft/approved/retired |
| `approved_by_id` | UUID | Yes | FK `iam_users.id` |
| `approved_at` | TIMESTAMPTZ | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |
| `created_by_id` | UUID | No | FK `iam_users.id` |

Indexes: IDX `(service_id, payer_category, effective_from, effective_to)`; UQ `tariff_code`. Prevent overlapping approved effective periods for the same service and payer category through transactional validation and database exclusion strategy where feasible.

### 6.7 `document_number_sequences`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `document_type` | VARCHAR(40) | No | NN |
| `prefix` | VARCHAR(30) | No | NN |
| `financial_year` | VARCHAR(9) | Yes | e.g. `2026-27` |
| `current_value` | BIGINT | No | Default 0; CHECK >= 0 |
| `padding_length` | SMALLINT | No | CHECK 1–12 |
| `reset_policy` | VARCHAR(20) | No | Never/year/month |
| `is_active` | BOOLEAN | No | Default true |
| `updated_at` | TIMESTAMPTZ | No | NN |

Constraint: UQ `(document_type, financial_year)` with null-safe handling for non-financial-year sequences. Generate numbers atomically; never use `MAX(number)+1`.

### 6.8 IAM tables

#### `iam_users`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `username` | VARCHAR(150) | No | UQ |
| `email` | VARCHAR(254) | Yes | UQ when present |
| `phone` | VARCHAR(20) | Yes | IDX; not a universal login requirement |
| `password_hash` | VARCHAR(255) | No | Django password hash only |
| `first_name` | VARCHAR(100) | No | NN |
| `last_name` | VARCHAR(100) | Yes | — |
| `is_active` | BOOLEAN | No | False until approved activation; see V2 account state |
| `is_staff` | BOOLEAN | No | Default false |
| `is_superuser` | BOOLEAN | No | Default false; tightly restricted |
| `mfa_enabled` | BOOLEAN | No | Default false |
| `last_login_at` | TIMESTAMPTZ | Yes | — |
| `password_changed_at` | TIMESTAMPTZ | Yes | — |
| `failed_login_count` | INTEGER | No | Default 0 |
| `locked_until` | TIMESTAMPTZ | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

Indexes: UQ username; partial UQ normalized email when present; IDX phone; IDX `(is_active, locked_until)`.

#### `iam_roles`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `code` | VARCHAR(50) | No | UQ |
| `name` | VARCHAR(100) | No | NN |
| `description` | TEXT | Yes | — |
| `is_system_role` | BOOLEAN | No | Default true for seeded 16 roles |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

#### `iam_permissions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `module_code` | VARCHAR(50) | No | NN |
| `resource_code` | VARCHAR(80) | No | NN |
| `action` | VARCHAR(20) | No | View/Create/Edit/Approve/Reject/Cancel/Print/Export/Configure |
| `description` | VARCHAR(200) | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |

Constraint: UQ `(module_code, resource_code, action)`.

#### `iam_role_permissions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `role_id` | UUID | No | FK `iam_roles.id` |
| `permission_id` | UUID | No | FK `iam_permissions.id` |
| `scope_type` | VARCHAR(30) | No | Hospital/department/assigned-patient/self |
| `created_at` | TIMESTAMPTZ | No | NN |
| `created_by_id` | UUID | Yes | FK `iam_users.id` |

Constraint: UQ `(role_id, permission_id, scope_type)`.

#### `iam_user_roles`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `user_id` | UUID | No | FK `iam_users.id` |
| `role_id` | UUID | No | FK `iam_roles.id` |
| `department_id` | UUID | Yes | FK `departments.id` |
| `valid_from` | TIMESTAMPTZ | No | NN |
| `valid_until` | TIMESTAMPTZ | Yes | > valid_from |
| `assigned_by_id` | UUID | No | FK `iam_users.id` |
| `created_at` | TIMESTAMPTZ | No | NN |

Indexes: IDX `(user_id, valid_until)`; IDX `(role_id, department_id)`; prevent overlapping active duplicate assignments.

#### `iam_user_sessions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `user_id` | UUID | No | FK `iam_users.id` |
| `session_hash` | VARCHAR(255) | No | UQ; never store raw token |
| `ip_address` | INET | Yes | — |
| `user_agent` | VARCHAR(500) | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |
| `last_seen_at` | TIMESTAMPTZ | No | NN |
| `expires_at` | TIMESTAMPTZ | No | IDX |
| `revoked_at` | TIMESTAMPTZ | Yes | — |
| `revoked_reason` | VARCHAR(120) | Yes | — |

#### `iam_break_glass_events`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `user_id` | UUID | No | FK `iam_users.id` |
| `patient_id` | UUID | No | FK `patients.id` |
| `reason_code` | VARCHAR(40) | No | NN |
| `reason_text` | TEXT | No | NN |
| `started_at` | TIMESTAMPTZ | No | NN |
| `expires_at` | TIMESTAMPTZ | No | Short bounded duration |
| `ended_at` | TIMESTAMPTZ | Yes | — |
| `reviewed_by_id` | UUID | Yes | FK `iam_users.id` |
| `reviewed_at` | TIMESTAMPTZ | Yes | — |
| `review_outcome` | VARCHAR(30) | Yes | — |

Indexes: IDX `(user_id, started_at)`; IDX `(patient_id, started_at)`; IDX `expires_at`.

### 6.9 `audit_events`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `event_time` | TIMESTAMPTZ | No | IDX |
| `actor_user_id` | UUID | Yes | FK `iam_users.id`; null only for system actor |
| `actor_role_code` | VARCHAR(50) | Yes | Role snapshot |
| `action` | VARCHAR(80) | No | NN |
| `module_code` | VARCHAR(50) | No | IDX |
| `resource_type` | VARCHAR(80) | No | NN |
| `resource_id` | UUID | Yes | IDX with resource type |
| `patient_id` | UUID | Yes | FK `patients.id`; sensitive access audit |
| `outcome` | VARCHAR(20) | No | Success/denied/failure |
| `reason` | TEXT | Yes | Required for configured sensitive actions |
| `ip_address` | INET | Yes | — |
| `user_agent` | VARCHAR(500) | Yes | — |
| `request_id` | UUID | Yes | IDX |
| `correlation_id` | UUID | Yes | IDX |
| `before_snapshot` | JSONB | Yes | Redacted diff; no secrets |
| `after_snapshot` | JSONB | Yes | Redacted diff; no secrets |
| `source_system` | VARCHAR(60) | No | Default `nextcare` |

Audit events are append-only. Application roles have INSERT and SELECT according to policy, but no ordinary UPDATE/DELETE permission. Database owner/operations access is separately controlled and audited.

### 6.10 `system_configurations`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `config_key` | VARCHAR(120) | No | UQ |
| `config_value` | JSONB | No | NN; never store secrets |
| `description` | VARCHAR(250) | Yes | — |
| `effective_from` | TIMESTAMPTZ | No | NN |
| `effective_to` | TIMESTAMPTZ | Yes | >= effective_from |
| `version` | INTEGER | No | Default 1 |
| `is_active` | BOOLEAN | No | Default true |
| `changed_by_id` | UUID | No | FK `iam_users.id` |
| `created_at` | TIMESTAMPTZ | No | NN |

### 6.11 `document_files`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `storage_key` | VARCHAR(500) | No | UQ; private path/key |
| `original_filename` | VARCHAR(255) | No | NN |
| `content_type` | VARCHAR(120) | No | Validated MIME |
| `file_size_bytes` | BIGINT | No | CHECK > 0 |
| `sha256_checksum` | CHAR(64) | No | IDX |
| `scan_status` | VARCHAR(20) | No | Pending/clean/quarantined/rejected |
| `document_category` | VARCHAR(50) | No | NN |
| `uploaded_by_id` | UUID | No | FK `iam_users.id` |
| `uploaded_at` | TIMESTAMPTZ | No | NN |
| `patient_id` | UUID | Yes | FK `patients.id` |
| `retention_until` | DATE | Yes | Policy-derived |
| `is_quarantined` | BOOLEAN | No | Default false |

Indexes: IDX `(patient_id, document_category, uploaded_at)`; IDX `sha256_checksum`.

### 6.12 `integration_outbox`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `event_id` | UUID | No | UQ |
| `event_type` | VARCHAR(120) | No | IDX |
| `schema_version` | SMALLINT | No | Default 1 |
| `aggregate_type` | VARCHAR(80) | No | NN |
| `aggregate_id` | UUID | No | IDX |
| `payload` | JSONB | No | Validated contract payload |
| `occurred_at` | TIMESTAMPTZ | No | NN |
| `available_at` | TIMESTAMPTZ | No | IDX |
| `published_at` | TIMESTAMPTZ | Yes | — |
| `attempt_count` | INTEGER | No | Default 0 |
| `status` | VARCHAR(20) | No | Pending/processing/published/dead |
| `last_error_code` | VARCHAR(80) | Yes | Do not store secrets/PHI in error |
| `correlation_id` | UUID | No | IDX |

Indexes: `(status, available_at)`; `(aggregate_type, aggregate_id)`; unique `event_id`.

### 6.13 `integration_inbox`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `consumer_name` | VARCHAR(80) | No | NN |
| `event_id` | UUID | No | NN |
| `event_type` | VARCHAR(120) | No | NN |
| `received_at` | TIMESTAMPTZ | No | NN |
| `processed_at` | TIMESTAMPTZ | Yes | — |
| `status` | VARCHAR(20) | No | Received/processed/rejected |
| `failure_reason` | TEXT | Yes | Redacted |
| `correlation_id` | UUID | Yes | IDX |

Constraint: UQ `(consumer_name, event_id)`.

---

## 7. Member A — clinical and patient-care schema

All tables in this section are owned and migrated by Member A. UUID PKs are assumed unless stated. `created_at`, `updated_at`, `created_by_id`, `updated_by_id` are included on mutable records unless the table is an immutable event or ledger. All listed FK targets are mandatory unless marked nullable.

### 7.1 `patients`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `hospital_id` | UUID | No | FK hospital |
| `uhid` | VARCHAR(30) | No | UQ |
| `patient_type` | VARCHAR(20) | No | Regular/temporary |
| `first_name` | VARCHAR(100) | Yes | Required before permanent registration |
| `middle_name` | VARCHAR(100) | Yes | — |
| `last_name` | VARCHAR(100) | Yes | — |
| `date_of_birth` | DATE | Yes | — |
| `age_years_estimate` | SMALLINT | Yes | Used only if DOB unknown |
| `sex_at_registration` | VARCHAR(20) | Yes | Configured values |
| `gender_identity` | VARCHAR(40) | Yes | Optional, policy-controlled |
| `blood_group` | VARCHAR(5) | Yes | Controlled values |
| `mobile_primary` | VARCHAR(20) | Yes | Not mandatory |
| `mobile_secondary` | VARCHAR(20) | Yes | — |
| `email` | VARCHAR(254) | Yes | Not mandatory |
| `preferred_language` | VARCHAR(10) | No | Default `en` |
| `address_line_1` | VARCHAR(200) | Yes | — |
| `address_line_2` | VARCHAR(200) | Yes | — |
| `village_or_locality` | VARCHAR(120) | Yes | — |
| `mandal_or_taluk` | VARCHAR(120) | Yes | — |
| `district` | VARCHAR(100) | Yes | — |
| `state` | VARCHAR(100) | Yes | — |
| `pin_code` | CHAR(6) | Yes | Validate when supplied |
| `identity_status` | VARCHAR(20) | No | Unverified/verified/merged |
| `merged_into_patient_id` | UUID | Yes | Self-FK; no self-reference |
| `registered_at` | TIMESTAMPTZ | No | NN |
| `registration_source` | VARCHAR(30) | No | Counter/rural/ER/portal/import |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |
| `created_by_id` | UUID | Yes | FK IAM user |
| `updated_by_id` | UUID | Yes | FK IAM user |

Indexes: UQ `(hospital_id, uhid)`; IDX normalized name; IDX mobile; IDX `(district, village_or_locality)`; IDX `merged_into_patient_id`. Duplicate detection is advisory; it must not auto-merge.

### 7.2 `patient_identifiers`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `patient_id` | UUID | No | FK patients |
| `identifier_type` | VARCHAR(30) | No | Temporary UHID/ABHA/approved ID |
| `identifier_value` | VARCHAR(100) | No | Encrypted or protected as applicable |
| `issuing_authority` | VARCHAR(100) | Yes | — |
| `is_verified` | BOOLEAN | No | Default false |
| `verified_by_id` | UUID | Yes | FK IAM user |
| `verified_at` | TIMESTAMPTZ | Yes | — |
| `valid_from` | DATE | Yes | — |
| `valid_to` | DATE | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |

Indexes: IDX `(patient_id, identifier_type)`; unique identifier scoped by identifier type/issuer where legally and operationally appropriate.

### 7.3 `patient_guardians` *(Reconciled `CR-02` — Distinct from `patient_emergency_contacts`)*

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `patient_id` | UUID | No | FK patients (`PROTECT`) |
| `guardian_name` | VARCHAR(160) | No | NN (row created ONLY when guardian supplied) |
| `relationship` | VARCHAR(40) | **Yes** | **Nullable — never fabricated if omitted** |
| `mobile` | VARCHAR(20) | Yes | — |
| `address` | TEXT | Yes | — |
| `is_primary` | BOOLEAN | No | Default false |
| `is_legal_guardian` | BOOLEAN | No | Default false (never inferred from emergency contact) |
| `is_active` | BOOLEAN | No | Default true (soft-retire only) |
| `created_at` | TIMESTAMPTZ | No | NN |

Index `(patient_id, is_primary)`. Emergency contacts live in a **separate `patient_emergency_contacts`** child table (`id`, `patient_id` FK `PROTECT`, `contact_name` NN, `relationship` **nullable**, `phone` **nullable**, `priority_order` SMALLINT default `1`, `is_active` default `true`) and **never grant consent authority**.

### 7.4 `patient_consents`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `patient_id` | UUID | No | FK patients |
| `consent_type` | VARCHAR(50) | No | NN |
| `consent_status` | VARCHAR(20) | No | Granted/denied/withdrawn |
| `captured_at` | TIMESTAMPTZ | No | NN |
| `captured_by_id` | UUID | No | FK IAM user |
| `witness_name` | VARCHAR(160) | Yes | — |
| `document_id` | UUID | Yes | FK document_files |
| `valid_until` | TIMESTAMPTZ | Yes | — |
| `withdrawn_at` | TIMESTAMPTZ | Yes | — |
| `withdrawal_reason` | TEXT | Yes | — |

Index `(patient_id, consent_type, captured_at)`.

### 7.5 `patient_identity_merges`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `source_patient_id` | UUID | No | FK patients; UQ |
| `target_patient_id` | UUID | No | FK patients |
| `match_reason` | VARCHAR(40) | No | NN |
| `evidence_summary` | TEXT | No | NN |
| `requested_by_id` | UUID | No | FK IAM user |
| `approved_by_id` | UUID | No | FK IAM user; distinct requester |
| `approved_at` | TIMESTAMPTZ | No | NN |
| `merge_status` | VARCHAR(20) | No | Approved/executed/reversed |
| `executed_at` | TIMESTAMPTZ | Yes | — |
| `reversal_of_id` | UUID | Yes | Self-FK |
| `reversal_reason` | TEXT | Yes | — |

Constraints: source != target; one successful merge per source identity; all source identifiers and encounter references remain traceable. A merge never deletes source patient row.

### 7.6 `doctor_profiles`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `user_id` | UUID | No | FK IAM users; UQ |
| `employee_id` | UUID | Yes | Stable Member B employee UUID reference; no cross-domain ORM/FK dependency |
| `registration_number` | VARCHAR(80) | No | UQ |
| `department_id` | UUID | No | FK departments |
| `specialization_id` | UUID | Yes | FK specializations |
| `consultation_duration_minutes` | SMALLINT | No | CHECK > 0 |
| `is_available_for_booking` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

### 7.7 `doctor_schedules`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `doctor_id` | UUID | No | FK doctor_profiles |
| `department_id` | UUID | No | FK departments |
| `weekday` | SMALLINT | No | 1–7 |
| `start_time` | TIME | No | NN |
| `end_time` | TIME | No | > start |
| `slot_duration_minutes` | SMALLINT | No | > 0 |
| `effective_from` | DATE | No | NN |
| `effective_to` | DATE | Yes | >= start |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |

Index `(doctor_id, weekday, effective_from, effective_to)`.

### 7.8 `appointments`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `appointment_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients |
| `doctor_id` | UUID | No | FK doctor_profiles |
| `department_id` | UUID | No | FK departments |
| `appointment_date` | DATE | No | NN |
| `start_at` | TIMESTAMPTZ | No | NN |
| `end_at` | TIMESTAMPTZ | No | > start |
| `appointment_type` | VARCHAR(30) | No | New/follow-up/urgent |
| `booking_channel` | VARCHAR(30) | No | Counter/portal/phone/assisted |
| `status` | VARCHAR(20) | No | Requested/confirmed/arrived/cancelled/no-show/completed |
| `reason` | VARCHAR(300) | Yes | — |
| `booked_by_id` | UUID | Yes | FK IAM user |
| `cancelled_by_id` | UUID | Yes | FK IAM user |
| `cancel_reason` | TEXT | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

Indexes: `(doctor_id, start_at, end_at)`; `(patient_id, appointment_date)`; `(department_id, appointment_date, status)`. Prevent overlapping active reservations for the same doctor through a transaction-safe exclusion/locking strategy; slot policy must support variable durations.

### 7.9 `queue_tokens`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `token_number` | VARCHAR(20) | No | NN |
| `queue_date` | DATE | No | NN |
| `department_id` | UUID | No | FK departments |
| `doctor_id` | UUID | Yes | FK doctor_profiles |
| `patient_id` | UUID | No | FK patients |
| `appointment_id` | UUID | Yes | FK appointments |
| `encounter_id` | UUID | Yes | FK encounters |
| `priority` | SMALLINT | No | Configured priority scale |
| `status` | VARCHAR(20) | No | Waiting/called/in-consultation/completed/skipped/cancelled |
| `called_at` | TIMESTAMPTZ | Yes | — |
| `completed_at` | TIMESTAMPTZ | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |

Indexes: `(department_id, queue_date, status, priority)`; `(patient_id, queue_date)`; UQ `(department_id, queue_date, token_number)`.

### 7.10 `encounters`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `encounter_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients |
| `appointment_id` | UUID | Yes | FK appointments |
| `department_id` | UUID | No | FK departments |
| `doctor_id` | UUID | Yes | FK doctor_profiles |
| `encounter_type` | VARCHAR(20) | No | OPD/ER/IPD/telemedicine |
| `status` | VARCHAR(20) | No | Open/in-progress/completed/cancelled |
| `started_at` | TIMESTAMPTZ | No | NN |
| `ended_at` | TIMESTAMPTZ | Yes | — |
| `chief_complaint` | TEXT | Yes | — |
| `clinical_summary` | TEXT | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |
| `created_by_id` | UUID | No | FK IAM users |

Indexes: `(patient_id, started_at)`; `(department_id, status, started_at)`.

### 7.11 `clinical_diagnoses`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `encounter_id` | UUID | No | FK encounters |
| `patient_id` | UUID | No | FK patients |
| `code_system` | VARCHAR(30) | Yes | e.g. configured coding system |
| `diagnosis_code` | VARCHAR(40) | Yes | — |
| `diagnosis_text` | VARCHAR(300) | No | NN |
| `diagnosis_type` | VARCHAR(20) | No | Provisional/final |
| `is_primary` | BOOLEAN | No | Default false |
| `recorded_by_id` | UUID | No | FK IAM users |
| `recorded_at` | TIMESTAMPTZ | No | NN |
| `status` | VARCHAR(20) | No | Active/resolved/cancelled |

Index `(encounter_id, is_primary)`; `(patient_id, recorded_at)`.

### 7.12 `clinical_notes`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `encounter_id` | UUID | No | FK encounters |
| `patient_id` | UUID | No | FK patients |
| `note_type` | VARCHAR(40) | No | Consultation/progress/discharge/etc. |
| `note_status` | VARCHAR(20) | No | Draft/final/amended/superseded |
| `current_version` | INTEGER | No | Default 1 |
| `created_by_id` | UUID | No | FK IAM users |
| `finalized_by_id` | UUID | Yes | FK IAM users |
| `finalized_at` | TIMESTAMPTZ | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

Index `(patient_id, encounter_id, note_type)`.

### 7.13 `clinical_note_versions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `clinical_note_id` | UUID | No | FK clinical_notes |
| `version_number` | INTEGER | No | > 0 |
| `content` | JSONB | No | Structured note snapshot |
| `amendment_reason` | TEXT | Yes | Required for amended version |
| `author_id` | UUID | No | FK IAM users |
| `recorded_at` | TIMESTAMPTZ | No | NN |
| `supersedes_version_id` | UUID | Yes | Self-FK |
| `approval_status` | VARCHAR(20) | No | Draft/final/approved |

Constraint: UQ `(clinical_note_id, version_number)`. Finalized versions immutable.

### 7.14 `patient_allergies`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `patient_id` | UUID | No | FK patients |
| `substance` | VARCHAR(160) | No | NN |
| `reaction` | VARCHAR(240) | Yes | — |
| `severity` | VARCHAR(20) | Yes | Configured severity |
| `status` | VARCHAR(20) | No | Active/inactive/unverified |
| `onset_date` | DATE | Yes | — |
| `recorded_by_id` | UUID | No | FK IAM users |
| `verified_by_id` | UUID | Yes | FK IAM users |
| `created_at` | TIMESTAMPTZ | No | NN |

Index `(patient_id, status)`.

### 7.15 `vital_signs`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `patient_id` | UUID | No | FK patients |
| `encounter_id` | UUID | Yes | FK encounters |
| `admission_id` | UUID | Yes | FK admissions |
| `recorded_at` | TIMESTAMPTZ | No | NN |
| `temperature_c` | NUMERIC(5,2) | Yes | — |
| `pulse_bpm` | SMALLINT | Yes | — |
| `respiratory_rate` | SMALLINT | Yes | — |
| `systolic_bp_mmhg` | SMALLINT | Yes | — |
| `diastolic_bp_mmhg` | SMALLINT | Yes | — |
| `spo2_percent` | NUMERIC(5,2) | Yes | CHECK 0–100 |
| `height_cm` | NUMERIC(6,2) | Yes | — |
| `weight_kg` | NUMERIC(7,2) | Yes | — |
| `bmi` | NUMERIC(6,2) | Yes | Derived snapshot |
| `pain_score` | SMALLINT | Yes | Configured scale |
| `recorded_by_id` | UUID | No | FK IAM users |

Indexes `(patient_id, recorded_at)` and `(admission_id, recorded_at)`.

### 7.16 `prescriptions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `prescription_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients |
| `encounter_id` | UUID | No | FK encounters |
| `prescriber_id` | UUID | No | FK doctor_profiles |
| `status` | VARCHAR(20) | No | Draft/signed/cancelled/dispensed/part-dispensed |
| `issued_at` | TIMESTAMPTZ | Yes | — |
| `valid_until` | DATE | Yes | — |
| `clinical_instructions` | TEXT | Yes | — |
| `signed_by_id` | UUID | Yes | FK IAM users |
| `signed_at` | TIMESTAMPTZ | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |

Index `(patient_id, issued_at)`.

### 7.17 `prescription_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `prescription_id` | UUID | No | FK prescriptions |
| `line_number` | SMALLINT | No | > 0 |
| `medicine_reference_id` | UUID | Yes | Stable pharmacy medicine reference; no direct cross-domain writes |
| `medicine_name_snapshot` | VARCHAR(180) | No | NN |
| `dose` | VARCHAR(80) | No | NN |
| `route` | VARCHAR(40) | No | NN |
| `frequency` | VARCHAR(80) | No | NN |
| `duration_days` | SMALLINT | Yes | > 0 |
| `quantity` | NUMERIC(12,3) | Yes | — |
| `instructions` | TEXT | Yes | — |
| `substitution_allowed` | BOOLEAN | No | Default false |
| `created_at` | TIMESTAMPTZ | No | NN |

Constraint: UQ `(prescription_id, line_number)`.

### 7.18 `emergency_encounters`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `er_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients; may reference temporary patient |
| `arrival_at` | TIMESTAMPTZ | No | NN |
| `arrival_mode` | VARCHAR(30) | Yes | Ambulance/walk-in/transfer |
| `arrival_notes` | TEXT | Yes | — |
| `triage_category` | VARCHAR(20) | No | Configured acuity |
| `triage_status` | VARCHAR(20) | No | Pending/assessed/reassessed |
| `disposition` | VARCHAR(30) | Yes | Discharged/admitted/transferred/deceased |
| `disposition_at` | TIMESTAMPTZ | Yes | — |
| `attending_doctor_id` | UUID | Yes | FK doctor_profiles |
| `created_by_id` | UUID | No | FK IAM users |
| `created_at` | TIMESTAMPTZ | No | NN |

Indexes `(arrival_at, triage_category)` and `(patient_id, arrival_at)`.

### 7.19 `triage_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `emergency_encounter_id` | UUID | No | FK emergency_encounters |
| `triage_level` | VARCHAR(20) | No | Configured acuity |
| `chief_complaint` | TEXT | No | NN |
| `assessment` | TEXT | Yes | — |
| `recorded_at` | TIMESTAMPTZ | No | NN |
| `recorded_by_id` | UUID | No | FK IAM users |
| `reassessment_due_at` | TIMESTAMPTZ | Yes | — |
| `supersedes_id` | UUID | Yes | Self-FK |

Index `(emergency_encounter_id, recorded_at)`.

### 7.20 `wards`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `ward_code` | VARCHAR(30) | No | UQ |
| `name` | VARCHAR(120) | No | NN |
| `department_id` | UUID | Yes | FK departments |
| `ward_type` | VARCHAR(40) | No | General/ICU/private/etc. |
| `gender_policy` | VARCHAR(20) | Yes | Configured policy |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |

### 7.21 `rooms`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `ward_id` | UUID | No | FK wards |
| `room_number` | VARCHAR(30) | No | NN |
| `room_type` | VARCHAR(40) | No | NN |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |

Constraint: UQ `(ward_id, room_number)`.

### 7.22 `beds`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `room_id` | UUID | No | FK rooms |
| `bed_number` | VARCHAR(30) | No | NN |
| `bed_category` | VARCHAR(40) | No | NN |
| `operational_status` | VARCHAR(20) | No | Available/maintenance/blocked |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

Constraint: UQ `(room_id, bed_number)`; IDX `(room_id, operational_status)`.

### 7.23 `admissions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `admission_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients |
| `encounter_id` | UUID | Yes | FK encounters |
| `admitting_doctor_id` | UUID | No | FK doctor_profiles |
| `admission_type` | VARCHAR(30) | No | Emergency/elective/transfer |
| `admitted_at` | TIMESTAMPTZ | No | NN |
| `discharged_at` | TIMESTAMPTZ | Yes | — |
| `admission_status` | VARCHAR(20) | No | Admitted/transferred/discharged/cancelled |
| `admission_reason` | TEXT | No | NN |
| `discharge_summary_note_id` | UUID | Yes | FK clinical_notes |
| `created_at` | TIMESTAMPTZ | No | NN |
| `created_by_id` | UUID | No | FK IAM users |

Indexes `(patient_id, admitted_at)`; `(admission_status, admitted_at)`.

### 7.24 `bed_allocations`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `admission_id` | UUID | No | FK admissions |
| `bed_id` | UUID | No | FK beds |
| `allocated_at` | TIMESTAMPTZ | No | NN |
| `released_at` | TIMESTAMPTZ | Yes | — |
| `allocation_status` | VARCHAR(20) | No | Active/released/cancelled |
| `allocated_by_id` | UUID | No | FK IAM users |
| `released_by_id` | UUID | Yes | FK IAM users |
| `release_reason` | VARCHAR(160) | Yes | — |

Partial unique index: one active allocation per bed. Index `(admission_id, allocated_at)`. Allocation must lock the bed row in a transaction.

### 7.25 `bed_transfers`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `admission_id` | UUID | No | FK admissions |
| `from_bed_id` | UUID | No | FK beds |
| `to_bed_id` | UUID | No | FK beds |
| `requested_at` | TIMESTAMPTZ | No | NN |
| `completed_at` | TIMESTAMPTZ | Yes | — |
| `reason` | TEXT | No | NN |
| `status` | VARCHAR(20) | No | Requested/approved/completed/rejected |
| `requested_by_id` | UUID | No | FK IAM users |
| `approved_by_id` | UUID | Yes | FK IAM users |

### 7.26 `nursing_assessments`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `admission_id` | UUID | No | FK admissions |
| `patient_id` | UUID | No | FK patients |
| `assessment_type` | VARCHAR(40) | No | NN |
| `assessment_data` | JSONB | No | Versioned structured form |
| `recorded_at` | TIMESTAMPTZ | No | NN |
| `recorded_by_id` | UUID | No | FK IAM users |
| `status` | VARCHAR(20) | No | Draft/final/amended |

Index `(admission_id, recorded_at)`.

### 7.27 `nursing_notes`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `admission_id` | UUID | No | FK admissions |
| `patient_id` | UUID | No | FK patients |
| `note_text` | TEXT | No | NN |
| `note_type` | VARCHAR(40) | No | NN |
| `recorded_at` | TIMESTAMPTZ | No | NN |
| `recorded_by_id` | UUID | No | FK IAM users |
| `finalized_at` | TIMESTAMPTZ | Yes | — |
| `amendment_of_id` | UUID | Yes | Self-FK |

### 7.28 `care_plans`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `admission_id` | UUID | No | FK admissions |
| `patient_id` | UUID | No | FK patients |
| `title` | VARCHAR(180) | No | NN |
| `goals` | TEXT | No | NN |
| `interventions` | JSONB | No | Structured plan |
| `status` | VARCHAR(20) | No | Draft/active/completed/cancelled |
| `created_by_id` | UUID | No | FK IAM users |
| `approved_by_id` | UUID | Yes | FK IAM users |
| `created_at` | TIMESTAMPTZ | No | NN |

### 7.29 `medication_administrations`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `prescription_item_id` | UUID | No | FK prescription_items |
| `admission_id` | UUID | Yes | FK admissions |
| `patient_id` | UUID | No | FK patients |
| `scheduled_at` | TIMESTAMPTZ | Yes | — |
| `administered_at` | TIMESTAMPTZ | Yes | — |
| `dose_given` | VARCHAR(80) | Yes | — |
| `status` | VARCHAR(20) | No | Scheduled/given/held/refused/omitted |
| `reason` | TEXT | Yes | Required for held/refused/omitted |
| `administered_by_id` | UUID | Yes | FK IAM users |
| `witness_user_id` | UUID | Yes | FK IAM users |

### 7.30 `icu_observations`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `admission_id` | UUID | No | FK admissions |
| `patient_id` | UUID | No | FK patients |
| `observed_at` | TIMESTAMPTZ | No | NN |
| `observation_type` | VARCHAR(60) | No | NN |
| `value_numeric` | NUMERIC(12,3) | Yes | — |
| `value_text` | VARCHAR(240) | Yes | — |
| `unit` | VARCHAR(30) | Yes | — |
| `abnormal_flag` | BOOLEAN | No | Default false |
| `recorded_by_id` | UUID | No | FK IAM users |

Index `(admission_id, observed_at)`.

### 7.31 `ot_schedules`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `ot_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients |
| `admission_id` | UUID | Yes | FK admissions |
| `procedure_name` | VARCHAR(200) | No | NN |
| `ot_room` | VARCHAR(40) | No | NN |
| `scheduled_start` | TIMESTAMPTZ | No | NN |
| `scheduled_end` | TIMESTAMPTZ | No | > start |
| `lead_surgeon_id` | UUID | No | FK doctor_profiles |
| `status` | VARCHAR(20) | No | Planned/confirmed/in-progress/completed/cancelled |
| `created_at` | TIMESTAMPTZ | No | NN |

Prevent overlapping confirmed schedules for the same OT room through transaction-safe reservation.

### 7.32 `surgical_checklists`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `ot_schedule_id` | UUID | No | FK ot_schedules |
| `checklist_stage` | VARCHAR(30) | No | Sign-in/time-out/sign-out |
| `checklist_data` | JSONB | No | Versioned checklist response |
| `completed_by_id` | UUID | No | FK IAM users |
| `completed_at` | TIMESTAMPTZ | No | NN |
| `verified_by_id` | UUID | Yes | FK IAM users |

### 7.33 `maternity_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `mother_patient_id` | UUID | No | FK patients |
| `admission_id` | UUID | Yes | FK admissions |
| `pregnancy_number` | SMALLINT | Yes | — |
| `estimated_due_date` | DATE | Yes | — |
| `delivery_at` | TIMESTAMPTZ | Yes | — |
| `delivery_type` | VARCHAR(30) | Yes | Configured values |
| `outcome` | VARCHAR(30) | Yes | Configured values |
| `attending_doctor_id` | UUID | Yes | FK doctor_profiles |
| `recorded_at` | TIMESTAMPTZ | No | NN |
| `created_by_id` | UUID | No | FK IAM users |

### 7.34 `newborn_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `mother_patient_id` | UUID | No | FK patients |
| `patient_id` | UUID | Yes | FK patients once registered |
| `maternity_record_id` | UUID | No | FK maternity_records |
| `birth_at` | TIMESTAMPTZ | No | NN |
| `sex` | VARCHAR(20) | Yes | — |
| `birth_weight_kg` | NUMERIC(5,3) | Yes | — |
| `apgar_1_min` | SMALLINT | Yes | Validated scale |
| `apgar_5_min` | SMALLINT | Yes | Validated scale |
| `temporary_identifier` | VARCHAR(40) | No | UQ |
| `created_at` | TIMESTAMPTZ | No | NN |

### 7.35 `lab_tests`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `test_code` | VARCHAR(60) | No | UQ |
| `test_name` | VARCHAR(180) | No | NN |
| `department_id` | UUID | Yes | FK departments |
| `specimen_type` | VARCHAR(80) | Yes | — |
| `methodology` | VARCHAR(120) | Yes | — |
| `unit` | VARCHAR(40) | Yes | — |
| `reference_range` | JSONB | Yes | Age/sex/context-aware configuration |
| `is_critical_capable` | BOOLEAN | No | Default false |
| `turnaround_minutes` | INTEGER | Yes | > 0 |
| `is_active` | BOOLEAN | No | Default true |

### 7.36 `lab_orders`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `order_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients |
| `encounter_id` | UUID | Yes | FK encounters |
| `admission_id` | UUID | Yes | FK admissions |
| `ordered_by_id` | UUID | No | FK IAM users |
| `priority` | VARCHAR(20) | No | Routine/urgent/stat |
| `status` | VARCHAR(20) | No | Ordered/collected/processing/completed/cancelled |
| `ordered_at` | TIMESTAMPTZ | No | NN |
| `clinical_notes` | TEXT | Yes | — |

Index `(patient_id, ordered_at)`; `(status, priority, ordered_at)`.

### 7.37 `lab_order_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `lab_order_id` | UUID | No | FK lab_orders |
| `lab_test_id` | UUID | No | FK lab_tests |
| `status` | VARCHAR(20) | No | Ordered/collected/processing/resulted/approved |
| `created_at` | TIMESTAMPTZ | No | NN |

Constraint UQ `(lab_order_id, lab_test_id)` unless repeat tests are explicitly represented by a sequence number.

### 7.38 `lab_samples`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `lab_order_item_id` | UUID | No | FK lab_order_items |
| `sample_number` | VARCHAR(40) | No | UQ |
| `specimen_type` | VARCHAR(80) | No | NN |
| `collected_at` | TIMESTAMPTZ | Yes | — |
| `collected_by_id` | UUID | Yes | FK IAM users |
| `received_at` | TIMESTAMPTZ | Yes | — |
| `received_by_id` | UUID | Yes | FK IAM users |
| `rejection_reason` | TEXT | Yes | — |
| `sample_status` | VARCHAR(20) | No | Pending/collected/received/rejected/disposed |

### 7.39 `lab_results`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `lab_order_item_id` | UUID | No | FK lab_order_items |
| `sample_id` | UUID | No | FK lab_samples |
| `result_value` | VARCHAR(240) | No | NN |
| `numeric_value` | NUMERIC(16,5) | Yes | — |
| `unit` | VARCHAR(40) | Yes | — |
| `reference_range_snapshot` | VARCHAR(160) | Yes | Preserve at result time |
| `abnormal_flag` | VARCHAR(20) | Yes | Low/high/critical/normal |
| `is_critical` | BOOLEAN | No | Default false |
| `entered_by_id` | UUID | No | FK IAM users |
| `entered_at` | TIMESTAMPTZ | No | NN |
| `result_version` | INTEGER | No | Default 1 |
| `status` | VARCHAR(20) | No | Draft/submitted/approved/amended |

### 7.40 `lab_result_approvals`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `lab_result_id` | UUID | No | FK lab_results |
| `approver_id` | UUID | No | FK IAM users |
| `decision` | VARCHAR(20) | No | Approved/rejected |
| `decision_reason` | TEXT | Yes | Required for rejection |
| `decided_at` | TIMESTAMPTZ | No | NN |

Index `(lab_result_id, decided_at)`; approver must have Laboratory Approver permission.

### 7.41 `radiology_orders`

> **Task 03D Reconciliation (Sprint 3 Complete Scope):** Extended schema (`radiology_modalities`, `radiology_services`, `radiology_orders` scheduling/prep/performer columns, `radiology_attachments` → `document_files`, `radiology_report_approvals`, and conditional `radiology_dicom_studies`) is specified in [07_diagnostic_imaging_and_radiology.md](07_diagnostic_imaging_and_radiology.md) §4–§5.

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `order_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients |
| `encounter_id` | UUID | Yes | FK encounters (`FR-OPD`/`FR-ER`) |
| `admission_id` | UUID | Yes | FK admissions (`FR-IPD`) |
| `radiology_service_id` | UUID | Yes | FK `radiology_services` |
| `modality` | VARCHAR(30) | No | Configured modality (`XRAY`/`US`/`CT`/`MRI`/custom) |
| `procedure_name` | VARCHAR(180) | No | NN |
| `priority` | VARCHAR(20) | No | Routine/urgent/stat |
| `status` | VARCHAR(20) | No | Ordered/scheduled/in_progress/performed/reported/approved/released/cancelled |
| `preparation_instructions_snapshot` | TEXT | Yes | Copied from service master at order creation |
| `scheduled_at` | TIMESTAMPTZ | Yes | Appointment slot timestamp |
| `performed_at` | TIMESTAMPTZ | Yes | Completion timestamp |
| `performed_by_id` | UUID | Yes | FK IAM users |
| `ordered_by_id` | UUID | No | FK IAM users |
| `ordered_at` | TIMESTAMPTZ | No | NN |

### 7.42 `radiology_reports`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `radiology_order_id` | UUID | No | FK radiology_orders |
| `report_text` | TEXT | No | NN (Findings narrative) |
| `impression` | TEXT | Yes | Radiologist diagnostic impression |
| `technique_notes` | TEXT | Yes | Modality/contrast/sequence notes |
| `critical_finding_flag` | BOOLEAN | No | Default false |
| `report_status` | VARCHAR(20) | No | Draft/final/amended |
| `radiologist_id` | UUID | No | FK doctor_profiles |
| `reported_at` | TIMESTAMPTZ | Yes | — |
| `approved_by_id` | UUID | Yes | FK IAM users (`R-09`) |
| `approved_at` | TIMESTAMPTZ | Yes | — |
| `released_at` | TIMESTAMPTZ | Yes | Gate for `FR-POR` / released clinician views |
| `correction_reason` | VARCHAR(255) | Yes | Required when `supersedes_id` is set |
| `version_number` | INTEGER | No | Default 1 |
| `supersedes_id` | UUID | Yes | Self-FK |

### 7.43 `blood_units`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `unit_number` | VARCHAR(50) | No | UQ |
| `component_type` | VARCHAR(50) | No | NN |
| `blood_group` | VARCHAR(5) | No | NN |
| `collection_date` | DATE | No | NN |
| `expiry_at` | TIMESTAMPTZ | No | NN |
| `screening_status` | VARCHAR(20) | No | Pending/cleared/reactive |
| `storage_location` | VARCHAR(80) | Yes | — |
| `unit_status` | VARCHAR(20) | No | Available/reserved/issued/quarantined/expired/discarded |
| `created_at` | TIMESTAMPTZ | No | NN |

Indexes `(unit_status, expiry_at, blood_group)`; unique unit number.

### 7.44 `blood_requests`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `request_number` | VARCHAR(30) | No | UQ |
| `patient_id` | UUID | No | FK patients |
| `admission_id` | UUID | Yes | FK admissions |
| `component_type` | VARCHAR(50) | No | NN |
| `blood_group_requested` | VARCHAR(5) | Yes | — |
| `units_requested` | SMALLINT | No | CHECK > 0 |
| `priority` | VARCHAR(20) | No | Routine/urgent/emergency |
| `status` | VARCHAR(20) | No | Requested/crossmatch/reserved/issued/rejected/cancelled |
| `requested_by_id` | UUID | No | FK IAM users |
| `requested_at` | TIMESTAMPTZ | No | NN |

### 7.45 `blood_compatibility_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `blood_request_id` | UUID | No | FK blood_requests |
| `blood_unit_id` | UUID | No | FK blood_units |
| `test_result` | VARCHAR(20) | No | Compatible/incompatible/pending |
| `tested_by_id` | UUID | No | FK IAM users |
| `tested_at` | TIMESTAMPTZ | No | NN |
| `approved_by_id` | UUID | Yes | FK IAM users |
| `approved_at` | TIMESTAMPTZ | Yes | — |

### 7.46 `blood_issues`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `blood_request_id` | UUID | No | FK blood_requests |
| `blood_unit_id` | UUID | No | FK blood_units; UQ for single issue |
| `issued_at` | TIMESTAMPTZ | No | NN |
| `issued_by_id` | UUID | No | FK IAM users |
| `received_by_name` | VARCHAR(160) | No | NN |
| `issue_status` | VARCHAR(20) | No | Issued/returned/transfusion-started |
| `return_reason` | TEXT | Yes | — |

### 7.47 Additional Member A modules

These modules are in scope and must not be omitted. Their detailed extension tables are maintained by Member A and must follow the same PK/FK, audit, index and immutability rules above.

| Module | Required tables | Principal fields and relationships |
|---|---|---|
| Ambulance | `ambulances`, `ambulance_requests`, `ambulance_trips` | Vehicle registration UQ, vehicle type, capacity, availability, request patient FK, pickup/destination, dispatch/arrival timestamps, crew references, trip status |
| Mortuary | `mortuary_cases`, `mortuary_releases` | Patient FK where identified, case number UQ, received time, cause/document references subject to access, storage location, release authority, recipient, release timestamp and audit |
| Telemedicine | `telemedicine_sessions`, `telemedicine_participants` | Patient FK, encounter FK, doctor FK, scheduled time, session status, approved meeting provider reference, consent reference, participant role and join/leave times; never persist raw meeting credentials |
| Rural access | `outreach_events`, `assisted_registrations`, `referral_records` | Event date/location, community identifier, assisted patient FK, assistance mode, referral source/destination, follow-up status and responsible staff |
| MRD | `medical_record_requests`, `medical_record_releases`, `medical_record_index` | Patient FK, requested record range, requestor, purpose, approval, release channel, document FK, release timestamp and access audit |
| Clinical reporting | `clinical_report_snapshots` | Report code, period start/end, department scope, generated timestamp, generated-by actor, query version, JSONB aggregate values; no copied unrestricted patient notes |

---

## 8. Member B — revenue, pharmacy and ERP schema

All tables in this section are owned and migrated by Member B. Cross-domain patient, encounter, admission and user references are UUID references validated through shared contracts or permitted stable FK constraints; Member B does not modify Member A records.

### 8.1 `medicines`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `medicine_code` | VARCHAR(60) | No | UQ |
| `generic_name` | VARCHAR(180) | No | NN |
| `brand_name` | VARCHAR(180) | Yes | — |
| `strength` | VARCHAR(80) | Yes | — |
| `dosage_form` | VARCHAR(60) | No | NN |
| `manufacturer` | VARCHAR(160) | Yes | — |
| `schedule_category` | VARCHAR(30) | Yes | Applicable drug schedule |
| `barcode` | VARCHAR(80) | Yes | UQ when present |
| `reorder_level` | NUMERIC(12,3) | No | Default 0 |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |
| `updated_at` | TIMESTAMPTZ | No | NN |

### 8.2 `medicine_batches`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `medicine_id` | UUID | No | FK medicines |
| `store_id` | UUID | No | FK stores |
| `batch_number` | VARCHAR(80) | No | NN |
| `manufactured_on` | DATE | Yes | — |
| `expires_on` | DATE | No | NN |
| `purchase_rate` | NUMERIC(14,2) | No | CHECK >= 0 |
| `mrp` | NUMERIC(14,2) | No | CHECK >= 0 |
| `quantity_received` | NUMERIC(12,3) | No | CHECK >= 0 |
| `quantity_available` | NUMERIC(12,3) | No | CHECK >= 0 |
| `quarantine_status` | VARCHAR(20) | No | Clear/quarantined/recalled |
| `created_at` | TIMESTAMPTZ | No | NN |

Indexes `(medicine_id, expires_on)`; `(store_id, medicine_id, expires_on)`; UQ `(medicine_id, store_id, batch_number)`.

### 8.3 `dispensing_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `dispense_number` | VARCHAR(30) | No | UQ |
| `prescription_reference_id` | UUID | Yes | Developer B (`FR-RX`) prescription reference |
| `patient_id` | UUID | No | Shared patient reference |
| `dispensed_at` | TIMESTAMPTZ | No | NN |
| `dispensed_by_id` | UUID | No | FK IAM users |
| `status` | VARCHAR(20) | No | Draft/dispensed/part-dispensed/reversed |
| `invoice_reference_id` | UUID | Yes | Developer A (`FR-BIL`) invoice reference (contract-linked) |
| `created_at` | TIMESTAMPTZ | No | NN |

### 8.4 `dispensing_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `dispensing_record_id` | UUID | No | FK dispensing_records |
| `medicine_batch_id` | UUID | No | FK medicine_batches |
| `quantity` | NUMERIC(12,3) | No | CHECK > 0 |
| `unit_price` | NUMERIC(14,2) | No | CHECK >= 0 |
| `discount_amount` | NUMERIC(14,2) | No | Default 0 |
| `line_total` | NUMERIC(14,2) | No | Stored calculation snapshot |
| `created_at` | TIMESTAMPTZ | No | NN |

### 8.5 `stores`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `store_code` | VARCHAR(30) | No | UQ |
| `name` | VARCHAR(120) | No | NN |
| `location_description` | VARCHAR(200) | Yes | — |
| `store_type` | VARCHAR(40) | No | Pharmacy/general/central/department |
| `is_active` | BOOLEAN | No | Default true |
| `created_at` | TIMESTAMPTZ | No | NN |

### 8.6 `stock_transactions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `store_id` | UUID | No | FK stores |
| `item_reference_id` | UUID | No | FK medicines or inventory item through explicit item type/reference contract |
| `batch_reference_id` | UUID | Yes | Domain batch reference |
| `transaction_type` | VARCHAR(30) | No | Receipt/dispense/transfer/adjustment/return |
| `quantity_in` | NUMERIC(12,3) | No | Default 0 |
| `quantity_out` | NUMERIC(12,3) | No | Default 0 |
| `source_reference` | VARCHAR(100) | No | Source document/event |
| `idempotency_key` | VARCHAR(120) | No | UQ |
| `occurred_at` | TIMESTAMPTZ | No | NN |
| `performed_by_id` | UUID | No | FK IAM users |
| `reason` | TEXT | Yes | Required for adjustment/reversal |

Check exactly one of quantity_in or quantity_out is positive for ordinary movement. Stock balance must reconcile to immutable movements.

### 8.7 `invoices`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `invoice_number` | VARCHAR(40) | No | UQ |
| `patient_id` | UUID | No | Shared patient reference |
| `encounter_id` | UUID | Yes | Shared encounter reference |
| `admission_id` | UUID | Yes | Shared admission reference |
| `invoice_type` | VARCHAR(30) | No | OPD/IPD/pharmacy/other |
| `invoice_date` | TIMESTAMPTZ | No | NN |
| `subtotal` | NUMERIC(14,2) | No | >= 0 |
| `discount_total` | NUMERIC(14,2) | No | >= 0 |
| `tax_total` | NUMERIC(14,2) | No | >= 0 |
| `rounding_adjustment` | NUMERIC(8,2) | No | Default 0 |
| `grand_total` | NUMERIC(14,2) | No | >= 0 |
| `paid_total` | NUMERIC(14,2) | No | >= 0 |
| `balance_due` | NUMERIC(14,2) | No | >= 0 |
| `status` | VARCHAR(20) | No | Draft/final/part-paid/paid/cancelled/adjusted |
| `finalized_at` | TIMESTAMPTZ | Yes | — |
| `finalized_by_id` | UUID | Yes | FK IAM users |
| `created_by_id` | UUID | No | FK IAM users |
| `created_at` | TIMESTAMPTZ | No | NN |

Indexes `(patient_id, invoice_date)`; `(status, invoice_date)`; `(admission_id, status)`.

### 8.8 `invoice_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `invoice_id` | UUID | No | FK invoices |
| `line_number` | SMALLINT | No | > 0 |
| `source_module` | VARCHAR(40) | No | NN |
| `source_record_id` | UUID | Yes | Source service reference |
| `source_event_id` | UUID | Yes | UQ when present |
| `service_code` | VARCHAR(60) | No | NN |
| `description_snapshot` | VARCHAR(240) | No | NN |
| `quantity` | NUMERIC(12,3) | No | > 0 |
| `unit_price` | NUMERIC(14,2) | No | >= 0 |
| `gross_amount` | NUMERIC(14,2) | No | >= 0 |
| `discount_amount` | NUMERIC(14,2) | No | >= 0 |
| `tax_amount` | NUMERIC(14,2) | No | >= 0 |
| `net_amount` | NUMERIC(14,2) | No | >= 0 |
| `performed_at` | TIMESTAMPTZ | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |

Constraints: UQ `(invoice_id, line_number)`; unique source event to prevent duplicate posting. Finalized invoice items immutable.

### 8.9 `discount_approvals`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `invoice_id` | UUID | No | FK invoices |
| `requested_amount` | NUMERIC(14,2) | No | > 0 |
| `reason` | TEXT | No | NN |
| `requested_by_id` | UUID | No | FK IAM users |
| `approved_by_id` | UUID | Yes | FK IAM users |
| `approval_status` | VARCHAR(20) | No | Pending/approved/rejected |
| `decided_at` | TIMESTAMPTZ | Yes | — |
| `decision_reason` | TEXT | Yes | — |

### 8.10 `credit_debit_notes`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `note_number` | VARCHAR(40) | No | UQ |
| `invoice_id` | UUID | No | FK invoices |
| `note_type` | VARCHAR(10) | No | Credit/debit |
| `amount` | NUMERIC(14,2) | No | > 0 |
| `reason` | TEXT | No | NN |
| `status` | VARCHAR(20) | No | Draft/approved/posted/cancelled |
| `created_by_id` | UUID | No | FK IAM users |
| `approved_by_id` | UUID | Yes | FK IAM users |
| `posted_at` | TIMESTAMPTZ | Yes | — |

### 8.11 `payments`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `payment_number` | VARCHAR(40) | No | UQ |
| `patient_id` | UUID | No | Shared patient reference |
| `payment_method` | VARCHAR(30) | No | Cash/card/UPI/bank/gateway |
| `amount` | NUMERIC(14,2) | No | > 0 |
| `currency_code` | CHAR(3) | No | INR |
| `gateway_reference` | VARCHAR(120) | Yes | UQ when present |
| `idempotency_key` | VARCHAR(120) | No | UQ |
| `status` | VARCHAR(20) | No | Initiated/pending/succeeded/failed/reversed |
| `received_at` | TIMESTAMPTZ | Yes | — |
| `received_by_id` | UUID | Yes | FK IAM users |
| `cash_counter_id` | UUID | Yes | FK cash_counters |
| `created_at` | TIMESTAMPTZ | No | NN |

### 8.12 `payment_allocations`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `payment_id` | UUID | No | FK payments |
| `invoice_id` | UUID | No | FK invoices |
| `allocated_amount` | NUMERIC(14,2) | No | > 0 |
| `allocated_at` | TIMESTAMPTZ | No | NN |
| `allocated_by_id` | UUID | No | FK IAM users |

Index `(invoice_id, allocated_at)`; total allocation cannot exceed succeeded payment amount or invoice balance.

### 8.13 `refunds`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `refund_number` | VARCHAR(40) | No | UQ |
| `payment_id` | UUID | No | FK payments |
| `amount` | NUMERIC(14,2) | No | > 0 |
| `reason` | TEXT | No | NN |
| `status` | VARCHAR(20) | No | Requested/approved/rejected/processed/failed |
| `requested_by_id` | UUID | No | FK IAM users |
| `approved_by_id` | UUID | Yes | FK IAM users |
| `processed_at` | TIMESTAMPTZ | Yes | — |
| `gateway_reference` | VARCHAR(120) | Yes | UQ when present |
| `idempotency_key` | VARCHAR(120) | No | UQ |

### 8.14 `cash_counters`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `counter_code` | VARCHAR(30) | No | UQ |
| `counter_name` | VARCHAR(100) | No | NN |
| `location` | VARCHAR(120) | Yes | — |
| `is_active` | BOOLEAN | No | Default true |

### 8.15 `cash_counter_sessions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `cash_counter_id` | UUID | No | FK cash_counters |
| `opened_by_id` | UUID | No | FK IAM users |
| `opened_at` | TIMESTAMPTZ | No | NN |
| `opening_cash` | NUMERIC(14,2) | No | >= 0 |
| `closed_by_id` | UUID | Yes | FK IAM users |
| `closed_at` | TIMESTAMPTZ | Yes | — |
| `expected_cash` | NUMERIC(14,2) | Yes | — |
| `counted_cash` | NUMERIC(14,2) | Yes | — |
| `variance` | NUMERIC(14,2) | Yes | — |
| `status` | VARCHAR(20) | No | Open/closed/reconciled |

### 8.16 Insurance and government schemes

#### `insurers`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `insurer_code` | VARCHAR(40) | No | UQ |
| `name` | VARCHAR(180) | No | NN |
| `contact_phone` | VARCHAR(20) | Yes | — |
| `contact_email` | VARCHAR(254) | Yes | — |
| `address` | TEXT | Yes | — |
| `is_active` | BOOLEAN | No | Default true |

#### `patient_policies`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `patient_id` | UUID | No | Shared patient reference |
| `insurer_id` | UUID | No | FK insurers |
| `policy_number` | VARCHAR(100) | No | NN; protected |
| `member_number` | VARCHAR(100) | Yes | Protected |
| `valid_from` | DATE | No | NN |
| `valid_to` | DATE | No | >= valid_from |
| `sum_insured` | NUMERIC(14,2) | Yes | >= 0 |
| `verification_status` | VARCHAR(20) | No | Pending/verified/rejected |
| `verified_by_id` | UUID | Yes | FK IAM users |
| `created_at` | TIMESTAMPTZ | No | NN |

#### `insurance_authorizations`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `patient_policy_id` | UUID | No | FK patient_policies |
| `admission_id` | UUID | Yes | Shared admission reference |
| `requested_amount` | NUMERIC(14,2) | No | >= 0 |
| `authorized_amount` | NUMERIC(14,2) | Yes | >= 0 |
| `authorization_number` | VARCHAR(100) | Yes | — |
| `status` | VARCHAR(20) | No | Requested/approved/partial/rejected/expired |
| `requested_at` | TIMESTAMPTZ | No | NN |
| `decided_at` | TIMESTAMPTZ | Yes | — |

#### `insurance_claims`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `claim_number` | VARCHAR(50) | No | UQ |
| `patient_policy_id` | UUID | No | FK patient_policies |
| `invoice_id` | UUID | No | FK invoices |
| `authorization_id` | UUID | Yes | FK insurance_authorizations |
| `claimed_amount` | NUMERIC(14,2) | No | >= 0 |
| `approved_amount` | NUMERIC(14,2) | Yes | >= 0 |
| `settled_amount` | NUMERIC(14,2) | No | Default 0 |
| `status` | VARCHAR(30) | No | Draft/submitted/query/rejected/approved/settled |
| `submitted_at` | TIMESTAMPTZ | Yes | — |
| `external_reference` | VARCHAR(120) | Yes | — |
| `created_by_id` | UUID | No | FK IAM users |

#### `government_scheme_cases`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `scheme_code` | VARCHAR(50) | No | IDX |
| `patient_id` | UUID | No | Shared patient reference |
| `beneficiary_id` | VARCHAR(100) | Yes | Protected |
| `eligibility_status` | VARCHAR(20) | No | Pending/eligible/ineligible |
| `preauthorization_reference` | VARCHAR(120) | Yes | — |
| `claim_reference` | VARCHAR(120) | Yes | — |
| `approved_amount` | NUMERIC(14,2) | Yes | >= 0 |
| `case_status` | VARCHAR(30) | No | Configured workflow |
| `created_at` | TIMESTAMPTZ | No | NN |

### 8.17 Finance and accounting

#### `chart_of_accounts`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `account_code` | VARCHAR(40) | No | UQ |
| `account_name` | VARCHAR(160) | No | NN |
| `account_type` | VARCHAR(30) | No | Asset/liability/equity/income/expense |
| `parent_account_id` | UUID | Yes | Self-FK |
| `is_control_account` | BOOLEAN | No | Default false |
| `is_active` | BOOLEAN | No | Default true |

#### `financial_periods`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `period_code` | VARCHAR(20) | No | UQ |
| `start_date` | DATE | No | NN |
| `end_date` | DATE | No | >= start |
| `status` | VARCHAR(20) | No | Open/closing/closed |
| `closed_by_id` | UUID | Yes | FK IAM users |
| `closed_at` | TIMESTAMPTZ | Yes | — |

#### `journal_entries`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `journal_number` | VARCHAR(40) | No | UQ |
| `financial_period_id` | UUID | No | FK financial_periods |
| `journal_date` | DATE | No | NN |
| `source_module` | VARCHAR(40) | No | NN |
| `source_reference` | VARCHAR(100) | Yes | — |
| `description` | TEXT | No | NN |
| `status` | VARCHAR(20) | No | Draft/approved/posted/reversed |
| `total_debit` | NUMERIC(14,2) | No | >= 0 |
| `total_credit` | NUMERIC(14,2) | No | >= 0 |
| `created_by_id` | UUID | No | FK IAM users |
| `posted_by_id` | UUID | Yes | FK IAM users |
| `posted_at` | TIMESTAMPTZ | Yes | — |

#### `journal_lines`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `journal_entry_id` | UUID | No | FK journal_entries |
| `account_id` | UUID | No | FK chart_of_accounts |
| `line_number` | SMALLINT | No | > 0 |
| `debit_amount` | NUMERIC(14,2) | No | >= 0 |
| `credit_amount` | NUMERIC(14,2) | No | >= 0 |
| `cost_center` | VARCHAR(60) | Yes | — |
| `narration` | VARCHAR(240) | Yes | — |

Check exactly one of debit or credit is positive per line. Posted journal must balance exactly.

#### `expenses`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `expense_number` | VARCHAR(40) | No | UQ |
| `expense_date` | DATE | No | NN |
| `vendor_name` | VARCHAR(180) | No | NN |
| `account_id` | UUID | No | FK chart_of_accounts |
| `amount` | NUMERIC(14,2) | No | > 0 |
| `tax_amount` | NUMERIC(14,2) | No | >= 0 |
| `description` | TEXT | No | NN |
| `document_id` | UUID | Yes | FK document_files |
| `status` | VARCHAR(20) | No | Draft/submitted/approved/paid/rejected |
| `created_by_id` | UUID | No | FK IAM users |
| `approved_by_id` | UUID | Yes | FK IAM users |

### 8.18 HRMS and payroll

#### `employees`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `employee_number` | VARCHAR(40) | No | UQ |
| `first_name` | VARCHAR(100) | No | NN |
| `last_name` | VARCHAR(100) | Yes | — |
| `date_of_birth` | DATE | Yes | — |
| `date_of_joining` | DATE | No | NN |
| `department_id` | UUID | No | FK departments |
| `designation` | VARCHAR(120) | No | NN |
| `employment_type` | VARCHAR(30) | No | NN |
| `mobile` | VARCHAR(20) | Yes | Protected |
| `email` | VARCHAR(254) | Yes | Protected |
| `address` | TEXT | Yes | Protected |
| `pan_reference` | VARCHAR(20) | Yes | Protected |
| `uan_reference` | VARCHAR(30) | Yes | Protected |
| `esi_reference` | VARCHAR(30) | Yes | Protected |
| `bank_account_reference` | VARCHAR(100) | Yes | Encrypted/tokenized |
| `status` | VARCHAR(20) | No | Active/on-leave/terminated |
| `created_at` | TIMESTAMPTZ | No | NN |

#### `employee_qualifications`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `employee_id` | UUID | No | FK employees |
| `qualification` | VARCHAR(180) | No | NN |
| `institution` | VARCHAR(180) | Yes | — |
| `registration_number` | VARCHAR(80) | Yes | — |
| `valid_until` | DATE | Yes | — |
| `document_id` | UUID | Yes | FK document_files |

#### `employee_shifts`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `employee_id` | UUID | No | FK employees |
| `shift_date` | DATE | No | NN |
| `start_at` | TIMESTAMPTZ | No | NN |
| `end_at` | TIMESTAMPTZ | No | > start |
| `shift_type` | VARCHAR(40) | No | NN |
| `status` | VARCHAR(20) | No | Planned/confirmed/completed/cancelled |

#### `attendance_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `employee_id` | UUID | No | FK employees |
| `attendance_date` | DATE | No | NN |
| `check_in_at` | TIMESTAMPTZ | Yes | — |
| `check_out_at` | TIMESTAMPTZ | Yes | >= check-in |
| `attendance_status` | VARCHAR(20) | No | Present/absent/leave/half-day |
| `source` | VARCHAR(30) | No | Manual/biometric/import |
| `approved_by_id` | UUID | Yes | FK IAM users |
| `created_at` | TIMESTAMPTZ | No | NN |

Constraint UQ `(employee_id, attendance_date)` unless split shifts are explicitly modeled as separate attendance segments.

#### `leave_requests`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `employee_id` | UUID | No | FK employees |
| `leave_type` | VARCHAR(40) | No | NN |
| `start_date` | DATE | No | NN |
| `end_date` | DATE | No | >= start |
| `days_requested` | NUMERIC(5,2) | No | > 0 |
| `reason` | TEXT | Yes | — |
| `status` | VARCHAR(20) | No | Requested/approved/rejected/cancelled |
| `decided_by_id` | UUID | Yes | FK IAM users |
| `decided_at` | TIMESTAMPTZ | Yes | — |

#### `salary_structures`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `employee_id` | UUID | No | FK employees |
| `effective_from` | DATE | No | NN |
| `effective_to` | DATE | Yes | >= start |
| `pay_components` | JSONB | No | Versioned component definitions |
| `gross_monthly` | NUMERIC(14,2) | No | >= 0 |
| `approved_by_id` | UUID | No | FK IAM users |
| `created_at` | TIMESTAMPTZ | No | NN |

#### `payroll_runs`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `payroll_period` | CHAR(7) | No | YYYY-MM |
| `period_start` | DATE | No | NN |
| `period_end` | DATE | No | >= start |
| `financial_year` | VARCHAR(9) | No | NN |
| `status` | VARCHAR(20) | No | Draft/calculated/approved/posted/paid |
| `calculated_at` | TIMESTAMPTZ | Yes | — |
| `approved_by_id` | UUID | Yes | FK IAM users |
| `approved_at` | TIMESTAMPTZ | Yes | — |
| `created_by_id` | UUID | No | FK IAM users |

Constraint UQ `(payroll_period)` for a single hospital payroll run unless multiple payroll groups are formally approved.

#### `payroll_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `payroll_run_id` | UUID | No | FK payroll_runs |
| `employee_id` | UUID | No | FK employees |
| `salary_structure_id` | UUID | No | FK salary_structures |
| `earnings` | JSONB | No | Component snapshot |
| `deductions` | JSONB | No | Component snapshot |
| `gross_amount` | NUMERIC(14,2) | No | >= 0 |
| `deduction_total` | NUMERIC(14,2) | No | >= 0 |
| `net_amount` | NUMERIC(14,2) | No | >= 0 |
| `employer_contribution_total` | NUMERIC(14,2) | No | >= 0 |
| `calculation_version` | VARCHAR(40) | No | Rule engine version |
| `created_at` | TIMESTAMPTZ | No | NN |

Constraint UQ `(payroll_run_id, employee_id)`.

#### `statutory_rule_versions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `rule_code` | VARCHAR(40) | No | NN |
| `jurisdiction` | VARCHAR(80) | No | India/state |
| `effective_from` | DATE | No | NN |
| `effective_to` | DATE | Yes | >= start |
| `rule_parameters` | JSONB | No | Reviewed rule values |
| `source_reference` | VARCHAR(255) | No | Official reference identifier/URL |
| `reviewed_by_id` | UUID | No | FK IAM users |
| `approved_at` | TIMESTAMPTZ | No | NN |
| `version` | INTEGER | No | > 0 |

No statutory rates are hardcoded as universal constants. Rules must be reviewed for applicability and effective date by authorized payroll/finance professionals.

### 8.19 Procurement and inventory

#### `suppliers`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `supplier_code` | VARCHAR(40) | No | UQ |
| `name` | VARCHAR(180) | No | NN |
| `gstin` | VARCHAR(15) | Yes | Validate when applicable |
| `contact_person` | VARCHAR(120) | Yes | — |
| `phone` | VARCHAR(20) | Yes | — |
| `email` | VARCHAR(254) | Yes | — |
| `address` | TEXT | Yes | — |
| `payment_terms_days` | SMALLINT | Yes | >= 0 |
| `is_active` | BOOLEAN | No | Default true |

#### `inventory_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `item_code` | VARCHAR(60) | No | UQ |
| `item_name` | VARCHAR(180) | No | NN |
| `category` | VARCHAR(60) | No | NN |
| `unit_of_measure` | VARCHAR(30) | No | NN |
| `reorder_level` | NUMERIC(12,3) | No | >= 0 |
| `is_batch_tracked` | BOOLEAN | No | Default false |
| `is_expiry_tracked` | BOOLEAN | No | Default false |
| `is_active` | BOOLEAN | No | Default true |

#### `purchase_requests`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `request_number` | VARCHAR(40) | No | UQ |
| `requested_by_id` | UUID | No | FK IAM users |
| `department_id` | UUID | No | FK departments |
| `requested_at` | TIMESTAMPTZ | No | NN |
| `required_by` | DATE | Yes | — |
| `justification` | TEXT | No | NN |
| `status` | VARCHAR(20) | No | Draft/submitted/approved/rejected/converted |

#### `purchase_request_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `purchase_request_id` | UUID | No | FK purchase_requests |
| `inventory_item_id` | UUID | No | FK inventory_items |
| `quantity_requested` | NUMERIC(12,3) | No | > 0 |
| `estimated_unit_cost` | NUMERIC(14,2) | Yes | >= 0 |
| `notes` | TEXT | Yes | — |

#### `purchase_orders`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `po_number` | VARCHAR(40) | No | UQ |
| `supplier_id` | UUID | No | FK suppliers |
| `order_date` | DATE | No | NN |
| `expected_delivery_date` | DATE | Yes | — |
| `subtotal` | NUMERIC(14,2) | No | >= 0 |
| `tax_total` | NUMERIC(14,2) | No | >= 0 |
| `grand_total` | NUMERIC(14,2) | No | >= 0 |
| `status` | VARCHAR(20) | No | Draft/approved/sent/part-received/received/cancelled |
| `approved_by_id` | UUID | Yes | FK IAM users |
| `created_by_id` | UUID | No | FK IAM users |

#### `purchase_order_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `purchase_order_id` | UUID | No | FK purchase_orders |
| `inventory_item_id` | UUID | No | FK inventory_items |
| `quantity_ordered` | NUMERIC(12,3) | No | > 0 |
| `unit_cost` | NUMERIC(14,2) | No | >= 0 |
| `tax_rate` | NUMERIC(8,4) | Yes | Configured |
| `line_total` | NUMERIC(14,2) | No | >= 0 |

#### `goods_receipts`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `grn_number` | VARCHAR(40) | No | UQ |
| `purchase_order_id` | UUID | No | FK purchase_orders |
| `received_at` | TIMESTAMPTZ | No | NN |
| `received_by_id` | UUID | No | FK IAM users |
| `supplier_document_number` | VARCHAR(100) | Yes | — |
| `status` | VARCHAR(20) | No | Draft/inspected/accepted/rejected/posted |
| `notes` | TEXT | Yes | — |

#### `goods_receipt_items`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `goods_receipt_id` | UUID | No | FK goods_receipts |
| `purchase_order_item_id` | UUID | No | FK purchase_order_items |
| `quantity_received` | NUMERIC(12,3) | No | >= 0 |
| `quantity_accepted` | NUMERIC(12,3) | No | >= 0 and <= received |
| `quantity_rejected` | NUMERIC(12,3) | No | >= 0 |
| `batch_number` | VARCHAR(80) | Yes | Required for tracked items |
| `expiry_date` | DATE | Yes | Required for expiry-tracked items |
| `rejection_reason` | TEXT | Yes | — |

#### `stock_batches`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `inventory_item_id` | UUID | No | FK inventory_items |
| `store_id` | UUID | No | FK stores |
| `batch_number` | VARCHAR(80) | Yes | — |
| `received_at` | TIMESTAMPTZ | No | NN |
| `expiry_date` | DATE | Yes | — |
| `unit_cost` | NUMERIC(14,2) | No | >= 0 |
| `quantity_on_hand` | NUMERIC(12,3) | No | >= 0 |
| `status` | VARCHAR(20) | No | Available/quarantined/expired/blocked |

#### `stock_movements`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `stock_batch_id` | UUID | No | FK stock_batches |
| `movement_type` | VARCHAR(30) | No | Receipt/issue/transfer/adjustment/return |
| `quantity_in` | NUMERIC(12,3) | No | >= 0 |
| `quantity_out` | NUMERIC(12,3) | No | >= 0 |
| `source_type` | VARCHAR(50) | No | NN |
| `source_id` | UUID | Yes | Source reference |
| `idempotency_key` | VARCHAR(120) | No | UQ |
| `occurred_at` | TIMESTAMPTZ | No | NN |
| `performed_by_id` | UUID | No | FK IAM users |
| `reason` | TEXT | Yes | Required for adjustment |

Indexes `(stock_batch_id, occurred_at)`; `(source_type, source_id)`. Movement ledger is append-only.

### 8.20 Assets and facilities

#### `assets`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `asset_number` | VARCHAR(40) | No | UQ |
| `asset_name` | VARCHAR(180) | No | NN |
| `asset_category` | VARCHAR(60) | No | NN |
| `department_id` | UUID | Yes | FK departments |
| `location` | VARCHAR(160) | Yes | — |
| `serial_number` | VARCHAR(100) | Yes | UQ when present |
| `purchase_date` | DATE | Yes | — |
| `purchase_cost` | NUMERIC(14,2) | Yes | >= 0 |
| `warranty_until` | DATE | Yes | — |
| `status` | VARCHAR(30) | No | Active/maintenance/broken/disposed |
| `supplier_id` | UUID | Yes | FK suppliers |
| `created_at` | TIMESTAMPTZ | No | NN |

#### `maintenance_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `asset_id` | UUID | No | FK assets |
| `maintenance_type` | VARCHAR(30) | No | Preventive/corrective/breakdown |
| `scheduled_at` | TIMESTAMPTZ | Yes | — |
| `performed_at` | TIMESTAMPTZ | Yes | — |
| `vendor_name` | VARCHAR(160) | Yes | — |
| `cost` | NUMERIC(14,2) | Yes | >= 0 |
| `description` | TEXT | No | NN |
| `status` | VARCHAR(20) | No | Scheduled/in-progress/completed/cancelled |
| `performed_by_id` | UUID | Yes | FK IAM users |

#### `calibration_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `asset_id` | UUID | No | FK assets |
| `calibrated_at` | TIMESTAMPTZ | No | NN |
| `next_due_at` | TIMESTAMPTZ | Yes | — |
| `result` | VARCHAR(30) | No | Pass/fail/conditional |
| `certificate_document_id` | UUID | Yes | FK document_files |
| `calibrated_by` | VARCHAR(160) | No | NN |

#### `cleaning_tasks`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `task_number` | VARCHAR(40) | No | UQ |
| `location` | VARCHAR(160) | No | NN |
| `task_type` | VARCHAR(50) | No | Routine/terminal/spill |
| `priority` | VARCHAR(20) | No | NN |
| `assigned_employee_id` | UUID | Yes | FK employees |
| `requested_at` | TIMESTAMPTZ | No | NN |
| `completed_at` | TIMESTAMPTZ | Yes | — |
| `status` | VARCHAR(20) | No | Open/assigned/in-progress/completed/verified |

#### `laundry_records`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `batch_number` | VARCHAR(40) | No | UQ |
| `ward_reference` | UUID | Yes | Ward reference |
| `quantity_received` | NUMERIC(12,3) | No | >= 0 |
| `quantity_cleaned` | NUMERIC(12,3) | No | >= 0 |
| `quantity_rejected` | NUMERIC(12,3) | No | >= 0 |
| `received_at` | TIMESTAMPTZ | No | NN |
| `completed_at` | TIMESTAMPTZ | Yes | — |
| `status` | VARCHAR(20) | No | Received/processing/cleaned/dispatched |

#### `diet_orders`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `patient_id` | UUID | No | Shared patient reference |
| `admission_id` | UUID | No | Shared admission reference |
| `diet_type` | VARCHAR(60) | No | NN |
| `diet_instructions` | TEXT | Yes | — |
| `effective_from` | TIMESTAMPTZ | No | NN |
| `effective_to` | TIMESTAMPTZ | Yes | — |
| `ordered_by_id` | UUID | No | FK IAM users |
| `status` | VARCHAR(20) | No | Active/completed/cancelled |

#### `sterilization_batches`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `batch_number` | VARCHAR(40) | No | UQ |
| `sterilization_method` | VARCHAR(60) | No | NN |
| `equipment_asset_id` | UUID | Yes | FK assets |
| `cycle_started_at` | TIMESTAMPTZ | No | NN |
| `cycle_completed_at` | TIMESTAMPTZ | Yes | — |
| `indicator_result` | VARCHAR(20) | No | Pending/pass/fail |
| `released_by_id` | UUID | Yes | FK IAM users |
| `status` | VARCHAR(20) | No | Processing/sterile/rejected/released |

### 8.21 Communications, quality, portal and website

#### `notification_templates`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `template_code` | VARCHAR(60) | No | UQ |
| `channel` | VARCHAR(20) | No | SMS/email/WhatsApp/in-app |
| `language_code` | VARCHAR(10) | No | NN |
| `subject_template` | VARCHAR(200) | Yes | — |
| `body_template` | TEXT | No | NN |
| `is_active` | BOOLEAN | No | Default true |
| `version` | INTEGER | No | > 0 |

#### `notifications`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `template_id` | UUID | Yes | FK notification_templates |
| `recipient_user_id` | UUID | Yes | FK IAM users |
| `recipient_patient_id` | UUID | Yes | Shared patient reference |
| `channel` | VARCHAR(20) | No | NN |
| `event_type` | VARCHAR(100) | No | NN |
| `payload` | JSONB | No | Minimize personal data |
| `status` | VARCHAR(20) | No | Queued/sent/delivered/failed |
| `scheduled_at` | TIMESTAMPTZ | Yes | — |
| `sent_at` | TIMESTAMPTZ | Yes | — |
| `correlation_id` | UUID | Yes | IDX |

#### `notification_delivery_logs`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `notification_id` | UUID | No | FK notifications |
| `provider` | VARCHAR(80) | No | NN |
| `provider_reference` | VARCHAR(120) | Yes | — |
| `attempt_number` | SMALLINT | No | > 0 |
| `attempted_at` | TIMESTAMPTZ | No | NN |
| `result` | VARCHAR(20) | No | Success/failure |
| `error_code` | VARCHAR(80) | Yes | Redacted |

#### `quality_incidents`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `incident_number` | VARCHAR(40) | No | UQ |
| `incident_type` | VARCHAR(60) | No | NN |
| `severity` | VARCHAR(20) | No | NN |
| `occurred_at` | TIMESTAMPTZ | No | NN |
| `reported_at` | TIMESTAMPTZ | No | NN |
| `department_id` | UUID | Yes | FK departments |
| `patient_reference_id` | UUID | Yes | Shared patient reference; restricted |
| `description` | TEXT | No | NN |
| `status` | VARCHAR(20) | No | Reported/under-review/actioned/closed |
| `reported_by_id` | UUID | No | FK IAM users |

#### `complaints`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `complaint_number` | VARCHAR(40) | No | UQ |
| `patient_id` | UUID | Yes | Shared patient reference |
| `category` | VARCHAR(60) | No | NN |
| `description` | TEXT | No | NN |
| `received_at` | TIMESTAMPTZ | No | NN |
| `status` | VARCHAR(20) | No | Open/investigating/resolved/closed |
| `assigned_to_id` | UUID | Yes | FK IAM users |
| `resolution` | TEXT | Yes | — |

#### `corrective_actions`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `incident_id` | UUID | Yes | FK quality_incidents |
| `complaint_id` | UUID | Yes | FK complaints |
| `action_description` | TEXT | No | NN |
| `owner_id` | UUID | No | FK IAM users |
| `due_at` | DATE | Yes | — |
| `completed_at` | TIMESTAMPTZ | Yes | — |
| `effectiveness_review` | TEXT | Yes | — |
| `status` | VARCHAR(20) | No | Open/in-progress/completed/verified |

#### `portal_accounts`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `user_id` | UUID | No | FK IAM users; UQ |
| `patient_id` | UUID | No | Shared patient reference |
| `verification_status` | VARCHAR(20) | No | Pending/verified/blocked |
| `verified_at` | TIMESTAMPTZ | Yes | — |
| `created_at` | TIMESTAMPTZ | No | NN |

Portal access must be limited to the linked patient and properly verified guardian/dependent relationships.

#### `website_pages`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `slug` | VARCHAR(160) | No | UQ |
| `title` | VARCHAR(180) | No | NN |
| `language_code` | VARCHAR(10) | No | NN |
| `content` | JSONB | No | Sanitized structured content |
| `publication_status` | VARCHAR(20) | No | Draft/review/published/archived |
| `published_at` | TIMESTAMPTZ | Yes | — |
| `updated_by_id` | UUID | No | FK IAM users |
| `updated_at` | TIMESTAMPTZ | No | NN |

### 8.22 Executive reporting

#### `executive_report_snapshots`

| Column | Type | Null | Key / rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `report_code` | VARCHAR(60) | No | NN |
| `period_start` | DATE | No | NN |
| `period_end` | DATE | No | >= start |
| `department_id` | UUID | Yes | FK departments |
| `metric_payload` | JSONB | No | Aggregates only |
| `generated_at` | TIMESTAMPTZ | No | NN |
| `generated_by_id` | UUID | Yes | FK IAM users |
| `source_watermark` | TIMESTAMPTZ | Yes | Data freshness boundary |

---

## 9. Relationship map

| Parent | Child | Cardinality | Integrity rule |
|---|---|---|---|
| Patient | Encounters | 1:N | Encounter patient required |
| Patient | Admissions | 1:N | Admission patient required |
| Encounter | Diagnoses | 1:N | Diagnoses retained with encounter |
| Encounter | Prescriptions | 1:N | Prescription signed by authorized prescriber |
| Prescription | Prescription items | 1:N | At least one item before signing |
| Encounter | Lab orders | 1:N | Ordering actor authorized |
| Lab order | Lab order items | 1:N | Each item references configured test |
| Lab order item | Samples | 1:N | Collection/rejection history retained |
| Lab order item | Results | 1:N over versions | Approved result immutable |
| Admission | Bed allocations | 1:N over time | At most one active bed allocation per bed |
| Bed | Bed allocations | 1:N over time | One active allocation maximum |
| Invoice | Invoice items | 1:N | Finalized lines immutable |
| Payment | Payment allocations | 1:N | Allocations cannot exceed payment amount |
| Invoice | Payment allocations | 1:N | Allocation cannot exceed outstanding balance |
| Payment | Refunds | 1:N | Total successful refunds <= successful payment |
| Medicine | Medicine batches | 1:N | FEFO by expiry date |
| Purchase order | Purchase order items | 1:N | Ordered quantity > 0 |
| Purchase order | Goods receipts | 1:N | Partial receipt supported |
| Employee | Attendance records | 1:N | Period/date uniqueness according to shift policy |
| Employee | Payroll items | 1:N | One employee row per payroll run |
| Journal entry | Journal lines | 1:N | Total debit equals total credit |
| Asset | Maintenance records | 1:N | History retained |
| Incident | Corrective actions | 1:N | Action owner and due date traceable |

---

## 10. Concurrency and transaction design

### 10.1 Required transaction controls

| Resource | Lock/constraint | Transaction steps | Conflict response |
|---|---|---|---|
| UHID | Unique constraint + atomic sequence | Lock sequence, allocate, insert | Retry or show registration conflict |
| Appointment | Lock schedule/slot row + active overlap constraint | Validate availability, reserve, commit | HTTP 409 slot unavailable |
| Bed | `SELECT FOR UPDATE` equivalent through ORM transaction | Lock bed, verify no active allocation, create allocation, update status | HTTP 409 bed already allocated |
| OT room | Lock room/time reservation resource | Check overlap and reserve | HTTP 409 schedule conflict |
| Pharmacy batch | Lock batch row | Validate expiry/recall/quarantine/quantity, deduct and ledger | HTTP 409 insufficient stock |
| Blood unit | Lock unit row | Verify compatibility and available status, reserve/issue | HTTP 409 unavailable |
| Payment | Unique idempotency key and gateway reference | Create/resolve request, process callback once | Return original transaction |
| Charge posting | Unique source event reference | Inbox dedupe, validate tariff, insert invoice line | Existing posting or reconciliation failure |
| Payroll | Unique employee + run | Lock payroll run, calculate and approve | Duplicate run/item rejected |
| Journal | Lock period and entry | Validate period open and balance, post once | Posting rejected |

### 10.2 Isolation and retry

- Default PostgreSQL isolation is READ COMMITTED.
- Use explicit row locks for critical allocations and financial balance updates.
- Use SERIALIZABLE only for narrowly scoped operations where correctness requires it and retry logic is implemented.
- Retry deadlocks and serialization failures a bounded number of times with jitter.
- Do not retry non-idempotent external payment actions without the same idempotency key.
- Every retry must be observable through request/correlation IDs.
- Database constraints remain the final integrity guard.

### 10.3 Monetary calculations

- Store INR amounts as `NUMERIC(14,2)` unless a specific calculation requires more precision.
- Never use binary floating point for money.
- Store quantity and rate separately.
- Store invoice line snapshots so tariff changes do not rewrite finalized bills.
- Define one approved rounding policy for line tax, invoice totals and payment allocation.
- Journal posting requires exact debit-credit equality at the currency precision.
- Refunds must reference the original successful payment and cannot exceed the refundable balance.

---

## 11. Immutable audit and clinical/financial amendment architecture

### 11.1 Audit requirements

Every important action records:

- Actor user ID and role snapshot.
- Action and module.
- Affected resource type and ID.
- Event timestamp.
- Outcome.
- Reason when required.
- Request and correlation IDs.
- Source system and client metadata where appropriate.
- Redacted before/after values where permitted.

Audit records must not contain passwords, access tokens, payment-card secrets, raw authentication headers or unnecessary clinical content.

### 11.2 Clinical amendments

- Draft clinical notes may be edited by their author or authorized staff.
- Finalization records author and timestamp.
- Finalized versions are immutable.
- Amendment creates a new version linked to the prior version.
- Amendment requires a reason and actor attribution.
- Superseded content remains readable to authorized roles.
- A correction must never silently overwrite a prior finalized diagnosis, result or report.
- Laboratory result amendments require the configured approval workflow.
- Access to amended records is audited.

### 11.3 Financial corrections

- Draft invoices may be edited under permission.
- Finalized invoices cannot be silently edited or deleted.
- Credit/debit notes and reversal entries correct posted financial facts.
- Payments and refunds are immutable ledger events.
- Journal entries, once posted, are corrected through reversal and replacement entries.
- Original invoice, payment, refund and journal references remain linked.

---

## 12. Indexing, partitioning and retention

### 12.1 Index strategy

Create indexes for:

- UHID, appointment number, encounter number, admission number, invoice number and payment number.
- Patient ID plus descending event timestamp on patient-history tables.
- Department plus status plus scheduled/created timestamp on operational queues.
- Bed and stock allocation state.
- Batch expiry and availability.
- Claim status and submission date.
- Employee plus attendance date and payroll period.
- Audit event timestamp, actor, patient, resource and correlation ID.
- Outbox status and next available timestamp.

Do not add an index to every column. Validate indexes using query plans and production-like synthetic data.

### 12.2 Partitioning

Initial implementation should use ordinary indexed tables unless measured volume justifies partitioning. Audit events, delivery logs and high-volume observations may be partitioned by time after operational sizing and retention approval. Partitioning must not weaken uniqueness, foreign-key integrity or audit retrieval.

### 12.3 Retention and archival

The SRS requires applicable record retention and controlled archival but does not specify every retention duration. The hospital must approve a retention schedule by record category with legal/clinical review. Do not invent a universal retention period.

---

## 13. Migration ownership and merge protocol

### 13.1 App ownership

- Shared creates migrations only for `common`, `iam`, `administration`, `audit`, `integration` and shared storage metadata.
- Member A creates migrations only for Member A-owned apps.
- Member B creates migrations only for Member B-owned apps.
- A developer must not generate migrations inside another developer's app.
- A shared schema change requires a written proposal, owner approval and integration review.

### 13.2 Migration collision controls

1. Pull and rebase the latest `develop` before creating migrations.
2. Generate migration only in an owned app.
3. Inspect migration dependencies and operations.
4. Never renumber another branch's migration.
5. If two migrations in the same app branch from the same parent, the app owner creates and reviews a merge migration.
6. CI runs migration graph checks and applies all migrations from an empty database.
7. CI also upgrades a database from the previous integration baseline.
8. Never edit an already applied production migration.
9. Shared migrations merge before dependent feature migrations.
10. All migration files are reviewed in PR.

### 13.3 Database acceptance checklist

- [ ] Every table has a UUID primary key unless a justified exception exists.
- [ ] Every relationship has a documented FK or explicit cross-domain reference contract.
- [ ] Critical invariants have database constraints.
- [ ] Monetary fields use fixed-precision decimals.
- [ ] Timestamps are timezone-aware.
- [ ] Required attribution is present.
- [ ] Search and queue indexes are documented.
- [ ] No cross-domain direct-write dependency exists.
- [ ] Migrations apply from an empty database.
- [ ] Migrations upgrade from the previous integration release.
- [ ] Concurrent bed, slot and stock tests pass.
- [ ] Finalized clinical and financial records cannot be silently changed.
- [ ] Backup and restoration are tested.

---

## 14. Resolved Technical Gaps & Design Decisions



### V2 centralized IAM and deployment

Use a single Django identity service and same-origin React application behind Nginx. Staff login routes are presentation variants of one authentication service. Public and patient routes have distinct access policies. Staff may have multiple approved role/department assignments; a workspace selection narrows context and never grants privileges. Keep existing `iam_user_roles` as the authority for effective-dated assignments. Do not duplicate employee, patient or password records per portal. Use Django password hashing and secure HttpOnly session cookies, CSRF protection, session rotation on authentication, and server-side revocation. MFA is mandatory for privileged accounts and proposed for all staff, with approved emergency continuity procedures. No demo credentials in production.

| Entity / change | Fields and constraints | Owner |
|---|---|---|
| iam_users extension | account_state: invited/active/suspended/disabled; identity_type: staff/patient; is_active derived consistently; invited users have unusable password | Shared |
| iam_workspaces | UUID PK, unique slug, display name, audience, enabled, route key; seed registry; no permission implied | Shared |
| iam_workspace_grants | UUID PK, user_role_id FK, workspace_id FK, valid_from/until, approved_by FK, revoked_at; prevent overlapping duplicate grants; department inherited from assignment | Shared |
| iam_staff_invitations | UUID PK, user FK, token_digest unique, expires_at, consumed_at, revoked_at, created_by FK; one active invitation per user; token never logged | Shared |
| iam_mfa_devices | UUID PK, user FK, method, encrypted secret or public credential, verified_at, revoked_at; recovery codes hashed separately | Shared |
| iam_user_sessions extension | active_grant_id nullable FK, auth_strength, permission_version, last_mfa_at; rotate on login, revoke on suspension | Shared |
| workflow_handoffs | UUID PK, source/destination department FK, source resource type/id, patient/encounter FK when relevant, task_type, state, priority, assignee FK nullable, due_at nullable, version, correlation_id, idempotency_key, created_by, timestamps; unique source command key | Shared contract; domain-owned records |
| workflow_handoff_history | UUID PK, handoff FK, previous/new state, actor FK, reason, timestamp, version; append-only | Shared |

Invitation activation locks invitation and user rows, checks expiry/revocation, consumes token once and establishes password; MFA enrollment precedes full access where required. Suspension revokes sessions, invitations and sockets. HR requests provisioning/offboarding; IAM executes approved changes. Patient enrolment uses existing portal_accounts and verified patient/delegation links, not staff invitations. An employee who is also a patient uses a separately scoped patient identity/context; no implicit clinical access.

### V2 dependency and transaction model

| Producer | Consumer | Contract | Authoritative owner |
|---|---|---|---|
| Emergency | Doctor/IPD | Assessment/admission request | A clinical |
| Doctor | Lab/Radiology | Authorized investigation order | A ordering domain; diagnostic result owned by recipient |
| Lab/Radiology | Doctor | Verified result released | A diagnostic domain |
| Doctor | Pharmacy/Nursing | Signed prescription/care order | A prescription; B dispensing; A administration |
| Nursing | Doctor | Observation/escalation | A nursing |
| IPD | Facilities | Cleaning request/completion | A bed state; B cleaning record |
| Clinical/Pharmacy | Billing | Validated charge event | B billing |
| Inventory | Procurement | Replenishment request | B supply chain |
| HR | IAM | Approved employee lifecycle event | B employee; Shared identity |
| All | Reporting/Audit | Scoped facts and audit events | A/B reports; Shared audit |

Persist domain change and outbox event atomically. Handoff acknowledgement is not clinical completion; only domain commands change clinical/financial state. Handoff states requested, acknowledged, in_progress, completed, rejected, cancelled; transitions version-checked, actor-scoped and audited. Domain services validate dependencies, never directly mutate another domain's tables. Retry consumers idempotently; REST is authoritative, Channels sends minimal invalidation events after commit. No cyclic migration dependencies: shared IAM references core departments, domain apps reference IAM; generic source references in handoffs validated by domain services. Add indexes on destination/state/due_at, patient/encounter and correlation ID. Test empty database migration and concurrent activation, handoff and revocation.


This subsection records matters not fully specified by the source and the selected implementation default.

| Gap ID | Source gap | Resolved decision | Approval / validation |
|---|---|---|---|
| DB-001 | Entity names listed, full columns absent | Physical schema defined in this file | Architecture review |
| DB-002 | Data types not prescribed | UUID, NUMERIC, TIMESTAMPTZ, JSONB and bounded VARCHAR standards | DBA review |
| DB-003 | No explicit domain table ownership | Shared/A/B ownership registry defined | Both developers |
| DB-004 | Single hospital scope | `hospital_id` retained on core operational records for explicit scope and future-safe constraints | Hospital confirmation |
| DB-005 | UHID allocation details absent | Atomic sequence table and unique constraint | Registration UAT |
| DB-006 | Duplicate identity handling unspecified | Candidate matching plus authorized merge; no automatic merge | Clinical/admin approval |
| DB-007 | Temporary identity merge mechanics absent | Source identity retained, target linked, all history traceable | Emergency UAT |
| DB-008 | Clinical amendment schema absent | Immutable version table and amendment reason | Medical superintendent |
| DB-009 | Invoice correction schema absent | Credit/debit notes and immutable finalized invoice | Finance approval |
| DB-010 | Cross-domain write rules absent | Contract-driven charge request and outbox/inbox | A/B integration sign-off |
| DB-011 | Bed concurrency implementation absent | Row locking plus partial unique active allocation | IPD UAT |
| DB-012 | Appointment concurrency absent | Transactional slot reservation and overlap protection | OPD UAT |
| DB-013 | Pharmacy batch concurrency absent | Batch row locking and append-only stock movement | Pharmacy UAT |
| DB-014 | Blood unit reservation concurrency absent | Unit-level lock and unique issue history | Blood bank UAT |
| DB-015 | Payment duplicate protection absent | Idempotency key and gateway reference uniqueness | Finance/payment gateway UAT |
| DB-016 | Event delivery reliability absent | Transactional outbox, inbox deduplication and retry | Integration test |
| DB-017 | WebSocket is not in source baseline | Channels/Redis added as locked real-time layer; database remains authoritative | Infrastructure test |
| DB-018 | Audit immutability mechanism absent | Append-only audit permissions and restricted database ownership | Security review |
| DB-019 | Tax applicability details absent | Effective-dated tax codes and finance-approved configuration | Tax professional |
| DB-020 | Payroll statutory rates absent | Effective-dated statutory rule versions; no hardcoded universal rates | Payroll professional |
| DB-021 | Retention periods not fully defined | Record-category retention schedule requires hospital/legal approval | Compliance sign-off |
| DB-022 | RPO/RTO targets are proposed | Source proposes RPO <= 1 hour and RTO <= 4 hours; use these as provisional targets pending approval | Hospital management |
| DB-023 | Performance targets require workload validation | Source proposes routine screens <= 2 seconds p95 and APIs <= 1 second p95 | Load-test sign-off |
| DB-024 | Low-bandwidth implementation unspecified | Paginated APIs, compressed payloads, lazy loading, minimized images and resilient retry | Rural workflow UAT |
| DB-025 | Offline synchronization not approved | No silent offline writes; controlled downtime records and later reconciliation only | Separate approval required |
| DB-026 | Document storage implementation unspecified | Private storage keys, checksum, malware scan status and permission-controlled access | Security review |
| DB-027 | External integrations conditional | Provider adapters and sandbox-first configuration; no assumed live credentials | Vendor/hospital approval |
| DB-028 | Shared migration collision risk | One owner per Django app; shared migrations integrated before dependent app migrations | CI enforcement |
| DB-029 | Role-to-table enforcement unspecified | Server-side permission plus department/patient object scope; never rely on UI hiding | Security UAT |
| DB-030 | Reporting freshness unspecified | Operational views are live; executive snapshots display generated time and source watermark | Management approval |

### 14.1 Source-proposed performance and recovery targets

The SRS §58 proposes the following targets and explicitly states they require validation against infrastructure and approved workload:

| Metric | Source-proposed target |
|---|---|
| Routine screen response | Within 2 seconds at agreed 95th-percentile workload |
| Routine API response | Within 1 second at agreed 95th-percentile workload |
| Availability | 99.9% for approved production service boundary |
| Recovery Point Objective | Not more than 1 hour of data loss |
| Recovery Time Objective | Not more than 4 hours |
| Accessibility | WCAG 2.2 AA target for applicable interfaces |
| Concurrent users | Based on confirmed hospital operating volumes |

These are proposed acceptance targets, not contractual guarantees until approved.

---

## 15. Architecture Definition of Done

File 1 is considered implemented only when:

1. The modular monolith boots in Docker Compose.
2. PostgreSQL and Redis health checks pass.
3. HTTP and WebSocket routes are reverse-proxied correctly.
4. Shared IAM, administration and audit migrations are integrated.
5. Member A and Member B apps are registered without circular imports.
6. Every table in the approved schema has an owner.
7. Every cross-domain reference has a documented contract.
8. Charge posting works without Member A writing billing tables.
9. Outbox and inbox deduplication tests pass.
10. Concurrent appointment, bed, pharmacy batch and payment tests pass.
11. Clinical and financial amendment rules pass automated tests.
12. Audit records are retrievable and protected against ordinary mutation.
13. Migration graph checks pass from empty and upgraded databases.
14. Backup restoration is demonstrated in a non-production environment.
15. Architecture and database documentation are committed and reviewed.

---

## 16. Three-Layer ERD Architecture & Phase 0 Schema Audit (`Task 04A.1`)

### A. Conceptual Hospital ERD (`TN-LKSH-NC-BRD-FRD-001` Core Flows)
- One centralized **Hospital Profile & Master Catalog (`FR-ADM`)** and **Centralized Identity (`FR-IAM`)** govern `24` portal experiences without splitting into multiple hospital databases.
- **Patient (`FR-PAT`)** holds one permanent longitudinal UHID anchoring **Appointments & Queue (`FR-APT`, `FR-QUE`)**, **OPD/EMR/Rx (`FR-OPD`, `FR-EMR`, `FR-RX`)**, **Emergency (`FR-ER` with non-blocking temporary ID reconciliation)**, **Admissions/Beds/Nursing/ICU/OT/Maternity (`FR-BED`, `FR-IPD`, `FR-NUR`, `FR-ICU`, `FR-OT`, `FR-MAT`)**, and **Diagnostics/Blood/Pharmacy (`FR-LAB`, `FR-RAD`, `FR-BBK`, `FR-PHM`)**.
- **Clinical & Diagnostic Events** emit `billing.charge_requested.v1` across the modular-monolith isolation boundary to **Billing, Payments, Insurance, Government Schemes, Finance GL & Reporting (`FR-BIL`, `FR-PAY`, `FR-INS`, `FR-GOV`, `FR-FIN`, `FR-RPT`)**, while **Workforce (`FR-HR`, `FR-ATT`, `FR-PRL`)** and **Supply/Facilities (`FR-PRO`, `FR-INV`, `FR-AST`, `FR-HSK`, `FR-DIE`, `FR-CSSD`, `FR-AMB`, `FR-MOR`)** operate through explicit service/outbox contracts ([integration_register.md](../../contracts/events/integration_register.md)).

### B. Logical Planned Database ERD (`44` Modules — Domain-Isolated Schemas)

```mermaid
erDiagram
  HOSPITAL_PROFILES ||--o{ DEPARTMENTS : owns
  DEPARTMENTS ||--o{ SERVICE_CATALOG : categorizes
  SERVICE_CATALOG ||--o{ TARIFFS : prices
  IAM_USERS ||--o{ IAM_USER_ROLES : assigned
  IAM_ROLES ||--o{ IAM_USER_ROLES : grants_role
  IAM_USER_ROLES ||--o{ IAM_WORKSPACE_GRANTS : scopes_portal
  IAM_WORKSPACES ||--o{ IAM_WORKSPACE_GRANTS : enables
  IAM_USERS ||--o{ AUDIT_EVENTS : actor
  PATIENTS ||--o{ APPOINTMENTS : books
  APPOINTMENTS ||--o| QUEUE_TOKENS : generates
  PATIENTS ||--o{ ENCOUNTERS : visits_opd_er
  PATIENTS ||--o{ ADMISSIONS : admitted_ipd
  WARDS ||--o{ BEDS : contains
  ADMISSIONS ||--o{ BED_ALLOCATIONS : occupies
  ENCOUNTERS ||--o{ PRESCRIPTIONS : orders_rx
  PRESCRIPTIONS ||--o{ DISPENSING_RECORDS : fulfills_via_service_ref
  ENCOUNTERS ||--o{ LAB_ORDERS : orders_lab
  ENCOUNTERS ||--o{ RADIOLOGY_ORDERS : orders_rad
  STOCK_BATCHES ||--o{ STOCK_MOVEMENTS : tracks_inv
  INVOICES ||--o{ INVOICE_ITEMS : bills_via_inbox
  INVOICES ||--o{ PAYMENTS : settles
  INTEGRATION_OUTBOX }o..|| INTEGRATION_INBOX : async_event_delivery
```

### C. Physical Implemented Database ERD (`PostgreSQL nextcare_dev` — Verified Phase 0 State)
Direct PostgreSQL inspection confirms **`31` physical base tables**, **`315` constraints**, and **`32` physical foreign keys** (zero clinical/billing domain tables migrated yet):
- **`administration` (`FR-ADM`, `8` tables, A-owned):** `hospital_profiles`, `departments` (`FK -> hospital_profiles`), `specializations`, `department_specializations` (`FK -> departments, specializations`), `service_catalog` (`FK -> departments`), `tariffs` (`FK -> service_catalog`), `document_number_sequences`, `system_configurations`.
- **`iam` (`FR-IAM`, `11` domain tables + `2` Django M2M `iam_users_groups`/`iam_users_user_permissions`, A-owned):** `iam_users`, `iam_roles`, `iam_permissions`, `iam_role_permissions` (`FK -> iam_roles, iam_permissions, iam_users`), `iam_workspaces`, `iam_user_roles` (`FK -> iam_users, iam_roles, departments, iam_users`), `iam_workspace_grants` (`FK -> iam_user_roles, iam_workspaces, iam_users`), `iam_user_sessions` (`FK -> iam_users, iam_workspace_grants`) [all active]; **`iam_staff_invitations`, `iam_mfa_devices`, `iam_break_glass_events`** (`schema-reserved` / unimplemented runtime).
- **`audit` (`FR-SYS`, `1` table, A-owned):** `audit_events` (`FK -> iam_users`, ORM append-only protection verified).
- **`integration` (`FR-SYS`, `2` tables, A-owned):** `integration_outbox`, `integration_inbox`.
- **Django Framework (`7` tables):** `django_migrations`, `django_content_type`, `django_session`, `django_admin_log`, `auth_permission`, `auth_group`, `auth_group_permissions`.
- **Intentional Audit & Identity Tradeoffs Verified:** `common.DecoupledAuditableModel` (`created_by_id`/`updated_by_id`) uses non-FK UUIDs strictly to avoid circular migration between `administration` and `iam` (`0001_initial`), while `audit_events.patient_id` and `iam_break_glass_events.patient_id` are non-FK UUIDs until `patients` (`FR-PAT`, B-owned) is introduced. Migration dependency DAG remains strictly acyclic (`audit 0001` <- `iam 0001` <- `administration 0001` <- `audit 0002`, with `integration 0001` independent).

### D. Phase 0 Schema Defects & `SCH-01` Engineering Resolution *(Zero Migration Edits Performed Yet)*

| Defect ID | Finding in Physical Schema vs Planned Architecture | Classification & Risk | Owner & Blocking Gate | Proposed Remediation |
|---|---|---|---|---|
| **`SCH-01`** | `IntegrationInbox` (`integration_inbox`) enforces `uq_inbox_consumer_event (consumer_name, event_id)` only — no `idempotency_key` column or semantic operation uniqueness | **Existing foundation schema gap & BLOCKING PREREQUISITE for Phase 1 `FR-BIL` ingestion** (**High**) | **Developer A** — **Blocks `FR-BIL` charge ingestion (`Phase 1 / P01-A-CP02`)** | See detailed 10-point design & migration plan below |
| `SCH-02` | `common.DecoupledAuditableModel` (`created_by_id`/`updated_by_id`) validates actors in `.clean()`, which `.save()` / `.create()` omit unless called explicitly | **Medium** (Foundation tradeoff) | **Developer A** — Phase 1 CRUD services | Require service-layer `.full_clean()` or audited actor helper for all admin/domain writes |
| `SCH-03` | Physical `Tariff` (`unit_price`, `TIMESTAMPTZ`) differs from draft logical spec `01` §6.6 (`amount`, `tariff_code`, `DATE`, `approval_status`) | **Low** | **Developer A** — Phase 1 `FR-ADM`/`FR-BIL` | Implemented `administration.Tariff` is authoritative; revise only via joint migration if policy requires |
| `SCH-04` | `PermissionsMixin` creates unused `auth_group` / `iam_users_groups` tables while `django.contrib.admin` URLs stay unmounted | **Low** | **Developer A** — Governance check | Keep `contrib.admin` unmounted; enforce RBAC strictly via `iam_role_permissions` & `iam_workspace_grants` |
| `SCH-05` | `audit_events.patient_id` / `iam_break_glass_events.patient_id` have no DB FK because `patients` (`FR-PAT`) is uncreated | **Low (Intentional)** | **Dev A + B** — Phase 1 / Phase 7 | Retain domain decoupling; validate `patient_id` via `FR-PAT` contract on runtime Break-Glass |

#### `SCH-01` Deep-Dive Design & Proposed Remediation *(Approved Implementation Blueprint Before Phase 1 `FR-BIL`)*
1. **Why Event-ID Deduplication Alone Fails:** `uq_inbox_consumer_event` on `(consumer_name, event_id)` protects against identical message re-delivery, **not** semantic duplicates where an outbox producer or retry creates a new `event_id` for the same logical charge (`opd-enc-{encounter_id}`, `rad-order-{order_id}`).
2. **Nullable `idempotency_key` + Partial Unique Constraint (Avoid Blind Uniqueness):** Do **not** blindly add a plain `UniqueConstraint(fields=["consumer_name", "idempotency_key"])`. Plain constraints collide on `NULL`/`""` or permanently block legitimate retries of previously `rejected` rows. Instead, add:
   - Field on `IntegrationInbox`: `idempotency_key = models.CharField(max_length=120, null=True, blank=True)` (normalized `"" -> None` on clean/save).
   - Attempt tracking fields: `attempt_count = models.PositiveIntegerField(default=1)` and `last_attempt_at = models.DateTimeField(null=True, blank=True)`.
   - Partial constraint:
     ```python
     models.UniqueConstraint(
         fields=["consumer_name", "idempotency_key"],
         condition=Q(idempotency_key__isnull=False) & ~Q(status=InboxStatus.REJECTED),
         name="uq_inbox_consumer_active_idempotency",
     )
     ```
     This keeps `(consumer_name, idempotency_key)` unique per consumer for `received`/`processed` rows while permitting explicit audited re-processing if an invalid-tariff `rejected` (DLQ) event is corrected and re-submitted with a fresh `event_id`, **and** prevents empty keys from colliding.
3. **Consumer Scoping & Transaction Boundary:** Scoping both `(consumer_name, event_id)` and active `(consumer_name, idempotency_key)` by `consumer_name` allows `FR-BIL`, `FR-COM`, and `FR-RPT` to independently consume identical outbox messages. Inside the consumer handler, insert/acquire the `IntegrationInbox` row (`transaction.atomic()` + `IntegrityError` handling / `select_for_update()`) AND write `billing.ChargeRequest`/`InvoiceItem` inside **one ACID transaction**:
   - If `(consumer_name, event_id)` or active `(consumer_name, idempotency_key)` already exists with `status == 'processed'`: return existing posting reference without double-billing (`idempotent no-op`).
   - If transient failure occurs inside `transaction.atomic()`, the atomic block rolls back cleanly (or outer exception handler records attempt failure/DLQ cleanly), allowing retry backoff without partial billing writes.
4. **Legitimate Repeated Business Operations:** Semantic keys must mirror atomic billable units rather than coarse encounter/patient IDs: `opd-enc-{encounter_id}` (1 consult), `lab-order-{lab_order_item_id}` (multiple lab tests per visit), `rad-order-{radiology_order_id}`, `phm-disp-{dispense_id}-line-{item_id}` (partial/repeat dispenses), `ipd-bed-{allocation_id}-{YYYY-MM-DD}` (daily recurring bed accrual), and distinct return/credit keys (`phm-ret-{return_id}`).
5. **Defense-in-Depth Billing Business Uniqueness:** In Phase 1 (`billing/migrations/0001_initial.py`), `FR-BIL` MUST also enforce business-level uniqueness directly on billing's ledger (`UniqueConstraint(fields=["source_module", "source_record_id", "charge_key"], condition=Q(is_reversed=False), name="uq_billing_active_source_charge")`), protecting against double charges even across direct synchronous service calls.
6. **Backward-Compatible Migration Plan & Mandatory Tests (Pre-Approved for Phase 1 `integration/migrations/0002_*`):** Adding nullable `idempotency_key` + partial `UniqueConstraint` is non-breaking for `0001_initial.py` and existing empty/populated rows (`makemigrations` creates clean additive migration `0002_integrationinbox_idempotency_key.py`). Required Phase 1 tests (`test_integration_idempotency.py`): (a) identical `event_id` replay creates 1 charge; (b) different `event_id` + same active `idempotency_key` creates 1 charge; (c) concurrent threads/savepoints race safely (`select_for_update` / `IntegrityError`); (d) retry after transient failure or post-`rejected` correction succeeds; (e) legitimate multi-day/multi-line keys succeed independently; (f) distinct `consumer_name` (`FR-BIL` vs `FR-COM`) both process the same `event_id` cleanly.

### E. Sprint 1 Corrected Logical ERD, Concurrency & `SCH-01` Final Draft (`Task 04B.2-B-R`)

> **Physical vs. Logical Boundary:** On approved `main` (`23fe919`), PostgreSQL contains **`31` verified physical base tables** (`8` `administration`, `11` + `2` `iam`, `1` `audit`, `2` `integration`, `7` Django framework). **All entities listed in §§E.1–E.3 below are UNIMPLEMENTED PROPOSED LOGICAL SPRINT 1 ENTITIES** until jointly approved at `G2` and migrated via acyclic Sprint 1 migrations (never create migrations or install `btree_gist` during documentation tasks). Governed by binding technical decisions **`OD-01`–`OD-04`, `OD-07`, `OD-08`** in [hospital_policy_register.md](../requirements/hospital_policy_register.md) §3 (`POL-01`–`POL-13` are dev defaults only, never permanent statutory retention).

#### E.1 Sprint 1 Proposed Logical Entity Specifications (`patients`, `appointments`, `queue_sequences`, `integration 0002`, `billing`)

1. **`patients` (`patients` app, `FR-PAT`, Dev B, Unimplemented):** PK `id UUID`. FK `hospital_id -> administration.hospital_profiles (PROTECT, N:1)`, `merged_into_patient_id -> self (PROTECT, N:1 nullable)`. API aliases (`phone` -> `mobile_primary`, `approximate_age` -> `age_years_estimate`, `sex` -> `sex_at_registration`, `address_line` -> `address_line_1`, `village` -> `village_or_locality`). Constraints: `UQ(hospital_id, uhid)`, `CK merged_into_patient_id != id`, `CK (date_of_birth IS NOT NULL OR age_years_estimate IS NOT NULL)` when `patient_type='regular'`. States: `identity_status`: `unverified | verified | merged`; `patient_type`: `regular | temporary`. Deletion: **no hard delete** (`POL-11`); UHID minted via `FR-ADM next_sequence("UHID")` inside tx (`POL-01`); **mandatory `Idempotency-Key` for EVERY `POST /api/v1/patients/` request incl. direct API clients (`G2-F03`)** backed by `common.RequestIdempotency`; `AuditEvent` on create/update/merge; optional `INT-01` outbox (`charge_key: "reg-card"`) emitted ONLY when `SystemConfiguration("billing.registration_fee_enabled")` is `true` (`POL-02` dev default `false`), never blocking registration on downstream billing.
2. **`patient_identifiers` (`patients`, `FR-PAT`, Dev B, Unimplemented):** PK `id`. FK `patient_id -> patients (PROTECT, N:1)`. Nullable `issuing_authority`, `verified_by_id`, `verified_at`, `valid_from`, `valid_to`. Partial `UQ(identifier_type, issuing_authority, identifier_value)` where `identifier_value != ''`. Preserved unchanged on merge so aliases stay traceable.
3. **`patient_guardians` & `patient_emergency_contacts` (`patients`, `FR-PAT`, Dev B, Unimplemented — `CR-02`):**
   - `patient_guardians`: PK `id`, FK `patient_id -> patients (PROTECT, N:1)`, `guardian_name NN`, `relationship` **nullable** (never fabricated when omitted), nullable `mobile`/`address`, `is_primary`, `is_legal_guardian DEFAULT FALSE`, `is_active DEFAULT TRUE`. Row created ONLY when `guardian` is supplied.
   - `patient_emergency_contacts`: PK `id`, FK `patient_id -> patients (PROTECT, N:1)`, `contact_name NN`, nullable `relationship`, nullable `phone`, `priority_order SMALLINT DEFAULT 1`, `is_active DEFAULT TRUE` (`IDX (patient_id, priority_order)`). **Emergency contacts NEVER populate `patient_guardians` and NEVER confer legal consent authority** (`patient_consents` remains distinct). Both soft-retire; neither deleted on merge.
4. **`patient_consents` (`patients`, `FR-PAT`, Dev B, Unimplemented):** PK `id`. FK `patient_id -> patients (PROTECT, N:1)`. Non-FK UUID `document_id` (decoupled until Phase 3 `document_files`). `CK consent_status IN ('granted','denied','withdrawn')`. Full grant/withdrawal audit trail.
5. **`patient_identity_merges` (`patients`, `FR-PAT`, Dev B, Unimplemented):** PK `id`. FKs `source_patient_id -> patients (PROTECT, 1:1 UQ active)`, `target_patient_id -> patients (PROTECT, N:1 — permits multiple distinct source patients to merge into one canonical target)`. Constraints: `CK source_patient_id != target_patient_id`; service layer walks ancestor chain with cycle guard to prevent `A -> B -> A` merge cycles and rejects re-merging an already `merged` target cleanly (`409`). Distinct requester/approver (`requested_by_id != approved_by_id`). Source row is never deleted.
6. **`doctor_profiles` & `doctor_schedules` (`appointments`, `FR-APT`, Dev B, Unimplemented):** `DoctorProfile` PK `id`, `1:1 user_id -> iam.iam_users (PROTECT, UQ)`, `N:1 department_id -> administration.departments (PROTECT)`, `N:1 specialization_id -> administration.specializations (PROTECT, null)`, non-FK `employee_id` (`[Ph 6]`), `UQ registration_number`, `CK consultation_duration_minutes > 0`, **`consultation_room_label VARCHAR(40) null`** (`CR-03` single default source for `QueueToken.counter_label`). `DoctorSchedule` `N:1 doctor_id (PROTECT)`, `N:1 department_id (PROTECT)`, `weekday (1..7)`, `end_time > start_time`, `slot_duration_minutes > 0`, `effective_from..effective_to` (IST date).
7. **`appointments` (`appointments`, `FR-APT`, Dev B, Unimplemented) + `common.request_idempotency` (Dev A `P01-A-CP01`):**
   - `common.RequestIdempotency` (`request_idempotency` in `apps.common`, owned & migrated by **Developer A in `P01-A-CP01`**, `G2-F02` / `DEF-CONTRACT-02` / `PV-05`): PK `id`, `scope`, `actor_user_id -> iam.iam_users (PROTECT)`, `idempotency_key VARCHAR(120)` (`1..120` trimmed printable ASCII; `400 IDEMPOTENCY_KEY_REQUIRED` if missing, `400 IDEMPOTENCY_KEY_INVALID` if blank/`>120`/malformed), `request_sha256 CHAR(64)`, `status` (`in_progress | completed | failed_rolled_back`), **`lease_token UUID`** (`RV-02` fencing token), `lock_expires_at TIMESTAMPTZ` (configurable `30s` dev default via `SystemConfiguration("sys.idempotency_lease_seconds")`), `response_status`, `response_body` (minimal safe payload), `expires_at` (`30d` dev default, `[POL-13]`). Enforces `UQ(scope, actor_user_id, idempotency_key)`, auth re-check before cache hit, and `409 IDEMPOTENCY_REQUEST_IN_PROGRESS` during active lock. **Executable Two-Phase PostgreSQL Lease & Same-Transaction Fencing (`PV-05`):** Proxy timeouts MUST NOT be relied upon to abort a running worker. (**Tx 1:**) Initial lease acquisition (`T1`) or expired reclaim (`T2`) runs and **commits** in a short transaction with NO row lock held across the business operation. (**Tx 2:**) Domain row locks (in deterministic ascending order), business writes, `IntegrationOutbox` inserts, AND the fenced completion `UPDATE request_idempotency ... WHERE id=:id AND status='in_progress' AND lease_token=:T1` execute in the **exact same `transaction.atomic()` block**; irreversible external side effects are **strictly prohibited before fence completion (`rowcount == 1`) and DB commit** (`on_commit` only); `0` rows rolls back 100% of business + outbox writes (`F`/`G`) so `T2` commits **exactly one** effect (`H`/`I`) and replays cleanly (`J`). (**Tx 3:**) Failure cleanup updates `status='failed_rolled_back'` strictly fenced `WHERE id=:id AND status='in_progress' AND lease_token=:T1` so failed Request 1 cannot release/overwrite a newer lease (`T2`), tested via **actual concurrent PostgreSQL transactions** (`P01-A-CP01`).
   - `appointments`: PK `id`, `UQ appointment_number`, FKs `patient_id -> patients (PROTECT)`, `doctor_id -> doctor_profiles (PROTECT)`, `department_id -> administration.departments (PROTECT)`, nullable `schedule_id -> doctor_schedules (PROTECT)`. Nullable `reason`, `cancel_reason`, `booked_by_id`, `cancelled_by_id`. **Concurrency (`RC-03`):** `CK end_at > start_at`; **PostgreSQL `ExclusionConstraint` (`btree_gist`, trusted v`1.8` on PG `18.1` — runnable by least-privilege DB owner via `CREATE EXTENSION IF NOT EXISTS btree_gist;` before exclusion index creation, verified without `SUPERUSER`) on `(doctor_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&)` `WHERE status IN ('confirmed','checked_in','waiting','in_consultation')`** + `select_for_update()` on `DoctorProfile` / canonical ascending `(doctor_id, start_at)` lock order + retry `40001`/`40P01` (`<=3x`). States: `requested -> confirmed -> checked_in -> waiting -> in_consultation -> completed | cancelled | no_show` (canonical `409 APPOINTMENT_SLOT_UNAVAILABLE`). Soft-cancel (`reason` required, **`Idempotency-Key` MANDATORY for all callers incl. direct API clients `G2-F04`**) releases slot immediately with zero duplicate state transitions/outbox/downstream effects; same-key/same-payload cancel safely replays `200`; same-tx `INT-10A` outbox hook.
8. **`queue_sequences` & `queue_tokens` (`appointments` `0001`, `FR-QUE`, Dev B, Core Allocator in `P01-B-CP04` `DEP-01`):**
   - `QueueSequence` (`queue_sequences`): PK `id`, `FK department_id -> administration.departments (PROTECT)`, `queue_date DATE` (**normalized in `Asia/Kolkata` IST** — cleanly separated from FY `DocumentNumberSequence`), `current_value INTEGER >= 0`, `UQ (department_id, queue_date)`. Initialized race-safely via `INSERT ... ON CONFLICT (department_id, queue_date) DO NOTHING` (or savepoint `get_or_create`), immediately followed by `SELECT ... FOR UPDATE` inside caller tx (`RC-04`). Placed in `appointments 0001` & active inside `P01-B-CP04` (`allocate_queue_token()`) so `check-in` executes live PostgreSQL token creation cleanly (**never mocked**).
   - `QueueToken` (`queue_tokens`): PK `id`, `FK department_id (PROTECT)`, nullable `FK doctor_id (PROTECT)`, `FK patient_id (PROTECT)`, nullable `FK appointment_id -> appointments (PROTECT)` (**null for walk-ins, set for scheduled check-in**), non-FK `encounter_id UUID null`, **`counter_label VARCHAR(40) default ''`** (snapshotted from configured `DoctorProfile.consultation_room_label` or **server-side allow-listed** department room/counter override on `/call/`, `/recall/`, or `/queue/tokens/` — arbitrary free-text/cross-dept/patient-derived strings rejected `400` without echo, `G2-F06`), `version INTEGER >= 1`. **Constraints:** `UQ (department_id, queue_date, token_number)` preserves daily + historical records safely; partial `UQ (appointment_id) WHERE appointment_id IS NOT NULL AND status IN ('waiting','called','recalled','in_service','skipped')` prevents duplicate active tokens per appointment while permitting new tokens after terminal `completed`/`cancelled`; `RequestIdempotency` key support. States: `waiting -> called | skipped`; `called|skipped -> recalled`; `called|recalled -> in_service -> completed` (terminal: `completed`, `cancelled`). Emits same-tx zero-PHI `IntegrationOutbox` (`realtime.envelope.v1`).
9. **`integration_inbox` Upgrade (`integration` `0002`, `FR-SYS` `SCH-01`, Dev A, Unimplemented GATE):** Retains `UQ (consumer_name, event_id)`; adds `idempotency_key VARCHAR(120) null` (normalized `"" -> None`), `payload_sha256 CHAR(64) null`, `replayed_from_inbox_id -> self (PROTECT, null)`, `attempt_count INTEGER >= 1`, `last_attempt_at TIMESTAMPTZ null`; adds partial `UQ (consumer_name, idempotency_key) WHERE idempotency_key IS NOT NULL AND status <> 'rejected'`. Inner savepoint handles billing atomicity + rollback; outer transaction cleanly increments durable `attempt_count` or records `rejected`; authorized replay mints a distinct `event_id = uuid4()` + links `replayed_from_inbox_id` under `select_for_update()` lock (`RC-05`), handling `40001`/`40P01` cleanly.
10. **`billing_charge_requests`, `invoices`, `invoice_items` (`billing` `0001`, `FR-BIL`, Dev A, Unimplemented):** Non-FK UUID refs (`patient_id`, `encounter_id`, `admission_id`, `source_record_id`, `ordered_by_user_id` validated via `FR-PAT` `patients.profile.v1`), FKs `service_id -> administration.service_catalog (PROTECT)`, nullable `tariff_id -> administration.tariffs (PROTECT)`, nullable `inbox_record_id -> integration.integration_inbox (PROTECT)`. `BillingChargeRequest`: **`charge_key VARCHAR(80) NOT NULL`** (**no unconditional `DEFAULT 'primary'`**) + `CK (btrim(charge_key) <> '' AND charge_key ~ '^[a-z0-9][a-z0-9._:-]*$')` (producers canonicalize `strip().lower()` `1..80` before emit; consumer rejects missing/null/empty/whitespace/noncanonical keys strictly without silent repair unless an explicit registered legacy compatibility route is active — currently inactive since `0` legacy producers exist and missing `charge_key` alone never implies legacy status), active partial `UQ (source_module, source_record_id, charge_key) WHERE is_reversed = FALSE`, `CK quantity > 0 AND unit_price >= 0 AND net_amount >= 0`, distinguishes explicit `0.00` free service vs missing/expired tariff (`TARIFF_NOT_CONFIGURED` -> `rejected` inbox, **never silent `0.00`**) while preserving `replayed_from_inbox_id` lineage and same business identity across replays, states `pending -> invoiced | reversed | on_hold_tariff`. `Invoice`: `UQ invoice_number`, `FK finalized_by_id -> iam.iam_users (PROTECT null)`, states `draft -> final -> part_paid -> paid | cancelled | adjusted`, immutable once non-draft. `InvoiceItem`: `UQ (invoice_id, line_number)`, partial `UQ charge_request_id`, partial `UQ source_event_id`. No hard deletion; retention `[POL-11]`.

#### E.2 Sprint 1 Corrected Mermaid ERD *(Solid = Physical FK; Dotted = Async Event / Decoupled Contract)*

```mermaid
erDiagram
  HOSPITAL_PROFILES ||--o{ DEPARTMENTS : owns
  DEPARTMENTS ||--o{ SERVICE_CATALOG : categorizes
  SERVICE_CATALOG ||--o{ TARIFFS : prices
  IAM_USERS ||--o{ IAM_USER_ROLES : holds
  IAM_WORKSPACES ||--o{ IAM_WORKSPACE_GRANTS : grants

  HOSPITAL_PROFILES ||--o{ PATIENTS : registers
  PATIENTS ||--o{ PATIENT_IDENTIFIERS : aliases
  PATIENTS ||--o{ PATIENT_GUARDIANS : guardians
  PATIENTS ||--o{ PATIENT_EMERGENCY_CONTACTS : emergency_contacts
  PATIENTS ||--o{ PATIENT_CONSENTS : signs
  PATIENTS ||--o{ PATIENT_IDENTITY_MERGES : "merged_sources (N:1)"
  PATIENTS |o--o{ PATIENTS : canonical_target

  IAM_USERS ||--o| DOCTOR_PROFILES : doctor_user
  DEPARTMENTS ||--o{ DOCTOR_PROFILES : assigns
  DOCTOR_PROFILES ||--o{ DOCTOR_SCHEDULES : defines
  PATIENTS ||--o{ APPOINTMENTS : books
  DOCTOR_PROFILES ||--o{ APPOINTMENTS : "slot_excl_guard"
  DEPARTMENTS ||--o{ QUEUE_SEQUENCES : daily_ist_counter
  APPOINTMENTS |o--o{ QUEUE_TOKENS : "optional (null=walk-in)"
  PATIENTS ||--o{ QUEUE_TOKENS : queues
  DEPARTMENTS ||--o{ QUEUE_TOKENS : scopes

  PATIENTS }o..o{ INTEGRATION_OUTBOX : "INT-01 optional"
  INTEGRATION_OUTBOX }o..|| INTEGRATION_INBOX : "SCH-01 idempotency"
  INTEGRATION_INBOX |o--o| BILLING_CHARGE_REQUESTS : "atomic intake"
  SERVICE_CATALOG ||--o{ BILLING_CHARGE_REQUESTS : active_tariff
  TARIFFS |o--o{ BILLING_CHARGE_REQUESTS : resolves_price
  INVOICES ||--o{ INVOICE_ITEMS : contains
  BILLING_CHARGE_REQUESTS |o--o| INVOICE_ITEMS : assemblies
```

#### E.3 Acyclic Sprint 1 Migration DAG *(Zero Circular Migration Dependencies)*

```mermaid
flowchart TD
  ADM1["administration 0001 (existing)"] --> IAM1["iam 0001 (existing)"]
  AUD1["audit 0001 (existing)"] --> IAM1
  ADM1 --> AUD2["audit 0002 (existing)"]
  IAM1 --> AUD2
  INT1["integration 0001 (existing)"] --> INT2["integration 0002: SCH-01 Upgrade (Dev A Gate)"]

  ADM1 --> PAT1["patients 0001: Patient, Identifier, Guardian, EmergencyContact, Consent, Merge (Dev B, A-reviewed)"]
  COM1["common 0001/0002: RequestIdempotency (Dev A P01-A-CP01 Gate)"] --> PAT1
  COM1 --> APT1
  COM1 --> BIL1
  IAM1 --> PAT1
  PAT1 --> APT1["appointments 0001: DoctorProfile+room, Schedule, Appointment+btree_gist, QueueSequence, QueueToken (Dev B; CP04 Check-In Live Allocator)"]
  ADM1 --> APT1
  IAM1 --> APT1

  INT2 --> BIL1["billing 0001: BillingChargeRequest, Invoice, InvoiceItem (Dev A; non-FK UUID to patients)"]
  ADM1 --> BIL1
  IAM1 --> BIL1
```

---

**End of File 1 — `01_architecture_and_db.md`**

**Next file:** `02_api_and_socket_specs.md` — complete REST API catalog, request/response contracts, RBAC, idempotency, error codes, WebSocket event schemas and Redis channel groups.
