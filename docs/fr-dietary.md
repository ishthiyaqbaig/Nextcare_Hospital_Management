# FR-DIE — Dietary and Kitchen Management

**Project:** NextCare Hospital Management & ERP (LKSH)  
**Module:** FR-DIE (`apps.dietary` + `frontend/src/features/dietary`)  
**Branch:** `feature/dietary-management`

---

## 1. Module Architecture

```mermaid
flowchart LR
    UI["DietaryWorkspace (Facilities -> Dietary)"] --> API["/api/v1/dietary/ (DRF + PortalPermission)"]
    API --> SVC["apps.dietary.services"]
    SVC --> DB["PostgreSQL (die_* tables)"]
    PAT["FR-PAT (Patient) & FR-OPD (Encounter)"] --> SVC
    EMR["FR-EMR (PatientAllergy)"] --> SVC
    HR["FR-HR (Employee)"] --> SVC
    ADM["FR-ADM (allocate_sequence_number)"] --> SVC
    SVC --> AUD["FR-SYS AuditEvent"]
    SVC -. "Integration Boundary" .-> INV["Future FR-INV / FR-PROC / FR-IPD"]
```

## 2. Dietary Order Workflow

```mermaid
flowchart TD
    DOC["Doctor / Dietitian"] --> ORD["create_diet_order()"]
    ORD --> SUP["Supersede Prior Active Orders + Cancel Future Allocated Trays"]
    SUP --> HIST["DietOrderHistory + AuditEvent"]
    ORD --> CHK{"NPO or Allergy Conflict?"}
    CHK -- NPO --> BLK1["400 npo_restriction"]
    CHK -- Allergy Match in Profile/EMR --> BLK2["400 allergy_conflict + AuditEvent(DENIED)"]
    CHK -- Safe & Category Match --> ALLOC["Create MealAllocation (TRAY-...)"]
```

## 3. Kitchen Workflow

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> planned
    planned --> preparing
    preparing --> quality_check
    quality_check --> ready: FoodQualityInspection (pass)
    quality_check --> rejected: FoodQualityInspection (fail)
    rejected --> preparing: Re-preparation
    ready --> dispatched
    dispatched --> delivered
```

## 4. Meal Delivery Workflow

```mermaid
sequenceDiagram
    participant K as Kitchen Staff
    participant API as FR-DIE API
    participant W as Ward Nurse / Delivery
    K->>API: POST /allocations/{id}/dispatch/
    API-->>K: 200 Dispatched (requires Ready batch & Active non-NPO order)
    W->>API: POST /allocations/{id}/deliver/
    API-->>W: 200 Delivered (requires confirmed_by_name) or Undelivered/Refused/Returned
```

## 5. Entity Relationship Diagram

```mermaid
erDiagram
    Patient ||--o| PatientDietaryProfile : has
    Patient ||--o{ DietOrder : receives
    DietCategory ||--o{ DietOrder : classifies
    DietOrder ||--o{ DietOrderHistory : logs
    DietOrder ||--o{ MealAllocation : generates
    MealSchedule ||--o{ KitchenBatch : schedules
    MenuItem ||--o{ KitchenBatch : prepared_in
    KitchenBatch ||--o{ FoodQualityInspection : verified_by
    KitchenBatch ||--o{ MealAllocation : supplies
    KitchenBatch ||--o{ FoodWastageRecord : records_loss
```

---

## API Endpoints (`/api/v1/dietary/`)

- `GET /overview/` — Dietary dashboard KPIs (`service_date` filter)
- `GET, POST /categories/` — Configurable diet categories (`is_npo`, `is_therapeutic`)
- `GET, POST /profiles/` — Patient dietary assessment & allergen profiles
- `GET, POST /orders/` & `POST /orders/{order_id}/discontinue/` — Clinical diet orders & history
- `GET, POST /schedules/` — Meal schedules by `service_date` and `meal_slot`
- `GET, POST /menu-items/` — Menu items with diet categories, ingredients, and allergen tags
- `GET, POST /batches/` & `POST /batches/{batch_id}/transition/` — Kitchen batch workflow
- `GET, POST /inspections/` — Food quality & temperature inspections
- `GET, POST /allocations/` — Patient meal tray allocation (NPO, allergy, category & duplicate guarded)
- `POST /allocations/{allocation_id}/dispatch/` & `POST /allocations/{allocation_id}/deliver/`
- `GET, POST /wastage/` — Food wastage tracking
- `GET /reports/export.csv` — CSV meal distribution export
