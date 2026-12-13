# FR-AMB — Ambulance Management

## 1. Module Overview
`apps.ambulance` implements Ambulance & Emergency Transportation Management for NextCare Hospital Management & ERP (LKSH), integrated into the Facilities portal (`Ambulance` tab) and `/api/v1/ambulance/`.

## 2. Architecture & Integrations
- **Asset Management (`apps.assets`)**: `AmbulanceVehicle.asset` links to `Asset`; `AmbulanceEquipmentAssignment.equipment_asset` links onboard equipment to `Asset`; `AmbulanceMaintenanceLog.work_order` links to `MaintenanceWorkOrder`.
- **HR & Attendance (`apps.hr`, `apps.attendance`)**: `AmbulanceDriverProfile.employee` links to `Employee` (`EmploymentStatus.ACTIVE` required) and validates active `ShiftAssignment` when attendance shifts are configured. Supporting dispatch staff reference `Employee`.
- **Patients & Administration (`apps.patients`, `apps.administration`)**: `EmergencyTransportRequest` and `PatientTransportRecord` link to `Patient` and `Department`; `allocate_sequence_number` generates `AMB`, `AMB-REQ`, `AMB-DSP`, `AMB-TRP`, and `AMB-TRN` numbers.
- **Notifications & Audit (`apps.notifications`, `apps.common.audit`)**: Uses `try_notify_scoped_recipients` (`amb.*` event types) and `record_audit_event` (`module_code="FR-AMB"`).
- **Documented Missing Dependencies**: `ipd`/`bed` and `finance` modules do not exist in `backend/apps/`. `PatientTransportRecord.admission_reference` and `FuelExpenseRecord.finance_reference` provide clean integration boundaries. No external GPS provider is connected; `AmbulanceLocationUpdate` stores explicit location updates without fabricated coordinates.

### A. Ambulance Module Architecture
```mermaid
flowchart LR
  UI["React AmbulanceWorkspace (Facilities > Ambulance)"] --> API["DRF /api/v1/ambulance/"]
  API --> SVC["apps.ambulance.services"]
  SVC --> DB[(PostgreSQL amb_* tables)]
  SVC --> AST["apps.assets (Asset, WorkOrder)"]
  SVC --> HR["apps.hr & apps.attendance (Employee, ShiftAssignment)"]
  SVC --> PAT["apps.patients & apps.administration"]
  SVC --> AUD["apps.audit & apps.notifications"]
```

### B. Emergency Request Workflow
```mermaid
flowchart TD
  Create["Create Request (new)"] --> Review["Prioritize / Validate"]
  Review -->|"Cancel with reason"| Cancelled["cancelled"]
  Review -->|"Dispatch"| Dispatched["dispatched"]
  Dispatched --> InProgress["in_progress"]
  InProgress --> Completed["completed"]
```

### C. Ambulance Dispatch Workflow
```mermaid
flowchart TD
  Lock["Lock Request, Vehicle, Driver (select_for_update)"] --> VehCheck{"Vehicle active, available, no open maintenance, valid mandatory docs?"}
  VehCheck -- No --> Reject["400 ValidationError"]
  VehCheck -- Yes --> DrvCheck{"Driver HR active, valid licence, on active shift, available?"}
  DrvCheck -- No --> Reject
  DrvCheck -- Yes --> StaffCheck{"Supporting staff >= category.min_staff_count?"}
  StaffCheck -- No --> Reject
  StaffCheck -- Yes --> Commit["Create Dispatch + Trip, mark vehicle & driver busy, audit & notify"]
```

### D. Trip Lifecycle
```mermaid
stateDiagram-v2
  [*] --> scheduled
  scheduled --> en_route_pickup
  scheduled --> at_pickup
  scheduled --> in_transit
  scheduled --> cancelled
  en_route_pickup --> at_pickup
  en_route_pickup --> in_transit
  en_route_pickup --> interrupted
  en_route_pickup --> cancelled
  at_pickup --> in_transit
  at_pickup --> interrupted
  at_pickup --> cancelled
  in_transit --> arrived_destination
  in_transit --> completed
  in_transit --> interrupted
  in_transit --> cancelled
  arrived_destination --> completed
  arrived_destination --> interrupted
  interrupted --> en_route_pickup
  interrupted --> in_transit
  interrupted --> completed
  interrupted --> cancelled
```

### E. Entity Relationship Diagram
```mermaid
erDiagram
  AmbulanceCategory ||--o{ AmbulanceVehicle : classifies
  AmbulanceVehicle ||--o{ AmbulanceComplianceDocument : has
  AmbulanceVehicle ||--o{ AmbulanceDriverProfile : assigned_to
  AmbulanceVehicle ||--o{ AmbulanceEquipmentAssignment : carries
  AmbulanceVehicle ||--o{ AmbulanceMaintenanceLog : serviced_by
  AmbulanceVehicle ||--o{ FuelExpenseRecord : incurs
  EmergencyTransportRequest ||--o| AmbulanceDispatch : fulfilled_by
  AmbulanceDispatch ||--|| AmbulanceTrip : starts
  AmbulanceTrip ||--o{ AmbulanceLocationUpdate : logs
  AmbulanceTrip ||--o{ PatientTransportRecord : records
```

## 3. API Endpoints (`/api/v1/ambulance/`)
- `GET /overview/`
- `GET/POST /categories/`
- `GET/POST /fleet/`, `GET/PATCH /fleet/<uuid:ambulance_id>/`
- `GET/POST /drivers/`
- `GET/POST /requests/`, `POST /requests/<uuid:request_id>/cancel/`
- `GET/POST /dispatches/`
- `GET /trips/`, `POST /trips/<uuid:trip_id>/transition/`, `GET /trips/export.csv`
- `GET/POST /locations/`
- `GET/POST /transports/`
- `GET/POST /equipment/`
- `GET/POST /expenses/`
- `GET/POST /maintenance/`, `POST /maintenance/<uuid:log_id>/return-to-service/`
- `GET/POST /compliance/`

## 4. Testing Instructions
Run backend PostgreSQL tests:
```bash
cd backend && pytest -v
```
Run frontend tests and build:
```bash
cd frontend && npx vitest run --maxWorkers=1 && npm run build
```
