# Cross-module workflow boundaries

## Connected workflows

- APT appointment booking and check-in feed QUE and OPD through their existing API resources; EMR opens from an authorized OPD encounter; RX prescriptions are consumed by PHM's prescription queue.
- LAB and RAD are linked to encounter records and their existing verification/report operations.
- BIL charges/invoices and PAY collections/refunds use the existing billing/payments APIs; FIN exposes the current finance workspace.
- HR, ATT, and PRL use the existing employee, attendance, and payroll APIs.
- AST, HSK, DIE, and CSSD expose their current operations APIs. AMB is available only from the Facilities grant required by its backend.
- POR calls authenticated patient endpoints for the signed-in patient's own resources.

## Explicit gaps

Demo ER, IPD, BED, ICU, OT, MAT, INS, GOV, PRO, INV, MOR, TEL, RUR, MRD, QLT, and RPT changes stay in local storage. They do not emit events, create linked objects, or change another module. No IPD/bed dependency is fabricated for ambulance. No booking is invented for telemedicine. No external insurer, government scheme, SMS, telehealth, backup, or reporting provider is implied.

Each linked workflow remains constrained by the existing backend contracts and permissions. Additional hand-offs require a reviewed API/event contract and tests before they appear as live behavior.
