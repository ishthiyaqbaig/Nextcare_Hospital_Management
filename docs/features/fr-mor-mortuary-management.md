# FR-MOR Mortuary Management

FR-MOR adds an operational mortuary register under the existing Facilities portal. It references canonical Patient and IPD Admission records, uses the existing IAM grants, audit ledger, notification producer and response envelope, and leaves clinical death documentation with Medical Records and authorized clinicians.

## Scope and boundaries

- Registers patient-linked and external deceased admissions, intake identity tags, storage, belongings, representatives, document references, inspections, release requests, transfers, and authorized disposal.
- Patient-linked release, transfer, and disposal fail closed unless the FR-MRD `get_mrd_clearance_for_patient_or_encounter` contract reports cleared status. FR-MOR does not write or amend that clearance.
- External identity intake is operational. Only an R-03 Medical Officer can submit external death facts and a verification decision through the clinical endpoint; patient-linked clinical facts remain owned by MRD.
- Document metadata may reference a secure external `DocumentFile` UUID. File upload returns `424 DOCUMENT_SERVICE_UNAVAILABLE` until the repository has an authenticated secure document service. No public URL or local file store is introduced.
- Preservation readings are manual only. The API rejects `reading_source=sensor` because there is no sensor adapter. Equipment IDs remain references; Asset Management and Maintenance are not present on the selected integration baseline.
- No statutory clearance is presumed. Authority holds and clearance are represented per case, with an audited approval and verified authority document.
- HR does not expose a canonical employee record in this baseline. Staff are attributed to the existing IAM User identity.

## Architecture

```mermaid
flowchart LR
  UI[Facilities portal · Mortuary tab] --> API[Versioned Django REST API]
  API --> AUTH[IAM grant and FR-MOR permission scopes]
  API --> SVC[Mortuary services and transaction rules]
  SVC --> DB[(PostgreSQL mortuary tables)]
  SVC --> PAT[Patient and IPD Admission]
  SVC --> MRD[MRD clearance read contract]
  SVC --> AUD[Shared append-only audit ledger]
  SVC --> NOTIF[Shared zero-PHI notification producer]
  SVC -. secure file reference only; upload fails closed .-> DOC[DocumentFile service dependency]
  SVC -. equipment reference only .-> ASSET[Asset and Maintenance dependency]
```

## Data model

`MortuaryRecord` is the operational case register. It references a canonical `Patient` and optional IPD `Admission`, or records a controlled external identity. Patient name and hospital number are snapshots for register continuity, not replacement patient records. Identification verification, external declaration verification, restriction status and lifecycle state are separate.

`StorageUnit` describes a mortuary room/compartment and its capacity/status. `StorageAllocation` is historical; a conditional unique constraint permits at most one active allocation per record. Allocation takes row locks on the record and unit and checks capacity in one transaction. Release, transfer and disposal close the allocation rather than deleting it.

`PreservationInspection`, `PersonalBelonging`, `AuthorizedContact`, `MortuaryDocumentReference`, `ReleaseRequest`, and `MortuaryTransfer` preserve custody and workflow evidence. All domain records use UUIDs, timezone-aware timestamps, `PROTECT` foreign keys and hard-delete guards. The shared AuditEvent table stores sensitive action history; no duplicate audit table is added.

## Workflows

### Deceased registration

```mermaid
flowchart TD
  A[Start intake] --> B{Canonical patient available?}
  B -->|Yes| C[Reference Patient and optional IPD Admission]
  B -->|No| D[Enter external identity and declaration references]
  C --> E[Create operational mortuary record and unique tag]
  D --> E
  E --> F[Receive and record staff/time/condition]
  F --> G[Verify identity and allocate storage]
  G --> H{Patient linked?}
  H -->|Yes| I[MRD owns clinical death documentation and clearance]
  H -->|No| J[R-03 Medical Officer verifies external declaration]
  I --> K[Continue inspection, custody, and document workflows]
  J --> K
```

### Storage allocation

```mermaid
flowchart TD
  A[Choose record and storage unit] --> B[Lock record and storage unit]
  B --> C{Record open, unit usable, and capacity available?}
  C -->|No| D[Reject without changing occupancy]
  C -->|Yes| E{Existing active allocation?}
  E -->|Yes| F[Close prior allocation with actor/time/reason]
  E -->|No| G[Create active allocation]
  F --> G
  G --> H[Update unit occupancy and record status]
  H --> I[Write audit event]
```

### Release, transfer, and disposal

```mermaid
flowchart TD
  A[Submit action request] --> B[Verify identity and contact/authority]
  B --> C[Check required verified documents]
  C --> D{Patient-linked record?}
  D -->|Yes| E{MRD clearance is cleared?}
  D -->|No| F{External declaration verified?}
  E -->|No| X[Keep blocked and return blockers]
  F -->|No| X
  E -->|Yes| G{Authority hold or discrepancy?}
  F -->|Yes| G
  G -->|Yes| X
  G -->|No| H[Authorized approver decides]
  H --> I[Physical handover acknowledgement]
  I --> J[Close active storage allocation]
  J --> K[Persist lifecycle state and audit event]
```

## Access and permission model

FR-MOR uses the existing Facilities (`facilities`) workspace; it does not add a 25th portal. `seed_demo` idempotently creates the FR-MOR permission catalog and binds the existing baseline roles. R-01 handles configuration and operations; R-02 is the sole approval role; R-04 handles operational intake/custody; R-13 handles storage and transfer operations; R-03 has read access plus external clinical declaration review; and R-15 is read-only audit/report access. Release requesters cannot approve their own requests, approvers cannot record the physical handover, and transfer requesters cannot complete their own transfer. Each request checks active grants, workspace, role and scoped permission server-side. Restricted case details are withheld from non-approver and auditor operational views; the restricted-case endpoint is approver-only.

## API

All routes are under `/api/v1/mortuary/`, require the existing session authentication and return the standard NextCare JSON envelope unless they return CSV or the explicit 424 upload boundary.

| Route | Purpose |
| --- | --- |
| `GET access/` | Effective FR-MOR permissions for the active Facilities grant; drives permission-aware navigation and action controls |
| `GET dashboard/` | Operational counts and filtered count |
| `GET, POST records/` | Search/list and register mortuary records |
| `GET records/{id}/` | Detail and MRD clearance summary |
| `POST records/{id}/identification/` | Record identity status and verification actor/time |
| `POST records/{id}/death-verification/` | Authorized external declaration verification; patient-linked records rejected |
| `GET, POST storage-units/` | List/configure rooms and compartments |
| `POST storage-units/{id}/status/` | Mark unit available, reserved, maintenance or unavailable |
| `GET, POST records/{id}/storage/` | Allocation and reassignment history |
| `GET, POST inspections/` | Manual preservation inspection, condition and corrective action |
| `GET, POST, PATCH records/{id}/belongings/` | Custody inventory and handover acknowledgement |
| `GET, POST records/{id}/contacts/` | Register and view contacts; family status is not authorization |
| `POST contacts/{id}/decision/` | Approve/reject/revoke contact authorization |
| `GET, POST records/{id}/documents/` | Secure file reference metadata and verification state |
| `POST records/{id}/documents/upload/` | Fails closed with 424 until DocumentFile service exists |
| `POST documents/{id}/decision/` | Verify, reject or expire a document reference |
| `GET release-requests/`, `POST records/{id}/release-requests/` | Review and submit controlled release requests |
| `POST release-requests/{id}/decision/`, `POST release-requests/{id}/handover/` | Approve/hold/reject and record physical handover |
| `GET, POST records/{id}/transfers/`, `POST transfers/{id}/complete/` | Transfer authorization and destination handover |
| `POST records/{id}/case/` | Approver restriction and clearance state changes |
| `POST records/{id}/disposal/` | Audited disposal under a verified authority reference |
| `GET reports/` | Database-backed register with date/status filters; `format=csv` exports CSV |
| `GET audit/` | Paginated FR-MOR rows from shared redacted audit ledger |

## Business rules and security

- A record has a unique mortuary number and unique tag. Patient identity is a foreign-key reference; a merged patient cannot be selected instead of its canonical identity.
- Assignment is serialized with database row locks; a partial unique constraint protects one active allocation per record. Unit capacity, maintenance, reserved and unavailable states are enforced.
- Identification status alone is insufficient: a verification timestamp/actor is also required.
- Release requires an authorized recipient, matching presented identity reference, verified release authorization, no unresolved hold, and MRD clearance for patient-linked records. External records also require verified declaration and identity references.
- Transfer requires verified transfer authorization and does not use the body-release authorization document. Disposal requires an exact verified disposal authorization reference.
- Contact relationship never implies release permission. Document download URLs are not exposed.
- Important mutations, decisions, inspections, allocation changes and record detail access produce shared audit events. Notifications are generic, role-scoped and contain no names or direct identifiers.
- All persistence uses project timezone settings (`Asia/Kolkata` by default) with timezone-aware Django values.

## Testing

Run from `backend/` with the project virtual environment and a reachable PostgreSQL configured from local environment variables:

```powershell
pytest apps/mortuary/tests.py
python manage.py check
python manage.py makemigrations mortuary --check --dry-run
ruff check apps/mortuary apps/common/queries.py apps/iam/management/commands/seed_demo.py
```

The storage transaction tests require PostgreSQL. The current branch intentionally does not substitute SQLite.
