# FR-BBK blood request intake

Assigned doctors can submit component requests from an in-progress OPD consultation. Patient and hospital are derived from the canonical encounter. A submission UUID is scoped to the clinician and encounter. A replay with the same payload returns the existing request, and reuse with a changed payload returns 409. The encounter is locked during creation and the audit event is committed with the request.

The Blood Bank queue is read-only. Provision an approved staff role with an active Blood Bank workspace grant, a hospital-linked department, and a hospital-scoped `FR-BBK:blood_request:view` binding. The demo seeder registers the permission without assigning it to an existing clinical role. Every intake record is shown as pending review.

| Requirement | Current coverage |
|---|---|
| Clinical requests and history | OPD submission and encounter history, hospital-scoped Blood Bank queue |
| IPD and ER | Canonical modules and integration contracts are required |
| Donor registration, eligibility, collection and components | Donor identity and privacy policy, approved eligibility roles, collection and component data definitions are required |
| Screening, compatibility, quarantine and release | Validated clinical rules and approved FR-LAB verification and result-reference contracts are required |
| Reservation, issue, return, discard and transfusion traceability | Approved component ledger, custody and storage policy, release authority and transfusion incident workflow are required |
| Billing | Approved source event and charge mapping are required |

Apply the Blood Bank migration to an authorized development database with the normal Django migration command. This branch remains WIP pending the requirements above and PostgreSQL acceptance testing.
