# Pharmacy inventory integration requirements

FR-PHM currently provides only a hospital-scoped review queue for finalized, in-date FR-RX prescriptions. It intentionally does not record dispensing, stock, returns, or billing because FR-INV is the canonical owner.

| Capability | Owner | Required contract | Failure behaviour | Acceptance evidence |
|---|---|---|---|---|
| Medicine and batch identity | FR-INV | Canonical medicine UUID mapped to batch UUID, hospital ID and unit of measure | Reject unknown/cross-hospital mappings | Pharmacy can display an eligible batch for a prescription item |
| Availability and expiry | FR-INV | Locked eligible-batch lookup with available quantity and expiry | Reject missing, expired, quarantined or insufficient stock | No expired/insufficient batch can be issued |
| FEFO allocation | FR-INV | Server-side allocation or validated explicit batch selection | Reject stale selection | Earliest eligible expiry is selected deterministically |
| Reservation and issue | FR-INV | Idempotent reservation/issue keyed by pharmacy submission ID | No duplicate issue on replay/concurrency | One ledger movement for one dispense submission |
| Return | FR-INV | Authorized reversal referencing original issue movement | Reject unknown/already-reversed issue | Return restores stock through the canonical ledger |
| Billing | FR-BIL | Idempotent charge source reference from committed issue | No charge if issue fails; no duplicate charge on replay | One charge per committed dispensing event |

Proposed, not approved, endpoint shape: Pharmacy submits a prescription-item UUID, requested quantity, optional batch UUID, and idempotency key to an FR-INV-owned issue operation. The response must contain committed movement IDs, fulfilled quantity, remaining quantity, batch details, and a stable source-event reference. FR-PHM must not infer balances or create a competing ledger.
