# FR-CSSD — Central Sterile Services Department Management

## 1. Overview
`apps.cssd` implements end-to-end instrument and sterilization-batch traceability for **Lakshmi Kishore Super Speciality Hospital (LKSH)**: masters, dirty receipt, decontamination, inspection & assembly, packaging, sterilization cycles & monitoring, controlled batch release, sterile storage, distribution, returns, reprocessing, and recalls.

## 2. Architecture & Integration

```mermaid
flowchart LR
    UI["React Facilities Portal (CSSD Tab)"] --> API["DRF /api/v1/cssd/"]
    API --> IAM["apps.iam (PortalPermission)"]
    API --> SVC["apps.cssd.services"]
    SVC --> HR["apps.hr.Employee"]
    SVC --> ADM["apps.administration (Department, Sequences)"]
    SVC --> AUD["apps.audit (record_audit_event)"]
    SVC --> DB["PostgreSQL (cssd_* tables)"]
```

```mermaid
flowchart TD
    OT["FR-OT / ICU / ER (Future)"] -->|"source_event_id"| REC["FR-CSSD CssdReceipt"]
    HR["FR-HR Employee"] --> CSSD["FR-CSSD Operators & Supervisors"]
    ADM["FR-ADM Department"] --> CSSD
    CSSD --> AUD["FR-SYS AuditEvent"]
```

## 3. Workflows

### Dirty Receipt & Decontamination

```mermaid
flowchart LR
    DEPT["OT / ICU / Ward"] -->|"Dirty Set"| REC["CssdReceipt (idempotent source_event_id)"]
    REC -->|"Auto-created"| DECON["DecontaminationWorkOrder (pending)"]
```

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> in_progress
    in_progress --> completed
    in_progress --> reprocessing_required
    completed --> inspection_passed
    completed --> inspection_failed
    inspection_failed --> reprocessing_required
    reprocessing_required --> in_progress
```

### Assembly & Packaging

```mermaid
flowchart LR
    PASS["inspection_passed"] --> ASM["Verify Set Items & Snapshot Composition"]
    ASM -->|"All Mandatory Present (or Exception)"| PKG["SetAssemblyPackage (packaged)"]
```

### Sterilization Cycle & Batch Release

```mermaid
stateDiagram-v2
    [*] --> loaded
    loaded --> running
    running --> monitoring_pending
    monitoring_pending --> passed: Physical + Chem + Bio OK
    monitoring_pending --> failed
    passed --> released: Authorized Release
    passed --> rejected: Reject
```

```mermaid
flowchart TD
    B["SterilizationBatch"] --> CHK{"physical_params_ok AND chem==PASS AND bio in {PASS, NOT_REQUIRED}?"}
    CHK -->|"Yes"| REL["RELEASED -> Packages STERILE_STORED"]
    CHK -->|"No"| REJ["REJECTED / Blocked -> Packages QUARANTINED"]
```

### Sterile Distribution, Recall & Reprocessing

```mermaid
flowchart LR
    STORE["STERILE_STORED + Batch RELEASED"] --> DIST["SterileDistribution (ISSUED)"]
    DIST --> RET["CssdReturn (QUARANTINED)"]
    RET -->|"reprocessing_triggered=true"| NEWREC["New CssdReceipt + Decon"]
```

```mermaid
flowchart LR
    REC["CssdRecall Initiated"] --> BAT["Batch -> RECALLED"]
    BAT --> PKG["Packages -> RECALLED"]
    PKG --> DEPTS["Identify Affected Destination Departments"]
```

## 4. API Endpoints (`/api/v1/cssd/`)
- `GET /overview/`
- `GET, POST /categories/`, `GET, POST /instruments/`, `GET, POST /instrument-sets/`, `GET, POST /equipment/`
- `GET, POST /receipts/`, `GET /decontamination/`, `POST /decontamination/<id>/advance/`
- `GET, POST /packages/`, `GET, POST /batches/`, `POST /batches/<id>/advance/`, `POST /batches/<id>/release/`
- `GET, POST /distributions/`, `GET, POST /returns/`, `GET, POST /recalls/`
- `GET /traceability/?q=...`, `GET /reports/export/` (CSV)

## 5. Setup & Tests
```powershell
.\.venv\Scripts\python.exe backend\manage.py migrate
.\.venv\Scripts\python.exe backend\manage.py seed_demo
cd backend && ..\.venv\Scripts\python.exe -m pytest apps/cssd/tests.py -v
cd frontend && npm test
```
