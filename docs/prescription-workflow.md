# FR-RX prescribing and pharmacy handoff

The assigned clinician can open the existing prescription editor from the selected OPD consultation. Existing FR-RX create, update, finalize and cancel permissions still govern mutations. Draft items use the existing formulary and non-formulary validation. Finalization preserves the prescribed snapshots and cancellation keeps the historical record. Finalized prescriptions are immutable through the draft editor. An approved correction policy is needed before enabling amendment of finalized prescriptions.

Clinical staff review allergies in the canonical EMR. Validated interaction and contraindication screening is unavailable. Formulary status describes eligibility for prescribing and does not indicate stock.

| Boundary | Contract |
|---|---|
| OPD and staff FR-RX | Canonical encounter, patient, prescriber, department, medication snapshots, status, validity date and version |
| Patient Portal | Paginated own finalized history and private PDF, with matching patient, department and encounter context |
| Pharmacy review | R-06 with FR-RX prescription view permission and an active hospital-linked grant. Review uses prescription and line UUIDs, patient and encounter references, prescribing identity, status, validity and prescribed quantities. Hospital scope is resolved by the server |
| Pharmacy fulfillment | FR-PHM and FR-INV own actual issue, reversal and remaining quantities. No fulfillment or amendment events are introduced here. Consumers should recheck status immediately before an authorized transaction |

The FR-PHM feature branch consumes the FR-RX serializer without relying on a new prescription model or fields. Patient PDFs identify the record version and use the canonical patient's hospital identity. The branch remains WIP pending PostgreSQL acceptance and an approved finalized-prescription amendment policy.
