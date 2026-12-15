# FR-PHM pharmacy review and inventory dependency

The Pharmacy Stock tab provides a live, searchable, paginated review queue. Staff use the existing Prescriptions tab for finalized and cancelled prescription history and private PDFs. The queue uses canonical FR-RX patient, encounter, prescriber and medication snapshots, including the prescribed quantity. It excludes drafts, cancellations and prescriptions past their recorded validity date.

GET `/api/v1/pharmacy/queue/` requires the pharmacy workspace, R-06 and FR-RX prescription view permission. Pharmacy prescription reads enforce hospital scope using the active grant's department. Allergy status requires verification in the clinical record.

| Requirement | Status |
|---|---|
| FR-RX queue, prescription details and navigation | Implemented |
| FR-IAM pharmacist access and hospital scope | Implemented |
| INT-04A availability, mapping and FEFO issue | Requires shared inventory store, medicine mapping, eligible batch lookup, locked issue and movement references |
| Pharmacy returns | Implemented against committed FR-PHM issue movement IDs through the inventory reversal contract; cumulative quantity, idempotency and batch disposition remain inventory-owned |
| Dispensing and partial fulfillment | Require finalized-prescription reservation and issue calls, committed dispensation quantities, and approved billing and FR-RX fulfillment feedback contracts |
| INT-04B billing and FR-RX fulfillment feedback | Require committed dispensation quantities, stable source references and approved pricing and reversal contracts |

There are no Pharmacy-owned stock balances, dispensing mutations, charge events or new migrations in this increment. Returns require a prior committed FR-PHM inventory issue. Deployments use existing session authentication and PostgreSQL configuration. FR-PHM remains work in progress.
