# FR-PRL — Payroll Management

**Project:** NextCare Hospital Management & ERP (LKSH)  
**Module:** FR-PRL (`apps.payroll` + `frontend/src/features/payroll`)  
**Branch:** `feature/payroll-management`

---

## 1. Architecture & Integration Overview

FR-PRL integrates directly with **FR-HR** (`Employee`, `EmployeeLeaveRecord`, `Designation`, `EmploymentType`), **FR-ATT** (`AttendanceRecord`, `AttendanceCorrection`, `ShiftAssignment`), **FR-ADM** (`allocate_sequence_number`), **FR-IAM** (`PortalPermission`), and **FR-SYS** (`record_audit_event`, `build_hospital_pdf_document`) without duplicating employee, attendance, or IAM tables.

```mermaid
flowchart LR
    HR["FR-HR (Employee & Leave)"] --> PRL["FR-PRL (Payroll Engine)"]
    ATT["FR-ATT (Attendance & Shifts)"] --> PRL
    ADM["FR-ADM (Sequence Numbers)"] --> PRL
    IAM["FR-IAM (PortalPermission & SoD)"] --> PRL
    PRL --> PDF["ReportLab Payslip PDF"]
    PRL --> FIN["PayrollAccountingBatch (FR-FIN Boundary)"]
    PRL --> AUD["FR-SYS AuditEvent"]
```

## 2. Payroll Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> calculated: calculate_payroll_run()
    calculated --> under_review: submit_payroll_run()
    under_review --> rejected: reject_payroll_run()
    rejected --> calculated: recalculate
    under_review --> approved: approve_payroll_run() [Checker != Preparer]
    approved --> partially_paid: record_payroll_payment()
    partially_paid --> paid: all payslips paid
    approved --> paid: single-batch full payment
```

## 3. Salary Calculation Pipeline

```mermaid
flowchart TD
    A["Eligible HR Employee + PayrollProfile"] --> B["Snapshot FR-ATT Attendance & FR-HR Leave"]
    B --> C{"Blocking Flags?"}
    C -- Yes --> D["Flagged for Review (Submit Blocked)"]
    C -- No --> E["Prorate Basic & Fixed Earnings (Decimal ROUND_HALF_UP)"]
    E --> F["Evaluate % of Basic / Gross + OT + Night Shift Allowance"]
    F --> G["Apply Active Loan/Advance EMI & Statutory Config (PF/ESI/PT/TDS)"]
    G --> H["Persist PayrollEmployeeRecord & Payslip Number"]
```

## 4. Maker-Checker Approval & Separation of Duties

```mermaid
sequenceDiagram
    participant Maker as Payroll Preparer
    participant API as FR-PRL API
    participant Checker as Payroll Approver
    Maker->>API: POST /runs/{id}/calculate/
    Maker->>API: POST /runs/{id}/submit/
    Maker->>API: POST /runs/{id}/approve/
    API-->>Maker: 403 Maker-Checker Violation + AuditEvent(DENIED)
    Checker->>API: POST /runs/{id}/approve/
    API-->>Checker: 200 Approved + PayrollAccountingBatch Created
```

## 5. Attendance & Leave Snapshot Validation

```mermaid
flowchart TD
    ATT["FR-ATT AttendanceRecord + ShiftAssignment"] --> SNAP["collect_employee_attendance_and_leave_snapshot"]
    HR_LV["FR-HR EmployeeLeaveRecord"] --> SNAP
    SNAP --> CHK1{"Pending Corrections > 0?"}
    CHK1 -- Yes --> BLK1["Flag: PENDING_ATTENDANCE_CORRECTIONS (blocking)"]
    SNAP --> CHK2{"Unapproved Leave > 0?"}
    CHK2 -- Yes --> BLK2["Flag: UNAPPROVED_LEAVE_RECORDS (blocking)"]
    SNAP --> CHK3{"No Attendance Records?"}
    CHK3 -- Yes --> WARN["Flag: MISSING_ATTENDANCE_RECORDS (warning)"]
```

## 6. Statutory Configuration Model (No Hardcoded Legal Rates)

```mermaid
erDiagram
    StatutoryConfiguration {
        uuid id PK
        string code UK
        string statutory_type
        decimal employee_rate_percent
        decimal employer_rate_percent
        decimal wage_ceiling
        decimal flat_monthly_amount
        date effective_from
        date effective_to
    }
    EmployeePayrollProfile {
        uuid id PK
        uuid employee_id FK
        string payroll_code UK
        boolean pf_applicable
        boolean esi_applicable
        boolean pt_applicable
        decimal declared_monthly_tds
    }
```

## 7. Payslip Access Control (Self-Service vs Payroll Staff)

```mermaid
flowchart LR
    REQ["GET /api/v1/payroll/records/{id}/payslip.pdf"] --> PERM{"Has FR-PRL payroll_run:view?"}
    PERM -- Yes --> PDF["200 application/pdf"]
    PERM -- No --> SELF{"record.employee.user_id == request.user.id?"}
    SELF -- Yes --> PDF
    SELF -- No --> DENY["403 PermissionDenied + AuditEvent(DENIED)"]
```

## 8. Finance GL Integration Boundary

`FR-FIN` (General Ledger / Chart of Accounts) is not yet present in `backend/apps/`. Upon payroll approval, `FR-PRL` generates an immutable `PayrollAccountingBatch` (`status=ready_for_posting`) with balanced `total_debit == total_credit` journal lines ready for Finance GL consumption.

```mermaid
flowchart LR
    PRL_APP["PayrollRun Approved"] --> BATCH["PayrollAccountingBatch (ready_for_posting)"]
    BATCH --> FIN_PENDING["Future FR-FIN GL Posting Consumer"]
```

---

## API Endpoints (`/api/v1/payroll/`)

- `GET /overview/` — Dashboard KPIs
- `GET, POST /components/` — Configurable earning/deduction components
- `GET, POST /structures/` — Effective-dated salary structures
- `POST /structures/{structure_id}/components/` — Attach/update structure component rules
- `GET, POST /statutory-configs/` — Effective-dated PF/ESI/PT/TDS parameters
- `GET, POST /profiles/` — Employee payroll profiles
- `GET, POST /compensations/` — Compensation assignments & revision history
- `GET, POST /deductions/` — Staff loans & salary advances
- `GET, POST /periods/` — Payroll periods
- `GET, POST /runs/` — Payroll runs
- `POST /runs/{run_id}/{calculate|submit|approve|reject}/` — Payroll run lifecycle actions
- `GET /runs/{run_id}/register.csv` — CSV payroll register export
- `GET /records/` — Employee payslip records (self-scoped for non-payroll staff)
- `GET /records/{record_id}/payslip.pdf` — ReportLab PDF payslip
- `GET, POST /payments/` — Disbursement tracking (duplicate-payment protected)
- `GET /accounting-batches/` — Finance GL journal batches
