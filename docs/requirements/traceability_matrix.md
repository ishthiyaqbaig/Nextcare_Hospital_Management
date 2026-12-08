# NextCare Canonical Requirements Traceability, Dependency & Approval Register

> **Authoritative Source:** `TN-LKSH-NC-BRD-FRD-001` v1.0 (local private `.docx` ignored by Git per [docs/requirements/README.md](README.md))<br>
> **Task:** 03E-R Domain-Based Full-Stack Reconciliation (`22` Developer A / `22` Developer B) | **Baseline:** NextCare V4 (`nextcare_v4_revised.html`, `ADR-001`–`003`) | **Register:** [module_register.csv](../module_register.csv) | **Contracts:** [integration_register.md](../../contracts/events/integration_register.md)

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
- **`[ARCH]` Proposed Architectural Decision:** Structural choice recorded in `ADR-001`–`003` / Specs `01`–`07` (e.g., V4 freeze, modular monolith, `RadiologyPACSAdapter` boundary, Option B Phases 0–9).
- **`[POL]` Hospital-Configurable Policy (Awaiting Approval):** Values intentionally not hardcoded until hospital management/clinical/finance sign-off (tariffs, discount limits, statutory payroll rates, clinical thresholds, retention periods, downtime forms).
- **`[COND]` Conditional External Integration:** Subject to hardware/vendor conformance, merchant accounts, statutory onboarding, or explicit dependency approval (§4.3 & §57).

### 2.2 Honest Implementation Status Taxonomy (§32)
Never treat HTML prototypes, mock fixtures, planned schema tables, or schema reservations as implemented production features:
1. `Identified` → `Designed` → `Reviewed` → `Approved`
2. `Backend Implemented` (partial/complete) → `Frontend Implemented` → `Frontend Integrated`
3. `Automated Tests Passed` → `E2E Verified` → `Hospital Accepted` | `Blocked` | `Deferred`

**Current Verified Repository State (`91d89e2ff7c2ec04f0ca6ad7e1191124a2ef9def`, `2026-12-04`):**
- **Foundation Partial Backend (`FR-IAM`, core `FR-ADM`, core `FR-SYS` audit/health):** `User`/`Role`/`Permission`/`Workspace`/`UserRole`/`WorkspaceGrant`/`UserSession`/`AuditEvent`/`HospitalProfile`/`Department`/`ServiceCatalog`/`Tariff`/`DocumentNumberSequence`/`SystemConfiguration`/`IntegrationOutbox`/`IntegrationInbox` models migrated (`25` Django migrations, `31` physical tables, `315` constraints, `32` FKs), `seed_demo` idempotent, `8` REST endpoints + `2` WS consumers implemented and tested (**`10` pytest tests passing** on `91d89e2` vs historical `2026-12-03` notes). `MfaDevice`, `BreakGlassEvent`, `StaffInvitation`, `UserSession.permission_version`, and `ScopeType.ASSIGNED_PATIENT` remain **schema-reserved / unimplemented**; **`SCH-01`** remains an unimplemented mandatory Phase 1 gate (`P01-A-CP02`).
- **Frontend Shell:** V4 Gateway (`24` cards), department `PortalLogin`, `AuthContext` + `authContextHelpers.ts` wired to `/api/v1/auth/*`, `PublicWebsitePage` static shell, and shared primitives implemented (Revised V4 with zero JS motion toggles; **`6` Vitest specs passing** on `91d89e2` vs historical `4` Vitest notes); `WorkspaceView` tabs and `frontend/src/features/{administration,billing,clinical,diagnostics,pharmacy,portal}` contain placeholder previews / `.gitkeep` only. `frontend/src/lib/realtime/socket.ts` has types/URL builder only (no active WS subscription client yet).
- **Clinical, Operational, Financial Modules (`FR-PAT`..`FR-RPT`):** **Zero domain models, domain APIs, or domain UI screens implemented yet** (Sprint 1 contract drafts reconciled in `contracts/openapi/sprint1_reception_contracts.md` & `sprint1_admin_billing_contracts.md`, awaiting joint `G2` review).

---

## 3. Non-Functional, Business, Security & Deliverable Coverage (`TN-LKSH-NC-BRD-FRD-001`)

| Source Block | Count | Canonical Trace Location | Current Implementation / Approval Status |
|---|---:|---|---|
| **Business Objectives (`BR-001`–`BR-015`)** | 15 | This matrix + `03` §1 & `05` | **Designed** across Specs `01`–`07`; runtime delivery staged across Option B Phases 0–9 |
| **Business Rules (`BRL-001`–`BRL-020`)** | 20 | `03_roles_and_workflows.md` (Business Control Matrix) | `BRL-014`/`BRL-015` partially implemented in IAM/Audit; remaining clinical/financial rules **Designed** |
| **Non-Functional (`NFR-001`–`NFR-015`)** | 15 + 7 targets | `01` §14.1, `02` §36, `06` §12 | Proposed targets (`2s` UI / `1s` API p95, `99.9%`, `1h` RPO, `4h` RTO, `WCAG 2.2 AA`) are **`[POL]` unapproved targets**, not verified benchmarks |
| **Security & Privacy (`SEC-001`–`SEC-020`)** | 20 | `02` §35, `03` §§2–4, `07` §5 | Cookie/CSRF/Lockout/Session/Audit **Implemented** in `iam`+`audit`; HTTPS/MFA/BreakGlass/AV-Scan/SSE/Vuln-Scan **Designed/Pending** |
| **Compliance (§60)** | 15 areas | `03` §16 | DPDP Act 2023, ABDM, NMC, Telemedicine, NABH, BMW, Drugs, Blood Bank, Finance/Payroll rules require hospital legal/compliance validation |
| **Baseline Tests (`TC-001`–`TC-040`)** | 40 | `03_roles_and_workflows.md` §13.1 + `07` §7.4 (`TC-RAD-*`) | `TC-026`, `TC-027` (auth isolation), `TC-040` partially tested at IAM layer; rest **Planned** for Phases 1–9 |
| **Project Deliverables (`DEL-001`–`DEL-024`)** | 24 | `05`, `06`, `option_b_master_implementation_plan.md` | Architecture/DB/API/Traceability docs (`DEL-012..014`, `024`) **In Review**; app/training/UAT deliverables pending Phases 1–9 |
| **Missing Source §§68–70** | 3 | Blocked / Escalated (§6 below) | Present in `.docx` TOC only; body missing — requires client sign-off package before acceptance |

---

## 4. Complete 44-Module Ownership, Dependency, Effort & Critical Path Matrix (`Task 03E-R` / `Task 04A.1`)

*Domain-Based Full-Stack Owners:* **`A` = Developer A (`@ishthiyaqbaig`, `22` modules):** ERP & Shared Backend (`FR-ADM`, `FR-IAM`, `FR-SYS`, Revenue/Finance, HR/Payroll, Procurement/Inventory/Assets, Facilities, Ambulance/Mortuary, Comms, Quality, Reporting) + shared `backend/config/`, IAM/security, outbox/Celery, Python deps, migration review. **`B` = Developer B (`@Abhiramtshetty`, `22` modules):** Clinical HMS & Shared Frontend Foundation (`FR-PAT`..`FR-BBK`, `FR-POR`, `FR-TEL`, `FR-RUR`, `FR-MRD`, `FR-WEB`) + shared V4 React shell, components, API/WS client, `npm` deps.
*Dependency Classification (`Task 04A.1` §6):* **`I`** = Independent after Phase 0 foundation; **`C`** = Contract-dependent (develops cleanly against locked schema/outbox contract); **`H`** = Hard implementation dependency (requires upstream schema/service live before E2E flow); **`X`** = Cross-developer integration (`A ↔ B` boundary). Effort Size: `S` (1–2 days full-stack), `M` (3–5 days), `L` (6–9 days), `XL` (10–14 days).

| § | Module ID | Name | Owner | Phase | Effort | Dep Class | Portal (`0..23`) & Roles | Spec `01` DB Entities & Cross-Module Integration | Upstream Deps | Downstream Consumers | Security / Audit & Acceptance (`TC-*`) | Current Status & Pending `[POL]`/`[COND]` |
|---:|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 | `FR-ADM` | Hospital Administration | `A` | `0` | `M` | `H` | `0` Admin (`R-01, R-16`) | `hospital_profiles`, `departments`, `specializations`, `service_catalog`, `tariffs`, `document_number_sequences`, `system_configurations` (`INT-13`) | None | All 43 modules | `AuditEvent` before/after; `TC-ADM` / seed + CRUD | Models/seed **Tested**; Admin CRUD API & UI **Phase 0/1** (`[POL]` logo, depts, tariffs, sequences) |
| 10 | `FR-IAM` | User Management & Access Control | `A` | `0` | `XL` | `H` | `0` Admin (`R-01, R-16` + all) | `iam_users`, `iam_roles`, `iam_permissions`, `iam_workspaces`, `iam_user_roles`, `iam_workspace_grants`, `iam_user_sessions`, `iam_staff_invitations`, `iam_mfa_devices`, `iam_break_glass_events` (`INT-13`) | `FR-ADM` | All 23 auth portals | `CTL-01..03`, `SEC-01..05`; `TC-026`, `TC-027`, `TC-040` | Auth/grants/WS/audit **Tested**; MFA/BG/Invite **Phase 7/9** (`[POL]` MFA, lockout, break-glass) |
| 11 | `FR-PAT` | Patient Registration | `B` | `1` | `L` | `H / X` | `2` Reception (`R-05` + scoped) | `patients`, `patient_identifiers`, `patient_guardians`, `patient_consents`, `patient_identity_merges` (`INT-01` -> `BIL`) | `ADM, IAM` | `APT, QUE, OPD, EMR, ER, IPD, BIL, POR, RUR, MRD` | Optional phone/email, mandatory `Idempotency-Key` (`G2-F03`), no auto-merge; `TC-001`..`003`, `TC-040` | **`CON-DRAFT`** (`5` core, pending `G2`); **Phase 1** (`[POL]` UHID format, merge rules; `[COND]` ABDM) |
| 12 | `FR-APT` | Appointment Management | `B` | `1` | `M` | `H / X` | `2` Reception (`R-05, R-03`) | `doctor_profiles`, `doctor_schedules`, `appointments` (`INT-10A` -> `COM`) | `ADM, PAT` | `QUE, OPD, POR, TEL, COM, WEB` | `select_for_update` slot lock (`409`), mandatory `Idempotency-Key` on cancel (`G2-F04`); `TC-004` | **`CON-DRAFT`** (`7` core, pending `G2`); **Phase 1** (`[POL]` slot duration, holidays, overbooking) |
| 13 | `FR-QUE` | Queue & Token Management | `B` | `1` | `M` | `H` | `2` Reception (`R-05, R-03`) | `queue_tokens` + `realtime.envelope.v1` | `APT, PAT` | `OPD, COM` | **Zero-PHI** display (`counter_label` allow-list, seq `display_token`); `TC-005` | **`CON-DRAFT`** (`8` core, pending `G2`); **Phase 1** (`[POL]` token reset/recall rules, `en`/`te` audio prefs) |
| 14 | `FR-OPD` | Outpatient Department | `B` | `2` | `L` | `C / X` | `3` Doctor (`R-03`) | `encounters`, `clinical_notes`, `clinical_note_versions`, `vital_signs` (`INT-02` -> `BIL`) | `PAT, APT, QUE` | `EMR, RX, LAB, RAD, IPD, BIL` | Finalized notes immutable; `TC-006`, `TC-026`, `TC-035` | **Designed** (`[POL]` specialty templates, OPD consultation fees) |
| 15 | `FR-EMR` | Electronic Medical Records | `B` | `2` | `XL` | `C / X` | `3` Doctor (`R-03, R-04, R-09` scoped) | `clinical_diagnoses`, `clinical_notes`, `clinical_note_versions`, `patient_allergies`, `document_files` (`INT-07` -> `DIE`) | `PAT, OPD` | `RX, ER, IPD, LAB, RAD, DIE, POR, MRD` | Care-team/patient scope + audited export; `TC-007`, `TC-028` | **Designed** (`[POL]` ICD-10/11 standard, amendment taxonomy, retention) |
| 16 | `FR-RX` | Prescription Management | `B` | `2` | `M` | `C` | `3` Doctor (`R-03` sign; `R-06` read) | `prescriptions`, `prescription_items` (`INT-15`) | `OPD, EMR` (+ `PHM` ref) | `PHM, NUR, POR` | Only `R-03` signs; allergy banner check; `TC-007`, `TC-035` | **Designed** (`[POL]` formulary, controlled drug flags, allergy alerts) |
| 17 | `FR-ER` | Emergency & Casualty | `B` | `4` | `L` | `C / X` | `4` Emergency (`R-03..05` scoped) | `emergency_encounters`, `triage_records` (`INT-03A/B`, `INT-09`, `INT-12`) | `IAM` (**never** `PAT`/`BIL` gate) | `IPD, EMR, LAB, RAD, AMB, BIL, MOR` | `BRL-013` zero pre-pay gate; temp ID reconciliation; `TC-010` | **Designed** (`[POL]` triage scales, red-flag alerts, MLC rules) |
| 18 | `FR-IPD` | Inpatient Department | `B` | `4` | `XL` | `H / X` | `6` IPD (`R-03..05` scoped) | `admissions` (`INT-05A/B` -> `BIL`/`INS`, `INT-12` -> `MOR`) | `PAT, OPD/ER, BED` | `NUR, ICU, OT, MAT, LAB, RAD, DIE, BIL, MRD, MOR` | Clinical discharge separated from billing settlement; `TC-011`, `TC-012` | **Designed** (`[POL]` advance/hold rules, discharge summary checklist) |
| 19 | `FR-BED` | Ward & Bed Management | `B` | `4` | `M` | `C / X` | `6` IPD (`R-03..05` scoped) | `wards`, `rooms`, `beds`, `bed_allocations`, `bed_transfers` (`INT-06` <-> `HSK`) | `ADM, PAT` (+ `HSK` gate) | `IPD, ICU, HSK` | `SELECT FOR UPDATE` bed lock (`409`); `HSK` cleaning gate; `TC-011` | **Designed** (`[POL]` ward categories, room tariffs, isolation SOPs) |
| 20 | `FR-NUR` | Nursing Management | `B` | `4` | `L` | `C / X` | `5` Nursing (`R-04`) | `nursing_assessments`, `nursing_notes`, `care_plans`, `medication_administrations` (`INT-07` -> `DIE`) | `IPD, RX` | `IPD, ICU, MAT, DIE` | Assigned ward scope; late-entry flag; MAR != dispense; `TC-013`, `TC-031` | **Designed** (`[POL]` fall/pain/vital scales, escalation SOPs) |
| 21 | `FR-ICU` | Intensive Care Unit | `B` | `5` | `M` | `C` | `7` ICU (`R-03, R-04` ICU) | `icu_observations`, flowsheet logs | `IPD, BED, NUR` | `EMR, BIL` | Unvalidated monitor imports flagged non-final; `TC-030` | **Designed** (`[POL]` flowsheet intervals; `[COND]` ICU monitor drivers) |
| 22 | `FR-OT` | Operation Theatre | `B` | `5` | `L` | `C / X` | `8` Operation Theatre (`R-03, R-04` OT) | `ot_schedules`, `surgical_checklists` (`INT-08` <-> `CSSD`) | `IPD, BED` (+ `CSSD`, `INV`) | `IPD, BIL, INV, CSSD` | Theatre exclusion lock (`409`); sterile batch verification; `TC-024` | **Designed** (`[POL]` WHO safety checklist, cancellation overrides) |
| 23 | `FR-MAT` | Maternity & Newborn | `B` | `5` | `M` | `H` | `9` Maternity (`R-03, R-04` Mat) | `maternity_records`, `newborn_records` | `IPD, NUR, PAT` | `PAT, EMR, BIL` | Atomic newborn `FR-PAT` UHID linked to mother; birth register | **Designed** (`[POL]` delivery register fields, birth notification rules) |
| 24 | `FR-LAB` | Laboratory Info System | `B` | `3` | `XL` | `C / X` | `10` Laboratory (`R-07, R-08`) | `lab_tests`, `lab_orders`, `lab_order_items`, `lab_samples`, `lab_results`, `lab_result_approvals`, `document_files` (`INT-03A`) | `OPD/ER/IPD, EMR` (+ `BIL` contract) | `EMR, POR, BIL, RPT` | `R-07` draft vs `R-08` release gate; unapproved hidden (`TC-008`, `TC-038`) | **Designed** (`[POL]` ref ranges, critical thresholds; `[COND]` LIS analyzers) |
| 25 | `FR-RAD` | Radiology Management | `B` | `3` | `XL` | `C / X` | `11` Radiology (`R-09` + rad staff) | `radiology_modalities`, `radiology_services`, `radiology_orders`, `radiology_attachments` (`document_files`), `radiology_reports`, `radiology_report_approvals`, `radiology_dicom_studies` (`[COND]`) (`INT-03B`, `INT-10B`) | `OPD/ER/IPD, EMR` (+ `BIL`, `SYS` docs) | `EMR, POR, BIL, COM, MRD, RPT` | Magic-byte/quarantine uploads; `R-09` release/amendment; **`TC-RAD-001..010`** | **Designed & Reconciled (Spec 07)** (`[POL]` prep, limits; `[COND]` PACS) |
| 26 | `FR-PHM` | Pharmacy Management | `B` | `3` | `XL` | `H / X` | `13` Pharmacy (`R-06`) | `medicines`, `medicine_batches`, `dispensing_records`, `dispensing_items` (`INT-04A/B` -> `INV` + `BIL`) | `RX` (+ `INV` sync lock, `BIL` outbox) | `BIL, FIN, RPT` | Block expired/quarantined batches & negative stock; FEFO (`TC-009`, `TC-014..016`) | **Designed** (`[POL]` controlled drugs, substitution/returns; `[COND]` printer) |
| 27 | `FR-BBK` | Blood Bank Management | `B` | `5` | `L` | `C / X` | `12` Blood Bank (`BBK` roles) | `blood_units`, `blood_requests`, `blood_compatibility_records`, `blood_issues` | `IPD, LAB` | `OT, ICU, BIL` | Compatibility approval gate + row lock + transfusion log | **Designed** (`[POL]` licensed blood bank / cross-match SOPs) |
| 28 | `FR-BIL` | Billing & Invoicing | `A` | `1–2` | `XL` | `C / X` | `14` Billing (`R-10`) | `invoices`, `invoice_items`, `discount_approvals`, `credit_debit_notes`, `integration_inbox` (`INT-01..05`, `09`, `14A`) | `ADM, PAT` + charge events | `PAY, INS, GOV, FIN, POR, RPT` | `NUMERIC(14,2)` INR; strict non-null `charge_key`; finalized immutable; `TC-017`..`019` | `7` S1 ops **`CON-DRAFT`** (pending `G2`); Phase 2 ops **Designed** (`[POL]` tariffs, GST, concessions) |
| 29 | `FR-PAY` | Payments & Refunds | `A` | `2` | `L` | `C` | `14` Billing (`R-10, R-11`) | `payments`, `payment_allocations`, `refunds`, `cash_counters`, `cash_counter_sessions` (`INT-14A`) | `BIL` | `INS, FIN, POR, RPT` | Maker-checker refunds; idempotency keys; `TC-020`..`022`, `TC-039` | **Designed** (`[POL]` refund limits, counter close; `[COND]` payment gateway) |
| 30 | `FR-INS` | Insurance & TPA | `A` | `4` | `L` | `C / X` | `15` Insurance (`R-10, R-11` scoped) | `insurers`, `tpas`, `policies`, `pre_authorizations`, `claims`, `settlements` (`INT-05B`, `INT-14A`) | `BIL, PAY, PAT` | `GOV, FIN, RPT` | Settlement reconciles to `BIL`; pre-auth status guard; `TC-021` | **Designed** (`[POL]` cashless/co-pay rules; `[COND]` Insurer/TPA APIs) |
| 31 | `FR-GOV` | Government Healthcare Schemes | `A` | `4` | `M` | `C` | `15` Insurance (`R-10, R-11` scoped) | `schemes`, `scheme_packages`, `scheme_beneficiaries`, `scheme_claims` (`INT-14A`) | `INS, PAT, BIL` | `FIN, RPT` | Unverified eligibility blocked from approved claim state | **Designed** (`[POL]` PM-JAY/state schemes; `[COND]` scheme APIs) |
| 32 | `FR-FIN` | Finance & Accounting | `A` | `4–6` | `XL` | `C` | `16` Finance (`R-11`) | `accounts`, `journals`, `journal_lines`, `vouchers`, `expenses`, `financial_periods` (`INT-14A/B/C`) | `BIL, PAY, INS, GOV, PRO, PRL` | `RPT` | `SUM(dr) == SUM(cr)` DB check; closed period lock; **`TC-023`** | **Designed** (`[POL]` Chart of Accounts, fiscal calendar; `[COND]` export) |
| 33 | `FR-HR` | Human Resource Management | `A` | `6` | `L` | `I` | `17` HRMS (`R-12`) | `employees`, `qualifications`, `registrations`, `employee_documents`, `onboarding_requests` | `ADM, IAM` | `ATT, PRL, IAM` | HR onboarding cannot bypass `IAM` approval; **`TC-025`** | **Designed** (`[POL]` credential alerts, HR retention) |
| 34 | `FR-ATT` | Attendance & Shift | `A` | `6` | `M` | `H` | `17` HRMS (`R-12` + supvs) | `shifts`, `shift_assignments`, `rosters`, `attendance_logs`, `leave_requests` | `HR` | `PRL` | Audit log on attendance adjustments; supervisor approval | **Designed** (`[POL]` shift/OT rules; `[COND]` biometric devices) |
| 35 | `FR-PRL` | Payroll Management | `A` | `6` | `L` | `C` | `17` HRMS (`R-12` prep; `R-11/02` appr) | `salary_structures`, `payroll_runs`, `payroll_items`, `payslips` (`INT-14C`) | `HR, ATT` (+ `FIN` contract) | `FIN, RPT` | Unique `(employee, run)` lock; HR/Payroll privacy; **`TC-025`** | **Designed** (`[POL]` PF/ESI/PT/TDS statutory effective-dated tables) |
| 36 | `FR-PRO` | Procurement Management | `A` | `3` | `L` | `C` | `18` Supply Chain (`R-13, R-11`) | `suppliers`, `purchase_requisitions`, `purchase_orders`, `goods_receipts`, `supplier_invoices` (`INT-14B`) | `ADM, INV` (+ `FIN` AP) | `INV, FIN, AST` | PO approval limits; 3-way PO/GRN/Invoice match; **`TC-024`** | **Designed** (`[POL]` approval slabs, quotation & variance tolerances) |
| 37 | `FR-INV` | Inventory Management | `A` | `3` | `L` | `I / X` | `18` Supply Chain (`R-13`) | `stores`, `stock_transactions`, `items`, `stock_batches`, `stock_movements` (`INT-04A`, `INT-14B`) | `ADM` | `PHM, OT, PRO, AST, CSSD, RPT` | Row-locked atomic ledger (`>= 0`); expiry/quarantine gate; **`TC-014..016`** | **Designed** (`[POL]` reorder rules, write-off approval matrix) |
| 38 | `FR-AST` | Asset & Equipment | `A` | `7` | `M` | `I` | `19` Facilities (`R-13` / Maint) | `assets`, `amc_contracts`, `maintenance_schedules`, `calibrations`, `breakdowns` | `ADM, INV, PRO` | `RPT, COM` | Calibration due escalations; asset custody audit | **Designed** (`[POL]` calibration schedules, depreciation policy) |
| 39 | `FR-HSK` | Housekeeping & Laundry | `A` | `5` | `M` | `C / X` | `19` Facilities (`HSK` roles) | `cleaning_tasks`, `linen_inventory`, `laundry_records` (`INT-06` <-> `BED`) | `BED` (contract Phase 4) | `BED` | `INT-06` cleaning sign-off unlocks `FR-BED` bed availability | **Designed** (`[POL]` isolation/terminal clean checklist) |
| 40 | `FR-DIE` | Dietary & Kitchen | `A` | `5` | `S` | `C / X` | `19` Facilities (Diet / `R-04`) | `diet_categories`, `diet_orders`, `meal_schedules` (`INT-07`) | `IPD, NUR, EMR` (allergies) | `IPD` | Displays `patient_allergies` & NPO flags cleanly (`INT-07`) | **Designed** (`[POL]` therapeutic diets & meal schedule windows) |
| 41 | `FR-CSSD` | Central Sterile Services | `A` | `5` | `M` | `C / X` | `19` Facilities (`CSSD` role) | `instruments`, `sterilization_batches`, `sterile_issues` (`INT-08` <-> `OT`) | `INV` | `OT` | Blocks failed/recalled cycle release to `FR-OT`; **`TC-024`** | **Designed** (`[POL]` biological/chemical indicator & recall SOPs) |
| 42 | `FR-AMB` | Ambulance Management | `A` | `7` | `S` | `C / X` | `4` Emergency (`AMB`/ER dispatch) | `ambulances`, `ambulance_requests`, `ambulance_trips` (`INT-09` -> `ER`/`BIL`) | `ER, PAT` (+ `BIL` contract) | `ER, BIL, RPT` | Never blocks dispatch on payment; handoff audit | **Designed** (`[POL]` mileage/tariff tiers, crew handover SOP) |
| 43 | `FR-MOR` | Mortuary Management | `A` | `7` | `S` | `C / X` | `19` Facilities / `20` MRD (`[POL]`) | `mortuary_cases`, `mortuary_releases` (`INT-12`) | `IPD, ER, PAT, MRD` | `BIL, MRD` | Pronouncement + recipient ID verification + MLC gate | **Designed** (`[POL]` confirm Portal 19 vs 20 UI placement, MLC SOP) |
| 44 | `FR-POR` | Patient Portal | `B` | `7` | `L` | `C / X` | `22` Patient (`R-14`) | `patients.portal_user` (`OneToOne`), `portal_enrolments`, `portal_consents`, `access_delegations` (`INT-15`) | `PAT, APT, LAB, RAD, RX, BIL, PAY` | Self-service patients | Separate `IdentityType.PATIENT`, `portal_user==self`, finalized/released-only (`TC-027`, `TC-RAD-006`) | Limited read-only Sprint 1 slice **IMPL+TEST** (`me/overview/appointments/queue/rx/invoices/payments` + PDFs); full **Phase 7** (`lab/rad/proxy/payment`) |
| 45 | `FR-TEL` | Telemedicine | `B` | `7` | `M` | `C` | `3` Doctor + `22` Patient (`R-03, R-14`) | `telemedicine_sessions`, `telemedicine_participants` | `OPD, EMR, POR, RX` | `BIL, COM` | Explicit tele-consent; zero persisted session secrets | **Designed** (`[POL]` NMC tele-Rx rules; `[COND]` video SDK) |
| 46 | `FR-COM` | Communication & Notifications | `A` | `8` | `M` | `C / X` | `0` Admin (`R-01` / auto) | `notification_templates`, `notifications`, `delivery_logs` (`INT-10A/B/C`) | `IAM` + outbox | All modules | Zero sensitive clinical text on external SMS/WA channels | **Designed** (`[POL]` opt-in & `te`/`en` templates; `[COND]` SMS/WA/Email) |
| 47 | `FR-RUR` | Rural Healthcare & Access | `B` | `6` | `M` | `C` | `2` Reception (`R-05` / outreach) | `outreach_events`, `assisted_registrations`, `referral_records` | `PAT, APT, QUE` | `PAT, RPT` | Zero smartphone/email req; `te`/`en`; downtime sync (`TC-037`) | **Designed** (`[POL]` village list, bilingual copy, downtime forms) |
| 48 | `FR-MRD` | Medical Records Dept | `B` | `6` | `M` | `C / X` | `20` Medical Records (MRD) | `medical_record_requests`, `medical_record_releases`, `medical_record_index` (`INT-12`) | `EMR, IPD, LAB, RAD` | `SYS, MOR` | Legal disclosure approval + purpose logging + audited export (`CTL-21`) | **Designed** (`[POL]` legal disclosure & retention/destruction rules) |
| 49 | `FR-QLT` | Quality & Incident Mgmt | `A` | `8` | `M` | `C / X` | `21` Quality (`QLT` / staff) | `feedback`, `complaints`, `incidents`, `corrective_actions`, `quality_audits` (`INT-11B`) | `IAM, IPD` | `RPT` | CAPA closure workflow + role-scoped incident privacy | **Designed** (`[POL]` NABH quality indicators, CAPA SLAs) |
| 50 | `FR-RPT` | Management Dashboards & Reports | `A` | `8` | `XL` | `H / X` | `1` Management (`R-02` + scoped) | `executive_report_snapshots`, `report_jobs` (`INT-11A`) | All active operational ledgers | Management / Dept heads | Reconciles 1:1 with authoritative DB; export audit (`TC-032`) | **Designed** (`[POL]` official KPI definitions, scheduled export RBAC) |
| 51 | `FR-WEB` | Hospital Website | `B` | `7` | `M` | `I` | `23` Public Website (Anon / `R-01`) | `website_pages`, `health_packages`, `public_appointment_requests` | `ADM` (depts/doctors) | `APT` (`requested`) | Anonymous read (`0` PHI); `R-01` CMS audit | Static `PublicWebsitePage.tsx` shell; CMS APIs **Phase 7** (`[POL]` copy) |
| 52 | `FR-SYS` | Administration, Audit & Backup | `A` | `0+8+9` | `L` | `H` | `0` Admin (`R-01, R-15, R-16`) | `audit_events`, `integration_outbox`, `integration_inbox`, `system_configurations`, `backup_records` (`INT-13`) | `IAM` | All 43 modules | Immutable `AuditEvent`; checksummed backup + multi-party restore (`TC-029`, `TC-036`) | `/api/health/`, `/api/ready/`, `AuditEvent` **Tested**; DR/backup **Phase 8/9** (`[POL]` RPO/RTO) |

### 4.1 Ownership Count Verification & Workload Balance Analysis (`Task 03E-R`)

- **Strict Partition Verified:** Developer A owns **`22`** modules (`FR-ADM, FR-IAM, FR-SYS, FR-BIL, FR-PAY, FR-INS, FR-GOV, FR-FIN, FR-HR, FR-ATT, FR-PRL, FR-PRO, FR-INV, FR-AST, FR-HSK, FR-DIE, FR-CSSD, FR-AMB, FR-MOR, FR-COM, FR-QLT, FR-RPT`); Developer B owns **`22`** modules (`FR-PAT, FR-APT, FR-QUE, FR-OPD, FR-EMR, FR-RX, FR-ER, FR-IPD, FR-BED, FR-NUR, FR-ICU, FR-OT, FR-MAT, FR-LAB, FR-RAD, FR-PHM, FR-BBK, FR-POR, FR-TEL, FR-RUR, FR-MRD, FR-WEB`). Overlap: `0`. Missing: `0`. Total: `44`.
- **Why Equal Module Count (`22 / 22`) Does NOT Equal Identical Engineering Workload:**
  1. **Clinical Density on Developer B:** Developer B's 22 modules concentrate NextCare's richest multi-state workflows, real-time clinical safety locks, file pipelines, and dense portals (`FR-EMR`, `FR-OPD`, `FR-ER`, `FR-IPD`, `FR-NUR`, `FR-ICU`, `FR-OT`, `FR-LAB`, `FR-RAD` Spec 07, `FR-PHM` FEFO, `FR-BBK`, `FR-POR`), alongside owning the **shared V4 frontend foundation, UI primitives library, routing, and API/WS client**.
  2. **Platform, Financial & Integration Load on Developer A:** Developer A's 22 modules encompass core financial correctness (`FR-BIL`, `FR-PAY`, `FR-FIN` double-entry GL, `FR-INS`, `FR-GOV`, `FR-PRL`), atomic `FR-INV` stock valuation, complex cross-system reporting (`FR-RPT`), PLUS **shared backend infrastructure, `FR-IAM`, `FR-ADM`, `FR-SYS` audit/DR, migration governance/review across all 44 apps, Python dependencies, and Celery/outbox orchestration**.
  3. **Mitigation in Phases 0–9 Roadmap:** Phases stagger heavy modules (`LAB`/`RAD`/`PHM` paired against `INV`/`PRO`; `ER`/`IPD`/`NUR` paired against `INS`/`GOV`/`FIN`; `RPT`/`QLT`/`COM` scheduled in Phase 8 once operational schemas settle), preventing one developer from becoming a permanent review or critical-path bottleneck.
- **Critical Path Sequence (`Phase 0 -> 9`):** `FR-ADM` → `FR-IAM` → `FR-PAT` → `FR-APT` → `FR-QUE` → `FR-OPD` / `FR-EMR` / `FR-RX` → `FR-INV` / `FR-LAB` / `FR-RAD` / `FR-PHM` → `FR-BIL` / `FR-PAY` / `FR-BED` → `FR-IPD` / `FR-NUR` / `FR-OT` → `FR-FIN` / `FR-PRL` → `FR-POR` → `FR-RPT` → Phase 9 Full-System E2E, DR Restore Drill, WCAG 2.2 AA & UAT.

### 4.2 Independent & Parallelizable Slices *(Unblocked While Integrations Mature)*
1. **Developer A Independent Tracks:** `FR-ADM` CRUD UI/APIs (`I`), `FR-INV` stores/items/batches master (`I`), `FR-BIL` core ledger + `IntegrationInbox` consumer (`C`), `FR-HR` employee registry (`I`), `FR-AST` equipment registry (`I`), `FR-WEB` CMS backend wait-queue isolation (`I`).
2. **Developer B Independent Tracks:** `FR-PAT` UHID/demographics (`H` on Phase 0 only), `FR-APT` doctor schedules/booking (`H` on `PAT`), `FR-QUE` live token board (`H` on `APT`), `FR-WEB` static public service/package pages (`I`), V4 UI shells/mock-backed React views per locked schemas (`C`).
3. **Rule on Cross-Dev `X` & Runtime Gates (`H`):** Developers proceed immediately on single-owner `I`/`C` slices without waiting for downstream consumer UIs; however, **an approved contract or mocked producer NEVER satisfies Session C (`G6`) integration acceptance** (`OD-09` mandatory `Session C-A` + `Session C-B`, zero `N/A`). Mandatory live runtime prerequisites before integrated acceptance include: `FR-INV` FEFO lock before `FR-PHM` (`INT-04A`), `FR-HSK` clearance before `FR-BED` bed-reuse turnaround (`INT-06`), `FR-NUR`/`EMR` live allergy/NPO feed for `FR-DIE` (`INT-07`), `FR-CSSD` sterile validation before `FR-OT` checklist acceptance (`INT-08`), `FR-SYS document_files` quarantine before `FR-LAB`/`FR-RAD` uploads, `FR-FIN` GL engine for financial posting (`INT-14`), `FR-AMB` -> `FR-ER` handoff (`INT-09`), and live `INT-10`/`INT-11` for `FR-COM`/`FR-QLT`/`FR-RPT`. Authoritative binding technical decisions (`OD-01`–`OD-10`) and development defaults vs unapproved hospital production policies (`POL-01`–`POL-13`) reside in [hospital_policy_register.md](hospital_policy_register.md).

---

## 5. Module Dependency Diagram (`Task 03E-R` Phases 0–9, Domain-Based Full-Stack)

Solid arrows (`-->`) denote **mandatory structural/implementation prerequisites**; dashed arrows (`-.->`) denote **asynchronous events, outbox/inbox contracts (`INT-01`–`INT-15`), or read-only service queries** preventing circular dependencies. Owner tags `(A)` and `(B)` denote full-stack domain responsibility.

```mermaid
flowchart LR
  subgraph P0["Phase 0: Shared Platform (A + B UI Shell)"]
    ADM["FR-ADM Masters (A)"] --> IAM["FR-IAM Auth & RBAC (A)"]
    IAM --> SYS["FR-SYS Audit & Outbox (A)"]
  end

  subgraph P1["Phase 1: Front-Desk Clinical (B) + Billing Foundation (A)"]
    PAT["FR-PAT UHID (B)"] --> APT["FR-APT Appointments (B)"]
    APT --> QUE["FR-QUE Queue (B)"]
    BIL["FR-BIL Billing Ledger (A)"]
    PAT -.->|"INT-01"| BIL
  end

  subgraph P2["Phase 2: Outpatient (B) & Revenue Settlement (A)"]
    OPD["FR-OPD Consultations (B)"] --> EMR["FR-EMR Longitudinal (B)"]
    OPD --> RX["FR-RX Prescriptions (B)"]
    BIL --> PAY["FR-PAY Payments & Refunds (A)"]
    OPD -.->|"INT-02"| BIL
  end

  subgraph P3["Phase 3: Diagnostics/Pharmacy (B) & Inventory/Procurement (A)"]
    INV["FR-INV Stock Ledger (A)"] --> PHM["FR-PHM Pharmacy FEFO (B)"]
    PRO["FR-PRO Procurement (A)"] --> INV
    LAB["FR-LAB Laboratory (B)"]
    RAD["FR-RAD Radiology Spec 07 (B)"]
    LAB -.->|"INT-03"| BIL
    RAD -.->|"INT-03"| BIL
    PHM -.->|"INT-04"| BIL
  end

  subgraph P4["Phase 4: Acute Care (B) & Payers/GL (A)"]
    ER["FR-ER Emergency Zero-Pay-Gate (B)"]
    BED["FR-BED Ward & Bed Lock (B)"] --> IPD["FR-IPD Admissions (B)"]
    IPD --> NUR["FR-NUR Nursing & MAR (B)"]
    BIL --> INS["FR-INS Insurance/TPA (A)"] --> GOV["FR-GOV Schemes (A)"]
    FIN["FR-FIN Balanced GL (A)"]
    IPD -.->|"INT-05"| BIL
    IPD -.->|"INT-05"| INS
    BIL -.->|"INT-14"| FIN
    PAY -.->|"INT-14"| FIN
  end

  subgraph P5["Phase 5: Critical/OT/BBK (B) & Support Ops (A)"]
    IPD --> ICU["FR-ICU Critical Care (B)"]
    IPD --> OT["FR-OT Theatre (B)"]
    IPD --> MAT["FR-MAT Maternity & Newborn (B)"]
    LAB --> BBK["FR-BBK Blood Bank (B)"]
    HSK["FR-HSK Housekeeping (A)"] -.->|"INT-06"| BED
    NUR -.->|"INT-07"| DIE["FR-DIE Dietary (A)"]
    CSSD["FR-CSSD Sterile Batches (A)"] -.->|"INT-08"| OT
  end

  subgraph P6["Phase 6: Workforce (A) & Outreach/MRD (B)"]
    HR["FR-HR Employees (A)"] --> ATT["FR-ATT Attendance (A)"] --> PRL["FR-PRL Payroll (A)"]
    PRL -.->|"INT-14"| FIN
    PAT --> RUR["FR-RUR Rural Outreach (B)"]
    EMR --> MRD["FR-MRD Medical Records (B)"]
  end

  subgraph P7["Phase 7: Engagement (B) & Support/Custody (A)"]
    POR["FR-POR Patient Portal (B)"]
    TEL["FR-TEL Telemedicine (B)"]
    WEB["FR-WEB Public Website (B)"] -.-> APT
    AST["FR-AST Biomedical Assets (A)"]
    AMB["FR-AMB Ambulance (A)"] -.->|"INT-09"| ER
    MOR["FR-MOR Mortuary (A)"]
    IPD -.->|"INT-12"| MOR
    MRD -.->|"INT-12"| MOR
  end

  subgraph P8["Phase 8: Enterprise Comms, Quality & Reporting (A)"]
    COM["FR-COM Notifications (A)"]
    QLT["FR-QLT Quality & CAPA (A)"]
    RPT["FR-RPT Enterprise Reports (A)"]
    EMR -.->|"INT-11"| RPT
    BIL -.->|"INT-11"| RPT
  end

  IAM --> PAT
  PAT --> OPD
  RX -.-> PHM
  OPD -.-> LAB
  OPD -.-> RAD
  LAB -.-> EMR
  RAD -.-> EMR
  LAB -.-> POR
  RAD -.-> POR
  BIL -.-> POR
  SYS -.->|"INT-10"| COM
```

### Circular Dependency Resolution Rules (Modular Monolith Boundaries)
1. **Clinical (`B`) ↔ Billing (`A`) (`INT-01`–`INT-05`):** Clinical modules emit `billing.charge_requested.v1` post-commit via `IntegrationOutbox`; `FR-BIL` reconciles tariffs and writes `invoices`/`invoice_items` via `IntegrationInbox`. Zero direct cross-app DB writes.
2. **Bed Turnover (`FR-BED` `B` ↔ `FR-HSK` `A`, `INT-06`):** `FR-BED` owns bed occupancy state; discharge triggers an asynchronous cleaning task event consumed by `FR-HSK`; cleaning clearance via contract transitions the bed back to `available`.
3. **Emergency Stabilization vs Billing (`FR-ER` `B` ↔ `FR-PAT`/`FR-BIL`):** `FR-ER` runs against a temporary emergency identifier with zero registration/billing blocking (`BRL-013`). Identity reconciliation (`PAT`) and post-care charge events (`BIL`) occur asynchronously afterwards.
4. **OT Sterile Sets (`FR-OT` `B` ↔ `FR-CSSD` `A`, `INT-08`):** `FR-CSSD` owns batch sterilization and recall; `FR-OT` reserves/validates sterile batch status via published service contract.
5. **Pharmacy Stock (`FR-PHM` `B` ↔ `FR-INV` `A`, `INT-04`):** `FR-INV` owns the authoritative `stock_batches` ledger; `FR-PHM` invokes `FR-INV`'s synchronous atomic reservation/deduction service inside a single transaction without importing `FR-INV` private internals directly.
6. **HR Onboarding (`FR-HR` `A` ↔ `FR-IAM` `A`):** `FR-HR` creates `employees` & onboarding requests; `R-01`/`R-16` approves role/department/workspace grants in `FR-IAM`.

---

## 6. Hospital Approval & Unresolved Requirements Register (`[POL]` / `[COND]`)

Developers **must not** hardcode guessed clinical, financial, or statutory values for the items below. All remain configurable or blocked pending formal sign-off by Lakshmi Kishore Super Speciality Hospital:

| Category | Unresolved Item / Gap | Affected Modules | Required Hospital / External Owner | Target Resolution Gate |
|---|---|---|---|---|
| **Missing Source Sections** | **BRD/FRD §§68–70 (`Client Requirements Confirmation`, `Change Management`, `Client Approval & Sign-Off`)** exist in `.docx` TOC but have empty/missing body in `LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx` | All 44 modules | Hospital Management & Technext Lead | Prior to UAT / Milestone Sign-off |
| **Role & Portal Ambiguities** | 1) Preserve exact `16` baseline roles (`R-01`–`R-16`); represent Radiology Tech/Coordinator duties via approved scoped `FR-IAM` bundles, and keep `R-05` Reception cross-department registration/appointment desk scope separate from unrestricted clinical access.<br>2) `FR-MOR` recommended under Portal `19` (`Facilities`) nav with `FR-MRD` (`20`) disclosure access.<br>3) Separate `FR-INV` (`P0` stock core for `FR-PHM`) from Portal `18` (`P2` UI backlog). | `FR-PAT`, `FR-APT`, `FR-RAD`, `FR-MOR`, `FR-MRD`, `FR-INV` | Hospital Administrator & Medical Superintendent | Before Phase 1 / 3 / 7 `G0`–`G2` gates |
| **Sprint 1 Policies & Retention (`[POL]`)** | Patient identity merge SOP (multi-source -> 1 target, cycle & approval thresholds); UHID prefix/reset; registration fee (`INR` vs free); consultation tariffs; OPD slot duration & overbooking; IST queue reset & cancellation fee rules; official record retention periods per entity (no hardcoded legal retention numbers) | `ADM, PAT, APT, QUE, BIL, MRD` | Hospital Management, Reception & Finance Leads | Before Phase 1 / UAT `G2`–`G7` gates |
| **Clinical Rules (`[POL]`)** | Lab reference ranges & critical value thresholds; ER triage protocol; radiology contrast/fasting prep policies; Rx clinical allergy/interaction alert lists; fall/pain/nursing escalation thresholds; WHO OT surgical checklist & blood compatibility SOPs; approved clinical coding (`ICD-10/11`, `SNOMED`) | `OPD, EMR, RX, ER, NUR, ICU, OT, MAT, LAB, RAD, BBK` | Medical Superintendent, Dept Heads, Nursing Supt | Before clinical go-live of each sprint |
| **Financial & Statutory (`[POL]`)** | Official department/service tariff master (`INR`); GST/tax exemption rules; discount/concession approval thresholds; refund limit rules; cash counter reconciliation SOPs; PO approval hierarchy; Chart of Accounts; PF/ESI/PT/TDS payroll statutory rules | `ADM, BIL, PAY, FIN, PRO, PRL` | Hospital Director & Finance Head | Before Sprints 4, 7, 8 |
| **Security, IAM & Privacy (`[POL]`)** | Privileged MFA enforcement policy (`R-01, R-02, R-11, R-16`?); emergency break-glass eligibility, TTL, and audit reviewer; password rotation/session timeout policy; medical record retention & disposal schedule; radiology attachment size/count/virus scan policy | `IAM, RAD, MRD, SYS` | Hospital IT, Security Lead & Management | Before Sprints 3, 10, 12 |
| **Infrastructure & DR (`[POL]`)** | Official approval of RPO (`≤1h`), RTO (`≤4h`), `99.9%` availability, p95 (`1s` API / `2s` UI), `WCAG 2.2 AA`, hosting model (Cloud vs On-Prem), SSL/TLS domain, backup vault location, downtime paper form templates, approved Telugu UI glossary | `SYS, RUR, WEB, ALL` | Hospital Management & Hospital IT | Before Sprint 12 / Production |
| **External Integrations (`[COND]`)** | PACS/DICOM (`Orthanc`, `OHIF`, `Cornerstone3D`, `pydicom` + scanner conformance statements); SMS/WhatsApp/Email DLT/BSP providers; Payment gateway merchant specs; ABDM/ABHA onboarding; Lab analyzers; Biometric attendance devices; Insurance/TPA & PM-JAY/State portals; Barcode/thermal printers | `PAT, LAB, RAD, PAY, INS, GOV, ATT, COM, TEL` | External Vendors + Hospital IT + Project Owner (for new dependencies) | Separate integration change request per vendor |
