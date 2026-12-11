# FR-AST — Asset and Equipment Management

**Project:** NextCare Hospital Management & ERP (LKSH)  
**Module:** FR-AST (`apps.assets` + `frontend/src/features/assets`)  
**Branch:** `feature/asset-management`

---

## 1. Module Architecture

```mermaid
flowchart LR
    ADM["FR-ADM (Departments & Sequences)"] --> AST["FR-AST (Assets & Maintenance)"]
    HR["FR-HR (Responsible Employees / Techs)"] --> AST
    IAM["FR-IAM (PortalPermission)"] --> AST
    CSSD["FR-CSSD (linked_cssd_equipment_id)"] -.-> AST
    AST --> AUD["FR-SYS AuditEvent"]
    AST --> FIN["FR-FIN Boundary (Depreciation & Disposal Ref)"]
```

## 2. Asset Registration & Acquisition Workflow

```mermaid
flowchart TD
    A["Acquisition Input (Purchase/Donation/Lease/Transfer)"] --> B["register_asset()"]
    B --> C["Allocate AST_CODE & AST_TAG + QR Payload"]
    C --> D["Compute Initial Net Book Value"]
    D --> E["Persist Asset + AssetStatusHistory + AuditEvent"]
```

## 3. Asset Allocation & Controlled Transfer Workflow

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> approved: approve_asset_transfer() [FR-AST transfer:approve]
    approved --> received: receive_asset_transfer()
    received --> [*]: Updates Asset.current_department & AssetAllocation
```

## 4. Preventive Maintenance Lifecycle

```mermaid
flowchart LR
    PLAN["MaintenancePlan (next_due_date)"] --> GEN["generate_due_preventive_work_orders()"]
    GEN --> WO["MaintenanceWorkOrder (open)"]
    GEN --> ADV["Advance next_due_date by frequency"]
    WO --> CLOSE["close_work_order() (labor + parts + service cost)"]
```

## 5. Breakdown & Corrective Maintenance Workflow

```mermaid
flowchart TD
    BD["report_breakdown()"] --> STAT["Asset -> under_repair"]
    STAT --> WO["MaintenanceWorkOrder (corrective)"]
    WO --> CLOSE["close_work_order()"]
    CLOSE --> RESTORE["Asset -> operational (immutable closed WO)"]
```

## 6. Calibration & Inspection Workflow

```mermaid
flowchart TD
    CAL["record_calibration()"] --> RES{"Result?"}
    RES -- passed / conditional --> OK["Record Certificate & Due Date"]
    RES -- failed --> QUAR["Transition Asset -> quarantined + AuditEvent"]
```

## 7. Physical Asset Verification Workflow

```mermaid
flowchart LR
    VER["AssetVerification (Audit Period)"] --> RES["AssetVerificationResult (verified / mismatch / not_found / damaged)"]
    RES --> INV["No Auto-Deletion; Investigation Required"]
```

## 8. Asset Depreciation & Finance Integration Boundary

`FR-FIN` (General Ledger), `FR-INV` (Inventory Spare Parts), and `FR-PROC` (Procurement/Suppliers) are not yet present in `backend/apps/`. FR-AST computes configurable Straight-Line (`SLM`) and Written-Down-Value (`WDV`) depreciation previews and emits `finance_posting_reference` on disposal without duplicating Finance GL or Procurement/Inventory masters.

```mermaid
flowchart LR
    AST["Asset (cost, residual, useful_life, method)"] --> DEP["calculate_depreciation_preview()"]
    DISP["approve_asset_disposal()"] --> FINREF["finance_posting_reference (ASTFIN...)"]
    FINREF --> FIN_PENDING["Future FR-FIN GL Posting"]
```

## 9. Asset Disposal Workflow

```mermaid
sequenceDiagram
    participant Req as Requester
    participant API as FR-AST API
    participant App as Approver (Maker != Checker)
    Req->>API: POST /disposals/ (requested)
    Req->>API: POST /disposals/{id}/approve/
    API-->>Req: 403 Maker-Checker Violation
    App->>API: POST /disposals/{id}/approve/
    API-->>App: 200 Completed + Asset -> disposed + AuditEvent
```

---

## API Endpoints (`/api/v1/assets/`)

- `GET /overview/` — Asset & maintenance KPIs
- `GET, POST /categories/` — Asset category configuration
- `GET, POST /assets/` — Asset register search/filter & registration
- `GET /assets/register.csv` — CSV asset register export
- `GET /assets/{asset_id}/` — Asset detail + depreciation preview + status history
- `POST /assets/{asset_id}/allocate/` — Department/location/employee allocation
- `POST /assets/{asset_id}/status/` — Status & condition transition
- `GET, POST /transfers/` & `POST /transfers/{transfer_id}/{approve|receive}/`
- `GET, POST /maintenance-plans/` & `POST /maintenance-plans/generate-due/`
- `GET, POST /breakdowns/`
- `GET, POST /work-orders/` & `POST /work-orders/{work_order_id}/close/`
- `GET, POST /calibrations/`
- `GET, POST /contracts/` — Warranty & AMC/CMC contracts
- `GET, POST /verifications/` & `POST /verification-results/`
- `GET, POST /disposals/` & `POST /disposals/{disposal_id}/approve/`
