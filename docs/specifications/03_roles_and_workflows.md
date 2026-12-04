# NextCare — Roles, Permissions & End-to-End Workflows

> **V4 Baseline Reconciliation (`ADR-001` / `ADR-002` / `Task 03E-R` / `Task 04B.2-B-R`):** The project owner selected **NextCare V4** ([nextcare_v4_revised.html](../design/nextcare_v4_revised.html) active baseline; [nextcare_v4.html](../design/nextcare_v4.html) historical baseline) as the final UI/UX baseline. V4 department-specific login screens remain presentation entry points into one centralized Django IAM and RBAC engine enforcing role, department, workspace grant, and patient scope on every request. **Active Module Ownership (`Task 03E-R`):** Historical `V2` and §6–§9 / §13.1 horizontal `A/B` tags below are **superseded** by the authoritative `22` Developer A (ERP + Shared Backend) / `22` Developer B (Clinical HMS + Shared UI) full-stack split in `docs/module_register.csv`, preserved intact below only for historical traceability.

**Project:** NextCare — Hospital Management & Enterprise Resource Planning System<br>
**Client:** Lakshmi Kishore Super Speciality Hospital<br>
**Document reference:** TN-LKSH-NC-BRD-FRD-001<br>
**Version:** 2.0<br>
**Status:** Implementation specification — subject to hospital validation<br>
**Technology:** Django, Django REST Framework, Django Channels, PostgreSQL, Redis, Celery; React, TypeScript, Vite<br>
**Operating context:** Single hospital; INR; Indian Standard Time (IST)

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
| Facilities | B | Approved operational role mapping | Assets, housekeeping, dietary, CSSD (Portal 19 hosts `FR-MOR` UI in V4 traceability) | #526879 |
| Medical Records | A | Approved records role mapping | Authorized records, disclosure, mortuary custody authority (`FR-MOR` Portal 19 vs 20 pending hospital sign-off) | #087F80 |
| Quality | B | Approved quality role mapping | Incidents, complaints, corrective actions | #087F80 |
| Patient | B | R-14 | Own appointments, released reports, bills, telemedicine entry | #087F80 |
| Public Website | B | Anonymous | Public information and appointment requests | #087F80 |

Communication is a cross-cutting service owned by B; clinical reporting A and enterprise reporting B share a reporting contract. Rural assistance and mortuary remain A-owned. Telemedicine clinical services remain A-owned; B owns patient-facing entry. No new FRD module is created by a workspace. Porter/internal transport is an unconfirmed extension, not an additional baseline FRD module. Use FRD section numbers 9–52 for traceability; confirm canonical patient-portal identifier before implementation.


## 1. Purpose and authority

This document defines the operational role model, permission boundaries, workflow states, handoffs, approvals, exceptions and acceptance expectations for NextCare. It translates the BRD, FRD and SRS into implementation-ready workflow contracts.

The source document establishes the requirement for a unified hospital platform, a centralized patient identity, department coordination, financial accountability, configurable operations, patient accessibility, role-based access, traceable changes, downtime procedures and department-wise user acceptance testing. Detailed local policies, clinical protocols, statutory applicability, tariff rules, approval limits and retention schedules remain subject to confirmation by authorized hospital representatives.

### 1.1 Rules for interpreting this specification

- Source-defined functional scope is the baseline. Workflow sequencing and technical safeguards added here are implementation decisions, not claims that the hospital has already approved a clinical or financial policy.
- Clinical decisions, clinical thresholds, medication protocols, triage protocols, blood issue criteria and discharge criteria must be configured or approved by qualified hospital professionals.
- Monetary thresholds, discount limits, refund authority, purchase approval limits, payroll rules and insurance rules must be configured from approved hospital policy.
- A workflow may be enabled only after its responsible department has approved its operational details.
- Every write operation must be authorized on the server. Hiding a button in the frontend is not authorization.
- Patient-facing access is limited to the authenticated patient's own permitted information and actions, subject to verified identity and consent requirements.
- A workflow's status does not itself prove clinical approval, payment settlement or legal compliance; the relevant approval or transaction record must exist.

## 2. Role catalogue and responsibility boundaries

The following 16 application roles are the baseline application roles. A person may hold more than one role only where hospital policy permits it. Role assignment must be explicit, effective-dated where appropriate, approved and auditable.

| Role ID | Role | Primary responsibilities | Typical scope |
|---|---|---|---|
| R-01 | Hospital Administrator | Hospital configuration, departments, services, operational masters and authorized administration | Hospital-wide configuration; no automatic unrestricted clinical-record access |
| R-02 | Hospital Director | Executive oversight, approvals and management review | Hospital-wide aggregate dashboards; sensitive detail only when authorized |
| R-03 | Doctor | Consultation, diagnosis, orders, prescriptions, clinical notes and clinical decisions | Assigned patients, encounters, departments and approved covering responsibilities |
| R-04 | Nurse | Nursing assessment, observations, medication administration records and care documentation | Assigned ward, bed, shift and patients |
| R-05 | Receptionist | Patient registration, appointment, queue and front-desk operations | Registration and scheduling data required for assigned facility/desk |
| R-06 | Pharmacist | Pharmacy stock, prescription validation, dispensing and returns | Assigned pharmacy/store and authorized prescriptions |
| R-07 | Laboratory Technician | Sample collection, processing and draft results | Assigned laboratory sections and orders |
| R-08 | Laboratory Approver | Result review, validation and release | Authorized laboratory sections and results |
| R-09 | Radiologist | Imaging review and diagnostic report authorization | Assigned imaging worklist and patient context |
| R-10 | Billing Executive | Service charge review, estimates, invoices and receipts | Billing desk and permitted financial transactions |
| R-11 | Accountant | Ledger, reconciliation, finance, refunds and financial reporting | Finance books and approved transaction scopes |
| R-12 | HR Manager | Employee records, attendance review and payroll preparation | HR and payroll records |
| R-13 | Inventory Manager | Stores, procurement, stock, vendors and assets | Assigned stores, inventory and procurement |
| R-14 | Patient | Portal access, appointments, permitted records and communication preferences | Own verified patient identity and authorized proxy relationships |
| R-15 | Auditor | Read-only audit, compliance and approved record review | Explicitly assigned audit scope; all access logged |
| R-16 | IT Administrator | Technical operations, accounts and infrastructure support | Technical metadata and system administration; clinical content only through approved, audited support access |

### 2.1 Role is not the same as department assignment

The effective permission is the intersection of:
1. Assigned role permissions.
2. Department, facility, ward, store or service assignment.
3. Patient/encounter relationship and care-team scope where applicable.
4. Record state and workflow-specific conditions.
5. Explicit approval or delegation, if required.
6. Any temporary emergency access grant.

A Doctor role alone does not authorize access to every patient. A Nurse role alone does not authorize every ward. A Billing Executive does not gain clinical editing rights. An IT Administrator does not receive blanket clinical access merely because they administer the platform.

### 2.2 Additional operational job titles

The source document names stakeholders such as Medical Superintendent, Nursing Superintendent, department heads, reception staff, finance department, quality department and hospital IT. These are to be represented through configured staff profiles, department assignments, delegated approval capabilities and permission bundles—not by silently expanding the baseline role count. If the hospital requires separate formal roles, they must be approved and versioned in the access-control matrix.

## 3. Authorization model

### 3.1 Permission structure

Use granular permissions with a consistent resource-action pattern. The following action vocabulary is the baseline:

| Action | Meaning |
|---|---|
| view | Read permitted records and lists |
| create | Create a new draft or request |
| update | Modify a record that remains editable |
| submit | Send a record into a review or processing workflow |
| approve | Perform an explicitly assigned approval |
| reject | Reject with a mandatory reason where applicable |
| release | Make an approved result/document available to downstream users |
| dispense | Complete pharmacy dispensing |
| administer | Record administration of a medication or care action |
| allocate | Reserve or assign a scarce resource |
| transfer | Move a patient, stock, asset or work item |
| cancel | Cancel a non-finalized item under policy |
| reverse | Create a controlled reversal/adjustment; never erase a posted transaction |
| export | Export permitted data; requires export audit |
| configure | Change approved master/configuration data |
| administer_access | Assign/revoke roles and permissions within delegated authority |

### 3.2 Scope dimensions

| Scope dimension | Enforcement expectation |
|---|---|
| Hospital | Single-hospital boundary; all records belong to the configured hospital |
| Department | User must be assigned to the relevant department or have approved cross-department duty *(reconciled `OD-05` in [hospital_policy_register.md](../requirements/hospital_policy_register.md): `R-05` Reception holds resource-specific `HOSPITAL` scope ONLY on `FR-PAT`, `FR-APT`, `FR-QUE`, `FR-ADM:view`, blocking clinical notes, billing mutations & IAM admin; `R-03` Doctor stays strictly `DEPARTMENT`-scoped)* |
| Ward/bed | Nursing and ward operations limited to assigned ward/shift/patients |
| Store/pharmacy | Stock, dispensing and transfer actions restricted to assigned stores |
| Patient | Patient record access based on care relationship, task assignment, approved operational need or authorized exception |
| Encounter/admission | Clinical editing restricted to authorized participants and valid encounter state |
| Service/worklist | Lab, radiology, OT and other queues limited by assigned section and competency/authorization |
| Financial period/book | Finance actions restricted by assigned ledger, period status and approval authority |
| Record state | Finalized records cannot be silently edited; correction uses amendment/reversal workflow |
| Time | Temporary grants, shift assignments and delegations expire as configured |

### 3.3 Baseline role-permission matrix

Legend: **A** = administer/configure; **C** = create/update within scope; **V** = view within scope; **P** = approve/release; **X** = execute operational action; **—** = no default access. This matrix is a baseline bundle; detailed resource permissions and scope filters must be enforced separately.

| Domain / module | Admin | Director | Doctor | Nurse | Reception | Pharmacist | Lab Tech | Lab Approver | Radiologist | Billing | Accountant | HR | Inventory | Patient | Auditor | IT Admin |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hospital administration / masters | A | V | — | — | — | — | — | — | — | — | — | — | — | — | V | Technical |
| IAM / user access | A* | V | — | — | — | — | — | — | — | — | — | — | — | — | V | A* |
| Patient registration / demographics | V | V | V | V | C/X | V | V** | V** | V** | V | V** | — | — | Own | V | Technical |
| Appointment / queue | V | V | V | V | C/X | — | — | — | — | V | — | — | — | Own | V | Technical |
| OPD / EMR / clinical notes | — | V*** | C/X | C** | V** | V** | V** | V** | V** | — | — | — | — | Own permitted | V | Technical |
| Prescription / medication administration | — | V*** | C/X | X** | — | X | — | — | — | V** | — | — | V** | Own permitted | V | Technical |
| ER / IPD / bed / nursing / ICU | — | V*** | C/X | C/X | C** | V** | V** | V** | V** | V** | — | — | — | Own permitted | V | Technical |
| OT / maternity / newborn | — | V*** | C/X | C/X | — | V** | V** | V** | V** | V** | — | — | — | Own permitted | V | Technical |
| Laboratory | — | V*** | V** | V** | — | — | C/X | P/X | V** | V** | — | — | — | Own released | V | Technical |
| Radiology | — | V*** | V** | V** | — | — | — | — | C/P/X | V** | — | — | — | Own released | V | Technical |
| Blood bank | — | V*** | C** | C** | — | — | C/X** | P** | — | V** | — | — | V** | Own permitted | V | Technical |
| Pharmacy / stock | — | V*** | V** | V** | — | C/X | — | — | — | V** | V** | — | V** | Own permitted | V | Technical |
| Billing / invoices / payments | — | V*** | V** | V** | V** | V** | — | — | — | C/X | P/X** | — | — | Own permitted | V | Technical |
| Insurance / government schemes | — | V*** | V** | — | C** | — | — | — | — | C/X | P/X** | — | Own permitted | V | Technical |
| Finance / accounting | — | V*** | — | — | — | — | — | — | — | V** | C/P/X | — | — | — | V | Technical |
| HR / attendance / payroll | — | V*** | — | — | — | — | — | — | — | — | V** | C/P/X | — | — | V | Technical |
| Procurement / inventory / assets | — | V*** | — | — | — | V** | — | — | — | V** | V** | — | C/P/X | — | V | Technical |
| Housekeeping / diet / CSSD / porter | V** | V*** | V** | C/X** | — | — | — | — | — | — | — | — | C/X** | — | V | Technical |
| Ambulance / mortuary | V** | V*** | C/X** | C/X** | C** | — | — | — | — | V** | — | — | — | Own permitted | V | Technical |
| Patient portal / communication | A** | V*** | V** | V** | C** | — | — | — | — | V** | — | — | — | C/V own | V | Technical |
| Rural healthcare / MRD | V** | V*** | C/X** | C/X** | C/X | V** | V** | V** | V** | V** | — | — | — | Own permitted | V | Technical |
| Quality / incidents | V** | V*** | C/X** | C/X** | C/X** | C/X** | C/X** | C/X** | C/X** | C/X** | C/X** | C/X** | C/X** | Submit feedback | V/P** | Technical |
| Reports / dashboards | A** | V** | V** | V** | V** | V** | V** | V** | V** | V** | V** | V** | V** | Own permitted | V | Technical |
| Audit / backup / system | A** | V** | — | — | — | — | — | — | — | — | — | — | — | — | V | A/X** |

\* Access administration is subject to separation of duties, privileged-user controls and audit. No single administrator may approve their own privilege escalation where an independent approver is configured.
\** Only assigned department, task, patient, store, service, record class or operational scope.
\*** Management access is primarily aggregate/operational. Access to identifiable clinical detail requires an explicit approved purpose and permission.

### 3.4 Explicit prohibitions

- No user may approve their own high-risk financial transaction where maker-checker is required.
- A person preparing payroll must not be the sole final approver and payment releaser.
- A laboratory technician may enter/process results but cannot release results unless separately assigned the approver capability.
- A finalized clinical note, report or invoice must not be overwritten or deleted.
- An IT Administrator must not browse patient records for curiosity or routine support.
- A patient may not access another patient's record through a shared phone number or family contact.
- A user cannot grant themselves additional roles or extend their own emergency access.
- An auditor's default role is read-only; audit access must not modify operational records.
- Export, print and bulk download of sensitive information must be permission-controlled and logged.

## 4. Privileged access, break-glass and audit

### 4.1 Break-glass access

Break-glass access is an emergency exception for a genuine care or safety need when normal authorization cannot be obtained in time. It is not a convenience mechanism.

Required controls:
1. User authenticates with their own account and MFA where configured.
2. User selects a reason category and enters a meaningful free-text justification.
3. System grants the minimum record scope and shortest configured duration.
4. Access is visibly marked as emergency access.
5. Every viewed or changed record is logged.
6. Relevant supervisor, privacy/security officer or designated reviewer receives an alert.
7. Retrospective review is recorded with reviewer, outcome and corrective action.
8. Access expires automatically; extension requires a new justification and approval.
9. Break-glass does not bypass clinical documentation, medication safety or financial posting controls.

The hospital must approve eligible roles, reason categories, expiry duration, review SLA and notification recipients before production.

### 4.2 Audit events

At minimum, record:
- Authentication success/failure, logout, session revocation and MFA events.
- Role/permission grants, removals, scope changes and delegations.
- Patient search and sensitive record access where required by policy.
- Clinical record creation, amendment, signing, release and export.
- Prescription creation, modification, cancellation, dispensing and administration.
- Lab sample lifecycle, result entry, approval, release and correction.
- Bed allocation, transfer, discharge and resource override.
- Invoice issue, discount, payment, refund, cancellation and adjustment.
- Stock receipt, issue, transfer, adjustment, expiry disposal and controlled-item movement.
- Payroll preparation, approval, finalization and export.
- Procurement approval, purchase order issue, goods receipt and supplier invoice match.
- Report export, bulk data extraction, print and document release.
- Break-glass use and review.
- Administrative configuration changes and failed authorization attempts.

Audit records must capture actor, role, scope, action, target identifier, timestamp in IST presentation (with a consistent stored timestamp strategy), outcome, reason/reference, request correlation identifier and relevant before/after values or version references. Avoid copying unnecessary clinical or secret content into logs.

## 5. Workflow conventions

### 5.1 Common workflow envelope

Each workflow implementation must define:
- Initiating actor and authorized scope.
- Preconditions and required source records.
- Status transitions and terminal states.
- Mandatory fields, validation and duplicate prevention.
- Approval or release gates.
- Transaction boundaries and concurrency protection.
- Cross-module handoff and responsible owner.
- Events emitted after successful commit.
- Notifications and recipient privacy rules.
- Audit events.
- Cancellation, correction and downtime reconciliation behavior.
- Acceptance tests and responsible department approver.

### 5.2 Common statuses

Use only statuses relevant to each module; do not force all workflows into one universal enum.

| Status family | Typical states |
|---|---|
| Draft/review | draft, submitted, under_review, approved, rejected |
| Operational | queued, assigned, in_progress, on_hold, completed |
| Clinical result | pending_collection, collected, processing, draft_result, verified, released, amended |
| Financial | estimate, pending, partially_paid, paid, disputed, refunded, reversed, closed |
| Procurement | requested, approved, quotation, ordered, partially_received, received, inspected, matched, closed |
| Resource | available, reserved, occupied, cleaning, maintenance, blocked |
| Communication | queued, sent, delivered, failed, cancelled |
| Incident/CAPA | reported, triaged, investigating, action_assigned, verifying, closed |

A transition must be validated server-side against the current state, actor permissions and required data. Terminal records require amendment, reversal or a new linked record rather than destructive edits.

## 6. Patient access and front-office workflows

### 6.1 Patient registration and identity — FR-PAT (Member A)

**Actors:** Receptionist; authorized registration supervisor; Doctor/Nurse read within care scope.<br>
**Preconditions:** Registration desk access; patient/attendant details available to the extent possible.

**Workflow**
1. Search existing patients using approved identifiers and demographic matching.
2. Review possible matches before creating a new record.
3. If no reliable match exists, create a patient record and issue a unique UHID.
4. Capture demographics, address, emergency contact, preferred language and available contact information.
5. Permit registration without mobile number, email, smartphone or digital payment facility.
6. Support shared family contact numbers while retaining separate UHIDs for each individual.
7. Print patient card or provide an approved identifier.
8. Link later encounters, appointments, admissions, prescriptions, reports and invoices to the patient identity.

**Controls and exceptions**
- Duplicate candidates must be flagged; receptionist must not silently merge records.
- Emergency unidentified patient registration must permit temporary identity and later verified identity resolution.
- UHID merge/correction requires authorized review, audit trail, alias preservation and a reversible correction path.
- Do not block urgent treatment solely because identity details are incomplete.
- Patient demographic corrections must preserve history and actor attribution.

**Completion:** Unique patient identity exists or an approved temporary identity exists; the patient can proceed to the next workflow.

### 6.2 Appointment management — FR-APT (Member A)

**Actors:** Receptionist, patient, authorized scheduling staff, doctor/department scheduler.<br>
**Preconditions:** Patient identity or permitted provisional patient; active doctor/service schedule.

**Workflow**
1. Search/select patient.
2. Select department, doctor/service, date and available slot.
3. Validate schedule, slot capacity, clinic closure and duplicate booking rules.
4. Record booking source and relevant contact/communication preference.
5. Create appointment and generate confirmation.
6. Support reschedule/cancel with reason and policy.
7. On arrival, mark arrived and connect appointment to queue/token.
8. Record no-show or cancellation without deleting booking history.

**Exceptions:** Walk-in appointment; overbooking only through explicit authorized override; unavailable doctor; patient lacks phone/email; rescheduling after schedule change.

### 6.3 Queue and token management — FR-QUE (Member A)

**Actors:** Receptionist, queue operator, Doctor, patient display system.<br>
**Workflow:** Arrived appointment or walk-in → token generated → department/doctor queue assignment → called → in consultation → completed/deferred/cancelled. Token sequence must be concurrency-safe and scoped to the configured queue/date/service. Public display must use minimal information and must not expose diagnoses or other sensitive details.

**Live updates:** Queue position and call status may be published through the approved real-time event contract. Clients reconnecting after interruption must refresh authoritative queue state through REST.

### 6.4 OPD consultation — FR-OPD and EMR — Member A

**Actors:** Doctor; Nurse for permitted vitals; Receptionist for arrival/administrative status.<br>
**Preconditions:** Correct patient and active encounter; clinician has patient scope.

**Workflow**
1. Verify patient identity using approved identifiers.
2. Review relevant longitudinal history, allergies and alerts.
3. Record chief complaint, history, examination, vitals, assessment and diagnosis as applicable.
4. Add care plan, orders, prescription and follow-up.
5. Save draft and sign/finalize according to clinical policy.
6. Finalized note becomes immutable; correction uses a linked amendment with reason.
7. Complete encounter after required documentation and operational closure.

**Safety controls:** Clear patient identity banner; allergy/critical information visibility; no silent overwrite; clinician attribution; timestamp and version; no automated clinical decision substituted for clinician judgment.

### 6.5 Prescription workflow — FR-RX (Member A; pharmacy execution Member B)

**Actors:** Doctor creates; Pharmacist validates and dispenses; Nurse records administration for applicable inpatient workflow.<br>
**Workflow:** Draft prescription → clinician signs → transmitted to pharmacy → pharmacist validates patient, drug, dose, route, frequency, duration, allergies/interactions according to approved checks → stock/batch/expiry validation → dispense full/partial/alternative only as permitted → issue instructions → close or mark pending. Medication administration is a separate clinical record and must not be inferred from dispensing.

**Controls:** No dispensing of expired stock; quantity and batch traceability; prevent over-dispensing; record substitution and reason; controlled medicines require configured additional controls; cancelled prescriptions remain auditable.

## 7. Emergency, inpatient and clinical service workflows

### 7.1 Emergency and casualty — FR-ER (Member A)

**Actors:** Emergency clinician, Nurse, Receptionist, authorized registration supervisor.<br>
**Workflow:** Arrival → rapid identity or temporary emergency identity → emergency assessment/triage by qualified staff → immediate care actions and orders → patient disposition decision → admit/transfer/discharge/referral → reconcile temporary identity and encounter data.

**Controls:** Triage categories and clinical thresholds must be approved by the hospital; software must not invent triage rules. Registration or payment completion must not block urgent care. Critical alerts are restricted to relevant staff. Temporary patient identity merge follows the controlled identity process.

### 7.2 Inpatient admission — FR-IPD (Member A)

**Actors:** Doctor initiates; admission desk verifies; Nurse receives; Billing/insurance records financial arrangements.<br>
**Workflow**
1. Doctor records admission recommendation and clinical indication.
2. Admission request is created with priority and required service/ward.
3. Staff verifies patient identity, attendant and required documentation.
4. Bed availability is checked for the required class/ward and clinical suitability.
5. Bed is allocated under concurrency protection.
6. Consent and admission documentation are recorded as applicable.
7. Advance/insurance details are captured according to policy.
8. Nursing handover and initial assessment are completed.
9. Active admission becomes the parent context for orders, services and charges.

**Exceptions:** No suitable bed; emergency admission; temporary holding area; patient refusal; transfer from another facility. Any override must capture authorized actor and reason.

### 7.3 Ward and bed management — FR-BED (Member A)

**Actors:** Admission staff, Nurse, bed manager, housekeeping.<br>
**Resource states:** available → reserved → occupied → cleaning → available; maintenance/blocked are controlled alternate states.

**Controls:** One active occupancy per bed; atomic allocation; transfer requires destination validation and a recorded effective time; bed cannot become available until discharge/transfer and required cleaning/maintenance clearance; occupancy history is retained. Concurrent allocation attempts must produce one successful allocation at most.

### 7.4 Nursing management — FR-NUR (Member A)

**Actors:** Nurse; Nurse supervisor; Doctor read/review within scope.<br>
**Workflow:** Shift/assignment handover → patient assessment → observations and care plan → nursing interventions → medication administration record where applicable → escalation/notification → reassessment → handover.

**Controls:** Record author, time, patient, encounter, measurement unit and correction history. Late entries must be identified as late entries. Clinical observation thresholds and escalation protocols are hospital-approved configuration. A nurse may document care within scope but cannot sign a physician-only order.

### 7.5 ICU — FR-ICU (Member A)

**Actors:** Authorized ICU Doctor, Nurse, ICU supervisor.<br>
**Workflow:** ICU admission/transfer → bed/equipment assignment → baseline assessment → monitoring observations and care records → orders and interventions → escalation → transfer/discharge.

**Controls:** Device integrations are subject to compatibility and validation; imported readings retain source/device metadata and review status. Critical events must alert assigned care team. No unvalidated device feed should automatically become a finalized clinical record.

### 7.6 Operation theatre — FR-OT (Member A)

**Actors:** Surgeon, anesthetist, OT Nurse/coordinator, authorized scheduling staff.<br>
**Workflow:** Procedure request → clinical/administrative review → OT slot and resource scheduling → pre-operative checklist and consent → team/time-out checklist → procedure and anesthesia documentation → post-operative handover → recovery/ward/ICU transfer → procedure completion and charge handoff.

**Controls:** Scheduling conflicts are prevented or explicitly overridden; consent and required checklist completion are traceable; surgical notes are attributable and versioned. The checklist and clinical protocol are approved by the OT governance team.

### 7.7 Maternity and newborn — FR-MAT (Member A)

**Actors:** Authorized obstetrician, pediatric/newborn clinician, Nurse/midwife.<br>
**Workflow:** Maternal encounter/admission → assessment and monitoring → delivery/procedure documentation → newborn record creation and linkage → postnatal care → discharge/follow-up.

**Controls:** Maternal and newborn identities remain distinct and linked through a documented relationship. Newborn identity details may be provisional until finalized. Access is restricted to assigned care team; clinical forms and mandatory fields require clinical approval.

### 7.8 Laboratory — FR-LAB (Member A; cross-domain billing/IT contracts shared)

**Actors:** Doctor orders; Nurse/authorized collector collects; Lab Technician processes; Lab Approver verifies/releases.<br>
**Workflow:** Order → specimen labels/accession → collection → receipt → processing → draft result → technical/clinical verification → release → treating team notified → result visible in authorized patient record.

**Controls:** Specimen identity and patient identity must match; barcode/accession uniqueness; rejection reason recorded; critical result escalation uses approved thresholds and recipient rules; no unapproved result release; amendment retains original released version and reason. Analyzer integration is subject to device protocol validation.

### 7.9 Radiology — FR-RAD (Member A — Sprint 3 Option B Scope)

**Actors:** Doctor orders (`FR-OPD`, `FR-ER` STAT without billing block, `FR-IPD` portable/ward); Radiology Technologist (`R-10`) schedules/performs/uploads validated JPEG/PNG/PDF attachments; Radiologist (`R-09`) authors findings/impression, approves/releases, and issues versioned amendments.<br>
**Workflow:** Imaging order with snapshotted patient prep instructions → scheduling → procedure status tracking (`ordered → scheduled → in_progress → performed`) → quarantined multi-attachment upload → draft report (`findings`/`impression`) → formal `R-09` approval & release (`final`, ReportLab PDF) → idempotent `billing.charge_requested.v1` → longitudinal `FR-EMR` & released-only `FR-POR` visibility; conditional PACS/DICOM linkage (`Orthanc`/`DICOMweb`/`OHIF`) when hospital equipment is approved.

**Controls & Acceptance Baseline:** Strict patient/encounter/admission match; magic-byte MIME & size enforcement (`JPEG`/`PNG`/`PDF`); quarantine gate before preview/download; immutable `radiology_report_approvals` amendment chain; draft/unapproved reports strictly blocked from `FR-POR`. See [07_diagnostic_imaging_and_radiology.md](07_diagnostic_imaging_and_radiology.md) §7.4 for `TC-RAD-001`–`TC-RAD-010`.

### 7.10 Blood bank — FR-BBK (Member A)

**Actors:** Authorized clinician requests; blood bank staff process; designated approver authorizes issue.<br>
**Workflow:** Request → patient/sample identity verification → compatibility/testing workflow → component availability and expiry validation → approval → issue/dispatch → transfusion record/handover where in scope → traceability and reaction/return records.

**Controls:** Blood group, compatibility, component selection, release and transfusion protocols must be approved by qualified blood bank professionals and comply with applicable requirements. No software-generated assumption may replace required testing or authorization.

### 7.11 Ambulance — FR-AMB (Member A)

**Actors:** Dispatch/ambulance coordinator, driver, authorized clinical staff.<br>
**Workflow:** Request → urgency and destination details → vehicle/crew assignment → dispatch → pickup/transfer status → handover at destination → trip completion and resource availability.

**Controls:** Patient information shared only with assigned crew and destination as permitted; timestamps and handover are recorded; vehicle readiness and maintenance status are checked.

### 7.12 Mortuary — FR-MOR (Member A)

**Actors:** Authorized mortuary staff, authorized clinical/administrative staff.<br>
**Workflow:** Receipt/identification → custody record → storage location assignment → authorized release request → identity and documentation verification → handover and closure.

**Controls:** Strict access scope, chain-of-custody audit, identity verification, release authorization and retention of all handover events. Detailed legal requirements and forms require hospital/legal confirmation.

### 7.13 Telemedicine — FR-TEL (Member A)

**Actors:** Patient, authorized medical practitioner, assisted-care staff where approved.<br>
**Workflow:** Appointment/consent → identity verification → consultation session → clinician documentation → prescription/referral/follow-up → session closure.

**Controls:** Practitioner eligibility, consent, documentation and prescription restrictions must follow applicable telemedicine requirements and hospital policy. Session links and notifications must not disclose sensitive details.

### 7.14 Rural healthcare and accessibility — FR-RUR (Member A)

**Actors:** Assisted registration staff, health-camp staff, Doctor, Nurse, patient.<br>
**Workflow:** Assisted or camp registration → unique patient identity → village/taluk/district address and preferred language → consultation/referral → investigations/pharmacy/billing as applicable → follow-up communication.

**Controls:** No smartphone/email requirement; shared family contacts do not combine patient identities; printable cards, prescriptions and reports; low-bandwidth behavior; regional-language content approved by hospital; offline synchronization is not assumed. Downtime records are reconciled after restoration.

### 7.15 Medical records — FR-MRD (Member A)

**Actors:** Medical Records Department staff; authorized clinicians; auditor.<br>
**Workflow:** Document classification/indexing → encounter/admission linkage → completeness check → record request → authorization check → release/export → access audit → retention/archival.

**Controls:** Only authorized staff release records; amendment history and original references preserved; export purpose and recipient captured; retention and disclosure rules require hospital/legal confirmation.

## 8. Pharmacy, billing and enterprise workflows

### 8.1 Pharmacy operations — FR-PHM (Member B)

**Actors:** Pharmacist, Inventory Manager, Billing Executive.<br>
**Workflow:** Receive prescription → validate patient and prescription status → check item, batch, expiry and stock → reserve/dispense → record batch/quantity → generate charge handoff → provide dispensing instructions → handle return/correction under policy.

**Controls:** Block expired stock and over-dispensing; maintain batch traceability; stock decrement and dispense record must be atomic; partial fulfillment and unavailable items must be explicit. Pharmacy does not modify the doctor's signed prescription; clarification returns to prescriber.

### 8.2 Service charge posting and billing — FR-BIL (Member B; cross-domain contract shared)

**Actors:** Source department creates chargeable event; billing reviews tariff/eligibility; Billing Executive issues invoice; Accountant performs approved financial review.<br>
**Workflow**
1. Clinical/operational module completes a billable service or dispense event.
2. Source module emits a unique charge event with patient, encounter/admission, service, quantity, timestamp and source reference.
3. Billing validates tariff, payer, package/authorization and duplicate source reference.
4. Charge appears in the appropriate patient account/estimate.
5. Authorized staff review and generate invoice.
6. Invoice is issued and becomes financially controlled.
7. Subsequent corrections use credit/debit adjustment or approved reversal; no destructive edit.

**Ownership boundary:** Member A owns clinical source event creation and clinical context. Member B owns tariff, invoice, payment and financial ledger. A must not write directly to B's billing tables. The shared integration contract defines event schema, idempotency, retries, reconciliation and ownership.

### 8.3 Payments and refunds — FR-PAY (Member B)

**Actors:** Billing Executive records permitted receipts; Accountant/authorized approver approves refunds and reconciliation.<br>
**Workflow:** Invoice/advance → payment initiation → pending/confirmed/failed state → receipt issuance on confirmed payment → allocation to invoice → reconciliation → close. Refund request → reason/evidence → independent approval → refund execution → ledger entry and receipt/reference.

**Controls:** Payment request idempotency; gateway callback deduplication; immutable payment ledger; partial payment allocation; pending timeout reconciliation; refund cannot exceed refundable balance; approval limits configured; cancelled invoice handled by adjustment/reversal, not deletion. Cash and digital payment modes are supported subject to hospital controls.

### 8.4 Insurance and TPA — FR-INS (Member B)

**Actors:** Insurance/TPA desk (mapped to approved Billing/Finance permissions), Billing Executive, Accountant, authorized clinical staff for documents.<br>
**Workflow:** Capture payer/policy details → eligibility/preauthorization request → record authorization and limits → attach approved clinical/financial documents → generate claim → submit through supported channel → track query/rejection/approval → reconcile settlement and patient balance.

**Controls:** Payer-specific rules are configurable; approval is not assumed from submission; claim documents are access-controlled; patient liability and insurer liability remain separately traceable. External interfaces depend on insurer/TPA availability and approved integration scope.

### 8.5 Government healthcare schemes — FR-GOV (Member B)

**Actors:** Authorized scheme desk, Billing Executive, Accountant, clinical department for supporting records.<br>
**Workflow:** Record scheme and beneficiary identifiers → validate available eligibility evidence → map approved package/service → capture authorization → link services and documentation → submit claim → track queries/settlement → reconcile.

**Controls:** Scheme rules, package rates, eligibility, document checklist and portal integration must be confirmed per participating scheme. Do not infer eligibility or guarantee reimbursement from stored demographics alone.

### 8.6 Finance and accounting — FR-FIN (Member B)

**Actors:** Accountant; Hospital Director/authorized approver; Billing for source transactions.<br>
**Workflow:** Approved operational transaction → accounting mapping → journal preparation/posting → reconciliation → period review/close → financial statements and management reports.

**Controls:** Posted journals are immutable; corrections use reversal/adjustment; balanced journal validation; period locks; maker-checker for configured transactions; audit trail from ledger entry to source invoice/payment/purchase/payroll. Accounting policy, chart of accounts and tax mappings require finance approval.

### 8.7 Human resources — FR-HR (Member B)

**Actors:** HR Manager; authorized department approver; employee self-service if enabled.<br>
**Workflow:** Employee record creation → document verification → department/designation assignment → employment status tracking → changes recorded with effective date → separation/exit process.

**Controls:** HR records are restricted; sensitive employee documents protected; changes retain history; access to payroll details limited to authorized HR/Finance roles.

### 8.8 Attendance and shifts — FR-ATT (Member B)

**Actors:** Employee, HR Manager, authorized supervisor.<br>
**Workflow:** Shift/roster publication → attendance capture (manual/biometric if integrated) → exception/regularization request → supervisor/HR review → approved attendance period.

**Controls:** Device integration depends on compatibility; manual corrections require reason and approver; attendance records retain original capture and adjustment history.

### 8.9 Payroll — FR-PRL (Member B)

**Actors:** HR prepares; Finance/authorized approver verifies; authorized payment role executes.<br>
**Workflow:** Approved employee and attendance inputs → effective-dated salary components and deductions → draft payroll calculation → exception review → independent approval → payroll finalization → payslip/register → salary payment record → accounting handoff.

**Controls:** PF, ESI, professional tax, TDS, gratuity, bonus, overtime and other rules must be configured to applicable legal obligations and validated by qualified payroll professionals. No universal statutory rate is hardcoded. Finalized payroll is corrected through controlled adjustment in a later cycle or approved reversal process.

### 8.10 Procurement — FR-PRO (Member B)

**Actors:** Department requester; Inventory Manager; authorized approver; purchasing staff; receiving/inspection staff; Accountant.<br>
**Workflow:** Requisition → budget/need review → approval → supplier quotations → comparison → purchase order → supplier confirmation → goods receipt → quantity/quality inspection → inventory receipt → supplier invoice matching → payable handoff.

**Controls:** Approval limits configured; requester/approver separation where required; purchase order changes versioned; goods receipt cannot exceed ordered quantity without authorized exception; supplier invoice match must identify variances; return process links to original receipt/order.

### 8.11 Inventory — FR-INV (Member B)

**Actors:** Inventory Manager and authorized store staff; Pharmacist for pharmacy stock scope.<br>
**Workflow:** Item/store setup → opening balance → receipt → put-away → issue/transfer/return → batch/expiry tracking → stock verification → approved adjustment/disposal → reorder alerts and reports.

**Controls:** Stock movements are ledger-like and traceable; no direct quantity overwrite; batch/expiry support; stock reservation and issue concurrency-safe; expired/damaged stock quarantined and disposed through approval; minimum/maximum levels configurable.

### 8.12 Assets and equipment — FR-AST (Member B)

**Actors:** Inventory/asset custodian; department user; maintenance staff.<br>
**Workflow:** Asset registration → tagging/location/custodian assignment → issue/transfer → maintenance schedule/work order → service history → downtime status → disposal approval.

**Controls:** Asset identity and movement history retained; critical equipment availability/maintenance alerts; calibration and statutory records only as defined by hospital policy.

### 8.13 Housekeeping and laundry — FR-HSK (Member B)

**Actors:** Housekeeping supervisor, assigned staff, ward Nurse.<br>
**Workflow:** Cleaning/laundry request → assignment → in progress → completion confirmation → inspection/rework if required → resource/bed status update.

**Controls:** A bed in cleaning state is not available for allocation; task timestamps and responsible staff recorded; infection-control checklists and cleaning protocols approved by hospital.

### 8.14 Dietary and kitchen — FR-DIE (Member B)

**Actors:** Dietician/authorized clinician, kitchen staff, Nurse, patient-care team.<br>
**Workflow:** Authorized diet order → dietary restriction/allergy review → meal plan → kitchen preparation/dispatch → ward delivery confirmation → change/cancel when clinical order changes.

**Controls:** Diet order source and version retained; allergy and restriction alerts visible to relevant staff; clinical diet rules are approved by qualified professionals.

### 8.15 CSSD — FR-CSSD (Member B)

**Actors:** CSSD staff, OT/ward receiving staff.<br>
**Workflow:** Instrument set receipt → cleaning/decontamination → packing → sterilization cycle record → release/quality check → dispatch → receiving confirmation → traceability to set/batch/cycle.

**Controls:** Cycle parameters, release criteria and regulatory documentation must be approved by CSSD leadership; failed cycle cannot be released; traceability retained.

### 8.16 Porter and internal transport — optional extension, not baseline FRD (Member B if approved)

**Actors:** Porter coordinator, assigned porter, ward staff.<br>
**Workflow:** Transport request → priority and destination → staff assignment → pickup → in transit → handover → completion.

**Controls:** Patient identity and destination confirmed at handover; task access limited to operational details necessary for safe transport; timestamps and cancellation reason retained.

### 8.17 Communication and notifications — FR-COM (Member B)

**Actors:** Authorized module/service initiators; communications administrator.<br>
**Events:** Appointment confirmation/reminder, token call, report availability, payment confirmation, follow-up, hospital announcement, staff alert, low-stock and equipment maintenance alert.

**Controls:** Approved channels only (SMS, email, WhatsApp business interface and in-app notifications subject to provider approval); templates and regional language variants controlled; delivery status retained; no unnecessary confidential clinical information in messages; consent/preferences and opt-out rules applied where required.

### 8.18 Quality and incident management — FR-QLT (Member B)

**Actors:** All authorized staff may report; Quality team investigates; designated approvers close.<br>
**Workflow:** Feedback/complaint/incident → severity and category → assignment → investigation → corrective/preventive action (CAPA) → effectiveness verification → closure → indicator reporting.

**Controls:** Reporter identity and confidentiality managed by policy; clinical safety incidents are not hidden by routine operational closure; evidence and actions versioned; closure requires assigned authority and rationale.

### 8.19 Patient portal — FR-WEB / FR-PATIENT portal scope (Member B)

**Actors:** Verified patient or authorized proxy; support staff for assisted access.<br>
**Workflow:** Identity verification and account linking → consent/preferences → view permitted appointments, released reports, prescriptions, invoices and payment status → request appointment/follow-up → receive approved notifications → revoke session/access.

**Controls:** Shared phone numbers do not merge patient identities; account recovery must not disclose records; proxy access is explicit, scoped and revocable; unreleased results and internal notes remain hidden unless policy authorizes access.

### 8.20 Hospital website — FR-WEB (Member B)

**Actors:** Authorized content editor/administrator; public visitors.<br>
**Workflow:** Draft public content → review/approval → publish → version/retire.<br>
**Controls:** Public site is separated from authenticated clinical application; no patient data or internal operational records exposed; approved branding and accessibility standards applied.

### 8.21 Reports and dashboards — FR-RPT (shared split)

- **Member A:** Clinical operational reports—patient volumes, appointments, queues, admissions, bed occupancy, clinical service activity, laboratory/radiology operational status and other approved clinical indicators.
- **Member B:** Financial/executive/enterprise reports—revenue, collections, expenses, claims, stock, procurement, assets, HR, attendance, payroll and enterprise indicators.
- **Shared:** Metric definitions, common filters, patient privacy rules, reporting freshness labels, export permissions and data reconciliation contracts.

Report access must follow source-domain permissions and aggregation rules. A dashboard must not expose identifiable patient detail to a role that only has aggregate access. Export is audited. Report freshness and delayed data must be clearly indicated.

### 8.22 Administration, audit and backup — FR-ADM / FR-IAM / FR-SYS (Shared)

**Administration:** Maintain approved hospital masters, departments, wards, beds, services, schedules, tariffs/configuration references, document templates and operational settings. Changes are effective-dated where they affect historical transactions.

**IAM:** Provision users, assign approved role bundles and scopes, enforce authentication, session and privileged-user policy, disable accounts promptly on separation and review access periodically.

**System operations:** Monitor application/database/queue health, background jobs, integrations, backup jobs and security events. Technical support must use least privilege.

**Backup and recovery:** PostgreSQL backups and WAL recovery, secure document storage backup, restore testing, documented RPO/RTO, and controlled downtime reconciliation. Redis is rebuildable and must not be treated as the authoritative record store.

## 9. Cross-domain end-to-end journeys

### 9.1 Outpatient visit to follow-up

| Step | Owner | Action / handoff | Control |
|---|---|---|---|
| 1 | A | Patient search/registration | Duplicate check and UHID |
| 2 | A | Appointment or walk-in | Slot validation |
| 3 | A | Arrival and token | Queue uniqueness |
| 4 | A | Doctor consultation and EMR | Correct patient; signed note |
| 5 | A | Lab/radiology order if needed | Valid order and patient link |
| 6 | A | Result processing and release | Approver gate |
| 7 | A→B | Billable source event to billing | Idempotent charge event |
| 8 | B | Invoice/payment | Tariff and payment controls |
| 9 | B | Pharmacy dispense | Prescription and batch validation |
| 10 | A | Follow-up plan/appointment | Clinical plan and patient communication |
| 11 | A+B | Encounter and financial closure | Separate clinical and financial closure states |

### 9.2 Admission to discharge

Admission recommendation → identity verification → bed allocation → admission and consent → nursing assessment → orders/procedures/medicines → departmental charge events → bed transfers/ward care → discharge decision and summary → final bill/insurance settlement → discharge completion → bed cleaning → bed available.

**Critical rule:** Clinical discharge authorization and financial settlement are distinct statuses. Hospital policy must determine whether any administrative hold is permissible; urgent clinical decisions must not be silently blocked by an unpaid balance. Bed availability follows documented discharge/transfer and cleaning clearance.

### 9.3 Order-to-result lifecycle

Doctor order → order validation → specimen/study scheduling → collection/acquisition → processing → result draft → authorized review → release → treating team notification → patient access if permitted → charge reconciliation.

### 9.4 Prescription-to-administration lifecycle

Signed prescription → pharmacy validation → stock/batch allocation → dispensing → patient/ward delivery → nurse/authorized clinician verifies and records administration → omitted/refused/held dose reason → reconciliation. Dispensing is not proof of administration.

### 9.5 Service-to-charge-to-cash lifecycle

Service completion event → charge event/outbox → billing idempotency and tariff validation → invoice → payment initiation → confirmed payment/receipt → ledger posting/reconciliation → period reporting. Corrections are represented through linked credit/debit adjustments or reversals.

### 9.6 Procurement-to-pay lifecycle

Department requisition → approval → quotations → purchase order → goods receipt and inspection → stock ledger receipt → supplier invoice match → payable approval → payment → accounting reconciliation.

### 9.7 Hire-to-payroll lifecycle

Employee onboarding → role/department assignment → shift/attendance → approved leave/regularization → payroll calculation → exception review → independent approval → finalization → payslip/payment record → accounting posting.

### 9.8 Incident-to-CAPA lifecycle

Incident/complaint/feedback → severity classification → investigation owner → evidence collection → corrective/preventive action → verification → authorized closure → quality trend report.

### 9.9 Downtime and recovery lifecycle

1. Authorized staff declare application/network downtime using hospital procedure.
2. Essential care continues using approved controlled paper or alternate records.
3. Each downtime record carries a unique temporary reference, patient identifier if known, author, event time and source department.
4. After service restoration, designated staff enter/reconcile records with original event times and downtime references.
5. Duplicate patient, order, charge, payment and stock events are checked before finalization.
6. Clinical and financial discrepancies are routed to their respective authorized owners.
7. Reconciliation completion is audited; source paper records are retained according to hospital policy.

Advanced offline synchronization is outside the baseline unless separately approved and safety-validated.

### 9.10 End-to-End Business Workflow Diagrams (TN-LKSH-NC-BRD-FRD-001 §§7.1–7.7)

```mermaid
flowchart TD
  OPD["7.1 OPD: Search/Reg (FR-PAT) -> Appt/Walk-in (FR-APT) -> Token (FR-QUE) -> Consult & Rx/Orders (FR-OPD/RX) -> Diagnostics (LAB/RAD) -> Pharmacy (FR-PHM) -> Billing/Pay (FR-BIL/PAY)"]
  ER["7.3 Emergency: Arrival -> Temp ID Allowed -> Triage -> Stabilize (NO PRE-PAY GATE) -> STAT Orders -> Admit/Transfer/Discharge -> Identity Reconcile -> Post-Care Billing"]
  IPD["7.2 IPD: Admit Rec -> Bed Lock (FR-BED SELECT FOR UPDATE) -> Consent/Advance -> Nursing/MAR (FR-NUR) -> Orders/Charges -> Discharge Summary -> Final Bill -> Bed Release -> Cleaning (FR-HSK)"]
  LAB["7.4 Lab: Order -> Sample Collect/Barcode -> Accept/Reject -> Process -> Draft Result -> Approver Release Gate (R-08) -> Doctor/EMR/POR Review"]
  PHM["7.5 Pharmacy: Signed Rx -> Pharmacist Check -> Stock/FEFO Batch & Expiry Check -> Dispense -> Stock Deduct -> Charge Event (FR-BIL) -> Receipt"]
  PRO["7.6 Procurement: Requisition -> Dept Approval -> Quotations -> PO -> Goods Receipt & QA -> Inventory Update -> Invoice Match -> Pay -> GL Post (FR-FIN)"]
  BIL["7.7 Billing: Service Delivery -> Idempotent Charge Event -> Invoice -> Approved Discount/TPA/Scheme -> Payment/Allocation -> Receipt -> Ledger Post"]

  OPD -.-> LAB
  OPD -.-> PHM
  OPD -.-> IPD
  ER --> IPD
  ER -.-> LAB
  IPD -.-> LAB
  IPD -.-> PHM
  IPD -.-> BIL
  PHM -.-> BIL
  LAB -.-> BIL
  PRO -.-> PHM
```

---

## 10. Event, notification and real-time workflow expectations

- Events are emitted only after the corresponding database transaction commits.
- Where cross-domain reliability is required, use a transactional outbox or equivalent durable publication mechanism.
- Consumers must be idempotent; duplicate delivery must not duplicate charges, payments, stock movements, tokens or alerts.
- WebSocket messages are notifications of change, not the authoritative source of record.
- Reconnecting clients refresh current state from REST endpoints.
- Channel groups must be scoped by department/ward/queue/resource and must never broadcast patient data to public groups.
- Public queue displays use token/display identifiers and minimal information only.
- Critical lab alerts, ER triage updates, bed status, queue updates and low-stock alerts are sent only to authorized recipients.
- Delivery failure is observable and retryable; retry must not create duplicate business transactions.

## 11. Concurrency, integrity and record finality

| Resource/operation | Required safeguard |
|---|---|
| Patient identity merge | Authorized workflow, preserved aliases, linked records and reversible correction |
| Appointment slot/token | Atomic capacity/sequence allocation and duplicate protection |
| Bed allocation | Database transaction, row/resource lock or equivalent constraint; one active occupancy |
| OT scheduling | Conflict validation and authorized override |
| Lab accession/sample | Unique identifiers and patient/specimen match |
| Blood component issue | Component availability, expiry and approval validation |
| Pharmacy dispensing | Atomic stock/batch decrement and prescription quantity validation |
| Inventory issue/transfer | Stock ledger, reservation and concurrency control |
| Invoice/charge posting | Unique source event key and idempotent processing |
| Payment callback | Provider reference dedupe and immutable ledger |
| Refund | Refundable-balance check and independent approval |
| Payroll finalization | Period lock, approval and immutable finalized result |
| Clinical finalization | Versioned signed record; amendment workflow |
| Document release/export | Authorization, purpose and audit |

## 12. Notifications and escalation

Notification templates must be centrally controlled and support approved language variants. The notification body must reveal only what is necessary for the recipient to act. Examples:
- Appointment confirmation/reminder: appointment metadata, not diagnosis.
- Queue call: token and service/department display label.
- Report availability: notification that a report is available, not the result content unless expressly approved.
- Payment confirmation: receipt/reference and amount.
- Low stock: item/store and threshold details for authorized inventory users.
- Critical result: secure alert to the approved care team using hospital-defined escalation rules.

Escalation timing, on-call rosters, retry intervals and recipients are configuration decisions requiring department approval.

## 13. UAT and acceptance governance

The source SRS requires department-wise acceptance by authorized hospital representatives. The implementation team must maintain a requirements traceability matrix linking each FR module, workflow, permission, test case, defect and sign-off record.

| Department / scope | Acceptance owner stated or implied by source | Minimum demonstration |
|---|---|---|
| Administration | Hospital Administrator | Masters, configuration and authorized administration |
| Patient registration | Reception Department | Search, new registration, duplicate prevention, rural/no-contact registration |
| OPD and EMR | Medical Superintendent and Doctors | Consultation, clinical notes, orders and amendment controls |
| IPD and Nursing | Nursing Superintendent and Treating Doctors | Admission, bed, nursing, transfer and discharge |
| Emergency | Emergency Department Representative | Temporary identity, triage workflow and disposition |
| ICU and OT | Authorized Clinical Department Representatives | Resource scheduling, checklists, records and handoff |
| Laboratory | Laboratory Department Head | Accession, processing, verification and release |
| Radiology | Radiology Department Head | Study workflow, report and release |
| Pharmacy | Pharmacy Department Head | Prescription validation, batch/expiry and dispensing |
| Billing | Billing Department Head | Charges, invoice, payment and correction |
| Finance | Authorized Finance Representative | Journals, reconciliation and financial reports |
| Insurance | Insurance and TPA Representative | Eligibility, authorization, claim and settlement tracking |
| HRMS and Payroll | HR Department Head | Employee, attendance, payroll review and approval |
| Procurement and Inventory | Stores and Procurement Representative | Requisition, PO, receipt, stock and invoice match |
| Security and Infrastructure | Hospital IT and Security Representatives | IAM, audit, backup, restore and operations |
| Overall | Hospital Management | End-to-end workflows and overall acceptance |

### 13.1 Baseline test traceability

| Test ID | Scenario | Owner / scope | Workflow section |
|---|---|---|---|
| TC-001 | Patient without mobile/email | A | 6.1 |
| TC-002 | Search existing patient | A | 6.1 |
| TC-003 | Duplicate registration | A | 6.1 |
| TC-004 | Book appointment | A | 6.2 |
| TC-005 | Generate token | A | 6.3 |
| TC-006 | OPD consultation | A | 6.4 |
| TC-007 | Prescription | A | 6.5 |
| TC-008 | Lab order | A | 7.8 |
| TC-009 | Prevent unapproved lab release | A | 7.8 |
| TC-010 | Admit patient | A | 7.2 |
| TC-011 | Concurrent same-bed allocation | A | 7.3 |
| TC-012 | Bed transfer | A | 7.3 |
| TC-013 | Nursing observations | A | 7.4 |
| TC-014 | Prevent expired medicine dispensing | B | 8.1 |
| TC-015 | Dispense available medicine | B | 8.1 |
| TC-016 | Block over-dispensing | B | 8.1 |
| TC-017 | Consolidated invoice | A+B | 8.2 |
| TC-018 | Partial payment | B | 8.3 |
| TC-019 | Duplicate payment | B | 8.3 |
| TC-020 | Approved refund | B | 8.3 |
| TC-021 | Unauthorized discount | B | 8.2 |
| TC-022 | Insurance claim | B | 8.4 |
| TC-023 | Accounting journal | B | 8.6 |
| TC-024 | Purchase order receiving | B | 8.10 |
| TC-025 | Payroll | B | 8.9 |
| TC-026 | Restricted patient record | Shared+A | 3 and 4 |
| TC-027 | Patient portal access | B | 8.19 |
| TC-028 | Finalized clinical amendment block | A | 6.4 |
| TC-029 | Backup restore | Shared | 8.22 and 9.9 |
| TC-030 | Patient discharge | A+B | 9.2 |
| TC-031 | Release discharged bed | A | 7.3 and 9.2 |
| TC-032 | Management reports | A+B | 8.21 |
| TC-033 | Unidentified emergency registration | A | 7.1 |
| TC-034 | Downtime reconciliation | Shared+A+B | 9.9 |
| TC-035 | Print prescription and invoice | A+B | 6.5 and 8.2 |
| TC-036 | Change user permissions | Shared | 3 and 8.22 |
| TC-037 | Rural assisted patient workflow | A+B | 7.14 |
| TC-038 | Unauthorized file upload | Shared | 4 and 8.22 |
| TC-039 | Cancel finalized invoice | B | 8.2 and 8.3 |
| TC-040 | Unauthorized direct API request | Shared | 3 |

### 13.2 Release acceptance conditions

A module is not ready for production solely because its screens are complete. Acceptance requires:
- Approved functional requirements implemented.
- Applicable end-to-end workflows demonstrated.
- Critical business rules enforced server-side.
- Clinical workflows validated by qualified hospital professionals.
- Financial calculations and reconciliation verified by authorized finance staff.
- Role/scope access controls and sensitive-data audit tested.
- Backup and restoration demonstrated.
- No unresolved critical or high-severity release-blocking defects.
- Required technical/user documentation and training delivered.
- Authorized department representatives sign off their applicable modules.

## 14. Resolved Technical Gaps & Design Decisions



### V2 account lifecycle and stakeholder boundaries

HR creates employee record and requests onboarding; authorized administrator verifies identity and approved qualifications, assigns role/department/workspace grants, issues expiring invitation; employee activates and enrolls MFA; IAM activates only after required checks. Existing active staff sign in directly. Transfer changes effective-dated grants; offboarding suspends account and revokes sessions/sockets. Restoration requires approval and revalidation. No self-selected staff roles, shared staff passwords or public staff registration. Auditor access is time-bound and read-only. IT administrator does not automatically access clinical content. Patient self/assisted enrolment verifies identity and consent; care is not conditional on portal access.

The 16 baseline roles remain unchanged. Emergency, ICU and OT are workspaces, not automatically new roles. Specialist blood bank, facilities, records and quality eligibility must be approved before enabling access. Department, patient assignment, record state and approval checks apply in addition to role and workspace grant. Multi-role staff switch context using one identity; switching never expands authority. Management defaults to aggregate data.

### V2 cross-department workflow and escalation

| Scenario | Sender action | Recipient action | Completion evidence |
|---|---|---|---|
| Emergency assessment | Create assessment request; do not delay urgent care | Doctor acknowledges, assesses | Authorized encounter note |
| Investigation | Doctor signs order | Lab/radiology processes and verifies | Released result; doctor notified |
| Medication | Doctor signs prescription | Pharmacy dispenses; nurse records administration where ordered | Separate dispensing and administration records |
| Admission | Clinician requests admission | IPD allocates bed under concurrency control | Admission and allocation record |
| Bed turnover | IPD requests cleaning | Facilities completes cleaning | Cleaning record; IPD validates bed availability |
| Billing | Domain emits validated charge | Billing reconciles and invoices | Charge/invoice references |
| Supply | Inventory requests replenishment | Procurement reviews and orders | Approved purchase/receipt records |
| Employee lifecycle | HR requests onboarding or termination | IAM admin approves and executes | Account/grant audit event |

Requested → acknowledged → in progress → completed; rejection/cancellation requires reason. Only authorized destination staff acknowledge/start/complete; source cancellation subject to domain state. Escalate overdue tasks to configured supervisor; clinical urgency uses approved triage rules, not generic timer defaults. Patient journey is a read-only projection, not a mandatory linear pathway. Emergency treatment never waits for payment or account activation. Clinical and financial approvals remain separate from task completion.

### V2 UAT extensions

Add tests for employee invitation and expiry, active login, MFA, role/department switch, unauthorized direct URL, offboarding with open session, patient/proxy scope, emergency handoff, lab release, medication handoff, bed cleaning and charge reconciliation. Each department signs off its workspace, handoff ownership, escalation and minimum data disclosure. Preserve original 40 baseline test cases.


This section records the decisions needed to make the source requirements implementable. Items identified as “hospital approval required” must not be treated as finalized policy.

| Gap / ambiguity | Resolution for implementation | Approval / owner |
|---|---|---|
| Sixteen roles do not cover every named job title | Keep 16 baseline roles; model department titles and delegated duties as scoped assignments/permission bundles unless hospital approves separate roles | Hospital Administrator / department heads |
| Role-only access is too broad for clinical data | Apply role + department + patient/encounter + record-state scope on every server request | Shared IAM; clinical owners validate |
| IT admin may otherwise have unrestricted clinical access | Technical administration is separated from clinical content; exceptional access uses audited break-glass | Hospital IT and privacy/security authority |
| Emergency patient may be unidentified | Support temporary identity, later verified identity linkage, alias preservation and reversible correction | Member A; Emergency representative |
| Duplicate patient matching can produce unsafe merges | Flag possible duplicates; no silent merge; authorized review and audit | Member A; Registration lead |
| Finalized clinical records need correction | Immutable signed versions; linked amendment with reason, author, timestamp and original reference | Member A; Medical Superintendent |
| Lab result entry and release need separation | Technician enters/processes; authorized approver verifies/releases | Member A; Lab Head |
| Bed and other resource allocations can race | Atomic transaction and database-level integrity safeguard; conflict response and audit | Member A |
| Cross-domain charge ownership is unclear | A owns clinical source events; B owns tariffs/invoices/payments/ledger; integration contract only | Shared contract; A+B |
| Charge events may be delivered more than once | Stable source-event key, transactional outbox, idempotent consumer and reconciliation queue | Shared; A+B |
| Clinical discharge and financial settlement are conflated | Separate clinical discharge state from invoice/payment state; apply only hospital-approved administrative holds | A+B; Hospital Management |
| Payment callbacks may duplicate or arrive late | Idempotency keys, provider-reference dedupe, pending timeout reconciliation and immutable ledger | Member B |
| Final invoices/payroll/journals must not be overwritten | Controlled reversal/credit/debit adjustment and versioned correction trail | Member B; Finance |
| Maker-checker limits are unspecified | Configure transaction categories, monetary limits, approvers and delegation from approved authority matrix | Hospital Director / Finance |
| Statutory payroll rules vary | Effective-dated configurable rules; validate PF, ESI, PT, TDS and other applicability with qualified payroll professionals | Member B; HR/Finance |
| Clinical thresholds and protocols are not enumerated | Store only hospital-approved protocols and threshold configurations; no invented defaults in production | Relevant clinical department |
| Notification channels depend on vendors and consent | Provider integration and approved templates; delivery tracking and minimal disclosure | Member B; Hospital IT |
| Public queue display could disclose patient information | Token/display identifier only; no diagnosis or unnecessary personal details | Member A; Hospital privacy authority |
| Reports may expose cross-department details | Metric-level access, aggregation, freshness label and audited export; A/B split ownership | Shared reporting contract |
| Downtime reconciliation is not fully specified | Unique downtime reference, original event time, controlled replay, duplicate checks and reconciliation sign-off | Shared+A+B |
| Real-time event delivery is not guaranteed | WebSocket is a notification channel; REST refresh is authoritative; outbox and idempotent consumers for durable events | Shared |
| Backup recovery objectives need approval | Implement tested backup/restore process; proposed recovery targets remain subject to infrastructure and hospital sign-off | Shared; Hospital IT |
| Record retention and disclosure details are not fully specified | Configurable retention and release policy only after legal/hospital confirmation | Hospital Management / MRD |
| External interfaces are conditional | Payment, SMS, WhatsApp, ABDM/ABHA, lab devices, PACS/DICOM, biometric, insurance and accounting integrations require provider approval and compatibility testing | Relevant module owner / Hospital IT |
| Offline synchronization could create clinical/financial conflicts | Baseline supports controlled downtime capture and later reconciliation; advanced offline sync is separate scope | Hospital Management |
| Workflow closure semantics differ by domain | Maintain independent clinical, operational and financial lifecycle statuses; avoid one global “closed” flag | All module owners |

### 14.2 Departmental Data Flow & Business Control Matrix (Task 03D.1 Reconciliation)

> **IAM Security Status Note (`backend/apps/iam/`):** Password auth, CSRF cookies, lockout (5 failures / 15 min), active account state, patient/staff portal isolation, effective-dated workspace grants, `UserSession` revocation, department scope checks, and append-only `AuditEvent` logging are **Implemented & Tested**. `MfaDevice`, `BreakGlassEvent`, `StaffInvitation`, `UserSession.permission_version`, and `ScopeType.ASSIGNED_PATIENT` are **Schema-Reserved Only** (`0` runtime enforcement in Task 02).

#### Departmental Critical Handoff Matrix
| Handoff | Sending → Receiving | Trigger & Data | Authorization & Validation | Pre → Post State | Failure / Audit |
|---|---|---|---|---|---|
| **Registration → Appointment/Queue** | Reception (`FR-PAT`) → Scheduling (`FR-APT`/`FR-QUE`) | Patient UHID + visit intent | `R-05`; mobile/email optional; duplicate check flagged | Registered → `confirmed`/`waiting` | `409` slot/token conflict; `AuditEvent` |
| **Consultation → Diagnostics** | OPD/ER/IPD (`R-03`) → Lab (`FR-LAB`) / Radiology (`FR-RAD`) | Signed order + `patient_id` + `encounter_id`/`admission_id` + prep snapshot | Doctor scope; no pre-payment gate for `FR-ER` STAT | `ordered` → `scheduled`/`collected`/`performed` | Invalid link rejected (`400`); WS notify |
| **Diagnostics Release → EMR / Portal / Billing** | `R-08` (Lab) / `R-09` (Rad) → `FR-EMR`, `FR-POR`, `FR-BIL` | Approved signed report + `released_at` + idempotent `billing.charge_requested.v1` | Only `R-08`/`R-09` approve; `FR-POR` checks `final`/`amended` & self-scope | `draft` → `final`/`amended` | Unapproved blocked (`403`); outbox retries |
| **Prescription → Pharmacy / MAR** | Doctor (`FR-RX`) → Pharmacy (`FR-PHM`) → Nurse (`FR-NUR`) | Signed Rx lines + allergy alert state | Only `R-03` signs; `R-06` validates FEFO batch/expiry | `signed` → `dispensed`/`partial` → `administered` | Expired/over-dispense blocked (`409`); MAR distinct |
| **Admission / Discharge ↔ Bed / Cleaning** | Doctor/IPD → Bed (`FR-BED`) → Housekeeping (`FR-HSK`) | Admission req / discharge event | `SELECT FOR UPDATE` single active allocation | `available` → `occupied` → `cleaning` → `available` | Concurrent bed lock (`409`); clean gate before reuse |
| **Procurement → Inventory / Finance** | Supply Chain (`FR-PRO`) → Inventory (`FR-INV`) → Finance (`FR-FIN`) | Approved PO + GRN QC | Maker-checker PO approval + 3-way match | `ordered` → `received` → `posted` | Rejected QA never enters usable stock |
| **Clinical / Pharmacy → Billing → Finance** | Domain apps → Billing (`FR-BIL`) → Payments (`FR-PAY`) → Finance (`FR-FIN`) | `billing.charge_requested.v1` + invoices + receipts | Idempotency keys; `NUMERIC(14,2)`; `R-10`/`R-11` | `pending` → `invoiced` → `settled` → `journal_posted` | Inbox dedupe prevents double charges/payments |

#### Business Control Enforcement Matrix (23 Mandatory Controls)
| Control ID | BRD Rule / § | Module | Prohibited Action / Guard | Required Enforcement Layers | Positive / Negative Tests | Implementation Status |
|---|---|---|---|---|---|---|
| `CTL-01` | `BRL-001` | `FR-PAT` | Duplicate UHID generation | Service tx (`select_for_update` sequence) + DB `UNIQUE` | `TC-001`, `TC-002` | **Planned (Sprint 1)** |
| `CTL-02` | `BRL-002` | `FR-PAT` | Silent patient record merge; duplicate unflagged | Service similarity check + supervised merge flow + `AuditEvent` | `TC-003` | **Planned (Sprint 1)** |
| `CTL-03` | `FR-APT` | `FR-APT` | Conflicting double booking of slot | DB transaction row lock + overlap constraint (`409`) | `TC-004` | **Planned (Sprint 1)** |
| `CTL-04` | `FR-QUE` | `FR-QUE` | Duplicate queue token or PHI on public display | Atomic sequence lock + DB unique + minimal display serializer | `TC-005` | **Planned (Sprint 1)** |
| `CTL-05` | `BRL-014` | `FR-IAM` | Unauthorized portal/dept/patient record API access | API Auth (`401`) + RBAC/grant/dept/patient check (`403`/`404`) + UI guard | `TC-026`, `TC-040` | **IAM Core Enforced+Tested**; clinical scope **Planned** |
| `CTL-06` | `BRL-013` | `FR-ER` | Blocking emergency triage/stabilization on reg/payment | Workflow gate bypass (`billing` async) + API allows temp ID | `TC-033` | **Planned (Sprint 5)** |
| `CTL-07` | `BRL-006` | `FR-BED` | Concurrent allocation of same bed | DB transaction `SELECT FOR UPDATE` + partial `UNIQUE` active allocation (`409`) | `TC-010`, `TC-011`, `TC-012` | **Planned (Sprint 5)** |
| `CTL-08` | `FR-OT` | `FR-OT` | Conflicting OT theatre slot reservation | DB transaction lock + exclusion check (`409`) + audited override | §22 OT conflict test | **Planned (Sprint 6)** |
| `CTL-09` | `BRL-009` | `FR-LAB` | Release of unapproved lab result | Service transition + `R-08` role check + API/portal query filter | `TC-008`, `TC-009` | **Planned (Sprint 3)** |
| `CTL-10` | `FR-RAD` | `FR-RAD` | Unapproved radiology release; raw executable upload | `R-09` check + `released_at IS NOT NULL` + MIME magic-byte & quarantine | `TC-RAD-004..006`, `TC-038` | **Designed (Spec 07, Sprint 3)** |
| `CTL-11` | `BRL-005` | `FR-EMR/LAB/RAD` | Silent overwrite of finalized clinical records | Service immutability check (`409`/`403`) + linked version table | `TC-028`, `TC-RAD-007` | **Planned (Sprints 2–3)** |
| `CTL-12` | `BRL-007` | `FR-PHM/INV` | Dispensing expired, recalled, or quarantined batch | DB batch expiry/status check inside dispensing tx (`409`) | `TC-014` | **Planned (Sprint 3)** |
| `CTL-13` | `BRL-008` | `FR-PHM/INV` | Negative stock via dispensing / unauthorized adjustment | `SELECT FOR UPDATE` batch row + DB check `qty >= 0` + approval service | `TC-015`, `TC-016` | **Planned (Sprint 3/8)** |
| `CTL-14` | `FR-BIL` | `FR-BIL` | Duplicate service charge from retried outbox event | `IntegrationInbox` `UNIQUE(consumer_name, event_id)` + idempotency key | `TC-017`, `TC-RAD-009` | **Inbox Schema Ready; Service Planned** |
| `CTL-15` | `FR-PAY` | `FR-PAY` | Duplicate payment capture / gateway callback replay | DB `UNIQUE` idempotency/gateway ref + immutable payment ledger | `TC-018`, `TC-019` | **Planned (Sprint 4)** |
| `CTL-16` | `BRL-010/011` | `FR-PAY/BIL` | Unauthorized discount or excessive/unapproved refund | Policy threshold check (`403`) + maker-checker approval + orig tx check | `TC-020`, `TC-021`, `TC-039` | **Planned (Sprint 4)** |
| `CTL-17` | `FR-PRO` | `FR-PRO` | Unapproved PO or unverified goods entering stock | Multi-stage approval state machine + QC gate before `FR-INV` receipt | `TC-024` | **Planned (Sprint 8)** |
| `CTL-18` | `FR-PRL` | `FR-PRL` | Unapproved payroll calculation or duplicate run item | Period/run lock + `UNIQUE(employee, run)` + dual approval | `TC-025` | **Planned (Sprint 7)** |
| `CTL-19` | `FR-FIN` | `FR-FIN` | Unbalanced journal entry (`SUM(dr) != SUM(cr)`) | Transaction validation + DB/posting balance check + closed period lock | `TC-023` | **Planned (Sprint 7)** |
| `CTL-20` | `FR-POR` | `FR-POR` | Patient reading another patient's data or staff portal | Separate `IdentityType.PATIENT` + `patient_id == self` query filter (`403`/`404`) | `TC-027` | **Auth Split Enforced+Tested**; data views **Planned** |
| `CTL-21` | `FR-MRD` | `FR-MRD` | Unauthorized medical record release or export | Approval workflow + purpose logging + audited export stream | `TC-026`, `DEL-012` | **Planned (Sprint 9)** |
| `CTL-22` | `BRL-015` | `FR-SYS` | Mutating or deleting audit logs | ORM `PermissionError` on update/delete (DB trigger recommended in Sprint 12) | `test_audit_immutability` | **ORM Enforced+Tested** |
| `CTL-23` | `FR-SYS` | `FR-SYS` | Unverified backup / unapproved restore execution | Encrypted `pg_dump` + private storage checksum verification + change approval | `TC-029` | **Designed (Sprint 12)** |

## 15. Ownership and implementation boundaries (`Task 03E-R`)

> **Active Option B Execution Split (`Task 03E-R` Domain-Based Full-Stack Parallel):** NextCare assigns **full-stack domain ownership** across 44 modules (`22` Developer A / `22` Developer B): **Developer A (`@ishthiyaqbaig`)** owns the 22 ERP & Shared Platform modules full-stack plus shared backend infrastructure (`config/`, `iam`, `audit`, `integration`, migrations review); **Developer B (`@Abhiramtshetty`)** owns the 22 Clinical HMS, Diagnostics, Pharmacy, Portal & Public modules full-stack plus the shared V4 React foundation (`app/`, `components/`, `styles/`, `lib/`). See [AGENTS.md](../../AGENTS.md), [MEMBER_A.md](../../MEMBER_A.md), [MEMBER_B.md](../../MEMBER_B.md), and [contracts/events/integration_register.md](../../contracts/events/integration_register.md).

| Workstream | Primary owner | Shared dependency |
|---|---|---|
| `FR-ADM`, `FR-IAM`, `FR-SYS` and common platform (`config/`, `audit`, `integration`) | Developer A (full-stack + Shared Backend Lead) | Developer B consumes approved contracts & IAM/session APIs |
| Billing (`FR-BIL`), payments (`FR-PAY`), insurance (`FR-INS`), government schemes (`FR-GOV`), finance (`FR-FIN`) | Developer A (full-stack) | Developer B clinical source events and shared charge contract |
| HR (`FR-HR`, `FR-ATT`), payroll (`FR-PRL`), procurement (`FR-PRO`), inventory (`FR-INV`), assets (`FR-AST`) | Developer A (full-stack) | Shared IAM, audit, pharmacy stock contract (`INV -> PHM`) |
| Housekeeping (`FR-HSK`), diet (`FR-DIE`), CSSD (`FR-CSSD`), ambulance (`FR-AMB`), mortuary (`FR-MOR`), communications (`FR-COM`), quality (`FR-QLT`), reporting (`FR-RPT`) | Developer A (full-stack) | Bed/Nursing/OT/ER/MRD event contracts from Developer B |
| Patient (`FR-PAT`), appointment (`FR-APT`), queue (`FR-QUE`), OPD (`FR-OPD`), EMR (`FR-EMR`), prescription authoring (`FR-RX`) | Developer B (full-stack) | IAM, patient identity, audit, charge contract (`FR-BIL`), shared V4 shell |
| ER (`FR-ER`), IPD (`FR-IPD`), beds (`FR-BED`), nursing (`FR-NUR`), ICU (`FR-ICU`), OT (`FR-OT`), maternity (`FR-MAT`) | Developer B (full-stack) | Shared events (`HSK`, `DIE`, `CSSD`, `AMB`, `MOR`), audit, billing charge contract |
| Lab (`FR-LAB`), radiology (`FR-RAD`), pharmacy (`FR-PHM`), blood bank (`FR-BBK`), portal (`FR-POR`), telemedicine (`FR-TEL`), rural (`FR-RUR`), MRD (`FR-MRD`), website (`FR-WEB`) | Developer B (full-stack) | Shared IAM, documents, notifications (`FR-COM`), inventory (`FR-INV`), billing (`FR-BIL`) |
| Shared V4 React shell, component kit, design system, API/WS client | Developer B (Shared Frontend Lead) | Developer A builds ERP/admin module UIs using B's shared UI kit |

**Boundary rule:** A module owner may expose an approved service/API/event contract to another module, but may not directly modify another owner's application tables or bypass its business rules. Shared backend, shared frontend, and `/contracts/` changes require peer review before merge.

## 16. Configuration and hospital decisions required before production

The following are configuration inputs, not values to be invented by developers:
- Hospital departments, wards, beds, service catalogue and doctor schedules.
- Patient identifier format, duplicate matching rules and identity merge authority.
- Appointment slot duration, queue/token reset rules, walk-in and overbooking policy.
- Clinical forms, mandatory documentation, approved diagnosis/procedure catalogues and clinical protocols.
- Triage categories, escalation thresholds, critical laboratory result rules and on-call recipients.
- Medication formulary, dose validation rules, controlled medicine rules and pharmacy substitution policy.
- Blood bank testing, component release and transfusion procedures.
- OT scheduling, pre-operative checklist, consent and recovery handoff.
- Tariffs, packages, concessions, discounts, taxes, payer rules and approval limits.
- Payment modes, gateway provider, refund limits and reconciliation responsibilities.
- Insurance/TPA and government scheme participation, package rules and claim document requirements.
- Chart of accounts, journal mapping, accounting periods and financial approval matrix.
- Employee categories, shifts, leave, payroll components and statutory applicability.
- Item masters, stores, batch/expiry policy, reorder levels and stock adjustment authority.
- Asset classes, maintenance schedules, equipment criticality and calibration requirements.
- Cleaning, infection-control, diet, CSSD and porter procedures.
- Patient portal identity verification, proxy rules, consent and permitted result release.
- Notification vendors, channel consent, templates and regional languages.
- MRD retention, release, disclosure and export policies.
- Data backup location, restore drill schedule, RPO/RTO and downtime paper forms.
- Regulatory applicability, legal review, privacy notices and required records.

## 17. Change control

Any change to a role, permission, workflow transition, approval rule, clinical form, financial rule, external integration or acceptance criterion must be:
1. Raised as a change request with business reason and affected modules.
2. Reviewed by the owning developer and all impacted module owners.
3. Assessed for patient safety, privacy, finance, audit, data migration and API/event compatibility.
4. Approved by the designated hospital representative when policy or workflow changes.
5. Reflected in this document and the relevant architecture/API/design specifications.
6. Implemented with tests and traceability updates.
7. Released through the agreed Git workflow and deployment process.

No developer may silently alter an approved clinical or financial workflow to make implementation easier.

---

**End of document — File 3 of 6**<br>
**Next document:** `04_ui_ux_design_system.md`
