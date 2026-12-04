# 05 — Team implementation and Google Antigravity prompt guide

**NextCare | Lakshmi Kishore Super Speciality Hospital | NextCare V4 baseline (`ADR-001`)**

> **V4 & Domain-Based Reconciliation (`ADR-001` / `ADR-002` / `ADR-003` / `Task 03E-R`):** The project owner selected **NextCare V4** ([nextcare_v4.html](../design/nextcare_v4.html) historical baseline; [nextcare_v4_revised.html](../design/nextcare_v4_revised.html) revised baseline without `Pause motion` button/handler; and [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md)) as the final UI/UX baseline. V4.1 and proposed V5 consolidation are rejected. Staff portals preserve V4 department-specific login screens backed by one centralized Django IAM service (`ADR-002`). For the December 7–8, 2026 demo vertical slice target + realistic capacity assessment, see [accelerated_dec7_sprint_plan.md](../../prompts/sprint/accelerated_dec7_sprint_plan.md) and [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md); original §§1–67 / §§9–52 requirements below remain preserved.

Status: proposed execution plan, not hospital sign-off. Source: TN-LKSH-NC-BRD-FRD-001, supplied DOCX, §§1–67. Companion files: Files 01–04, `docs/design/nextcare_v4_revised.html` and `docs/design/NextCare_V4_traceability.md`. Source requirements prevail over every generated file; conflicting companion instructions must be logged and reconciled before implementation. HTML is visual reference only. All 44 modules remain in scope; specialized services are enabled according to hospital approval. No real patient data in development or AI prompts.

## 1. Operating model

> **Active Option B Operating Model (`Task 03E-R` Domain-Based Full-Stack Parallel + Dual Session C):** Per [AGENTS.md](../../AGENTS.md), [MEMBER_A.md](../../MEMBER_A.md), [MEMBER_B.md](../../MEMBER_B.md), [docs/module_register.csv](../module_register.csv), and [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md), NextCare uses **Domain-Based Full-Stack Development with Contract-First Parallel Implementation and Continuous Integration**: **Developer A (`@ishthiyaqbaig`)** owns the **22 ERP & Shared Platform modules** full-stack + shared backend infrastructure (`backend/config/`, IAM, security, infra, outbox/Celery, Python deps, migration review); **Developer B (`@Abhiramtshetty`)** owns the **22 Clinical HMS, Diagnostics, Pharmacy, Portal & Public modules** full-stack + shared frontend foundation (V4 app shell, shared React components, routing, API/WS client, `npm` deps). Work proceeds in parallel contract-first checkpoints merged into `integration/sprint-NN` followed by mandatory **Dual Session C** verification against the **identical Candidate Integration Commit SHA in BOTH `Session C-A` (`D:\Nextcare-integration`) AND `Session C-B` (`C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`)** (author = integrated regression only; non-author = independent reciprocal `G6`; zero `N/A` fields per [setup.md](../runbooks/setup.md) §3A) and Project Owner `G7` acceptance before merging to `main`. Legacy V2 domain attribution rows below are superseded by the reconciled Phase 0–9 master plan and [traceability_matrix.md](../requirements/traceability_matrix.md).

A (backend lead) owns architecture, clinical domain services, security, migration coordination, integration and infrastructure. B (frontend/design lead) owns shared React components, V4 screens and progressively implements simpler enterprise APIs with A review (see `ADR-003` for temporary Dec 7–8 accelerated demo allocation). A owns clinical backend and clinical acceptance evidence; B builds clinical UI from A contracts, with A contributing complex clinical screens. B owns enterprise vertical slices long-term including backend, UI and tests; A reviews all financial, stock, security and migration changes. Shared modules 9, 10, 52 are A-accountable with B UI delivery; 50 is B-accountable with A clinical reporting. Ownership is not a permission grant. Both review shared contracts. No independent duplicate patient, employee, stock, invoice or identity models.

Locked stack: Python/Django/DRF, PostgreSQL/Django ORM, Redis, Celery, Django Channels/ASGI (project real-time extension), React/TypeScript/Vite/Tailwind/shadcn/ui/Recharts/Lucide, ReportLab/openpyxl, OpenAPI/Swagger, pytest/pytest-django, Vitest/Playwright, Git/GitHub, Docker/Compose/Nginx/Gunicorn with compatible ASGI serving for sockets. Select compatible pinned versions together. Single hospital, INR, IST display (timezone-aware storage), English and approved regional languages. No native apps, multi-hospital platform, autonomous diagnosis, advanced AI or unapproved external integration/offline sync.

## 2. Delivery phases and gates

Planning estimates are provisional engineering weeks for two people, not a contractual deadline. Re-estimate after phase 1; do not compress clinical validation. Phases overlap only when upstream contracts are approved; release is gated by acceptance, not calendar.

| Phase | Indicative weeks | A focus | B focus | Exit evidence |
|---|---|---|---|---|
| 0 Foundation | 1–3 | Repo, DB, IAM, audit, ASGI, CI, masters | V4 shell, shared components, portal logins, admin UI, mock API | Scoped login, migration from clean DB, audit and restore smoke test |
| 1 Access and operational spine | 4–8 | Patient, appointment, queue, rural | Billing/payment core, stock core, HR master, communication, website | Assisted registration to token; idempotent charge/payment and stock tests |
| 2 OPD and diagnostics | 9–15 | OPD, EMR, Rx, emergency, lab, radiology | Clinical UI, pharmacy, billing integration | OPD to verified results, dispensing and invoice; emergency no payment block |
| 3 Inpatient and operations | 16–23 | Admission, beds, nursing | IPD UI, procurement, assets, housekeeping, diet, CSSD, attendance | Concurrent bed allocation, discharge/cleaning, receiving and sterile traceability |
| 4 Specialty and payer | 24–30 | ICU, OT, maternity, blood bank, ambulance, mortuary | Specialty UI, insurance and schemes | Qualified clinical review and payer reconciliation |
| 5 Enterprise and engagement | 31–38 | Telemedicine, MRD, clinical reports | Finance, payroll, patient portal, quality, management reports | Balanced ledger, payroll approval, own-record portal, reconciled dashboards |
| 6 Hardening and release | 39–44+ | Security, performance, restore, downtime, clinical UAT | Accessibility, localization, browser tests, training and enterprise UAT | All source acceptance conditions, no critical/high blockers, management approval |

Phases are delivery groupings, not strict module completion order. Establish interfaces for future dependencies early (e.g. CSSD before OT; patient portal identity before telemedicine). Phase 0 audit/backup and phase 1 billing/stock are incremental capabilities finalized in phase 6. A and B must re-estimate weekly based on tested vertical slices; reserve capacity for integration and hospital feedback.

## 3. First week — parallel execution

| Day | A | B | Joint checkpoint |
|---|---|---|---|
| 1 | Confirm source, create repo skeleton and ADRs, verify Python/PostgreSQL | Install Node/Git, inspect V4 prototype, inventory components and routes | Agree module IDs, folder ownership, environment and branch rules |
| 2 | Django project, local least-privilege DB user, environment config, initial custom user model before first migration | Vite React TS, Tailwind/shadcn, exact SRS/V4 tokens, responsive shell | Clean setup on both machines; no committed secrets |
| 3 | IAM models, permissions, session/CSRF design, OpenAPI auth contract | V4 department-specific login screens, patient entry, activation and portal gateway with mocks | Review portal-scoped login flows and error states |
| 4 | Auth endpoints, role/department/patient-scope tests, audit foundation | Connect auth client, route guards, accessible forms, sign-out | Direct API denial and no unauthorized navigation |
| 5 | Master data migration, Redis/Channels/Celery smoke, CI and test fixtures | Admin master screens, shared table/form/loading/error components, Vitest | Demo, review PRs, update traceability, plan next sprint |

Weekend optional; no production data or deployment. If tooling is blocked, B continues contract-based UI with synthetic fixtures; A resolves setup without weakening security. Week-one goal is a tested skeleton, not complete IAM or hospital-ready functionality.

## 4. Canonical module register and work packages

Each row is a proposed implementation assignment; the exact source module names and identifiers are preserved. B delivers UI for A modules in coordinated slices. A reviews B backend changes. Dependencies refer to source section numbers, not unrestricted data access.

| § | Module ID | Source module | Phase | Lead | Dependencies (§) | Implementation focus |
|---|---|---|---:|---|---|---|
| 9 | FR-ADM | HOSPITAL ADMINISTRATION | 0 | A | — | Configurable master data and templates |
| 10 | FR-IAM | USER MANAGEMENT AND ACCESS CONTROL | 0 | A | 9 | Centralized IAM, scoped permissions and portal validation |
| 11 | FR-PAT | PATIENT REGISTRATION AND MANAGEMENT | 1 | A | 9,10 | UHID, duplicates, consent and temporary identity |
| 12 | FR-APT | APPOINTMENT MANAGEMENT | 1 | A | 11,9 | Availability and booking concurrency |
| 13 | FR-QUE | QUEUE AND TOKEN MANAGEMENT | 1 | A | 12,11 | Token transitions and privacy-safe live display |
| 14 | FR-OPD | OUTPATIENT DEPARTMENT MANAGEMENT | 2 | A | 11–13 | Encounter lifecycle and clinical documentation |
| 15 | FR-EMR | ELECTRONIC MEDICAL RECORDS | 2 | A | 11,14 | Longitudinal record, amendments and allergies |
| 16 | FR-RX | PRESCRIPTION MANAGEMENT | 2 | A | 14,15 | Signed medication orders and pharmacy handoff |
| 17 | FR-ER | EMERGENCY AND CASUALTY MANAGEMENT | 2 | A | 11,15 | Triage and immediate care without payment gate |
| 18 | FR-IPD | INPATIENT DEPARTMENT MANAGEMENT | 3 | A | 11,14,17,19 | Admission, transfer and discharge |
| 19 | FR-BED | WARD AND BED MANAGEMENT | 3 | A | 9,11 | Atomic bed allocation and cleaning state |
| 20 | FR-NUR | NURSING MANAGEMENT | 3 | A | 18,16 | Nursing assessments, medication and handover |
| 21 | FR-ICU | INTENSIVE CARE UNIT MANAGEMENT | 4 | A | 18,20 | Critical observations and escalation |
| 22 | FR-OT | OPERATION THEATRE MANAGEMENT | 4 | A | 18,19,41 | Scheduling, checklist and sterile supplies |
| 23 | FR-MAT | MATERNITY AND NEWBORN MANAGEMENT | 4 | A | 18,20 | Mother/newborn linkage and care |
| 24 | FR-LAB | LABORATORY INFORMATION SYSTEM | 2 | A | 14,15 | Sample lifecycle, verification and critical results |
| 25 | FR-RAD | RADIOLOGY MANAGEMENT | 2 | A | 14,15 | Imaging worklist and approved report |
| 26 | FR-PHM | PHARMACY MANAGEMENT | 2 | B | 16,37 | Batch stock, expiry and dispensing |
| 27 | FR-BBK | BLOOD BANK MANAGEMENT | 4 | A | 18,24 | Compatibility, traceability and blood issue |
| 28 | FR-BIL | BILLING AND INVOICING | 1 | B | 9,11 | Charge contract first; consolidated billing across later phases |
| 29 | FR-PAY | PAYMENTS AND REFUNDS | 1 | B | 28 | Idempotent payment, refunds and reconciliation |
| 30 | FR-INS | INSURANCE AND TPA MANAGEMENT | 4 | B | 28,29 | Claims, authorization and settlement |
| 31 | FR-GOV | GOVERNMENT HEALTHCARE SCHEMES | 4 | B | 30,11 | Configurable eligibility and scheme rules |
| 32 | FR-FIN | FINANCE AND ACCOUNTING | 5 | B | 28–31,36,35 | Balanced journals, periods and reconciliation |
| 33 | FR-HR | HUMAN RESOURCE MANAGEMENT | 1 | B | 9,10 | Employee master and approved IAM lifecycle |
| 34 | FR-ATT | ATTENDANCE AND SHIFT MANAGEMENT | 3 | B | 33 | Shift and attendance validation |
| 35 | FR-PRL | PAYROLL MANAGEMENT | 5 | B | 33,34 | Approved effective-dated payroll rules |
| 36 | FR-PRO | PROCUREMENT MANAGEMENT | 3 | B | 37,9 | Purchase approval and goods receipt |
| 37 | FR-INV | INVENTORY MANAGEMENT | 1 | B | 9 | Stock ledger, batches and concurrent movement |
| 38 | FR-AST | ASSET AND EQUIPMENT MANAGEMENT | 3 | B | 9,37 | Asset maintenance and calibration |
| 39 | FR-HSK | HOUSEKEEPING AND LAUNDRY | 3 | B | 19 | Cleaning completion and bed release |
| 40 | FR-DIE | DIETARY AND KITCHEN MANAGEMENT | 3 | B | 18,20 | Diet orders and meal delivery |
| 41 | FR-CSSD | CENTRAL STERILE SERVICES DEPARTMENT | 3 | B | 37 | Sterilization traceability and issue |
| 42 | FR-AMB | AMBULANCE MANAGEMENT | 4 | A | 17,11 | Dispatch and trip handoff |
| 43 | FR-MOR | MORTUARY MANAGEMENT | 4 | A | 18,11 | Custody and authorized release |
| 44 | FR-POR | PATIENT PORTAL | 5 | B | 11,12,24,25,28,29 | Own authorized records and identity verification |
| 45 | FR-TEL | TELEMEDICINE MANAGEMENT | 5 | A | 14,15,44 | Consent and approved teleconsultation |
| 46 | FR-COM | COMMUNICATION AND NOTIFICATIONS | 1 | B | 10 | Consent-aware notification adapters |
| 47 | FR-RUR | RURAL HEALTHCARE AND ACCESSIBILITY | 1 | A | 11,12,13 | Assisted access and regional language |
| 48 | FR-MRD | MEDICAL RECORDS DEPARTMENT | 5 | A | 15,18 | Controlled disclosure and retention |
| 49 | FR-QLT | QUALITY AND INCIDENT MANAGEMENT | 5 | B | 10,18 | Incident and corrective action workflow |
| 50 | FR-RPT | MANAGEMENT DASHBOARDS AND REPORTS | 5 | B | all domain ledgers | Reconciled KPI definitions; A clinical metrics |
| 51 | FR-WEB | HOSPITAL WEBSITE | 1 | B | 9 | Public content and appointment entry |
| 52 | FR-SYS | ADMINISTRATION, AUDIT AND BACKUP | 0 | A | 10 | Audit, backup and restoration; B admin UI |

## 5. Detailed module backlog and source acceptance

The following 44 work packages preserve the complete source section text (including functional requirements, data fields, screens, rules and acceptance criteria where provided). For each requirement ID create an issue or checklist item with backend, UI, permission, audit, test and evidence links. The source text is not evidence of implementation. Where a source section has no explicit screen or acceptance criterion, derive a proposed one and obtain approval. Each package uses the common definition of done in §8.

### 5.1 — §9 HOSPITAL ADMINISTRATION

**Phase 0 | Accountable: A | Dependencies: —**

Implementation focus: Configurable master data and templates.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-ADM
The hospital administration module shall provide centralized configuration of hospital information and operational master data.
Functional Requirements
FR-ADM-01: Create and maintain hospital profile.
FR-ADM-02: Configure hospital departments and specializations.
FR-ADM-03: Configure hospital working hours and holidays.
FR-ADM-04: Manage wards, rooms and bed categories.
FR-ADM-05: Configure consultation and service charges.
FR-ADM-06: Manage document numbering formats.
FR-ADM-07: Configure hospital logo and branding.
FR-ADM-08: Configure prescription, invoice and report templates.
FR-ADM-09: Activate or deactivate master records.
FR-ADM-10: Configure departmental approval workflows.
Required Data Fields
Hospital name, hospital code, registration number, address, district, state, PIN code, contact number, emergency number, email, website, logo and applicable tax registration details.
Required Screens
Hospital profile, department master, specialization master, service master, tariff master, document templates and general settings.
Acceptance Criteria
Authorized administrators shall be able to configure hospital departments, services and operational settings without requiring source-code changes.

### 5.2 — §10 USER MANAGEMENT AND ACCESS CONTROL

**Phase 0 | Accountable: A | Dependencies: 9**

Implementation focus: Centralized IAM, scoped permissions and portal validation.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-IAM
Functional Requirements
FR-IAM-01: Secure user login and logout.
FR-IAM-02: User account creation and activation.
FR-IAM-03: Account deactivation.
FR-IAM-04: Secure password reset.
FR-IAM-05: Role-based access control.
FR-IAM-06: Department-level access restrictions.
FR-IAM-07: Patient-record-level access restrictions.
FR-IAM-08: Session expiration.
FR-IAM-09: Login attempt protection.
FR-IAM-10: Multi-factor authentication for privileged accounts.
FR-IAM-11: User activity history.
FR-IAM-12: Controlled emergency access with justification and audit.
User Roles
Role | Authorized Functional Area
Hospital Administrator | Hospital settings and authorized administration
Hospital Director | Management and authorized business reports
Doctor | Assigned patient clinical records and treatment
Nurse | Assigned patient nursing records
Receptionist | Patient demographics and appointments
Pharmacist | Prescriptions and medicine dispensing
Laboratory Technician | Laboratory orders and result entry
Laboratory Approver | Result verification and approval
Radiologist | Imaging reports
Billing Executive | Invoices and payment recording
Accountant | Financial transactions and accounts
HR Manager | Employee and payroll information
Inventory Manager | Procurement and stock
Patient | Own authorized records
Auditor | Approved audit and reporting access
IT Administrator | Technical administration without unrestricted clinical access
Permission Types
View, create, edit, approve, reject, cancel, print, export and configure.
Acceptance Criteria
Unauthorized users shall be prevented from accessing restricted information through both application screens and direct API requests.

### 5.3 — §11 PATIENT REGISTRATION AND MANAGEMENT

**Phase 1 | Accountable: A | Dependencies: 9,10**

Implementation focus: UHID, duplicates, consent and temporary identity.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-PAT
Functional Requirements
FR-PAT-01: New patient registration.
FR-PAT-02: Automatic unique hospital identification number generation.
FR-PAT-03: Existing patient search.
FR-PAT-04: Duplicate patient identification.
FR-PAT-05: Patient demographic updates.
FR-PAT-06: Emergency and temporary patient registration.
FR-PAT-07: Patient identification card generation.
FR-PAT-08: Patient photograph upload, where appropriate.
FR-PAT-09: Emergency contact management.
FR-PAT-10: Guardian and dependent management.
FR-PAT-11: Patient referral information.
FR-PAT-12: Patient consent recording.
FR-PAT-13: Authorized patient record merging.
FR-PAT-14: Patient visit history.
FR-PAT-15: Insurance and scheme eligibility information.
FR-PAT-16: Optional ABHA identification, subject to applicable requirements.
Patient Registration Fields
Field | Requirement
UHID | Automatically generated and unique
Patient Name | Mandatory, except temporary emergency identification
Date of Birth | Required where known
Approximate Age | Supported where date of birth is unavailable
Sex and Relevant Clinical Demographics | Recorded as appropriate
Blood Group | Optional; verified status recorded
Mobile Number | Optional
Alternate Mobile Number | Optional
Email | Optional
Address | Collected as appropriate
Village | Supported
Taluk or Mandal | Supported
District | Supported
State | Supported
PIN Code | Supported
Preferred Language | Configurable
Guardian Name | Required where applicable
Emergency Contact | Where available
Referral Source | Optional
Insurance Information | Where applicable
ABHA Number | Optional and consent-based
Registration Date | Automatically recorded
Required Screens
Patient registration, patient directory, patient profile, visit history, duplicate review, patient card and consent management.
Acceptance Criteria
A patient without a mobile number, email address or smartphone shall be successfully registered and assigned a unique UHID.

### 5.4 — §12 APPOINTMENT MANAGEMENT

**Phase 1 | Accountable: A | Dependencies: 11,9**

Implementation focus: Availability and booking concurrency.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-APT
Functional Requirements
Doctor schedule management.
Department-wise appointment booking.
Walk-in appointment creation.
Online appointment requests.
Appointment rescheduling.
Appointment cancellation.
Follow-up appointment creation.
Doctor availability checking.
Holiday and leave restrictions.
Appointment confirmation notifications.
Waiting list management.
Appointment history.
No-show tracking.
Required Fields
Patient ID, department, doctor, appointment date, time slot, visit type, consultation fee, booking source, status and remarks.
Appointment Statuses
Requested, confirmed, checked-in, waiting, in consultation, completed, cancelled and no-show.
Acceptance Criteria
The system shall prevent unauthorized overbooking and shall update doctor availability when appointments are cancelled or rescheduled.

### 5.5 — §13 QUEUE AND TOKEN MANAGEMENT

**Phase 1 | Accountable: A | Dependencies: 12,11**

Implementation focus: Token transitions and privacy-safe live display.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-QUE
Functional Requirements
Automatic token generation.
Department-wise and doctor-wise queues.
Patient check-in.
Current token display.
Waiting patient list.
Token calling.
Token recall.
Authorized priority adjustments.
Queue transfer.
Consultation completion.
Regional language token announcements.
Public display screen.
Public displays shall avoid exposing patient diagnoses or unnecessary personal information.
Acceptance Criteria
Reception and clinical staff shall be able to manage a complete consultation queue, with token status synchronized across authorized screens.

### 5.6 — §14 OUTPATIENT DEPARTMENT MANAGEMENT

**Phase 2 | Accountable: A | Dependencies: 11–13**

Implementation focus: Encounter lifecycle and clinical documentation.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-OPD
Functional Requirements
Doctor consultation dashboard.
Patient visit history.
Chief complaint recording.
Medical history.
Allergy information.
Vital signs.
Clinical examination findings.
Provisional and final diagnosis.
Clinical notes.
Investigation ordering.
Digital prescription.
Procedure recording.
Referral to another specialist.
Admission recommendation.
Follow-up instructions.
Medical certificate generation.
Consultation summary printing.
Required Clinical Fields
Patient ID, encounter ID, doctor, department, consultation date, symptoms, history, examination findings, diagnosis, treatment plan, prescribed medicines, investigation orders and follow-up instructions.
Acceptance Criteria
An authorized doctor shall be able to complete a consultation, issue a prescription, request investigations and generate a consultation summary linked to the correct patient.

### 5.7 — §15 ELECTRONIC MEDICAL RECORDS

**Phase 2 | Accountable: A | Dependencies: 11,14**

Implementation focus: Longitudinal record, amendments and allergies.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-EMR
Functional Requirements
Longitudinal patient medical history.
Encounter-wise clinical records.
Diagnosis history.
Allergy and adverse reaction records.
Previous medication history.
Surgical history.
Family and social history where relevant.
Laboratory and radiology report history.
Admission and discharge history.
Clinical document uploads.
Authorized clinical record amendments.
Record version history.
Patient record access history.
Authorized medical record export.
Clinical terminology and diagnosis coding shall support hospital-approved standards, including applicable ICD and other clinical terminology systems where required.
Acceptance Criteria
Authorized clinical users shall be able to view a patient's historical records, and finalized records shall retain traceable amendment history.

### 5.8 — §16 PRESCRIPTION MANAGEMENT

**Phase 2 | Accountable: A | Dependencies: 14,15**

Implementation focus: Signed medication orders and pharmacy handoff.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-RX
Functional Requirements
Digital prescription creation.
Medicine master search.
Generic and brand name selection.
Dosage and frequency recording.
Route of administration.
Treatment duration.
Quantity and instructions.
Allergy warning display.
Clinician-approved medication alerts.
Prescription authorization.
Pharmacy order transmission.
Prescription printing.
Prescription amendment and cancellation history.
Required Fields
Medicine name, strength, dosage, route, frequency, duration, quantity, special instructions, prescribing doctor and prescription date.
The system shall not independently prescribe medicines or replace professional clinical judgment.
Acceptance Criteria
Only authorized prescribers shall finalize prescriptions. Pharmacists shall receive the approved prescription with the correct patient and encounter reference.

### 5.9 — §17 EMERGENCY AND CASUALTY MANAGEMENT

**Phase 2 | Accountable: A | Dependencies: 11,15**

Implementation focus: Triage and immediate care without payment gate.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-ER
Functional Requirements
Emergency patient registration.
Temporary patient identification.
Arrival and referral information.
Triage priority recording.
Emergency assessment.
Vital signs and clinical observations.
Emergency medication and investigation orders.
Procedure documentation.
Medico-legal case documentation where applicable.
Emergency bed management.
Admission, referral, transfer or discharge.
Patient identity reconciliation.
Emergency department reports.
Acceptance Criteria
Emergency staff shall be able to initiate a clinical encounter for an unidentified patient without waiting for routine registration or payment completion.

### 5.10 — §18 INPATIENT DEPARTMENT MANAGEMENT

**Phase 3 | Accountable: A | Dependencies: 11,14,17,19**

Implementation focus: Admission, transfer and discharge.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-IPD
Functional Requirements
Admission request creation.
Admission approval.
Admission number generation.
Ward and bed allocation.
Admission consent recording.
Attendant information.
Admitting doctor assignment.
Inpatient diagnosis and treatment plan.
Daily clinical progress notes.
Nursing care documentation.
Medication and investigation orders.
Procedure documentation.
Patient transfer.
Discharge initiation.
Discharge summary.
Discharge medication reconciliation.
Final billing coordination.
Follow-up scheduling.
Admission Statuses
Requested, admitted, transferred, discharge initiated, discharged, cancelled and deceased, where applicable.
Acceptance Criteria
The system shall maintain a complete admission record from bed allocation through clinical discharge and final administrative closure.

### 5.11 — §19 WARD AND BED MANAGEMENT

**Phase 3 | Accountable: A | Dependencies: 9,11**

Implementation focus: Atomic bed allocation and cleaning state.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-BED
Functional Requirements
Ward configuration.
Room configuration.
Bed creation.
Bed category management.
Bed tariff configuration.
Real-time bed availability.
Bed reservation.
Patient allocation.
Bed transfer.
Isolation bed management.
Cleaning status.
Maintenance blocking.
Occupancy reports.
Bed Statuses
Available, reserved, occupied, cleaning, isolation-blocked and maintenance-blocked.
Acceptance Criteria
Concurrent admission requests shall not result in the same bed being assigned to multiple active patients.

### 5.12 — §20 NURSING MANAGEMENT

**Phase 3 | Accountable: A | Dependencies: 18,16**

Implementation focus: Nursing assessments, medication and handover.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-NUR
Functional Requirements
Nursing dashboard.
Assigned patient list.
Initial nursing assessment.
Vital signs recording.
Nursing care plans.
Nursing observations.
Medication administration records.
Intake and output records.
Pain assessment.
Fall-risk assessment.
Patient handover.
Nursing shift notes.
Procedure assistance documentation.
Escalation to treating doctors.
Discharge nursing checklist.
Required Vital Fields
Temperature, pulse, respiratory rate, blood pressure, oxygen saturation, weight and other clinically approved observations.
Acceptance Criteria
Nurses shall be able to record observations and medication administration against the correct patient and admission, including the responsible staff member and recorded time.

### 5.13 — §21 INTENSIVE CARE UNIT MANAGEMENT

**Phase 4 | Accountable: A | Dependencies: 18,20**

Implementation focus: Critical observations and escalation.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-ICU
Functional Requirements
ICU bed management.
Critical care patient dashboard.
Frequent clinical observation recording.
ICU progress notes.
Ventilation and oxygen support documentation.
Medication and infusion documentation.
Intake and output monitoring.
Investigation tracking.
Critical event documentation.
Nursing and doctor handovers.
ICU transfer and discharge.
Acceptance Criteria
Authorized ICU staff shall be able to maintain a chronological record of critical care observations and treatment documentation.
Medical device connectivity and automated alerts shall require separate clinical and technical validation.

### 5.14 — §22 OPERATION THEATRE MANAGEMENT

**Phase 4 | Accountable: A | Dependencies: 18,19,41**

Implementation focus: Scheduling, checklist and sterile supplies.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-OT
Functional Requirements
Surgery scheduling.
Operation theatre availability.
Surgeon and assistant allocation.
Anaesthetist allocation.
Pre-operative assessment.
Surgical consent recording.
Surgical safety checklist.
Procedure and surgery documentation.
Anaesthesia documentation.
Consumable and implant usage.
Post-operative recovery notes.
OT utilization reporting.
Surgery cancellation and rescheduling.
Acceptance Criteria
The system shall prevent conflicting theatre reservations and maintain authorized pre-operative, intra-operative and post-operative records.

### 5.15 — §23 MATERNITY AND NEWBORN MANAGEMENT

**Phase 4 | Accountable: A | Dependencies: 18,20**

Implementation focus: Mother/newborn linkage and care.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-MAT
Where applicable to hospital services, the system shall support:
Antenatal visit records.
Pregnancy history.
Labour and delivery documentation.
Delivery outcome records.
Maternal clinical observations.
Newborn registration.
Mother and newborn record linking.
Birth documentation.
Postnatal care records.
Newborn discharge documentation.
Acceptance Criteria
Newborns shall receive independent patient identifiers while retaining an authorized link to the mother's record.

### 5.16 — §24 LABORATORY INFORMATION SYSTEM

**Phase 2 | Accountable: A | Dependencies: 14,15**

Implementation focus: Sample lifecycle, verification and critical results.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-LAB
Functional Requirements
Laboratory test master.
Test categories and pricing.
Test packages.
Investigation order receipt.
Sample collection.
Barcode and sample label generation.
Sample acceptance and rejection.
Sample tracking.
Result entry.
Reference ranges.
Critical result identification.
Result verification.
Authorized report approval.
Report release.
Corrected report generation.
Laboratory billing integration.
Laboratory turnaround reporting.
Required Fields
Test code, test name, sample type, collection instructions, units, reference range, result, remarks, technician, approver and status.
Laboratory Statuses
Ordered, collected, received, processing, result entered, verified, approved, released, rejected and cancelled.
Acceptance Criteria
A laboratory order shall be traceable from doctor request through sample collection, result approval and final report release. Unapproved results shall not be presented as finalized reports.

### 5.17 — §25 RADIOLOGY MANAGEMENT

**Phase 2 | Option B Assignment: Complete Sprint 3 Scope (Deferred `P2` Preview in Dec 7–8 Demo) | Accountable: A | Dependencies: 14,15**

Implementation focus: Full diagnostic imaging lifecycle, secure multi-attachment JPEG/PNG/PDF storage, approved & versioned reporting with ReportLab PDF output, EMR/Billing/Patient Portal integration, and conditional PACS/DICOM boundary per [07_diagnostic_imaging_and_radiology.md](07_diagnostic_imaging_and_radiology.md) and [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md).

A/B execution: A implements models, private file security pipeline, PDF rendering, APIs, billing event emission, and domain/security tests; B implements Portal 11 (`Radiology`) V4 screens, EMR diagnostic viewer, Patient Portal released imaging views, and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-RAD
Functional Requirements
Radiology service master.
X-ray, ultrasound, CT, MRI and other applicable service configuration.
Imaging investigation orders.
Imaging appointment scheduling.
Patient preparation instructions.
Procedure status tracking.
Radiologist reporting.
Report approval.
Image and document attachments.
Corrected report history.
Radiology billing integration.
Diagnostic report printing.
DICOM and PACS integration shall be supported where compatible imaging infrastructure and approved interfaces are available.
Acceptance Criteria
Authorized radiology staff shall receive investigation orders, record procedure completion and release approved reports against the correct patient encounter.

### 5.18 — §26 PHARMACY MANAGEMENT

**Phase 2 | Accountable: B | Dependencies: 16,37**

Implementation focus: Batch stock, expiry and dispensing.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-PHM
Functional Requirements
Medicine master management.
Generic and brand name management.
Medicine category management.
Supplier records.
Batch number tracking.
Manufacturing and expiry dates.
Purchase and selling price management.
Medicine stock receipt.
Prescription-based dispensing.
Partial dispensing.
Inpatient medicine issue.
Medicine returns.
Stock adjustment with approval.
Low-stock alerts.
Near-expiry alerts.
Expired stock segregation.
Medicine recall and quarantine.
Pharmacy billing.
Stock valuation.
Pharmacy sales reports.
Medicine Master Fields
Medicine code, generic name, brand name, strength, dosage form, manufacturer, category, unit, batch number, expiry date, purchase price, selling price, applicable tax and stock quantity.
Acceptance Criteria
The system shall prevent dispensing of expired, recalled or quarantined stock and shall maintain batch-level traceability for medicine movements.

### 5.19 — §27 BLOOD BANK MANAGEMENT

**Phase 4 | Accountable: A | Dependencies: 18,24**

Implementation focus: Compatibility, traceability and blood issue.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-BBK
Subject to the hospital's licensed blood bank or blood storage operations, the system shall support:
Donor registration.
Donation records.
Blood group records.
Screening and testing records.
Blood component inventory.
Blood unit identification.
Storage and expiry tracking.
Blood request management.
Cross-match documentation.
Authorized blood issue.
Blood return and disposal.
Transfusion documentation.
Blood inventory reporting.
Acceptance Criteria
Blood units shall remain traceable from receipt or collection through authorized issue, transfusion, return or disposal.
Clinical compatibility decisions shall be made by authorized professionals under approved blood bank procedures.

### 5.20 — §28 BILLING AND INVOICING

**Phase 1 | Accountable: B | Dependencies: 9,11**

Implementation focus: Charge contract first; consolidated billing across later phases.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-BIL
Functional Requirements
OPD billing.
IPD billing.
Laboratory billing.
Radiology billing.
Pharmacy billing.
Procedure and surgery billing.
Room and bed charges.
Nursing and service charges.
Package billing.
Emergency billing.
Consolidated patient invoices.
Advance payment adjustment.
Discounts and concessions.
Applicable tax calculations.
Invoice cancellation.
Credit and debit adjustments.
Invoice printing.
Outstanding balance tracking.
Required Invoice Fields
Invoice number, patient ID, encounter or admission ID, billing date, service items, quantity, unit price, gross amount, discounts, applicable taxes, net amount, paid amount, payer allocation and outstanding balance.
Billing Calculation
Gross Amount = Sum of Item Quantity × Applicable Unit Price.
Net Invoice Amount = Gross Amount − Approved Discounts + Applicable Taxes and Charges.
Outstanding Balance = Net Invoice Amount − Valid Payment and Credit Allocations.
Acceptance Criteria
The system shall generate accurate itemized invoices and shall prevent duplicate billing for the same service event.

### 5.21 — §29 PAYMENTS AND REFUNDS

**Phase 1 | Accountable: B | Dependencies: 28**

Implementation focus: Idempotent payment, refunds and reconciliation.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-PAY
Supported Payment Methods
Cash, UPI, card, bank transfer, cheque, insurance settlement and approved credit arrangements.
Functional Requirements
Full and partial payment recording.
Multiple payment methods against an invoice.
Advance payment management.
Payment receipt generation.
Payment reference recording.
Outstanding balance management.
Refund requests.
Refund approvals.
Payment reversal.
Cash counter opening and closing.
Daily collection reconciliation.
Payment gateway integration where approved.
Acceptance Criteria
All payments and refunds shall be traceable to their originating transactions. Repeated payment callbacks or duplicate requests shall not create duplicate financial entries.

### 5.22 — §30 INSURANCE AND TPA MANAGEMENT

**Phase 4 | Accountable: B | Dependencies: 28,29**

Implementation focus: Claims, authorization and settlement.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-INS
Functional Requirements
Insurance company master.
Third-party administrator master.
Patient policy information.
Policy validity recording.
Insurance eligibility documentation.
Pre-authorization request tracking.
Cashless treatment documentation.
Approved amount tracking.
Claim document management.
Claim submission tracking.
Claim rejection and resubmission.
Settlement reconciliation.
Patient co-payment management.
Outstanding insurance receivables.
Claim Statuses
Draft, submitted, under review, approved, partially approved, rejected, settled and closed.
Acceptance Criteria
The system shall maintain complete insurance claim history and reconcile insurer settlements against the relevant patient invoices.

### 5.23 — §31 GOVERNMENT HEALTHCARE SCHEMES

**Phase 4 | Accountable: B | Dependencies: 30,11**

Implementation focus: Configurable eligibility and scheme rules.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-GOV
The system shall support applicable government-sponsored healthcare schemes, subject to hospital empanelment and approved interfaces.
Functional Requirements
Scheme master configuration.
Beneficiary identification.
Eligibility documentation.
Package and treatment information.
Authorization tracking.
Scheme-related claim documentation.
Claim status recording.
Settlement tracking.
Patient contribution recording where applicable.
Scheme utilization reports.
Examples may include Ayushman Bharat PM-JAY and applicable state healthcare schemes.
Acceptance Criteria
Authorized staff shall be able to record scheme beneficiary information and track scheme-related financial transactions without representing unverified eligibility as approved coverage.

### 5.24 — §32 FINANCE AND ACCOUNTING

**Phase 5 | Accountable: B | Dependencies: 28–31,36,35**

Implementation focus: Balanced journals, periods and reconciliation.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-FIN
Functional Requirements
Chart of accounts.
General ledger.
Journal entries.
Receipt vouchers.
Payment vouchers.
Contra entries.
Accounts receivable.
Accounts payable.
Supplier invoice management.
Expense management.
Petty cash.
Bank reconciliation.
Cost center management.
Department-wise revenue and expenditure.
Trial balance.
Profit and loss statement.
Balance sheet.
Cash flow reporting.
Financial period closing.
Financial adjustment approvals.
Applicable tax reporting.
Acceptance Criteria
Posted accounting entries shall balance, and financial reports shall reconcile with underlying approved transactions. Accounting rules shall be validated by the hospital's authorized finance representatives.

### 5.25 — §33 HUMAN RESOURCE MANAGEMENT

**Phase 1 | Accountable: B | Dependencies: 9,10**

Implementation focus: Employee master and approved IAM lifecycle.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-HR
Functional Requirements
Employee registration.
Employee profile management.
Department and designation allocation.
Employment type.
Employee document management.
Recruitment records.
Employee onboarding.
Qualification and credential records.
Professional registration expiry tracking.
Leave management.
Employee transfer.
Employee separation.
Training records.
Employee performance records.
Required Fields
Employee ID, name, contact information, address, department, designation, joining date, employment type, qualifications, professional registration details, emergency contact and employment status.
Acceptance Criteria
Authorized HR personnel shall be able to maintain employee records and restrict confidential employee information from unauthorized users.

### 5.26 — §34 ATTENDANCE AND SHIFT MANAGEMENT

**Phase 3 | Accountable: B | Dependencies: 33**

Implementation focus: Shift and attendance validation.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-ATT
Functional Requirements
Employee check-in and check-out.
Attendance records.
Shift configuration.
Shift allocation.
Doctor duty roster.
Nursing duty roster.
Holiday calendar.
Leave requests.
Leave approval.
Overtime records.
Attendance correction approvals.
Monthly attendance reporting.
Biometric integration where approved.
Acceptance Criteria
Attendance and leave records shall be available for authorized payroll processing, with traceable corrections and approvals.

### 5.27 — §35 PAYROLL MANAGEMENT

**Phase 5 | Accountable: B | Dependencies: 33,34**

Implementation focus: Approved effective-dated payroll rules.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-PRL
Functional Requirements
Salary structure configuration.
Basic salary and allowances.
Attendance-linked payroll.
Overtime calculation.
Incentives and deductions.
Leave-related adjustments.
Applicable statutory deductions.
Salary advances.
Payroll approval.
Payslip generation.
Salary payment records.
Payroll registers.
Payroll accounting integration.
Applicable PF, ESI, professional tax, TDS and other statutory requirements shall be configured and validated based on the hospital's legal obligations.
Acceptance Criteria
Authorized HR and finance personnel shall be able to generate, verify and approve payroll calculations before salary processing.

### 5.28 — §36 PROCUREMENT MANAGEMENT

**Phase 3 | Accountable: B | Dependencies: 37,9**

Implementation focus: Purchase approval and goods receipt.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-PRO
Functional Requirements
Supplier master.
Purchase requisitions.
Departmental purchase requests.
Approval workflows.
Supplier quotations.
Quotation comparison.
Purchase order generation.
Purchase order approval.
Goods receipt notes.
Received quantity verification.
Quality inspection.
Purchase returns.
Supplier invoice matching.
Procurement reports.
Acceptance Criteria
Approved purchase orders shall be traceable to received goods, inventory transactions and supplier invoices.

### 5.29 — §37 INVENTORY MANAGEMENT

**Phase 1 | Accountable: B | Dependencies: 9**

Implementation focus: Stock ledger, batches and concurrent movement.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-INV
Functional Requirements
Item master.
Item categories.
Units of measurement.
Store and stock location management.
Opening stock.
Stock receipts.
Departmental stock requests.
Stock issues.
Stock transfers.
Stock returns.
Batch and expiry tracking.
Minimum and maximum stock levels.
Reorder alerts.
Physical stock verification.
Stock adjustment approvals.
Damaged and expired stock disposal.
Stock movement reports.
Stock valuation.
Acceptance Criteria
Inventory balances shall reconcile with stock movements, and unauthorized stock adjustments shall be prevented.

### 5.30 — §38 ASSET AND EQUIPMENT MANAGEMENT

**Phase 3 | Accountable: B | Dependencies: 9,37**

Implementation focus: Asset maintenance and calibration.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-AST
Functional Requirements
Hospital asset registration.
Biomedical equipment records.
Asset identification numbers.
Asset location tracking.
Department allocation.
Purchase and warranty details.
Annual maintenance contract records.
Preventive maintenance scheduling.
Calibration records.
Equipment breakdown reporting.
Repair and service history.
Equipment downtime.
Asset disposal.
Depreciation records where applicable.
Acceptance Criteria
Authorized staff shall be able to identify equipment location, maintenance status, calibration history and service requirements.

### 5.31 — §39 HOUSEKEEPING AND LAUNDRY

**Phase 3 | Accountable: B | Dependencies: 19**

Implementation focus: Cleaning completion and bed release.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-HSK
Functional Requirements
Housekeeping staff assignment.
Ward and room cleaning requests.
Bed cleaning status.
Cleaning task completion.
Cleaning checklist management.
Linen inventory.
Laundry collection.
Laundry processing.
Clean linen distribution.
Damaged linen records.
Housekeeping reports.
Acceptance Criteria
A discharged bed shall remain unavailable for routine allocation until the approved cleaning workflow is completed.

### 5.32 — §40 DIETARY AND KITCHEN MANAGEMENT

**Phase 3 | Accountable: B | Dependencies: 18,20**

Implementation focus: Diet orders and meal delivery.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-DIE
Functional Requirements
Patient diet orders.
Diet category master.
Allergy and dietary restriction information.
Meal planning.
Patient meal schedules.
Kitchen order management.
Meal preparation tracking.
Meal distribution.
Dietary inventory.
Meal service reporting.
Acceptance Criteria
Kitchen staff shall receive the approved diet order for the correct patient, including authorized dietary restrictions and relevant allergy information.

### 5.33 — §41 CENTRAL STERILE SERVICES DEPARTMENT

**Phase 3 | Accountable: B | Dependencies: 37**

Implementation focus: Sterilization traceability and issue.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-CSSD
Functional Requirements
Instrument master.
Instrument collection.
Cleaning and decontamination records.
Sterilization batch management.
Sterilization process documentation.
Authorized batch release.
Instrument packaging.
Sterile stock management.
Instrument issue and return.
OT and departmental instrument requests.
Recall and traceability records.
Acceptance Criteria
Instrument sets shall be traceable to their sterilization batch and authorized release status.

### 5.34 — §42 AMBULANCE MANAGEMENT

**Phase 4 | Accountable: A | Dependencies: 17,11**

Implementation focus: Dispatch and trip handoff.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-AMB
Functional Requirements
Ambulance registration.
Vehicle information.
Driver and attendant assignment.
Ambulance availability.
Emergency transport requests.
Pickup and destination details.
Patient transport records.
Trip status.
Fuel and maintenance records.
Ambulance service charges.
Ambulance utilization reports.
Acceptance Criteria
Authorized staff shall be able to assign available ambulances and maintain a complete transport record.

### 5.35 — §43 MORTUARY MANAGEMENT

**Phase 4 | Accountable: A | Dependencies: 18,11**

Implementation focus: Custody and authorized release.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-MOR
Where applicable, the system shall support:
Deceased patient identification.
Authorized death documentation.
Mortuary admission.
Storage location allocation.
Personal belongings records.
Medico-legal references.
Authorized body release.
Recipient verification.
Mortuary register.
Applicable service charges.
Acceptance Criteria
All mortuary admissions and releases shall require authorized documentation and traceable identity verification.

### 5.36 — §44 PATIENT PORTAL

**Phase 5 | Accountable: B | Dependencies: 11,12,24,25,28,29**

Implementation focus: Own authorized records and identity verification.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-POR
Functional Requirements
Secure patient account access.
Patient profile viewing.
Appointment booking requests.
Appointment history.
Released prescription viewing.
Released laboratory report viewing.
Released radiology report viewing.
Invoice and receipt viewing.
Online payment where approved.
Discharge summary access.
Follow-up reminders.
Patient feedback.
Authorized dependent access.
Acceptance Criteria
Patients shall only be able to access their own records or records for which they have verified and authorized representative access.

### 5.37 — §45 TELEMEDICINE MANAGEMENT

**Phase 5 | Accountable: A | Dependencies: 14,15,44**

Implementation focus: Consent and approved teleconsultation.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-TEL
Functional Requirements
Teleconsultation appointment booking.
Doctor availability.
Patient consent recording.
Secure consultation session access.
Clinical consultation documentation.
Applicable prescription generation.
Consultation billing.
Follow-up scheduling.
Teleconsultation history.
Acceptance Criteria
Teleconsultations shall be conducted by authorized medical practitioners in accordance with applicable telemedicine requirements.

### 5.38 — §46 COMMUNICATION AND NOTIFICATIONS

**Phase 1 | Accountable: B | Dependencies: 10**

Implementation focus: Consent-aware notification adapters.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-COM
Functional Requirements
Appointment confirmations.
Appointment reminders.
Consultation token notifications.
Report availability notifications.
Payment confirmations.
Follow-up reminders.
Hospital announcements.
Staff notifications.
Low-stock alerts.
Equipment maintenance alerts.
Notification templates.
Regional language templates.
Notification delivery status.
Communication Channels
SMS, email, WhatsApp through approved business interfaces and in-application notifications.
Acceptance Criteria
Notifications shall be sent only through approved channels and shall not expose unnecessary confidential clinical information.

### 5.39 — §47 RURAL HEALTHCARE AND ACCESSIBILITY

**Phase 1 | Accountable: A | Dependencies: 11,12,13**

Implementation focus: Assisted access and regional language.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-RUR
The application shall accommodate patients from villages, towns and cities without requiring advanced digital literacy.
Functional Requirements
Assisted patient registration.
Registration without email or smartphone.
Support for shared family contact numbers.
Independent patient identifiers for family members.
Village, taluk, district and state address fields.
Preferred language selection.
Regional language patient instructions.
Printable patient cards.
Printable prescriptions and reports.
Cash and digital payment support.
Regional language token announcements.
Health camp registration.
Village-wise patient reporting.
Referral tracking.
Patient concession management.
Government scheme information.
Assisted telemedicine where approved.
Follow-up communication through approved channels.
Low-bandwidth application design.
Hospital-approved downtime procedures.
Acceptance Criteria
A rural patient without a smartphone or email address shall be able to complete registration, consultation, investigations, pharmacy, billing and follow-up through assisted hospital workflows.

### 5.40 — §48 MEDICAL RECORDS DEPARTMENT

**Phase 5 | Accountable: A | Dependencies: 15,18**

Implementation focus: Controlled disclosure and retention.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-MRD
Functional Requirements
Central medical record indexing.
Encounter and admission record search.
Clinical document classification.
Scanned document uploads.
Medical record requests.
Authorized record release.
Record completeness checks.
Discharge record tracking.
Record amendment history.
Record retention management.
Record access audit.
Authorized record exports.
Acceptance Criteria
Authorized medical records staff shall be able to retrieve and release approved patient records while preserving confidentiality and traceability.

### 5.41 — §49 QUALITY AND INCIDENT MANAGEMENT

**Phase 5 | Accountable: B | Dependencies: 10,18**

Implementation focus: Incident and corrective action workflow.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-QLT
Functional Requirements
Patient feedback.
Complaint registration.
Grievance assignment.
Incident reporting.
Medication incident documentation.
Patient safety incident documentation.
Infection control records.
Incident severity classification.
Investigation and review.
Corrective and preventive actions.
Quality audit checklists.
Resolution tracking.
Quality indicator reports.
Acceptance Criteria
Reported incidents and grievances shall be traceable from registration through investigation, corrective action and authorized closure.

### 5.42 — §50 MANAGEMENT DASHBOARDS AND REPORTS

**Phase 5 | Accountable: B | Dependencies: all domain ledgers**

Implementation focus: Reconciled KPI definitions; A clinical metrics.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-RPT
Executive Dashboard
The management dashboard shall provide authorized access to:
Total registered patients.
Daily patient visits.
OPD and IPD volumes.
Appointment status.
Bed occupancy.
Emergency patient volumes.
Laboratory investigation volumes.
Pharmacy sales.
Daily collections.
Revenue and expenses.
Outstanding receivables.
Insurance claims.
Employee attendance.
Inventory alerts.
Equipment maintenance alerts.
Patient feedback indicators.
Required Reports
Department | Reports
Reception | Patient registration, appointments and queue reports
OPD | Doctor-wise visits, department-wise visits and consultation reports
IPD | Admission, discharge, transfer and occupancy reports
Nursing | Nursing observations and medication administration records
Emergency | Emergency encounters and disposition reports
OT | Surgery schedules and theatre utilization
Laboratory | Test volumes, pending investigations and turnaround reports
Radiology | Investigation and reporting status
Pharmacy | Sales, stock, expiry and medicine movement
Billing | Invoice, discount, payment and refund reports
Finance | Ledger, trial balance, profit and loss, receivables and payables
Insurance | Claim status and settlement reports
HR | Employee, attendance, leave and payroll reports
Inventory | Purchase, stock movement and valuation reports
Assets | Maintenance, calibration and equipment status
Quality | Incident, grievance and corrective action reports
Management | Consolidated operational and financial reports
Reporting Features
Date range filters, department filters, doctor filters, status filters, search, sorting, pagination, PDF export, Excel export and printing.
Acceptance Criteria
Management reports shall reconcile with underlying operational and financial records and shall respect user access permissions.

### 5.43 — §51 HOSPITAL WEBSITE

**Phase 1 | Accountable: B | Dependencies: 9**

Implementation focus: Public content and appointment entry.

A/B execution: B implements the vertical slice and tests; A reviews schema, authorization, transactions and integration contracts.

**Source requirements and acceptance baseline**

Module Reference: FR-WEB
Functional Requirements
Hospital home page.
About the hospital.
Departments and specializations.
Doctor profiles.
Available services.
Appointment request form.
Hospital contact information.
Emergency contact information.
Health packages.
Hospital announcements.
Frequently asked questions.
Privacy policy.
Terms of use.
Authorized content management.
Acceptance Criteria
Authorized hospital staff shall be able to update public website content without accessing confidential clinical records.

### 5.44 — §52 ADMINISTRATION, AUDIT AND BACKUP

**Phase 0 | Accountable: A | Dependencies: 10**

Implementation focus: Audit, backup and restoration; B admin UI.

A/B execution: A implements models, services, API and domain tests; B implements screens and integration tests.

**Source requirements and acceptance baseline**

Module Reference: FR-SYS
Functional Requirements
System configuration.
User activity monitoring.
Login history.
Clinical record access audit.
Financial transaction audit.
Permission change audit.
Data export audit.
System error logging.
Automated database backups.
File storage backups.
Backup verification.
Controlled data restoration.
System health monitoring.
Authorized configuration history.
Audit Record Fields
User ID, role, action, affected record reference, timestamp, outcome, reason where required and relevant source information.
Acceptance Criteria
Authorized administrators shall be able to demonstrate successful backup restoration and retrieve audit records for important clinical, financial and administrative activities.

PART C – SOFTWARE REQUIREMENTS SPECIFICATION

## 6. Departmental dependency contracts

| Producer → consumer | Contract and guard |
|---|---|
| Reception → OPD / emergency | UHID and encounter reference; temporary identity merge retains aliases; no phone/email prerequisite |
| OPD / IPD / ER → lab, radiology | Authorized order, patient/encounter reference, priority; verified results only; critical result acknowledgement |
| Doctor → pharmacy / nursing | Signed prescription/order, dose and status; dispensing and administration distinct; no expired/negative stock |
| ER → IPD → nursing / ICU / OT | Admission/transfer request; atomic bed allocation; scoped handover and clinical authorization |
| IPD → housekeeping → bed management | Discharge triggers cleaning; availability only after approved cleaning completion |
| OT → CSSD / inventory / blood bank | Sterile batch and issue references; approved compatibility and stock controls |
| Clinical / pharmacy → billing → payment / insurance → finance | Charge event with unique source key; idempotent processing, adjustments not destructive edits, balanced posting |
| Procurement → inventory → pharmacy / facilities | Approved receipt creates stock movement; no direct mutation of another module's ledger |
| HR → IAM / payroll | Approved employee lifecycle and effective dates; account activation/revocation audited; salary data restricted |
| Clinical / billing → patient portal | Only released records for verified patient or approved proxy; no internal notes by default |
| Domains → reporting / quality / audit | Authorized read models, reconciled metrics, scoped export and traceable events |

Contract protocol: producer owns writes; consumer uses documented service/API or durable event. Use atomic transaction and outbox for cross-domain asynchronous effects; publish after commit, deduplicate by event ID and source key, retry safely and surface failures. Events include version, correlation ID, actor, authorized scope, timestamp and minimal payload. WebSockets are scoped invalidation/notification channels, not authoritative data; reconnect via REST, revoke subscriptions when permissions change. No PHI on public token displays. Never block emergency care on billing. Contract changes require both developers' review and compatibility tests.

## 7. Cross-cutting requirements and source traceability

The following source sections are retained to prevent non-module requirements being lost. A owns architecture, security, DB, infrastructure and clinical safety evidence; B owns UI, accessibility, documentation and enterprise acceptance evidence. Both own integration, tests, UAT and release readiness. Create individual tracked tasks for every numbered BR/NFR/SEC/TC/DEL and every unnumbered source requirement. Proposed targets require hospital validation.

### Source §1 — EXECUTIVE SUMMARY

Technext proposes the design, development and implementation of NextCare, an integrated Hospital Management and Enterprise Resource Planning System for Lakshmi Kishore Super Speciality Hospital.
The proposed solution shall provide a centralized digital platform to manage the hospital's clinical, administrative, financial and operational activities.
The application shall connect all authorized hospital departments and stakeholders through a unified information system, enabling efficient patient management, improved departmental coordination, accurate financial transactions, resource management and management-level decision-making.
The system shall accommodate patients from urban, semi-urban and rural communities and shall be designed to ensure ease of use, accessibility, reliability, security and operational continuity.
The proposed solution shall support the complete patient lifecycle, beginning with patient registration and continuing through appointments, consultations, diagnostics, treatment, pharmacy, admission, nursing care, billing, discharge and follow-up services.

### Source §2 — PROJECT BACKGROUND

Hospital operations involve multiple departments that require continuous coordination and accurate exchange of information.
The proposed healthcare ERP shall enable the hospital to manage these activities through a centralized application rather than relying on disconnected departmental records.
The solution shall address the following business needs:
Centralized patient information.
Digital clinical documentation.
Coordinated outpatient and inpatient operations.
Accurate billing and payment management.
Effective pharmacy and inventory management.
Improved laboratory and diagnostic workflows.
Employee and resource management.
Financial transparency and accountability.
Reduced dependency on repetitive manual data entry.
Secure access to hospital information.
Improved patient experience.
Management-level operational visibility.
Existing hospital processes, departmental policies and applicable statutory requirements shall be confirmed during client requirements validation.

### Source §3 — BUSINESS OBJECTIVES

Requirement ID | Business Objective
BR-001 | Digitize hospital clinical and administrative operations.
BR-002 | Maintain a centralized and longitudinal patient record.
BR-003 | Improve coordination between hospital departments.
BR-004 | Reduce duplicate patient registrations and data entry.
BR-005 | Improve appointment and patient queue management.
BR-006 | Enable accurate billing and financial reconciliation.
BR-007 | Improve medicine and medical consumable inventory control.
BR-008 | Provide real-time visibility of bed availability.
BR-009 | Improve employee and departmental resource management.
BR-010 | Enable management reporting and operational analytics.
BR-011 | Protect confidential patient and hospital information.
BR-012 | Improve healthcare accessibility for rural and urban patients.
BR-013 | Support applicable healthcare and financial compliance requirements.
BR-014 | Establish traceability and accountability for important system activities.
BR-015 | Ensure reliable hospital operations and recovery from system interruptions.

### Source §4 — PROJECT SCOPE

4.1 Implementation Scope
The proposed application shall support the operations of Lakshmi Kishore Super Speciality Hospital as a single-hospital implementation.
Parameter | Proposed Requirement
Hospital | Lakshmi Kishore Super Speciality Hospital
Implementation | Single Hospital
Hospital Category | Super Speciality Hospital
Bed Capacity | Configurable based on approved hospital details
Departments | Configurable
Application | Responsive Web Application
Patient Access | Web-based Patient Portal
Database | Centralized Database
Language | English and approved regional languages
Currency | Indian Rupee (INR)
Time Zone | Indian Standard Time
Deployment | Cloud or hospital-hosted infrastructure, subject to approval
4.2 In-Scope Functional Areas
The proposed solution includes:
Hospital administration.
Patient registration and management.
Appointment and queue management.
Outpatient and inpatient management.
Emergency and critical care.
Electronic medical records.
Nursing and clinical documentation.
Operation theatre management.
Laboratory and radiology.
Pharmacy and blood bank management.
Hospital billing and financial management.
Insurance and government healthcare schemes.
Human resources and payroll.
Procurement and inventory.
Asset and facility management.
Patient engagement and communication.
Rural healthcare accessibility.
Management dashboards and reporting.
Security, audit and system administration.
Specialized departments shall be enabled based on the actual services operated by the hospital.
4.3 Scope Boundaries
The following shall require separate confirmation or additional technical assessment:
Native Android and iOS applications.
Multi-hospital commercial platform management.
Medical equipment integrations requiring proprietary interfaces.
External insurance and government portal integrations.
Biometric device integrations.
Automated medical diagnosis or autonomous clinical decision-making.
Advanced artificial intelligence functionality.
Integration with external accounting systems.
Advanced offline synchronization between multiple servers.
Historical data migration beyond agreed data sources.
The inclusion of these capabilities shall be subject to hospital approval, technical feasibility and applicable third-party permissions.

### Source §5 — PROJECT STAKEHOLDERS

Stakeholder | Responsibility
Hospital Management | Business decisions and requirements approval
Hospital Administrator | Hospital configuration and operational administration
Medical Superintendent | Clinical workflow approval
Doctors and Consultants | Clinical consultations and treatment documentation
Nursing Superintendent | Nursing process validation
Nurses | Patient care and nursing documentation
Reception Staff | Patient registration and appointments
Laboratory Staff | Diagnostic sample and result management
Radiology Staff | Imaging orders and reports
Pharmacists | Medicine dispensing and pharmacy operations
Finance Department | Billing, accounts and financial reconciliation
HR Department | Employee and payroll management
Inventory Department | Procurement and stock management
Quality Department | Incident reporting and quality monitoring
Hospital IT Administrator | Infrastructure and authorized system administration
Patients | Healthcare services and authorized portal access
Technext | Solution design, development, testing and implementation

### Source §6 — BUSINESS REQUIREMENTS

6.1 Centralized Hospital Operations
The application shall provide a unified platform through which authorized departments can access relevant information without unnecessary duplication of records.
6.2 Patient-Centric Operations
Every registered patient shall receive a unique hospital identification number. All encounters, admissions, prescriptions, investigations, invoices and authorized records shall be associated with the respective patient.
6.3 Departmental Coordination
Clinical orders, pharmacy requests, laboratory investigations, billing entries and other interdepartmental activities shall be transferred electronically between authorized departments.
6.4 Financial Accountability
All financial transactions shall be recorded with appropriate references, user attribution, payment details, approval information and audit history.
6.5 Operational Visibility
Hospital management shall have access to authorized dashboards and reports covering patient volumes, bed occupancy, departmental activities, revenue, expenses, stock levels and employee information.
6.6 Patient Accessibility
Patients shall not be denied registration solely because they do not possess a smartphone, email address, mobile number or digital payment facility.
6.7 Configurable Operations
Hospital departments, wards, beds, service prices, roles, document templates, consultation schedules and applicable operational policies shall be configurable.

### Source §7 — BUSINESS PROCESS WORKFLOWS

7.1 Outpatient Workflow
Patient arrives at the hospital or requests an appointment.
Reception searches for an existing patient record.
New patient registration is completed where necessary.
Appointment or walk-in consultation is created.
Consultation charges are recorded according to hospital policy.
A consultation token is generated.
Patient is directed to the relevant department.
Doctor reviews patient history and records consultation findings.
Doctor issues prescriptions or investigation orders where required.
Laboratory or radiology departments process investigations.
Authorized results are made available to the treating doctor.
Pharmacy dispenses prescribed medicines.
Applicable charges and payments are recorded.
Follow-up instructions and appointments are provided.
Encounter is completed.
7.2 Inpatient Workflow
Doctor recommends admission.
Admission request is created.
Patient and attendant information is verified.
Ward and bed availability is checked.
Bed is allocated.
Admission documentation and applicable consent are recorded.
Advance payment or insurance details are recorded where applicable.
Nursing assessment is completed.
Doctors and nurses record treatment and observations.
Investigations, procedures and medicines are ordered.
Departmental services generate authorized charge entries.
Patient transfers are recorded where required.
Treating doctor initiates discharge.
Discharge summary and medication reconciliation are completed.
Final billing and insurance reconciliation are performed.
Discharge instructions are provided.
Bed is released for cleaning and subsequent availability.
Follow-up care is scheduled where required.
7.3 Emergency Workflow
Patient arrives at the emergency department.
Temporary identification is created if identity is unavailable.
Authorized clinical staff perform triage and record priority.
Emergency assessment and treatment are documented.
Required investigations and medicines are ordered.
Patient is admitted, transferred, referred or discharged.
Temporary records are reconciled with verified patient identity.
Emergency charges and documentation are completed.
Emergency clinical assessment and stabilization shall not be blocked by administrative registration or payment requirements.
7.4 Laboratory Workflow
Doctor Order → Sample Collection → Sample Identification → Laboratory Processing → Result Entry → Authorized Approval → Report Release → Doctor Review.
7.5 Pharmacy Workflow
Prescription → Pharmacist Verification → Stock Availability Check → Batch and Expiry Validation → Dispensing → Stock Deduction → Billing → Receipt.
7.6 Procurement Workflow
Purchase Request → Department Approval → Supplier Selection → Purchase Order → Goods Receipt → Quality Verification → Stock Update → Supplier Invoice → Payment.
7.7 Billing Workflow
Service Delivery → Charge Entry → Invoice Generation → Discount or Insurance Adjustment → Payment Recording → Receipt Generation → Financial Reconciliation.

### Source §8 — BUSINESS RULES

Rule ID | Business Rule
BRL-001 | Each patient shall have a unique hospital identification number.
BRL-002 | Duplicate patient records shall be identified and resolved through authorized review.
BRL-003 | Patient mobile number and email shall not be universally mandatory.
BRL-004 | Only authorized clinical professionals shall finalize clinical records.
BRL-005 | Finalized clinical records shall be amended through traceable corrections.
BRL-006 | A bed shall not be allocated to multiple active admissions simultaneously.
BRL-007 | Expired, recalled or quarantined medicines shall not be dispensed.
BRL-008 | Medicine stock shall not become negative through normal dispensing.
BRL-009 | Laboratory results shall require authorized approval before final release.
BRL-010 | Financial discounts shall follow configured approval limits.
BRL-011 | Refunds shall reference the original financial transaction.
BRL-012 | Finalized invoices shall not be silently modified or deleted.
BRL-013 | Emergency treatment shall not be blocked by financial clearance.
BRL-014 | Patient information shall only be accessible to authorized users.
BRL-015 | Important system actions shall generate audit records.
BRL-016 | Financial calculations shall use accurate decimal arithmetic.
BRL-017 | Changes to service prices shall not retrospectively alter finalized invoices.
BRL-018 | Patient discharge shall require authorized clinical documentation.
BRL-019 | Sensitive records shall follow approved retention and disposal policies.
BRL-020 | Clinical decisions shall remain the responsibility of qualified healthcare professionals.

PART B – FUNCTIONAL REQUIREMENTS DOCUMENT

### Source §53 — TECHNICAL ARCHITECTURE

NextCare shall be developed using a modular, centralized application architecture.
Architecture Layers
Presentation Layer
Responsive web interfaces for hospital staff, management, patients and authorized administrators.
Application Layer
Python and Django-based application services responsible for hospital business logic, workflow processing, authorization and validation.
API Layer
REST APIs for communication between frontend applications, backend services and approved external integrations.
Database Layer
PostgreSQL relational database for structured hospital information.
Document Storage Layer
Secure storage for clinical documents, reports, prescriptions, employee documents and approved attachments.
Background Processing Layer
Asynchronous processing for notifications, report generation and approved scheduled tasks.
Security and Monitoring Layer
Authentication, authorization, audit logging, monitoring, backup and incident management.
Architecture Principles
One integrated hospital application.
Centralized patient identity.
Modular business functionality.
Shared authentication and authorization.
Consistent API contracts.
Transactional data integrity.
Configurable operational policies.
Secure document management.
Maintainable and documented source code.

### Source §54 — TECHNOLOGY STACK

Component | Proposed Technology
Backend Language | Python
Backend Framework | Django
API Framework | Django REST Framework
Frontend | React.js
Frontend Language | TypeScript
Frontend Build Tool | Vite
UI Styling | Tailwind CSS
UI Components | shadcn/ui
Database | PostgreSQL
ORM | Django ORM
Authentication | Django Authentication
Authorization | Django Permissions and Custom RBAC
Cache | Redis
Background Processing | Celery
API Documentation | OpenAPI and Swagger
PDF Generation | ReportLab
Excel Export | openpyxl
Charts | Recharts
Backend Testing | pytest and pytest-django
Frontend Testing | Vitest and Playwright
Version Control | Git
Source Code Management | GitHub
Containerization | Docker and Docker Compose
Reverse Proxy | Nginx
Application Server | Gunicorn
Supported and mutually compatible technology versions shall be selected during implementation.

### Source §55 — APPLICATION DESIGN STANDARDS

Proposed Branding
Property | Specification
Application Name | NextCare
Primary Color | Teal – #087F80
Secondary Color | Navy – #102D43
Background | #F8FAFC
Success | #16A34A
Warning | #F59E0B
Error | #DC2626
Font | Inter or equivalent accessible font
Final branding shall incorporate the hospital's approved logo and identity.
User Interface Requirements
Responsive desktop and tablet interfaces.
Mobile browser support.
Consistent navigation.
Department-specific dashboards.
Accessible typography.
Clear form labels.
Searchable data tables.
Keyboard navigation.
Meaningful validation messages.
Loading and error states.
Confirmation for sensitive actions.
Regional language support.
Print-friendly documents.
Consistent date, currency and measurement formats.
Clear patient identity indicators on clinical screens.
Visible allergy and critical information where appropriate.
Main Application Navigation
Dashboard, patients, appointments, queue, doctors, OPD, IPD, emergency, nursing, ICU, operation theatre, laboratory, radiology, pharmacy, billing, insurance, finance, HRMS, procurement, inventory, assets, facilities, reports and settings.
Navigation shall be displayed according to the user's assigned permissions.

### Source §56 — DATABASE REQUIREMENTS

Proposed Core Database Entities
Domain | Principal Entities
Administration | Hospital, Department, Specialization, Service, Tariff
Identity | User, Role, Permission, UserRole, AccessLog
Employees | Employee, Doctor, Qualification, Shift, Attendance, Leave
Patients | Patient, PatientIdentifier, Address, Guardian, Consent
Appointments | Appointment, DoctorSchedule, QueueToken
Clinical | Encounter, Diagnosis, ClinicalNote, Allergy, VitalSign
Prescriptions | Prescription, PrescriptionItem, MedicationAdministration
Emergency | EmergencyEncounter, TriageRecord
Inpatient | Admission, Ward, Room, Bed, BedAllocation, Transfer
Nursing | NursingAssessment, NursingNote, CarePlan
Surgery | SurgerySchedule, Procedure, SurgicalChecklist
Laboratory | LabTest, LabOrder, Sample, LabResult, LabReport
Radiology | ImagingOrder, ImagingReport, Attachment
Pharmacy | Medicine, MedicineBatch, DispensingRecord, StockTransaction
Blood Bank | BloodUnit, BloodRequest, CompatibilityRecord, BloodIssue
Billing | Invoice, InvoiceItem, Discount, CreditNote
Payments | Payment, PaymentAllocation, Refund, CashCounter
Insurance | Insurer, Policy, Claim, Authorization, Settlement
Finance | Account, Journal, JournalLine, Expense, FinancialPeriod
Payroll | SalaryStructure, Payroll, PayrollItem, Payslip
Procurement | Supplier, PurchaseRequest, PurchaseOrder, GoodsReceipt
Inventory | Item, Store, StockBatch, StockMovement
Assets | Asset, MaintenanceRecord, CalibrationRecord
Facilities | CleaningTask, LaundryRecord, DietOrder, SterilizationBatch
Communication | Notification, Template, DeliveryLog
Quality | Incident, Complaint, CorrectiveAction
System | AuditLog, Configuration, BackupRecord
Database Design Requirements
Unique primary keys for all principal records.
Foreign key relationships between related entities.
Database constraints for critical business rules.
Transaction management for billing, stock and bed allocation.
Created and updated timestamps.
User attribution for important changes.
Appropriate indexes for frequently searched fields.
Decimal data types for financial values.
Secure handling of sensitive information.
Controlled record archival and deletion.
Versioned database migrations.
Backup and restoration support.
Key Entity Relationships
One patient may have multiple encounters.
One patient may have multiple admissions.
One encounter may contain multiple diagnoses and prescriptions.
One prescription may contain multiple prescription items.
One encounter may contain multiple investigation orders.
One laboratory order may contain multiple samples and results.
One admission may contain multiple bed allocations over time.
One bed may have only one active patient allocation.
One invoice may contain multiple invoice items.
One payment may be allocated across authorized invoice balances.
One medicine may contain multiple stock batches.
One purchase order may contain multiple purchased items.
One employee may have multiple attendance and payroll records.

### Source §57 — API AND INTEGRATION REQUIREMENTS

Proposed REST API Endpoints
Method | Endpoint | Purpose
POST | /api/v1/auth/login/ | User authentication
POST | /api/v1/auth/logout/ | End session
GET | /api/v1/patients/ | Authorized patient search
POST | /api/v1/patients/ | Register patient
GET | /api/v1/patients/{id}/ | Patient details
POST | /api/v1/appointments/ | Create appointment
POST | /api/v1/queue/tokens/ | Generate token
POST | /api/v1/encounters/ | Create clinical encounter
POST | /api/v1/prescriptions/ | Create prescription
POST | /api/v1/admissions/ | Create admission
GET | /api/v1/beds/availability/ | Bed availability
POST | /api/v1/nursing/observations/ | Record observation
POST | /api/v1/lab/orders/ | Create laboratory order
POST | /api/v1/lab/results/ | Record laboratory result
POST | /api/v1/radiology/orders/ | Create imaging order
POST | /api/v1/pharmacy/dispensations/ | Dispense medicine
POST | /api/v1/invoices/ | Generate invoice
POST | /api/v1/payments/ | Record payment
POST | /api/v1/refunds/ | Request refund
POST | /api/v1/insurance/claims/ | Create claim
POST | /api/v1/procurement/orders/ | Create purchase order
GET | /api/v1/inventory/stock/ | View authorized stock
GET | /api/v1/reports/dashboard/ | Dashboard information
API Standards
Versioned REST APIs.
JSON request and response formats.
Server-side input validation.
Authentication and authorization.
Standard HTTP response codes.
Consistent error responses.
Pagination for large datasets.
Search and filtering.
Rate limiting where appropriate.
Request tracing.
Idempotency for sensitive financial and stock operations.
OpenAPI documentation.
Automated API testing.
External Integration Requirements
Integration | Requirement
Payment Gateway | Subject to approved provider and merchant configuration
SMS | Approved messaging provider
WhatsApp | Approved business messaging interface
Email | Secure authorized email service
ABDM and ABHA | Subject to applicable onboarding and consent requirements
Laboratory Equipment | Subject to supported equipment protocols
PACS and DICOM | Subject to imaging infrastructure
Biometric Devices | Subject to device compatibility
Insurance Systems | Subject to approved insurer interfaces
Accounting Systems | Subject to approved integration scope
Barcode Printers | Subject to supported hardware
Thermal Printers | Subject to supported hardware

### Source §58 — NON-FUNCTIONAL REQUIREMENTS

Requirement ID | Requirement
NFR-001 | The application shall support authorized concurrent users without compromising data integrity.
NFR-002 | Frequently used screens shall be optimized for responsive performance.
NFR-003 | The application shall support low-bandwidth environments.
NFR-004 | The application shall provide consistent validation and error handling.
NFR-005 | The system shall support current approved web browsers.
NFR-006 | Database transactions shall protect critical operations from partial failure.
NFR-007 | The system shall support secure backup and restoration.
NFR-008 | Application modules shall be maintainable and documented.
NFR-009 | The system shall provide monitoring and error reporting.
NFR-010 | Sensitive information shall not be exposed through application logs.
NFR-011 | User interfaces shall support accessible navigation and readable content.
NFR-012 | The system shall support approved regional language content.
NFR-013 | Critical records shall retain traceable change history.
NFR-014 | System configuration shall be separated from source code.
NFR-015 | Production and development environments shall be separated.
Proposed Performance and Recovery Targets
The following targets shall be validated against hospital infrastructure and approved operating volumes.
Parameter | Proposed Target
Routine Screen Response | Within 2 seconds at the agreed 95th-percentile workload
Routine API Response | Within 1 second at the agreed 95th-percentile workload
Availability | 99.9% for the approved production service boundary
Recovery Point Objective | Not more than 1 hour of data loss
Recovery Time Objective | Not more than 4 hours
Accessibility | WCAG 2.2 AA target for applicable interfaces
Concurrent Users | Based on confirmed hospital operating volumes
These are proposed acceptance targets and shall not constitute contractual service guarantees until approved.

### Source §59 — SECURITY AND DATA PRIVACY

Security Requirements
SEC-001: Secure HTTPS communication.
SEC-002: Strong password hashing.
SEC-003: Role-based access control.
SEC-004: Least-privilege permissions.
SEC-005: Multi-factor authentication for privileged users.
SEC-006: Secure session management.
SEC-007: Protection against SQL injection.
SEC-008: Protection against cross-site scripting.
SEC-009: Protection against cross-site request forgery.
SEC-010: Secure API authentication.
SEC-011: Server-side authorization.
SEC-012: Secure document upload and download.
SEC-013: File type and malware validation.
SEC-014: Encryption of sensitive stored information as appropriate.
SEC-015: Audit logging of sensitive operations.
SEC-016: Restricted production database access.
SEC-017: Secure secrets management.
SEC-018: Dependency vulnerability monitoring.
SEC-019: Security incident reporting.
SEC-020: Regular security review and testing.
Patient Privacy Requirements
Collect information necessary for approved healthcare and operational purposes.
Provide applicable privacy notices.
Record consent where legally or operationally required.
Restrict access according to professional responsibility.
Maintain authorized patient record disclosure processes.
Support applicable patient data rights.
Maintain approved data retention policies.
Protect patient records during printing and exporting.
Restrict third-party data sharing.
Maintain traceability of sensitive data access.
Real patient information shall not be used in development or routine testing environments. Synthetic or appropriately approved de-identified information shall be used.

### Source §60 — REGULATORY AND COMPLIANCE REQUIREMENTS

The application shall be designed to support applicable Indian healthcare, privacy, financial and information security requirements.
The following shall be assessed based on the hospital's operations:
Digital Personal Data Protection Act, 2023, and applicable rules and commencement provisions.
Applicable Information Technology Act requirements.
Applicable CERT-In directions.
Applicable electronic health record standards.
Ayushman Bharat Digital Mission requirements where participating.
Applicable National Medical Commission requirements.
Applicable telemedicine practice requirements.
NABH requirements where relevant to hospital accreditation.
Applicable biomedical waste management requirements.
Applicable pharmacy and drug regulations.
Applicable blood bank regulations.
Applicable medical record retention requirements.
Applicable financial and taxation regulations.
Applicable employment and payroll regulations.
Final regulatory applicability and compliance shall be validated with authorized hospital representatives and qualified legal, clinical and compliance professionals.
Software implementation alone shall not constitute regulatory certification or accreditation.

### Source §61 — INFRASTRUCTURE AND DEPLOYMENT

Supported Deployment Models
Cloud Deployment
The application may be hosted on approved cloud infrastructure with secure database access, monitoring and backup services.
Hospital-Hosted Deployment
The application may be hosted on approved hospital infrastructure with appropriate network, security, backup and power continuity arrangements.
Environment Requirements
Development environment.
Testing environment.
User acceptance testing environment.
Production environment.
Infrastructure Requirements
Application server.
PostgreSQL database server.
Secure document storage.
HTTPS certificates.
Firewall configuration.
Restricted administrative access.
Monitoring and alerting.
Backup storage.
Reliable network connectivity.
Power continuity arrangements where applicable.
Approved workstation and printing infrastructure.
Operational Continuity
The hospital shall maintain approved procedures for network outages, power interruptions and application unavailability.
Essential clinical care shall continue through authorized downtime procedures, including controlled paper records where necessary.
When the application becomes available, downtime records shall be reconciled by authorized personnel to prevent duplicate or conflicting clinical and financial information.
Advanced offline synchronization shall require a separately approved architecture and safety validation.

### Source §62 — TESTING REQUIREMENTS

Technext shall perform structured testing before presenting the application for client acceptance.
Testing Categories
Unit testing.
API testing.
Database testing.
Functional testing.
Integration testing.
End-to-end testing.
Role and permission testing.
Security testing.
Performance testing.
Concurrent transaction testing.
Browser compatibility testing.
Responsive interface testing.
Accessibility testing.
Backup and restoration testing.
Financial reconciliation testing.
Clinical workflow validation.
User acceptance testing.
Mandatory Test Scenarios
Test ID | Scenario | Expected Result
TC-001 | Register a patient without mobile or email | Unique UHID generated
TC-002 | Search an existing patient | Correct authorized record displayed
TC-003 | Attempt duplicate registration | Duplicate review warning displayed
TC-004 | Book an appointment | Appointment and availability updated
TC-005 | Generate consultation token | Correct queue entry created
TC-006 | Complete OPD consultation | Encounter and clinical notes saved
TC-007 | Issue prescription | Authorized prescription available to pharmacy
TC-008 | Create laboratory order | Order available to laboratory staff
TC-009 | Release unapproved laboratory result | Release prevented
TC-010 | Admit patient | Admission and bed allocation created
TC-011 | Concurrently allocate the same bed | Conflicting allocation prevented
TC-012 | Transfer patient to another bed | Allocation history and bed status updated
TC-013 | Record nursing observations | Correct admission record updated
TC-014 | Dispense expired medicine | Dispensing prevented
TC-015 | Dispense available medicine | Correct batch stock deducted
TC-016 | Dispense more than available stock | Invalid transaction prevented
TC-017 | Generate consolidated invoice | Accurate service charges calculated
TC-018 | Record partial payment | Correct outstanding balance displayed
TC-019 | Submit duplicate payment request | Duplicate financial entry prevented
TC-020 | Process approved refund | Refund and audit records generated
TC-021 | Attempt unauthorized discount | Approval required or action prevented
TC-022 | Create insurance claim | Claim linked to patient and invoice
TC-023 | Post accounting journal | Debit and credit totals balance
TC-024 | Receive purchase order items | Inventory updated accurately
TC-025 | Generate payroll | Approved salary calculations produced
TC-026 | Access restricted patient record | Unauthorized access prevented
TC-027 | Access another patient's portal records | Unauthorized access prevented
TC-028 | Modify finalized clinical record | Traceable amendment required
TC-029 | Restore system backup | Data restored and verified
TC-030 | Complete patient discharge | Clinical and administrative records updated
TC-031 | Release discharged bed | Cleaning workflow initiated
TC-032 | Generate management reports | Report totals reconcile with source data
TC-033 | Register unidentified emergency patient | Emergency encounter created
TC-034 | Reconcile downtime records | Duplicate and conflicting entries prevented
TC-035 | Print prescription and invoice | Correct patient and document details displayed
TC-036 | Change user permissions | Changes enforced and audited
TC-037 | Complete rural assisted patient workflow | No smartphone or email dependency
TC-038 | Upload unauthorized file type | Upload rejected
TC-039 | Cancel a finalized invoice | Controlled adjustment workflow enforced
TC-040 | Attempt direct unauthorized API request | Request denied

### Source §63 — USER ACCEPTANCE TESTING

User acceptance testing shall be performed with authorized hospital representatives.
Department-Wise Acceptance
Department | Acceptance Responsibility
Administration | Hospital Administrator
Patient Registration | Reception Department
OPD and EMR | Medical Superintendent and Doctors
IPD and Nursing | Nursing Superintendent and Treating Doctors
Emergency | Emergency Department Representative
ICU and OT | Authorized Clinical Department Representatives
Laboratory | Laboratory Department Head
Radiology | Radiology Department Head
Pharmacy | Pharmacy Department Head
Billing | Billing Department Head
Finance | Authorized Finance Representative
Insurance | Insurance and TPA Representative
HRMS and Payroll | HR Department Head
Procurement and Inventory | Stores and Procurement Representative
Security and Infrastructure | Hospital IT and Security Representatives
Overall Acceptance | Hospital Management
Acceptance Conditions
Approved functional requirements are implemented.
Applicable end-to-end workflows are demonstrated.
Critical business rules are enforced.
Clinical workflows are validated by qualified hospital professionals.
Financial calculations and reconciliation are verified.
Security and access controls are tested.
Backup and restoration are demonstrated.
No unresolved critical or high-severity release-blocking defects remain.
Required documentation is delivered.
Authorized hospital users approve the applicable modules.

### Source §64 — PROJECT DELIVERABLES

Technext shall provide the following deliverables in accordance with the approved scope and contractual arrangements.
Deliverable ID | Deliverable
DEL-001 | Hospital ERP Web Application
DEL-002 | Backend Application and REST APIs
DEL-003 | PostgreSQL Database Schema and Migrations
DEL-004 | Hospital Administration Portal
DEL-005 | Department-Wise Operational Interfaces
DEL-006 | Doctor and Nursing Interfaces
DEL-007 | Patient Portal
DEL-008 | Hospital Website
DEL-009 | Reporting and Management Dashboards
DEL-010 | Approved Integration Components
DEL-011 | Application Source Code and Repository Access as contractually agreed
DEL-012 | Technical Architecture Documentation
DEL-013 | Database Documentation
DEL-014 | API Documentation
DEL-015 | Deployment Documentation
DEL-016 | User Manuals
DEL-017 | Test Cases and Test Reports
DEL-018 | User Acceptance Testing Records
DEL-019 | Backup and Restoration Procedures
DEL-020 | System Administration Manual
DEL-021 | Training Materials
DEL-022 | Production Handover Documentation
DEL-023 | Security and Operational Readiness Records
DEL-024 | Approved Requirements Traceability Matrix

### Source §65 — DOCUMENTATION AND TRAINING

Technical Documentation
System architecture.
Application setup.
Database schema.
Entity relationship diagrams.
API specifications.
Configuration requirements.
Deployment instructions.
Backup and recovery procedures.
Security configuration.
Troubleshooting procedures.
Integration documentation.
User Documentation
Hospital administrator manual.
Reception user manual.
Doctor user manual.
Nursing user manual.
Laboratory user manual.
Radiology user manual.
Pharmacy user manual.
Billing user manual.
Finance user manual.
HRMS user manual.
Inventory user manual.
Patient portal guide.
Management dashboard guide.
Training Requirements
Authorized hospital users shall receive role-specific training covering normal operations, error handling, privacy obligations, emergency downtime procedures and escalation processes.

### Source §66 — PRODUCTION READINESS

The application shall not be released for live hospital operations until the applicable production readiness requirements are satisfied.
Production Readiness Checklist
Approved hospital master data configured.
Approved departments and services configured.
User accounts and roles verified.
Clinical workflows validated.
Pharmacy and laboratory workflows validated.
Financial calculations verified.
Security testing completed.
Performance testing completed.
Production infrastructure configured.
HTTPS and security certificates configured.
Database backup configured.
Backup restoration demonstrated.
Downtime procedures approved.
User manuals delivered.
Hospital staff training completed.
Critical defects resolved.
User acceptance testing completed.
Hospital management approval obtained.

### Source §67 — SUPPORT AND MAINTENANCE

The application shall support structured operational maintenance and issue management.
Support Categories
Application errors.
Functional defects.
User access issues.
Database issues.
Infrastructure issues.
Integration issues.
Security incidents.
Report discrepancies.
Configuration assistance.
Approved software updates.
Incident Classification
Severity | Description
Critical | Patient safety risk, major data exposure or essential hospital operations unavailable
High | Important departmental functionality unavailable or materially incorrect
Medium | Partial functional disruption with an acceptable workaround
Low | Minor usability, cosmetic or non-critical issue
Support arrangements, responsibilities and service levels shall be established through separately approved contractual terms.

## 8. Engineering workflow and acceptance gates

Definition of ready: source section and exact IDs, approved workflow/role scope, owner and reviewer, dependency contract, data fields and states, UI states, validation rules, test cases and unresolved hospital decisions recorded. No guessing clinical thresholds, statutory formulas, tariffs, retention or approval rules.

Definition of done: migration reviewed and tested from clean and previous DB; service transaction boundaries and validation; OpenAPI contract; accessible V4 screen with loading/empty/error/confirmation states; backend permission checks including direct API and cross-patient denial; audit and safe logging; relevant concurrency/idempotency tests; report/print correctness; approved localization; unit/API/UI/integration tests passing; traceability updated; peer review; stakeholder acceptance where required. A module is not done merely because a screen renders. Use synthetic fixtures only. Every TC-001–040 must have executable evidence or documented manual UAT, and every DEL-001–024 must have an owner and delivery evidence. A leads technical deliverables DEL-002,003,010–015,019,020,023; B leads DEL-004–009,016,021; both own DEL-001,017,018,022,024. Source §63 acceptance representatives approve their respective workflows.

CI gates: lint/typecheck, dependency and secret scan, backend tests with PostgreSQL, migration check, frontend tests/build, contract diff, Playwright smoke and scoped access tests; scheduled restore, concurrency, load and accessibility suites. No merge on failed required checks. PRs small, linked to IDs, include migration and API impact. A coordinates migration order; B must not generate conflicting shared migrations. Feature branches and review; no direct main commits. File 06 will detail repository rules. Release requires approved hospital configuration, validated clinical and financial workflows, security review, restore drill, downtime reconciliation, training, UAT and management approval. Rollback must account for irreversible data changes; prefer tested forward fix and approved recovery plan.

## 9. Google Antigravity prompt guide

Use these prompts as reusable task instructions, not commands to implement the entire ERP at once. Each agent receives the original source, Files 01–04, File 05, V4 design baseline (`ADR-001`), and the relevant module issue. Never paste secrets or real patient information. Review diffs and test results before accepting agent changes.

### Shared session prompt

You are implementing NextCare for a single hospital. Read TN-LKSH-NC-BRD-FRD-001 and the selected NextCare V4 specifications (`ADR-001..003`). The source prevails. Work only on the assigned issue and exact requirement IDs. Identify conflicts, missing hospital decisions and dependencies before editing. Use the locked stack and shared contracts. Preserve all 44 modules and 16 baseline roles. V4 department-specific staff login backed by one centralized IAM service, dedicated patient login (`FR-POR`), account activation and authorized workspace/portal grant validation are required (`ADR-002`). Backend authorization is independent of UI visibility. Use synthetic data. Do not change another module's files or migrations without approval. Return plan, changed files, tests run and results, traceability updates, limitations and review questions. Never claim tests passed without execution.

### A — backend task prompt

Implement [module ID / requirement IDs] in [branch]. Inspect existing models, services, migrations and OpenAPI. Define ownership, state transitions, transaction boundaries, validation, permissions and audit. Use Django ORM and DRF; use PostgreSQL constraints and locking where needed. Publish scoped events after commit with deduplication; avoid leaking PHI. Add positive, negative, concurrency and idempotency tests as applicable. Provide API contract and synthetic fixtures for B before UI integration. Do not invent clinical or statutory rules. Stop and ask for approval on schema/contract changes affecting another owner.

### B — frontend and enterprise task prompt

Implement [module ID / requirement IDs] using V4 visual baseline (`docs/design/nextcare_v4.html`) and source §55. Reuse shared components, exact tokens, accessible labels, keyboard navigation, responsive layout, permission-filtered routes, loading/error/empty states and sensitive-action confirmation. Use typed API client and approved mock fixtures until endpoints are ready. Do not use mock auth or hardcoded permissions in production. For enterprise backend work follow A's service and migration patterns and request review. Include Vitest and Playwright scenarios, screenshot evidence using synthetic data and traceability. Preserve patient identity and critical alerts where appropriate. No continuous decorative motion in critical workspaces.

### Contract and integration prompt

Compare producer and consumer contracts for [handoff]. List source requirements, payload, version, ownership, allowed transitions, permission scope, failure/retry and idempotency. Verify no direct cross-domain writes. Implement contract tests for success, duplicate, unauthorized, stale and unavailable consumer. Confirm REST recovery after WebSocket disconnect. Report unresolved decisions before changing shared contracts.

### Review prompt

Review the diff against exact source IDs and V4 (`ADR-001..003`), not just style. Look for patient scope bypass, missing audit, unsafe clinical amendments, payment duplication, stock/bed races, PHI logs, accessibility failures and incompatible migrations. Rank findings by severity with file references, reproduction and proposed fix. Do not approve if critical/high release blockers remain.

### Test prompt

For [IDs], map source acceptance criteria and TC scenarios to tests. Use synthetic fixtures, test role and patient isolation, invalid state transitions, concurrency and recovery. Run relevant suites and record commands, actual outcomes and gaps. Do not fabricate coverage or replace manual clinical validation with automated assertions.

### Debug prompt

Reproduce [issue] using synthetic data. Identify root cause from logs without sensitive data. Propose minimal fix and regression test. Preserve authorization, transaction integrity and existing contracts. Report reproduction, change, actual test output and remaining risk.

### Migration / refactor prompt

Inspect migration graph and dependent modules. Propose backward-compatible change, data migration and rollback/forward recovery plan. Test clean install and upgrade on PostgreSQL. Do not reset shared database or rewrite applied migrations. Obtain A review before merge. For refactors preserve behavior and source traceability.

### Documentation / release prompt

Update module issue, OpenAPI, ERD, user guide, test evidence and requirements matrix. Identify source IDs not yet implemented, hospital approvals and release blockers. Produce deployment and recovery checklist. Never label prototype previews as complete functionality or claim regulatory certification.

## 10. Resolved planning gaps and open approvals

Resolved planning decisions (`ADR-001` / `ADR-002` / `ADR-003` final baseline): **NextCare V4** (`docs/design/nextcare_v4.html` + `NextCare_V4_traceability.md`) is the final selected design baseline (superseding earlier V4.1 draft proposals); V4 department-specific login screens authenticate against one centralized Django IAM backend validating role/department/workspace grants (`403` on unauthorized portal); patient entry (`FR-POR`) and public entry (`FR-WEB`) remain separate; canonical patient portal ID is `FR-POR`; 44 source sections are retained; 24 portal experiences are presentation groupings, not separate databases or role grants; A is accountable for shared IAM/audit/masters (and accelerated demo core services per `ADR-003`); B leads frontend/V4 design and enterprise slices long-term with A review; reporting is shared with B accountable; prototype CSV/print are replaced by required ReportLab/openpyxl outputs in production; real-time extension uses scoped Channels and REST recovery; all historical specification conflicts are reconciled via ADRs and must preserve source requirements.

Open hospital approvals: actual departments and capacity, approved branding/logo and languages, clinical forms/thresholds and signatures, role scopes and emergency access, tariffs/discounts/refunds, insurer/scheme policies, payroll/statutory calculations, retention and disclosure, integration vendors and devices, deployment environment, workload and service targets, downtime procedures, data migration scope, UAT representatives and support terms. Track each as a decision issue with owner, due date, evidence and affected requirements. No unapproved integrations or regulatory claims.

## 11. Traceability maintenance

Issue record template: source section / exact requirement ID or unnumbered clause; phase; accountable owner; reviewer; dependency; design screen; API/service; migration; permission; test ID; evidence link; status (not started / in progress / blocked / verified / accepted); approval and decision reference. At sprint review reconcile all IDs against source; do not mark accepted without evidence. This file is a planning baseline, not the final approved DEL-024 matrix.

Next: File 06 repository and collaboration protocol, then actual repository initialization. No repository has been changed by this document.
