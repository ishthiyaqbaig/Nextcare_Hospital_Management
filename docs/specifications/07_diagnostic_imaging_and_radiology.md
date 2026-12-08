# NextCare HMS/ERP — Specification 07: Diagnostic Imaging & Radiology Reconciliation (`FR-RAD`)

> **Task 03D / 03D.1 Specification** | **Module:** `FR-RAD` (§25) | **Option B Scope:** Complete **Sprint 3** Delivery (Deferred `P2` / Preview in Dec 7–8 Demo)<br>
> **Companion Master Plan:** [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md)<br>
> **Reconciles Across:** `FR-PAT` (§11), `FR-OPD` (§14), `FR-EMR` (§15), `FR-ER` (§17), `FR-IPD` (§18), `FR-LAB` (§24), `FR-RAD` (§25), `FR-BIL` (§28), `FR-POR` (§44), `FR-COM` (§46), `FR-MRD` (§48), `FR-SYS` (§52)

---

## 1. Source Verification & Cross-Module Reconciliation Summary

### 1.1 Verification Baseline & Custody
- Verified directly against the confidential original source **`D:\Nextcare-private-requirements\LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx`** (`TN-LKSH-NC-BRD-FRD-001` v1.0, kept outside the repository per [docs/requirements/README.md](../requirements/README.md)) and its verbatim extracted blocks in [05_team_implementation_and_prompts.md](05_team_implementation_and_prompts.md) (`5.3`, `5.6`, `5.7`, `5.9`, `5.10`, `5.16`, `5.17`, `5.20`, `5.36`, `5.38`, `5.40`, `5.44`).
- Cross-checked against Specifications `01`–`04`, `docs/module_register.csv`, `contracts/events/`, and [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md).
- **Cross-Module Integration Scope (`FR-PAT`, `FR-COM`, `FR-MRD`, `FR-SYS`):** `FR-PAT` provides canonical patient UHID/identity; `FR-COM` delivers released-report availability alerts (no sensitive clinical text in external notifications); `FR-MRD` governs record indexing, legal disclosure, and retention scheduling; `FR-SYS` provides `document_files`, immutable `audit_events`, and synchronized backup/restore controls.

### 1.2 Identified Specification Gaps & Task 03D Resolutions

| Module (§) | Baseline Gap Found Before Task 03D | Reconciled Requirement & Target Artifact |
|---|---|---|
| **FR-RAD (§25)** | `01` §7.41–7.42 defined only `radiology_orders` and `radiology_reports`; lacked modality & service masters, scheduling slots, patient prep instructions, performer tracking, multi-attachment file join, `findings` vs `impression`, `approved_by_id`/`released_at`/`correction_reason`, and conditional PACS/DICOM metadata. `02` §14 lacked `print` PDF endpoint, explicit `approve`/`release` split, and authorized attachment preview/download routes. | Expanded PostgreSQL schema (§4), secure private attachment lifecycle (§5), reconciled REST/WebSocket APIs (§7), and complete Sprint 3 assignment in `option_b_master_implementation_plan.md`. |
| **FR-LAB (§24)** | Shared `document_files` storage pattern existed in `01` §7.13, but attachment security, magic-byte validation, scan quarantine, and released-only portal gating rules were not unified with `FR-RAD`. | Shared `document_files` security pipeline, MIME allow-list (`JPEG`/`PNG`/`PDF`), SHA-256 verification, quarantine gate, and `billing.charge_requested.v1` emission pattern (§5, §7.2). |
| **FR-OPD (§14)** | Needed explicit outpatient order entry fields (`radiology_service_id`, priority, clinical indication, prep display) linked to `encounter_id`. | `encounter_id` FK validated against `patient_id`; prep instructions snapshotted onto order and printable on OPD order slip. |
| **FR-ER (§17)** | Emergency `STAT` imaging must never be blocked by advance payment (`FR-BIL`); emergency encounter link and STAT alert stream needed alignment. | `FR-ER` orders tag `priority='stat'` and `encounter_id`; bypass pre-payment gate (`FR-BIL` bills asynchronously post-perform/approve); WebSocket STAT completion/critical finding alert to ER board. |
| **FR-IPD (§18)** | Inpatient orders require `admission_id` (plus optional `encounter_id`) and bedside/portable procedure + prep coordination. | `admission_id` FK validated for active patient admission; `is_portable` and ward room context supported in scheduling & worklist. |
| **FR-EMR (§15)** | Longitudinal patient record needed clear distinction between pending/performed studies, radiologist `draft`, and `final`/`amended` released reports plus version history & attachment previews. | `GET /api/v1/emr/patients/{id}/diagnostics/` unifies `FR-LAB` + `FR-RAD` timeline with explicit release badge, version history drawer, and authorized preview endpoint. |
| **FR-POR (§44)** | `02` §23.2 listed `/portal/reports/` without explicit server-side filter blocking draft/unapproved radiology reports and raw unapproved image uploads. | Strict portal gate: `report_status IN ('final', 'amended') AND released_at IS NOT NULL`, `patient_id == request.user.patient_profile.id`, and `is_patient_visible = TRUE` for attachments. |
| **FR-BIL (§28)** | `02` §26 named `billing.charge.requested` whereas `01` §4.2 & `contracts/events/billing.charge_requested.v1.schema.json` use `billing.charge_requested.v1`. Trigger timing & amendment idempotency were unspecified. | Standardized on `billing.charge_requested.v1` with idempotency key `rad-order-{radiology_order_id}`; configurable hospital trigger (`on_performed` vs `on_approved`); amendments/reprints never double-bill. |

---

## 2. Sprint Assignment & Option B Alignment

- **Dec 7–8, 2026 Demo:** `FR-RAD` remains `P2` (`Preview only` on V4 Portal 11 `Radiology` shell) per `docs/module_register.csv` and [accelerated_dec7_sprint_plan.md](../archive/accelerated_dec7_sprint_plan.md).
- **Option B Master Plan & Ownership (`Task 03E-R`):** Complete `FR-RAD` full-stack functionality (backend domain models, migrations, file security pipeline, ReportLab PDF, `billing.charge_requested.v1` emission, EMR/portal integration, V4 Portal 11 UI, and full positive + negative backend/frontend tests) is owned full-stack by **Developer B (`@Abhiramtshetty`, Clinical HMS & Diagnostics Domain Lead)** in **Phase 3**, with Developer A reviewing migrations, file security/shared storage boundaries, and `FR-BIL` charge contract consumption in [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md).

---

## 3. End-to-End Functional & Clinical Requirements (`FR-RAD`)

### 3.1 Modalities & Configurable Diagnostic Services
- Baseline supported modalities: **X-ray (`XRAY`)**, **Ultrasound (`US`)**, **Computed Tomography (`CT`)**, **Magnetic Resonance Imaging (`MRI`)**, plus **configurable hospital modalities/services** managed by authorized Admin/Radiology leads (`R-01` Hospital Administrator / `R-09` Radiologist per configured hospital role policy).
- Every active `RadiologyService` maps to a `service_catalog` tariff item (`INR`), carries a modality link, estimated duration, turnaround target, contrast flag, and default patient preparation instructions.

### 3.2 Investigation Orders, Scheduling & Preparation Instructions
- **Order Sources:** `FR-OPD` (`encounter_id`), `FR-ER` (`encounter_id`, STAT priority allowed without advance payment gate), `FR-IPD` (`admission_id`), or direct Radiology Desk (`R-09` Radiologist / authorized radiology staff) against an existing registered patient + active encounter/admission.
- **Appointment Scheduling:** Authorized radiology coordinator/staff (configured permission bundle under `03_roles_and_workflows.md` §2.2, or `R-05` Receptionist / `R-09` if configured by hospital policy — never conflated with `R-10` Billing Executive) assigns `scheduled_at`, slot/room label, and portable/ward flag for IPD/ER when required. Note: A dedicated `Radiology Technologist` role does not exist in the 16 baseline roles; represent via scoped department permissions or seek formal hospital approval before adding a new role code.
- **Preparation Instructions:** Service-level `preparation_instructions` (e.g., fasting/hydration/contrast screening reminders configured by hospital leadership — no AI-invented clinical cutoffs) are **snapshotted onto `radiology_orders`** at order creation so later master edits never alter historical orders. Visible to ordering clinician, radiology worklist, and patient slip/portal.

### 3.3 Procedure Status State Machine
Enforced server-side transitions with actor + UTC timestamp (`Asia/Kolkata` display):
1. `ordered` → `scheduled` (slot assigned) or directly `in_progress` (walk-in/ER STAT) or `cancelled` (reason required).
2. `scheduled` → `in_progress` (patient checked in at modality) or `cancelled` (reason required).
3. `in_progress` → `performed` (`performed_at`, `performed_by_id` recorded; triggers `billing.charge_requested.v1` if hospital policy is `on_performed`).
4. `performed` → `reported` (draft `radiology_reports` created by `R-09`).
5. `reported` (`draft`) → `approved` / `released` (`report_status='final'`, `approved_by_id`, `approved_at`, `released_at` set by `R-09`; triggers `billing.charge_requested.v1` if hospital policy is `on_approved`).
6. `released` (`final` / `amended`) → `amended` (new immutable `radiology_reports` row with `version_number = prev + 1`, `supersedes_id = prev.id`, mandatory `correction_reason`, re-signed by `R-09`).

### 3.4 Reporting, Approval, Release, Version History & Printing
- **Findings & Impressions:** Structured `findings`, `impression`, `technique_notes`, and `critical_finding_flag` on `radiology_reports`.
- **Strict Release Gate:** Only `R-09` (Radiologist) may approve and release a report (`final` or `amended`). Non-radiologist radiology staff may upload images/worksheets and record procedure performance, **never** approve/release reports.
- **Corrected Report History:** Editing a released report is forbidden in place; corrections create a new version linked via `supersedes_id` and logged in `radiology_report_approvals` (`content_sha256` hash recorded). Both current and superseded versions remain viewable with clear `Amended (vN)` / `Superseded (vN-1)` badges.
- **Diagnostic Report Printing & Download (`ReportLab`):**
  - `GET /api/v1/radiology/reports/{id}/print/` streams `application/pdf`.
  - Unapproved (`draft`) reports return `403` to `FR-POR` and ordering wards/OPD; authorized Radiology staff (`R-09` / scoped radiology staff) printing a draft receive a prominent `DRAFT — NOT APPROVED FOR CLINICAL RELEASE` watermark.
  - Approved/amended PDFs include hospital banner, patient identifiers, `order_number`, modality/procedure, `encounter_id`/`admission_id`, `findings`, `impression`, radiologist sign-off timestamp, version number, and amendment notice if applicable.

### 3.5 Cross-Module Integration (`FR-EMR`, `FR-POR`, `FR-BIL`)
- **`FR-EMR` Integration:** Longitudinal patient chart aggregates `FR-LAB` + `FR-RAD` ordered by study date, displaying order status for pending studies, released `findings`/`impression` + version history for `final`/`amended` reports, and authorized attachment previews.
- **`FR-POR` Patient Portal Access:** Patients authenticate via separate V4 Patient Portal login (`FR-POR`) and may view/download **only** their own studies where `report_status IN ('final', 'amended')` AND `released_at IS NOT NULL`, plus attachments marked `is_patient_visible = TRUE` with `scan_status = 'clean'`.
- **`FR-BIL` Integration:** Emits `billing.charge_requested.v1` at the single configured billable milestone (`on_performed` or `on_approved`) with deterministic idempotency key `rad-order-{order.id}`. Cancelling before `performed` emits no charge; amending a report never triggers a duplicate charge.

---

## 4. PostgreSQL Metadata Schema (`radiology` App — Sprint 3 Review Gate)

Extends `01_architecture_and_db.md` §7.13 (`document_files`) and §7.41–7.42 (`radiology_orders`, `radiology_reports`). No Django migrations may run until joint review confirms these tables.

### 4.1 `radiology_modalities`
| Column | Type | Null | Key / Rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `code` | VARCHAR(20) | No | UQ (`XRAY`, `US`, `CT`, `MRI`, or configured code) |
| `name` | VARCHAR(100) | No | NN |
| `supports_dicom` | BOOLEAN | No | Default `false` |
| `default_room` | VARCHAR(60) | Yes | — |
| `is_active` | BOOLEAN | No | Default `true` |

### 4.2 `radiology_services`
| Column | Type | Null | Key / Rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `service_code` | VARCHAR(30) | No | UQ |
| `modality_id` | UUID | No | FK `radiology_modalities` |
| `service_catalog_id` | UUID | No | FK `service_catalog` (`INR` tariff source of truth) |
| `name` | VARCHAR(180) | No | NN |
| `preparation_instructions` | TEXT | Yes | Hospital-configured prep notes |
| `contrast_required` | BOOLEAN | No | Default `false` |
| `estimated_duration_mins` | INTEGER | No | Default `15` |
| `turnaround_hours` | INTEGER | No | Default `24` |
| `is_active` | BOOLEAN | No | Default `true` |

### 4.3 `radiology_orders` (Reconciled Extension of `01` §7.41)
Preserves all existing columns (`id`, `order_number`, `patient_id`, `encounter_id`, `admission_id`, `modality`, `procedure_name`, `priority`, `status`, `ordered_by_id`, `ordered_at`) and adds:

| Column | Type | Null | Key / Rule |
|---|---|---:|---|
| `radiology_service_id` | UUID | Yes | FK `radiology_services` (nullable only for legacy synthetic rows) |
| `clinical_indication` | TEXT | Yes | Ordering clinician clinical question |
| `preparation_instructions_snapshot` | TEXT | Yes | Copied from `radiology_services` at order creation |
| `is_portable` | BOOLEAN | No | Default `false` (`FR-IPD`/`FR-ER` bedside flag) |
| `scheduled_at` | TIMESTAMPTZ | Yes | Appointment timestamp |
| `scheduled_room` | VARCHAR(60) | Yes | Assigned modality room |
| `performed_at` | TIMESTAMPTZ | Yes | Set on transition to `performed` |
| `performed_by_id` | UUID | Yes | FK IAM `users` |
| `charge_requested_at` | TIMESTAMPTZ | Yes | Idempotent `FR-BIL` emission guard |
| `cancelled_at` | TIMESTAMPTZ | Yes | — |
| `cancel_reason` | VARCHAR(255) | Yes | Required when `status='cancelled'` |

### 4.4 `radiology_attachments` (Links Investigation & Reports to `document_files`)
Supports **multiple files per investigation** (`radiology_order_id`) while centralizing physical file integrity, checksums, quarantine status, and retention in `document_files` (`01` §7.13):

| Column | Type | Null | Key / Rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `radiology_order_id` | UUID | No | FK `radiology_orders` (Indexed) |
| `radiology_report_id` | UUID | Yes | FK `radiology_reports` (optional report-linked key image/PDF) |
| `document_file_id` | UUID | No | UQ FK `document_files` |
| `attachment_role` | VARCHAR(30) | No | `acquired_image` / `scanned_film` / `worksheet` / `external_report` / `annotated_key_image` |
| `display_order` | INTEGER | No | Default `0` |
| `caption` | VARCHAR(200) | Yes | — |
| `is_patient_visible` | BOOLEAN | No | Default `false` (explicit release control for `FR-POR`) |
| `uploaded_by_id` | UUID | No | FK IAM `users` |
| `uploaded_at` | TIMESTAMPTZ | No | NN |
| `is_retracted` | BOOLEAN | No | Default `false` (soft-retract preserves audit trail) |

### 4.5 `radiology_reports` (Reconciled Extension of `01` §7.42)
Preserves existing `id`, `radiology_order_id`, `report_text` (or `findings`), `impression`, `report_status`, `radiologist_id`, `reported_at`, `approved_at`, `version_number`, `supersedes_id` and adds:

| Column | Type | Null | Key / Rule |
|---|---|---:|---|
| `technique_notes` | TEXT | Yes | Exposure/contrast/sequence summary |
| `critical_finding_flag` | BOOLEAN | No | Default `false` (triggers urgent clinician notification) |
| `approved_by_id` | UUID | Yes | FK IAM `users` (`R-09`) |
| `released_by_id` | UUID | Yes | FK IAM `users` |
| `released_at` | TIMESTAMPTZ | Yes | **Gate for `FR-POR` and clinician released view** |
| `correction_reason` | VARCHAR(255) | Yes | Mandatory when `supersedes_id IS NOT NULL` |

### 4.6 `radiology_report_approvals` (Immutable Sign-Off & Amendment Ledger)
| Column | Type | Null | Key / Rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `radiology_report_id` | UUID | No | FK `radiology_reports` |
| `version_number` | INTEGER | No | NN |
| `action` | VARCHAR(25) | No | `draft_saved` / `approved` / `released` / `amended` / `printed` |
| `actor_id` | UUID | No | FK IAM `users` |
| `acted_at` | TIMESTAMPTZ | No | NN |
| `reason` | VARCHAR(255) | Yes | Required for `amended` |
| `content_sha256` | VARCHAR(64) | No | Integrity hash of report body + impression at action time |

### 4.7 `radiology_dicom_studies` (Conditional PACS Reference — Optional Phase/Hardware)
Populated **only** when hospital PACS/Orthanc integration is enabled:

| Column | Type | Null | Key / Rule |
|---|---|---:|---|
| `id` | UUID | No | PK |
| `radiology_order_id` | UUID | No | FK `radiology_orders` |
| `accession_number` | VARCHAR(64) | No | UQ |
| `study_instance_uid` | VARCHAR(128) | Yes | DICOM `(0020,000D)` |
| `pacs_ae_title` | VARCHAR(32) | Yes | Source modality/PACS AE Title |
| `dicomweb_study_url` | VARCHAR(500) | Yes | Internal PACS study reference (never public URL) |
| `series_count` | INTEGER | No | Default `0` |
| `instance_count` | INTEGER | No | Default `0` |
| `sync_status` | VARCHAR(20) | No | `pending` / `linked` / `unavailable` |

---

## 5. Secure File Storage, Validation, Governance & Lifecycle

### 5.1 Storage Architecture (Large Imaging & Report Files)
- **Separation of Metadata & Binaries:** PostgreSQL stores structured clinical metadata, foreign keys, `storage_key`, `content_type`, `file_size_bytes`, `sha256_checksum`, `scan_status`, `retention_until`, and `is_quarantined`. Binary payloads live exclusively in **private object storage (S3/MinIO-compatible) or an isolated private filesystem root** outside Nginx's public `static/`/`media/` directory.
- **No Unauthenticated URLs:** Direct Nginx directory serving of diagnostic uploads is prohibited.

### 5.2 Upload Validation & Limits
- **Allowed Formats Only:** `image/jpeg` (`.jpg`/`.jpeg`), `image/png` (`.png`), and `application/pdf` (`.pdf`).
- **Server-Side Magic-Byte & Structural Inspection:** Every upload is validated via magic bytes + parser verification (`Pillow` / PDF header & structural inspection — existing or approved stdlib/installed packages) regardless of client filename or `Content-Type` header. Mismatched MIME types, executables, SVG/HTML disguised as images, or malformed files are rejected (`400`/`415`) and logged.
- **Configurable Limits (Hospital Policy Defaults):**
  - Max single attachment size: **25 MB** (configurable per environment; hard pre-read streaming cutoff).
  - Max attachments per `radiology_order`: **20 files**; max cumulative size per order: **250 MB**.
  - Multipart request cap enforced in both Nginx (`client_max_body_size`) and Django (`DATA_UPLOAD_MAX_MEMORY_SIZE` / streaming storage write).
- **Multiple Attachments per Investigation:** One `radiology_order` may hold multiple `radiology_attachments` (e.g., AP + lateral X-ray views, multi-page external PDF, US stills) ordered by `display_order`.

### 5.3 Malware / Quarantine Gate & Authorized Retrieval
- **Quarantine-First Ingestion:** Newly uploaded files enter `document_files` with `scan_status = 'pending'` and `is_quarantined = TRUE`. A Celery scan worker (or approved scanner interface when configured; policy-gated in offline dev) validates file safety and sets `scan_status = 'clean', is_quarantined = FALSE` before any preview/download is permitted.
- **Authorized Preview & Download Endpoints:**
  - `GET /api/v1/radiology/attachments/{id}/preview/` → verifies JWT/session auth, RBAC + department/encounter/patient scope, `is_quarantined = FALSE`, `scan_status = 'clean'`, and (for `FR-POR`) `report_status IN ('final', 'amended')`, `released_at IS NOT NULL`, and `is_patient_visible = TRUE`. Serves `Content-Disposition: inline`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`, and strict CSP (`sandbox` / `frame-ancestors 'self'`).
  - `GET /api/v1/radiology/attachments/{id}/download/` → same authorization checks with `Content-Disposition: attachment; filename="<sanitized>"`.
  - In production Nginx deployments, Django authorizes and returns `X-Accel-Redirect` to an `internal` Nginx location (or streams via Django `FileResponse` / short-lived signed internal object URL).

### 5.4 Encryption, Audit Logging, Retention, Backup & Restore
- **Encryption:** TLS 1.2+/1.3 in transit for browser, API, and internal storage traffic; AES-256 / OS-volume or KMS server-side encryption (SSE) at rest for private file storage and PostgreSQL backups.
- **Audit Logging:** Append-only `audit_logs` entry on every upload, quarantine transition, failed MIME check, preview, download, report draft save, approval, release, amendment, PDF print, and cross-scope access denial (`403`). Logs store actor, role, workspace, `radiology_order_id`, `document_file_id`, timestamp, and IP/request ID — never raw PHI file bytes.
- **Retention:** Governed by `document_files.retention_until` configured per hospital legal/clinical policy (default statutory configuration in hospital settings — never hardcoded arbitrarily in code). Hard deletion is blocked while `retention_until` has not elapsed or while linked to an active clinical/billing record; staff errors use `is_retracted = TRUE` preserving audit history.
- **Backup & Restore:**
  - Daily automated PostgreSQL dump (`pg_dump` encrypted) paired with point-in-time/incremental snapshots of the private attachment bucket/directory.
  - Restore verification procedure requires restoring PostgreSQL + private storage together and verifying `sha256_checksum` integrity across sampled `document_files` rows before bringing the service online.

---

## 6. DICOM & PACS Integration Evaluation (§25)

Source §25 states: *"DICOM and PACS integration shall be supported where compatible imaging infrastructure and approved interfaces are available."*

### 6.1 Crucial Architectural Distinction

| Dimension | Track A: Ordinary Image & Document Attachments (Sprint 3 Core) | Track B: Diagnostic-Grade DICOM & PACS Integration (Conditional) |
|---|---|---|
| **Formats** | `JPEG`, `PNG`, `PDF` | DICOM Part 10 (`.dcm`), multi-frame CT/MRI/US/CR series, DICOM Modality Worklist (MWL) |
| **Clinical Purpose** | Clinical reference stills, scanned films, external reports, worksheet PDFs, patient portal attachments | Primary diagnostic interpretation requiring calibrated Hounsfield units, 12/16-bit grayscale window/level, slice scroll, MPR, and physical measurements |
| **Storage Path** | `document_files` + `radiology_attachments` in NextCare private storage | Dedicated PACS server (`Orthanc`) referenced by Study/Series UIDs in `radiology_dicom_studies` (never store DICOM series blobs in PostgreSQL) |
| **Browser Viewer** | Secure modal/iframe preview via authorized `/preview/` endpoint + ReportLab PDF | `OHIF Viewer` or `Cornerstone3D` speaking `DICOMweb` (`WADO-RS` / `QIDO-RS`) |
| **Dependencies Added Now?** | **None** (uses existing stack + ReportLab) | **None added now** — gated behind adapter interface & explicit owner approval |

### 6.2 Technology Evaluation
- **`Orthanc`:** Lightweight, open-source, REST/DICOMweb-native PACS server (`STOW-RS`, `QIDO-RS`, `WADO-RS`, DICOM C-STORE/MWL). Best fit for single-hospital Docker Compose deployment when physical modalities are ready to connect.
- **`DICOMweb`:** Standard HTTP/REST extension to DICOM; keeps NextCare decoupled from vendor-proprietary PACS databases and avoids proxying gigabytes of pixel arrays through synchronous Django WSGI workers.
- **`OHIF Viewer` vs `Cornerstone3D`:**
  - `OHIF Viewer` provides a complete diagnostic zero-footprint radiology workstation (cine, MPR, window/level, annotations) that NextCare Portal 11 can launch for an authorized study via scoped token/reverse-proxy auth.
  - `Cornerstone3D` is the underlying WebGL/rendering library to evaluate if bespoke embedded React viewports are preferred over launching OHIF.
- **`pydicom`:** Pure-Python DICOM dataset parser suited for asynchronous Celery tasks reading accession/study metadata, populating Modality Worklist entries, or generating de-identified synthetic fixtures for automated tests.
- **Adapter Boundary (No Premature Dependencies):** Sprint 3 implements `RadiologyPACSAdapter` interface (`NullPACSAdapter` active by default for non-DICOM hospital operation, `OrthancDICOMwebAdapter` deferred behind feature flag + owner approval when hospital PACS credentials and modality DICOM Conformance Statements exist).

---

## 7. Reconciled APIs, Contracts, V4 Screens, Permissions & Acceptance Tests

### 7.1 REST & WebSocket Endpoints (Reconciling `02` §14 & §23.2)

| Endpoint | Method | Role / Portal Scope | Purpose |
|---|---|---|---|
| `/api/v1/radiology/modalities/` | `GET, POST, PATCH` | `R-01, R-09` + radiology staff (read by `R-03, R-04`) | List & configure modalities (`XRAY`, `US`, `CT`, `MRI`, custom) |
| `/api/v1/radiology/services/` | `GET, POST, PATCH` | `R-01, R-09` (read by clinicians) | Configure services, tariffs (`INR`), and `preparation_instructions` |
| `/api/v1/radiology/orders/` | `GET, POST` | Ordering clinicians (`R-03, R-04`), `R-09`, radiology staff | Create/filter imaging orders (`patient_id`, `encounter_id`, `admission_id`, priority) |
| `/api/v1/radiology/orders/{id}/schedule/` | `POST` | `R-09`, radiology staff (or `R-05` desk per policy) | Assign appointment slot/room; update status to `scheduled` |
| `/api/v1/radiology/orders/{id}/perform/` | `POST` | `R-09`, radiology staff | Record procedure `in_progress` / `performed`; trigger `billing.charge_requested.v1` if `on_performed` |
| `/api/v1/radiology/orders/{id}/cancel/` | `POST` | Ordering doctor, `R-09`, radiology staff | Cancel prior to `performed` with mandatory `cancel_reason` |
| `/api/v1/radiology/orders/{id}/attachments/` | `GET, POST` | `R-09`, radiology staff (GET for authorized clinicians) | Upload/list multiple JPEG/PNG/PDF attachments (magic-byte + size + quarantine) |
| `/api/v1/radiology/attachments/{id}/preview/` | `GET` | Authorized clinicians, `R-09`, radiology staff, `R-14` (released+visible only) | Authorized `inline` preview stream |
| `/api/v1/radiology/attachments/{id}/download/` | `GET` | Same as preview | Authorized `attachment` download stream + audit event |
| `/api/v1/radiology/reports/` | `GET, POST` | `R-09` (read by authorized clinicians once released) | Create/update draft findings & impression |
| `/api/v1/radiology/reports/{id}/approve/` | `POST` | **`R-09` only** | Approve & release (`draft -> final`, sets `approved_at`, `released_at`) |
| `/api/v1/radiology/reports/{id}/amendments/` | `POST, GET` | **`R-09` only** (POST); authorized viewers (GET) | Create immutable corrected version (`amended`) with `correction_reason` & list version history |
| `/api/v1/radiology/reports/{id}/print/` | `GET` | `R-09`, radiology staff, authorized clinicians, `R-14` (released only) | Stream ReportLab PDF (`DRAFT` watermark if unapproved for radiology internal only) |
| `/api/v1/emr/patients/{id}/diagnostics/` | `GET` | `R-03, R-04, R-07, R-08, R-09` | Unified `FR-LAB` + `FR-RAD` longitudinal diagnostic timeline |
| `/api/v1/portal/reports/` | `GET` | **`R-14` (`FR-POR` Patient)** | Released-only (`final`/`amended`, `released_at IS NOT NULL`) own lab & radiology reports |

- **WebSocket Channels:** `radiology.orders` (modality/STAT worklist live updates), `emr.patient.{patient_id}` (order performed / report released / critical finding), `portal.patient.{patient_id}` (released report notification only).

### 7.2 Event Contract Alignment (`FR-BIL`)
- Standardized event name: `billing.charge_requested.v1` (reconciling `02` §26 `billing.charge.requested` naming difference to match [contracts/events/README.md](../../contracts/events/README.md) and `01` §4.2).
- Payload includes `event_id`, `idempotency_key` (`rad-order-{order.id}`), `source_module: "FR-RAD"`, `radiology_order_id`, `patient_id`, `encounter_id`, `admission_id`, `service_catalog_id`, `quantity: 1`, `currency: "INR"`.

### 7.3 V4 Screen Mappings (Portal 11 `Radiology` & Cross-Portal)
- **Portal 11 (`Radiology`, accent `#6755A5`, [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md)):**
  - `Orders` tab: Modality filters (`All`, `X-Ray`, `US`, `CT`, `MRI`), STAT highlight badges, prep instructions drawer, status actions (`Schedule`, `Start`, `Mark Performed`, `Cancel`).
  - `Schedule` tab: Modality room slots, IPD portable flags, prep checklist.
  - `Reports` tab: Worklist of `performed` / `reported` / `final` / `amended` studies, multi-attachment upload & secure inline preview gallery (JPEG/PNG/PDF), findings & impression editor, `Approve & Release` button (`R-09` only), `Create Amendment` modal, version history selector, `Download Report PDF` button, and optional conditional `Open PACS Study` button (hidden unless DICOM study linked).
- **Cross-Portal Views:**
  - **OPD / ER / IPD Doctor Consoles:** Order imaging modal with prep instructions preview + study status pill.
  - **EMR (`FR-EMR`):** Unified Diagnostics timeline (`Lab` + `Imaging`) with release badges, version comparison, and attachment previews.
  - **Billing (`FR-BIL`):** Radiology line items auto-posted via `billing.charge_requested.v1`.
  - **Patient Portal (`FR-POR`):** Released Imaging Reports list, prep instructions on upcoming scheduled scans, ReportLab PDF download, and `is_patient_visible` image previews.

### 7.4 Acceptance Tests for Sprint 3 Delivery
- `TC-RAD-001` / `API-RAD-001`: Configure new modality & radiology service (`INR`) with prep instructions; create OPD, ER STAT (no billing block), and IPD portable orders; confirm prep snapshot preserved if master edits later.
- `TC-RAD-002` / `API-RAD-002`: Enforce status state machine (`ordered -> scheduled -> in_progress -> performed`); reject illegal jumps and post-`performed` cancellation (`400`/`409`).
- `TC-RAD-003` / `API-RAD-003`: Upload multiple valid `JPEG`, `PNG`, and `PDF` files to one order; verify `document_files` SHA-256, `scan_status` quarantine flow, and multi-attachment listing.
- `TC-RAD-004` / `API-RAD-004` (**Negative Security**): Reject disguised `.exe`/`.html`/`.svg` renamed to `.jpg` or `.pdf` (magic-byte check -> `400`/`415`), reject oversized files (>25 MB -> `413`/`400`), and verify quarantined files cannot be previewed (`403`/`423`).
- `TC-RAD-005` / `API-RAD-005` (**Negative RBAC & Patient Scope**): Radiologist (`R-09`) approves/releases report; non-radiologist radiology staff attempting `/approve/` or `/amendments/` receive `403`. Patient A (`R-14`) attempting Patient B's report, preview, download, or PDF receives `403`/`404`.
- `TC-RAD-006` / `API-RAD-006` (**Negative Unapproved Release Gate**): Draft report and unapproved/non-patient-visible attachments return `0` items in `FR-POR` `/portal/reports/` and `403` on direct PDF/preview access by patients or unauthorized portals.
- `TC-RAD-007` / `API-RAD-007`: Amending a released report creates `version_number = 2` (`amended`, `supersedes_id` linked, mandatory `correction_reason`), preserves immutable v1 in `radiology_report_approvals`, and renders version history in EMR & Portal.
- `TC-RAD-008` / `API-RAD-008`: ReportLab PDF download renders watermark on internal draft vs clean signed report on final/amended; response uses `application/pdf`.
- `TC-RAD-009` / `API-RAD-009`: `FR-BIL` consumes `billing.charge_requested.v1` exactly once per billable order (`idempotency_key` blocks duplicate charges on retries, amendments, or reprints).
- `TC-RAD-010` / `API-RAD-010`: `audit_events` records upload, preview, download, print, approve, release, amend, and denied access attempts.
