# NextCare Canonical Requirements Traceability, Dependency & Approval Register

> **Authoritative Source:** `TN-LKSH-NC-BRD-FRD-001` v1.0 (local private `.docx` ignored by Git per [docs/requirements/README.md](README.md))  
> **Task:** 03D.1 Complete Option B Reconciliation | **Baseline:** NextCare V4 (`ADR-001`–`003`) | **Register:** [module_register.csv](../module_register.csv)

---

## 1. Authoritative Source Inspection & Custody Findings

- **Source File Verified on Disk:** `D:\Nextcare-private-requirements\LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx` (`81,199` bytes; kept outside `D:\Nextcare` repository per [docs/requirements/README.md](README.md) & `.gitignore` rule `*.docx`).
- **Source Content Coverage Verified (2026-12-03):**
  - **Part A (§§1–8):** Executive Summary, Background, Objectives (`BR-001`–`BR-015`), Scope Boundaries, Stakeholders, Business Requirements, 7 Principal Workflows (`§7.1`–`§7.7`), Business Rules (`BRL-001`–`BRL-020`).
  - **Part B (§§9–52):** All 44 functional module specifications (`FR-ADM` through `FR-SYS`). Direct automated comparison confirmed **100% of Functional Requirements, Fields, Statuses, and Acceptance Criteria in §§9–52 are preserved verbatim inside [05_team_implementation_and_prompts.md](../specifications/05_team_implementation_and_prompts.md)**.
  - **Part C (§§53–67):** Technical Architecture (§53), Technology Stack (§54), Design Standards (§55), Database Requirements (§56), API & 12 External Integration Requirements (§57), Non-Functional (`NFR-001`–`NFR-015` + proposed SLA targets, §58), Security & Privacy (`SEC-001`–`SEC-020`, §59), Regulatory (§60), Infrastructure & Downtime (§61), Testing (`TC-001`–`TC-040`, §62), UAT (§63), Deliverables (`DEL-001`–`DEL-024`, §64), Documentation & Training (§65), Production Readiness (§66), Support & Maintenance (§67).
  - **Critical Source Gap Found:** Sections **§68 (`Client Requirements Confirmation`)**, **§69 (`Change Management`)**, and **§70 (`Client Approval and Sign-Off`)** appear in the `.docx` Table of Contents, **but are missing from the `.docx` body** (which stops at §67). Client sign-off and formal requirements confirmation remain **unpopulated / awaiting hospital approval**.

---

## 2. Classification Key & Honest Implementation Status Definitions

### 2.1 Requirement Source Classification
- **`[ORIG]` Explicit Original Requirement:** Stated directly in `TN-LKSH-NC-BRD-FRD-001` §§1–67.
- **`[DER]` Derived Implementation Requirement:** Engineering mechanism added in Specs `01`–`07` to satisfy `[ORIG]` safely (e.g., transactional outbox, idempotency keys, `SELECT FOR UPDATE`, magic-byte MIME scanning).
- **`[ARCH]` Proposed Architectural Decision:** Structural choice recorded in `ADR-001`–`003` / Specs `01`–`07` (e.g., V4 freeze, modular monolith, `RadiologyPACSAdapter` boundary, Option B Sprints 0–12).
- **`[POL]` Hospital-Configurable Policy (Awaiting Approval):** Values intentionally not hardcoded until hospital management/clinical/finance sign-off (tariffs, discount limits, statutory payroll rates, clinical thresholds, retention periods, downtime forms).
- **`[COND]` Conditional External Integration:** Subject to hardware/vendor conformance, merchant accounts, statutory onboarding, or explicit dependency approval (§4.3 & §57).

### 2.2 Honest Implementation Status Taxonomy (§32)
Never treat HTML prototypes, mock fixtures, planned schema tables, or schema reservations as implemented production features:
1. `Identified` → `Designed` → `Reviewed` → `Approved`
2. `Backend Implemented` (partial/complete) → `Frontend Implemented` → `Frontend Integrated`
3. `Automated Tests Passed` → `E2E Verified` → `Hospital Accepted` | `Blocked` | `Deferred`

**Current Verified Repository State (2026-12-03):**
- **Foundation Partial Backend (`FR-IAM`, core `FR-ADM`, core `FR-SYS` audit/health):** `User`/`Role`/`Permission`/`Workspace`/`UserRole`/`WorkspaceGrant`/`UserSession`/`AuditEvent`/`HospitalProfile`/`Department`/`ServiceCatalog`/`Tariff`/`DocumentNumberSequence`/`SystemConfiguration`/`IntegrationOutbox`/`IntegrationInbox` models migrated (`25` Django migrations, `31` tables), `seed_demo` idempotent, `8` REST endpoints + `2` WS consumers implemented and tested (`pytest` IAM/WS security + `ruff` + `spectacular`). `MfaDevice`, `BreakGlassEvent`, `StaffInvitation`, `UserSession.permission_version`, and `ScopeType.ASSIGNED_PATIENT` are **schema-reserved / unimplemented**.
- **Frontend Shell:** V4 Gateway (`24` cards), department `PortalLogin`, `AuthContext` wired to `/api/v1/auth/*`, `PublicWebsitePage` static shell, and shared primitives implemented + `4` Vitest mocked specs passing; `WorkspaceView` tabs and `frontend/src/features/{administration,billing,clinical,diagnostics,pharmacy,portal}` contain placeholder previews / `.gitkeep` only. `frontend/src/lib/realtime/socket.ts` has types/URL builder only (no active WS subscription manager).
- **Clinical, Operational, Financial Modules (`FR-PAT`..`FR-RPT`):** **Zero domain models, domain APIs, or domain UI screens implemented yet** (`Sprint 1` `FR-PAT`/`FR-APT`/`FR-QUE` is ready for kickoff after review).

---

## 3. Non-Functional, Business, Security & Deliverable Coverage (`TN-LKSH-NC-BRD-FRD-001`)

| Source Block | Count | Canonical Trace Location | Current Implementation / Approval Status |
|---|---:|---|---|
| **Business Objectives (`BR-001`–`BR-015`)** | 15 | This matrix + `03` §1 & `05` | **Designed** across Specs `01`–`07`; runtime delivery staged across Option B Sprints 0–12 |
| **Business Rules (`BRL-001`–`BRL-020`)** | 20 | `03_roles_and_workflows.md` (Business Control Matrix) | `BRL-014`/`BRL-015` partially implemented in IAM/Audit; remaining clinical/financial rules **Designed** |
| **Non-Functional (`NFR-001`–`NFR-015`)** | 15 + 7 targets | `01` §14.1, `02` §36, `06` §12 | Proposed targets (`2s` UI / `1s` API p95, `99.9%`, `1h` RPO, `4h` RTO, `WCAG 2.2 AA`) are **`[POL]` unapproved targets**, not verified benchmarks |
| **Security & Privacy (`SEC-001`–`SEC-020`)** | 20 | `02` §35, `03` §§2–4, `07` §5 | Cookie/CSRF/Lockout/Session/Audit **Implemented** in `iam`+`audit`; HTTPS/MFA/BreakGlass/AV-Scan/SSE/Vuln-Scan **Designed/Pending** |
| **Compliance (§60)** | 15 areas | `03` §16 | DPDP Act 2023, ABDM, NMC, Telemedicine, NABH, BMW, Drugs, Blood Bank, Finance/Payroll rules require hospital legal/compliance validation |
| **Baseline Tests (`TC-001`–`TC-040`)** | 40 | `03_roles_and_workflows.md` §13.1 + `07` §7.4 (`TC-RAD-*`) | `TC-026`, `TC-027` (auth isolation), `TC-040` partially tested at IAM layer; rest **Planned** for Sprints 1–12 |
| **Project Deliverables (`DEL-001`–`DEL-024`)** | 24 | `05`, `06`, `option_b_master_implementation_plan.md` | Architecture/DB/API/Traceability docs (`DEL-012..014`, `024`) **In Review**; app/training/UAT deliverables pending Sprints 1–12 |
| **Missing Source §§68–70** | 3 | Blocked / Escalated (§6 below) | Present in `.docx` TOC only; body missing — requires client sign-off package before acceptance |

---

## 4. Complete 44-Module Traceability, Dependency & Status Matrix

*Lead Owners:* `A` = Member A (Backend/Integration Lead), `B` = Member B (Frontend/Design Lead; temporary Dec demo backend exceptions governed by `ADR-003` and `MEMBER_A.md` / `MEMBER_B.md`). Long-term Option B assigns backend API/DB to A and V4 frontend UI to B across Sprints 0–12 (`A/B` split in §3 & §6 below).

| § | Module ID | Name | Portal (`0..23`) | Eligible Roles | Spec `01` DB Entities | Spec `02` Ops | Mandatory Upstream Deps | Key Downstream Consumers | Option B Sprint (Dec Demo) | Current Status (§32) | Key Pending Policy / Approval (`[POL]` / `[COND]`) |
|---:|---|---|---:|---|---|---:|---|---|---|---|---|
| 9 | `FR-ADM` | Hospital Administration | `0` Administration | `R-01, R-16` | `hospital_profiles`, `departments`, `specializations`, `department_specializations`, `service_catalog`, `tariffs`, `document_number_sequences`, `system_configurations` | 8 | None | All 43 modules | **S0** (`P0`) | Models/seed **Tested**; Admin CRUD API & UI **Designed** | `[POL]` Logo, dept list, tariffs, numbering prefixes |
| 10 | `FR-IAM` | User Management & Access Control | `0` Administration | `R-01, R-16` (+ all roles auth) | `iam_users`, `iam_roles`, `iam_permissions`, `iam_role_permissions`, `iam_workspaces`, `iam_user_roles`, `iam_workspace_grants`, `iam_user_sessions`, `iam_staff_invitations`, `iam_mfa_devices`, `iam_break_glass_events` | 18 | `FR-ADM` | All 23 authenticated portals | **S0** (`P0`) | Auth/grants/WS/audit **Tested**; MFA/BG/Invite **Schema-Reserved** | `[POL]` MFA policy, break-glass approvers, timeout/lockout policy |
| 11 | `FR-PAT` | Patient Registration | `2` Reception | `R-05` (+ scoped read) | `patients`, `patient_identifiers`, `patient_guardians`, `patient_consents`, `patient_identity_merges` | 13 | `FR-ADM, FR-IAM` | `APT, QUE, OPD, EMR, ER, IPD, BIL, POR, RUR, MRD` | **S1** (`P0`) | **Contract Finalized** (`sprint1_reception_contracts.md`); awaiting S1 code | `[POL]` UHID format, merge authority, ABHA consent; `[COND]` ABDM |
| 12 | `FR-APT` | Appointment Management | `2` Reception | `R-05, R-03` | `doctor_profiles`, `doctor_schedules`, `appointments` | 14 | `FR-ADM, FR-PAT` | `QUE, OPD, POR, TEL, COM, WEB` | **S1** (`P0`) | **Contract Finalized** (`7` core routes); awaiting S1 code | `[POL]` Slot durations, holiday rules, overbooking override policy |
| 13 | `FR-QUE` | Queue & Token Management | `2` Reception | `R-05, R-03` | `queue_tokens` | 11 | `FR-APT, FR-PAT` | `OPD, COM` | **S1** (`P0`) | **Contract Finalized** (`8` routes + zero-PHI WS); awaiting S1 code | `[POL]` Token reset/recall rules, language announcement prefs |
| 14 | `FR-OPD` | Outpatient Department | `3` Doctor | `R-03` | `encounters`, `clinical_notes`, `clinical_note_versions`, `vital_signs` | 12 | `FR-PAT, FR-APT, FR-QUE` | `EMR, RX, LAB, RAD, IPD, BIL` | **S2** (`P0`) | **Designed**; Demo `P0` target | `[POL]` Structured specialty clinical templates, consultation fees |
| 15 | `FR-EMR` | Electronic Medical Records | `3` Doctor | `R-03, R-04, R-09` (scoped) | `clinical_diagnoses`, `clinical_notes`, `clinical_note_versions`, `patient_allergies`, `document_files` | 8 | `FR-PAT, FR-OPD` | `RX, ER, IPD, LAB, RAD, DIE, POR, MRD` | **S2** OPD + **S3** RAD + **S5** IPD (`P0`) | **Designed** | `[POL]` ICD coding standard, amendment reason taxonomy, retention |
| 16 | `FR-RX` | Prescription Management | `3` Doctor | `R-03` sign; `R-06` read | `prescriptions`, `prescription_items` | 9 | `FR-OPD, FR-EMR` (+ `FR-PHM` medicine catalog ref) | `PHM, NUR, POR` | **S2** (`P0`) | **Designed** | `[POL]` Formulary, controlled-drug flags, allergy severity alerts |
| 17 | `FR-ER` | Emergency & Casualty | `4` Emergency | `R-03, R-04, R-05` scoped | `emergency_encounters`, `triage_records` | 9 | `FR-IAM, FR-PAT` (temp ID allowed; **never blocked by BIL/PAY**) | `IPD, EMR, LAB, RAD, AMB, BIL` | **S5** (`P2` demo preview) | **Designed / Preview** | `[POL]` Hospital triage categories/red-flag protocols, MLC form rules |
| 18 | `FR-IPD` | Inpatient Department | `6` IPD | `R-03, R-04, R-05` scoped | `admissions` | 10 | `FR-PAT, FR-OPD/ER, FR-BED` | `NUR, ICU, OT, MAT, LAB, RAD, DIE, BIL, MRD` | **S5** (`P2` demo preview) | **Designed / Preview** | `[POL]` Admission advance/billing hold policy, discharge checklist |
| 19 | `FR-BED` | Ward & Bed Management | `6` IPD | `R-03, R-04, R-05` scoped | `wards`, `rooms`, `beds`, `bed_allocations`, `bed_transfers` | 8 | `FR-ADM, FR-PAT` (+ `FR-HSK` cleaning contract) | `IPD, ICU, HSK` | **S5** (`P2` demo preview) | **Designed / Preview** | `[POL]` Bed categories, room tariffs, isolation/cleaning turnaround rules |
| 20 | `FR-NUR` | Nursing Management | `5` Nursing | `R-04` | `nursing_assessments`, `nursing_notes`, `care_plans`, `medication_administrations` | 12 | `FR-IPD, FR-RX` | `IPD, ICU, MAT, DIE` | **S5** (`P2` demo preview) | **Designed / Preview** | `[POL]` Observation thresholds, fall/pain scales, escalation rules |
| 21 | `FR-ICU` | Intensive Care Unit | `7` ICU | `R-03, R-04` ICU | `icu_observations` | 10 | `FR-IPD, FR-BED, FR-NUR` | `EMR, BIL` | **S6** (`P2` demo preview) | **Designed / Preview** | `[POL]` Critical flowsheet intervals; `[COND]` ICU monitor interfaces |
| 22 | `FR-OT` | Operation Theatre | `8` Operation Theatre | `R-03, R-04` OT | `ot_schedules`, `surgical_checklists` | 12 | `FR-IPD, FR-BED` (+ `FR-CSSD` contract, `FR-INV`) | `IPD, BIL, INV, CSSD` | **S6** (`P2` demo preview) | **Designed / Preview** | `[POL]` WHO/hospital safety checklist, OT cancellation & override rules |
| 23 | `FR-MAT` | Maternity & Newborn | `9` Maternity | `R-03, R-04` Mat | `maternity_records`, `newborn_records` | 7 | `FR-IPD, FR-NUR, FR-PAT` | `PAT, EMR, BIL` | **S6** (`P2` demo preview) | **Designed / Preview** | `[POL]` Delivery register fields, birth notification rules |
| 24 | `FR-LAB` | Laboratory Info System | `10` Laboratory | `R-07` process; `R-08` approve/release | `lab_tests`, `lab_orders`, `lab_order_items`, `lab_samples`, `lab_results`, `lab_result_approvals`, `document_files` | 17 | `FR-OPD/ER/IPD, FR-EMR` (+ `FR-BIL` charge contract) | `EMR, POR, BIL, RPT` | **S3** (Dec demo `P0` slice) | **Designed** | `[POL]` Reference ranges, critical value thresholds; `[COND]` Analyzer LIS, barcode printer |
| 25 | `FR-RAD` | Radiology Management | `11` Radiology | `R-09` approve/release (+ configured radiology staff) | `radiology_modalities`, `radiology_services`, `radiology_orders`, `radiology_attachments` (`document_files`), `radiology_reports`, `radiology_report_approvals`, `radiology_dicom_studies` (`[COND]`) | 21 | `FR-OPD/ER/IPD, FR-EMR` (+ `FR-BIL` charge contract, `FR-SYS` docs) | `EMR, POR, BIL, COM, MRD, RPT` | **S3 (Complete)** (`P2` demo preview) | **Designed & Reconciled (Spec 07)** | `[POL]` Prep instructions, upload size/count defaults, retention, billing trigger; `[COND]` PACS/DICOM (`Orthanc`/`OHIF`/`pydicom`) |
| 26 | `FR-PHM` | Pharmacy Management | `13` Pharmacy | `R-06` | `medicines`, `medicine_batches`, `dispensing_records`, `dispensing_items` | 17 | `FR-RX, FR-INV` (+ `FR-BIL` charge contract) | `BIL, FIN, RPT` | **S3** (`P0` demo slice) | **Designed** | `[POL]` Controlled drug rules, substitution/return policy; `[COND]` Thermal printer |
| 27 | `FR-BBK` | Blood Bank Management | `12` Blood Bank | Approved qualified roles (`03` §2.2) | `blood_units`, `blood_requests`, `blood_compatibility_records`, `blood_issues` | 14 | `FR-IPD, FR-LAB` | `OT, ICU, BIL` | **S6** (`P2` demo preview) | **Designed / Preview** | `[POL]` Licensed blood bank vs storage SOPs, cross-match/issue approvals |
| 28 | `FR-BIL` | Billing & Invoicing | `14` Billing | `R-10` | `invoices`, `invoice_items`, `discount_approvals`, `credit_debit_notes`, `integration_inbox` | 18 | `FR-ADM, FR-PAT` + charge events (`OPD, LAB, RAD, PHM, IPD`) | `PAY, INS, GOV, FIN, POR, RPT` | **S4** (Demo `P0` slice; contract in S1/S3) | **Designed** (`billing` tab has hardcoded preview row in `WorkspaceView.tsx`) | `[POL]` Tariffs, GST/tax exemptions, concession/discount authority matrix |
| 29 | `FR-PAY` | Payments & Refunds | `14` Billing | `R-10, R-11` | `payments`, `payment_allocations`, `refunds`, `cash_counters`, `cash_counter_sessions` | 13 | `FR-BIL` | `INS, FIN, POR, RPT` | **S4** (`P0` demo simulated slice) | **Designed** | `[POL]` Refund approval thresholds, counter reconciliation; `[COND]` Payment gateway |
| 30 | `FR-INS` | Insurance & TPA | `15` Insurance | `R-10, R-11` scoped | `01` §8.16 (`insurers`, `tpas`, `policies`, `pre_authorizations`, `claims`, `settlements`) | 10 | `FR-BIL, FR-PAY, FR-PAT` | `GOV, FIN, RPT` | **S4** (`P2` demo preview) | **Designed / Preview** | `[POL]` Cashless/co-pay rules; `[COND]` Insurer/TPA portal APIs |
| 31 | `FR-GOV` | Government Healthcare Schemes | `15` Insurance | `R-10, R-11` scoped | `01` §8.16 (`schemes`, `scheme_packages`, `scheme_beneficiaries`, `scheme_claims`) | 5 | `FR-INS, FR-PAT, FR-BIL` | `FIN, RPT` | **S4** (`P2` demo preview) | **Designed / Preview** | `[POL]` Hospital empanelment & PM-JAY/state schemes; `[COND]` External scheme portals |
| 32 | `FR-FIN` | Finance & Accounting | `16` Finance | `R-11` | `01` §8.17 (`accounts`, `journals`, `journal_lines`, `vouchers`, `expenses`, `financial_periods`) | 16 | `FR-BIL, FR-PAY, FR-INS, FR-GOV, FR-PRO, FR-PRL` | `RPT` | **S7** (posting contract in S4) (`P2` preview) | **Designed / Preview** | `[POL]` Chart of accounts, fiscal periods; `[COND]` External accounting export |
| 33 | `FR-HR` | Human Resource Management | `17` HRMS | `R-12` | `01` §8.18 (`employees`, `qualifications`, `registrations`, `employee_documents`, `onboarding_requests`) | 9 | `FR-ADM, FR-IAM` | `ATT, PRL, IAM` | **S7** (`P2` demo preview) | **Designed / Preview** | `[POL]` Credential/registration renewal alerts, HR document retention |
| 34 | `FR-ATT` | Attendance & Shift | `17` HRMS | `R-12` + supervisors | `01` §8.18 (`shifts`, `shift_assignments`, `rosters`, `attendance_logs`, `leave_requests`) | 9 | `FR-HR` | `PRL` | **S7** (`P2` demo preview) | **Designed / Preview** | `[POL]` Shift/overtime/leave approval rules; `[COND]` Biometric devices |
| 35 | `FR-PRL` | Payroll Management | `17` HRMS | `R-12` prep; `R-11/R-02` approve | `01` §8.18 (`salary_structures`, `payroll_runs`, `payroll_items`, `payslips`) | 8 | `FR-HR, FR-ATT` (+ `FR-FIN` posting contract) | `FIN, RPT` | **S7** (`P2` demo preview) | **Designed / Preview** | `[POL]` PF/ESI/PT/TDS statutory applicability & effective dates |
| 36 | `FR-PRO` | Procurement Management | `18` Supply Chain | `R-13, R-11` | `01` §8.19 (`suppliers`, `purchase_requisitions`, `purchase_orders`, `goods_receipts`, `supplier_invoices`) | 11 | `FR-ADM, FR-INV` (+ `FR-FIN` contract) | `INV, FIN, AST` | **S8** (`P2` demo preview) | **Designed / Preview** | `[POL]` PO approval limits, vendor quotation rules, 3-way match tolerances |
| 37 | `FR-INV` | Inventory Management | `18` Supply Chain | `R-13` | `stores`, `stock_transactions`, `01` §8.19 (`items`, `stock_batches`, `stock_movements`) | 11 | `FR-ADM` | `PHM, OT, PRO, AST, CSSD, RPT` | **S3** (core) + **S8** (full) (`P0` in register; portal `P2` conflict noted) | **Designed** | `[POL]` Reorder levels, adjustment approval thresholds |
| 38 | `FR-AST` | Asset & Equipment | `19` Facilities | `R-13` / Maint role | `01` §8.20 (`assets`, `amc_contracts`, `maintenance_schedules`, `calibrations`, `breakdowns`) | 5 | `FR-ADM, FR-INV, FR-PRO` | `RPT, COM` | **S8** (`P2` demo preview) | **Designed / Preview** | `[POL]` Calibration frequencies, depreciation rules |
| 39 | `FR-HSK` | Housekeeping & Laundry | `19` Facilities | Facilities roles | `01` §8.20 (`cleaning_tasks`, `linen_inventory`, `laundry_records`) | 4 | `FR-BED` (handover contract in S5) | `BED` | **S8** (`P2` demo preview) | **Designed / Preview** | `[POL]` Discharge room cleaning checklist & clearance sign-off |
| 40 | `FR-DIE` | Dietary & Kitchen | `19` Facilities | Dietary / `R-04` | `01` §8.20 (`diet_categories`, `diet_orders`, `meal_schedules`) | 3 | `FR-IPD, FR-NUR, FR-EMR` (allergies) | `IPD` | **S8** (`P2` demo preview) | **Designed / Preview** | `[POL]` Therapeutic diet catalogue & meal schedule windows |
| 41 | `FR-CSSD` | Central Sterile Services | `19` Facilities | CSSD role | `01` §8.20 (`instruments`, `sterilization_batches`, `sterile_issues`) | 3 | `FR-INV` | `OT` | **S8** (contract in S6) (`P2` demo preview) | **Designed / Preview** | `[POL]` Sterilization cycle indicators, recall SOPs |
| 42 | `FR-AMB` | Ambulance Management | `4` Emergency | ER / dispatch role | `01` §7.47 (`ambulances`, `ambulance_requests`, `ambulance_trips`) | 5 | `FR-ER, FR-PAT` (+ `FR-BIL` charge) | `BIL, RPT` | **S9** (`P2` demo preview) | **Designed / Preview** | `[POL]` Ambulance tariff tiers, crew handover protocol |
| 43 | `FR-MOR` | Mortuary Management | `19` Facilities (UI) / `20` MRD (custody) | Approved custodian | `01` §7.47 (`mortuary_cases`, `mortuary_releases`) | 5 | `FR-IPD, FR-PAT` | `BIL, MRD` | **S9** (`P2` demo preview) | **Designed / Preview** | `[POL]` **Confirm Portal 19 vs 20 placement**, MLC & release verification rules |
| 44 | `FR-POR` | Patient Portal | `22` Patient | `R-14` | `01` §8.21 (`portal_enrolments`, `portal_consents`, `access_delegations`) | 11 | `FR-PAT, FR-APT, FR-LAB, FR-RAD, FR-RX, FR-BIL, FR-PAY` | Self-service patients | **S10** (`P1` optional preview) | **Designed** (portal login `demo.patient` tested; tabs placeholder) | `[POL]` Enrolment identity verification, dependent/proxy rules, online payment |
| 45 | `FR-TEL` | Telemedicine | `3` Doctor (+ `22` Patient entry) | `R-03, R-14` | `01` §7.47 (`telemedicine_sessions`, `telemedicine_participants`) | 8 | `FR-OPD, FR-EMR, FR-POR, FR-RX` | `BIL, COM` | **S10** (`P2` demo preview) | **Designed / Preview** | `[POL]` NMC telemedicine consent/Rx limits; `[COND]` Video SDK |
| 46 | `FR-COM` | Communication & Notifications | `0` Administration | `R-01` / automated | `01` §8.21 (`notification_templates`, `notifications`, `delivery_logs`) | 8 | `FR-IAM` (+ `integration_outbox`) | All clinical/apt/billing/inv alerts | **S10** (contract in S2) (`P1`) | **Designed** | `[POL]` Opt-in consent, `te`/`en` templates; `[COND]` SMS/WhatsApp/Email |
| 47 | `FR-RUR` | Rural Healthcare & Access | `2` Reception | `R-05` / outreach | `01` §7.47 (`outreach_events`, `assisted_registrations`, `referral_records`) | 5 | `FR-PAT, FR-APT, FR-QUE` | `PAT, RPT` | **S9** (`P2` demo preview) | **Designed / Preview** | `[POL]` Regional translations, village lists, health camp & downtime forms |
| 48 | `FR-MRD` | Medical Records Dept | `20` Medical Records | MRD custodian | `01` §7.47 (`medical_record_requests`, `medical_record_releases`, `medical_record_index`) | 6 | `FR-EMR, FR-IPD, FR-LAB, FR-RAD` | `SYS` audit/retention | **S9** (`P2` demo preview) | **Designed / Preview** | `[POL]` Legal disclosure approvals, retention & destruction schedule |
| 49 | `FR-QLT` | Quality & Incident Mgmt | `21` Quality | Quality role / reporters | `01` §8.21 (`feedback`, `complaints`, `incidents`, `corrective_actions`, `quality_audits`) | 8 | `FR-IAM, FR-IPD` | `RPT` | **S11** (`P2` demo preview) | **Designed / Preview** | `[POL]` NABH quality indicators, CAPA SLA targets |
| 50 | `FR-RPT` | Management Dashboards & Reports | `1` Management | `R-02` (+ dept scoped) | `clinical_report_snapshots` + `01` §8.22 (`executive_report_snapshots`, `report_jobs`) | 23 | All active operational ledgers | Management / Dept heads | **S11** (`P1` summary optional) | **Designed** | `[POL]` Official KPI definitions, scheduled export permissions |
| 51 | `FR-WEB` | Hospital Website | `23` Public Website | Anonymous (`R-01` CMS) | `01` §8.21 (`website_pages`, `health_packages`, `public_appointment_requests`) | 13 | `FR-ADM` (depts/doctors) | `APT` (`requested`) | **S10** (`P1` static in S2) | Static `PublicWebsitePage.tsx` shell; CMS API **Designed** | `[POL]` Official hospital branding, legal terms, doctors/packages copy |
| 52 | `FR-SYS` | Administration, Audit & Backup | `0` Administration | `R-01, R-15, R-16` | `audit_events`, `integration_outbox`, `integration_inbox`, `system_configurations`, `backup_records` | 16 | `FR-IAM` | Platform reliability & audit | **S0** (probes/audit) + **S12** (`P0`) | `/api/health/`, `/api/ready/`, `AuditEvent` **Tested**; backup/restore endpoints **Designed** | `[POL]` Confirmed RPO/RTO, backup encryption key mgmt, downtime SOPs |

---

## 5. Module Dependency Diagram (Centralized Modular Monolith)

Solid arrows (`-->`) denote **mandatory structural/implementation prerequisites**; dashed arrows (`-.->`) denote **asynchronous events, outbox/inbox charge/notification contracts, or runtime cross-module reads** that avoid circular dependencies.

```mermaid
flowchart LR
  subgraph Foundation["Sprint 0: Shared Platform Core"]
    ADM["FR-ADM Masters & Tariffs"] --> IAM["FR-IAM Auth, Roles & Grants"]
    IAM --> SYS["FR-SYS Audit, Outbox & Backup"]
  end

  subgraph FrontDesk["Sprint 1: Identity, Scheduling & Queue"]
    PAT["FR-PAT UHID & Demographics"] --> APT["FR-APT Appointments"]
    APT --> QUE["FR-QUE Queue & Tokens"]
  end

  subgraph Outpatient["Sprint 2: Outpatient & Clinical Core"]
    OPD["FR-OPD Consultations"] --> EMR["FR-EMR Longitudinal Record"]
    OPD --> RX["FR-RX Prescriptions"]
  end

  subgraph DiagPharm["Sprint 3: Diagnostics, Dispensing & Stock"]
    INV["FR-INV Inventory Ledger"] --> PHM["FR-PHM Pharmacy Dispensing"]
    LAB["FR-LAB Laboratory"]
    RAD["FR-RAD Radiology (Spec 07)"]
  end

  subgraph Revenue["Sprint 4: Revenue Cycle (Event Consumers)"]
    BIL["FR-BIL Billing (billing.charge_requested.v1)"] --> PAY["FR-PAY Payments & Refunds"]
    BIL --> INS["FR-INS Insurance & TPA"]
    INS --> GOV["FR-GOV Govt Schemes"]
  end

  subgraph AcuteCare["Sprint 5-6: ER, Inpatient & Specialty"]
    ER["FR-ER Emergency (No Pre-Pay Gate)"]
    BED["FR-BED Ward & Bed Lock"] --> IPD["FR-IPD Admissions & Discharge"]
    IPD --> NUR["FR-NUR Nursing & MAR"]
    IPD --> ICU["FR-ICU Critical Care"]
    IPD --> OT["FR-OT Operation Theatre"]
    IPD --> MAT["FR-MAT Maternity & Newborn"]
    LAB --> BBK["FR-BBK Blood Bank"]
  end

  subgraph Enterprise["Sprint 7-8: Workforce, Finance & Facilities"]
    HR["FR-HR Employees"] --> ATT["FR-ATT Attendance"]
    HR --> PRL["FR-PRL Payroll"]
    ATT --> PRL
    PRO["FR-PRO Procurement"] -.-> INV
    FIN["FR-FIN General Ledger"]
    CSSD["FR-CSSD Sterile Batches"] -.-> OT
    HSK["FR-HSK Bed Cleaning Release"] -.-> BED
    NUR --> DIE["FR-DIE Dietary"]
    INV --> AST["FR-AST Biomedical Assets"]
  end

  subgraph Engagement["Sprint 9-11: Outreach, Portal & Governance"]
    POR["FR-POR Patient Portal (Released Only)"]
    WEB["FR-WEB Public Website"] -.-> APT
    COM["FR-COM Notifications"]
    MRD["FR-MRD Medical Records"]
    QLT["FR-QLT Quality & Incidents"]
    RPT["FR-RPT Analytics & Reports"]
  end

  IAM --> PAT
  PAT --> OPD
  RX -.-> PHM
  OPD -.-> LAB
  OPD -.-> RAD
  ER -.-> LAB
  ER -.-> RAD
  IPD -.-> LAB
  IPD -.-> RAD
  LAB -.-> EMR
  RAD -.-> EMR
  LAB -.-> BIL
  RAD -.-> BIL
  PHM -.-> BIL
  IPD -.-> BIL
  ER -.-> BIL
  BIL -.-> FIN
  PAY -.-> FIN
  PRL -.-> FIN
  PRO -.-> FIN
  EMR -.-> POR
  LAB -.-> POR
  RAD -.-> POR
  BIL -.-> POR
  EMR --> MRD
  SYS -.-> COM
  BIL -.-> RPT
  EMR -.-> RPT
```

### Circular Dependency Resolution Rules (Modular Monolith Boundaries)
1. **Clinical ↔ Billing (`OPD`/`LAB`/`RAD`/`PHM`/`IPD` ↔ `FR-BIL`):** Clinical modules emit `billing.charge_requested.v1` post-commit via `IntegrationOutbox`; `FR-BIL` reconciles tariffs and writes `invoices`/`invoice_items` via `IntegrationInbox`. Zero direct cross-app DB writes.
2. **Bed Turnover (`FR-IPD` ↔ `FR-BED` ↔ `FR-HSK`):** `FR-BED` owns bed occupancy state; discharge triggers an asynchronous cleaning task event consumed by `FR-HSK`; completion marks bed ready for `FR-BED` availability transition (`available`). Defined via contract in Sprint 5 before full `FR-HSK` UI in Sprint 8.
3. **Emergency Stabilization vs Billing (`FR-ER` ↔ `FR-PAT`/`FR-BIL`):** `FR-ER` must run against a temporary emergency identifier with zero registration/billing blocking (`BRL-013`). Identity reconciliation (`PAT`) and post-care charge events (`BIL`) occur asynchronously afterwards.
4. **OT Sterile Sets (`FR-OT` ↔ `FR-CSSD`):** `FR-OT` consumes sterile batch release reference via shared sterile-supply service contract defined in Sprint 6 prior to full Sprint 8 CSSD screens.
5. **HR Onboarding (`FR-HR` ↔ `FR-IAM`):** `FR-HR` creates `employees` & requests onboarding; `R-01`/`R-16` approves role/department/workspace grants in `FR-IAM`. HR cannot silently activate IAM privileges without IAM approval.

---

## 6. Hospital Approval & Unresolved Requirements Register (`[POL]` / `[COND]`)

Developers **must not** hardcode guessed clinical, financial, or statutory values for the items below. All remain configurable or blocked pending formal sign-off by Lakshmi Kishore Super Speciality Hospital:

| Category | Unresolved Item / Gap | Affected Modules | Required Hospital / External Owner | Target Resolution Gate |
|---|---|---|---|---|
| **Missing Source Sections** | **BRD/FRD §§68–70 (`Client Requirements Confirmation`, `Change Management`, `Client Approval & Sign-Off`)** exist in `.docx` TOC but have empty/missing body in `LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx` | All 44 modules | Hospital Management & Technext Lead | Prior to UAT / Milestone Sign-off |
| **Role & Portal Ambiguities** | 1) No dedicated `Radiology Technologist` role in 16 baseline roles (`R-09` is Radiologist); confirm permission bundle vs role extension.<br>2) `FR-MOR` is mapped to Portal `19` (`Facilities`) in `module_register.csv` / `NextCare_V4_traceability.md` vs Portal `20` (`Medical Records`) narrative in Specs `03`/`04`.<br>3) `FR-INV` is `P0` in `module_register.csv` while Portal `18` (`Supply Chain`) is `P2` preview in `portals.ts`. | `FR-RAD`, `FR-MOR`, `FR-MRD`, `FR-INV` | Hospital Administrator & Medical Superintendent | Before Sprint 3 / Sprint 9 start |
| **Clinical Rules (`[POL]`)** | Lab reference ranges & critical value thresholds; ER triage protocol; radiology contrast/fasting prep policies; Rx clinical allergy/interaction alert lists; fall/pain/nursing escalation thresholds; WHO OT surgical checklist & blood compatibility SOPs; approved clinical coding (`ICD-10/11`, `SNOMED`) | `OPD, EMR, RX, ER, NUR, ICU, OT, MAT, LAB, RAD, BBK` | Medical Superintendent, Dept Heads, Nursing Supt | Before clinical go-live of each sprint |
| **Financial & Statutory (`[POL]`)** | Official department/service tariff master (`INR`); GST/tax exemption rules; discount/concession approval thresholds; refund limit rules; cash counter reconciliation SOPs; PO approval hierarchy; Chart of Accounts; PF/ESI/PT/TDS payroll statutory rules | `ADM, BIL, PAY, FIN, PRO, PRL` | Hospital Director & Finance Head | Before Sprints 4, 7, 8 |
| **Security, IAM & Privacy (`[POL]`)** | Privileged MFA enforcement policy (`R-01, R-02, R-11, R-16`?); emergency break-glass eligibility, TTL, and audit reviewer; password rotation/session timeout policy; medical record retention & disposal schedule; radiology attachment size/count/virus scan policy | `IAM, RAD, MRD, SYS` | Hospital IT, Security Lead & Management | Before Sprints 3, 10, 12 |
| **Infrastructure & DR (`[POL]`)** | Official approval of RPO (`≤1h`), RTO (`≤4h`), `99.9%` availability, p95 (`1s` API / `2s` UI), `WCAG 2.2 AA`, hosting model (Cloud vs On-Prem), SSL/TLS domain, backup vault location, downtime paper form templates, approved Telugu UI glossary | `SYS, RUR, WEB, ALL` | Hospital Management & Hospital IT | Before Sprint 12 / Production |
| **External Integrations (`[COND]`)** | PACS/DICOM (`Orthanc`, `OHIF`, `Cornerstone3D`, `pydicom` + scanner conformance statements); SMS/WhatsApp/Email DLT/BSP providers; Payment gateway merchant specs; ABDM/ABHA onboarding; Lab analyzers; Biometric attendance devices; Insurance/TPA & PM-JAY/State portals; Barcode/thermal printers | `PAT, LAB, RAD, PAY, INS, GOV, ATT, COM, TEL` | External Vendors + Hospital IT + Project Owner (for new dependencies) | Separate integration change request per vendor |
