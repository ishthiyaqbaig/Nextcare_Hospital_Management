# FR-HSK — Housekeeping and Laundry Management

## 1. Overview
`apps.housekeeping` implements hospital sanitation, scheduled cleaning, discharge/transfer bed-cleaning coordination, housekeeping incidents, and end-to-end laundry & linen management for **Lakshmi Kishore Super Speciality Hospital (LKSH)**.

## 2. Architecture & Integration

```mermaid
flowchart LR
    UI["React Facilities Portal (Cleaning Tab)"] --> API["DRF /api/v1/housekeeping/"]
    API --> IAM["apps.iam (PortalPermission)"]
    API --> SVC["apps.housekeeping.services"]
    SVC --> HR["apps.hr.Employee"]
    SVC --> ATT["apps.attendance.ShiftAssignment"]
    SVC --> ADM["apps.administration (Department, Sequences)"]
    SVC --> AUD["apps.audit (record_audit_event)"]
    SVC --> DB["PostgreSQL (hsk_* tables)"]
```

```mermaid
flowchart TD
    EXT["FR-BED / FR-IPD / FR-OT (Future)"] -->|"source_event_id + external_bed_id"| HSK["FR-HSK CleaningTask"]
    HR["FR-HR Employee"] --> HSK
    ATT["FR-ATT ShiftAssignment"] --> HSK
    ADM["FR-ADM Department"] --> HSK
    HSK --> AUD["FR-SYS AuditEvent"]
```

## 3. Cleaning Task & Bed Readiness Lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> assigned: Assign Employee/Team
    assigned --> accepted: Accept
    assigned --> in_progress: Start Task
    accepted --> in_progress: Start Task
    in_progress --> verification_pending: Complete Mandatory Checklist
    in_progress --> completed: Complete
    verification_pending --> verified: Supervisor Approves
    verification_pending --> rejected: Supervisor Rejects (reason)
    completed --> verified: Supervisor Approves
    rejected --> reopened: Reopen
    reopened --> assigned: Reassign
```

```mermaid
flowchart LR
    D["Discharge / Transfer Event"] -->|"idempotent source_event_id"| REQ["CLEANING_REQUESTED"]
    REQ --> PEND["CLEANING_PENDING (Assigned)"]
    PEND --> PROG["CLEANING_IN_PROGRESS"]
    PROG --> COMP["CLEANING_COMPLETED"]
    COMP --> VER["CLEANING_VERIFIED"]
```

## 4. Laundry & Linen Lifecycle

```mermaid
stateDiagram-v2
    [*] --> collected
    collected --> received
    received --> sorting
    sorting --> washing
    washing --> drying
    drying --> inspection
    inspection --> ready_for_distribution: Reconcile clean+rejected+damaged == received
    inspection --> rejected
    ready_for_distribution --> dispatched: Issue to Department
```

```mermaid
flowchart LR
    DEPT["Ward / OT / ICU"] -->|"Dirty Linen Collection"| COL["LinenCollection (in_laundry_stock +)"]
    COL --> BAT["LaundryBatch"]
    BAT -->|"Inspection Reconciled"| CLEAN["clean_stock + / damaged_stock +"]
    CLEAN -->|"LinenDistribution"| DIST["Department Issue (clean_stock -)"]
```

## 5. API Endpoints (`/api/v1/housekeeping/`)
- `GET /overview/` (`FR-HSK:task:view`)
- `GET, POST /categories/` (`FR-HSK:master_data:view|configure`)
- `GET, POST /checklists/` (`FR-HSK:master_data:view|configure`)
- `GET, POST /schedules/` and `POST /schedules/run-due/` (`FR-HSK:schedule:view|create`)
- `GET, POST /tasks/`, `GET /tasks/<id>/`, `POST /tasks/<id>/assign/`, `POST /tasks/<id>/transition/`
- `GET, POST /incidents/` and `PATCH /incidents/<id>/`
- `GET, POST /linen/items/`, `GET, POST /linen/collections/`, `GET /laundry/batches/`, `POST /laundry/batches/<id>/advance/`, `GET, POST /linen/distributions/`, `GET, POST /linen/damage-loss/`
- `GET /reports/export/` (CSV export)

## 6. Setup & Tests
```powershell
.\.venv\Scripts\python.exe backend\manage.py migrate
.\.venv\Scripts\python.exe backend\manage.py seed_demo
cd backend && ..\.venv\Scripts\python.exe -m pytest apps/housekeeping/tests.py -v
cd frontend && npm test
```
