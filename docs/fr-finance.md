# FR-FIN — Finance and Accounting backend

FR-FIN adds a hospital-scoped chart of accounts, explicit financial periods, draft and posted journal entries, the general ledger and trial balance. Monetary values use `DecimalField(18, 2)`. Account codes and financial-period dates are configured by authorized staff; no chart, opening balances, tariff mappings, or accounting defaults are seeded.

## APIs

All routes require an authenticated finance workspace grant and the listed FR-FIN IAM permission. Hospital scope is resolved from the active grant and every queried ledger record is constrained to that hospital.

| Route | Methods | Permission |
|---|---|---|
| `/api/v1/finance/accounts/` | GET, POST | `account:view`, `account:configure` |
| `/api/v1/finance/posting-mappings/` | GET, PUT | `account:view`, `account:configure` |
| `/api/v1/finance/periods/` | GET, POST | `period:view`, `period:configure` |
| `/api/v1/finance/periods/{period_id}/close/` | POST | `period:configure` |
| `/api/v1/finance/journal-entries/` | GET, POST | `journal_entry:view`, `journal_entry:create` |
| `/api/v1/finance/journal-entries/{entry_id}/` | PATCH | `journal_entry:update` (drafts only) |
| `/api/v1/finance/journal-entries/{entry_id}/post/` | POST | `journal_entry:approve` |
| `/api/v1/finance/ledger/{account_id}/` | GET | `report:view` |
| `/api/v1/finance/trial-balance/` | GET | `report:view` |
| `/api/v1/finance/payroll-batches/{batch_id}/post/` | POST | `journal_entry:approve` |

Draft journal entries can be corrected before posting. Journal posting is atomic, requires at least two lines with exactly one positive debit or credit per line, validates active postable same-hospital accounts, and requires equal positive debit and credit totals in an open period. Posted entries and lines are immutable through model protections and PostgreSQL triggers. Audit events are written in the same transaction. Source-system/reference uniqueness and row locks protect retry and duplicate posting.

## Integration boundaries and pending configuration

- **Payroll:** consumes the documented immutable `PayrollAccountingBatch` emitted by FR-PRL. New payroll batches contain mapping keys, not embedded account codes. FR-FIN operators configure hospital-scoped debit/credit account pairs at `/posting-mappings/` for each payroll component. Posting requires active, postable accounts and exactly one open FR-FIN period to contain the batch date. It fails closed otherwise. Payroll has no hospital foreign key; the consumer therefore refuses posting unless exactly one active hospital exists.
- **INS/GOV settlements:** `ins.claim.settled.v1` and `gov.claim.settled.v1` have durable FR-FIN consumers. Each nonzero settlement, withholding, and disallowance component requires a hospital-scoped mapping; missing configuration leaves the outbox event pending and retryable. FR-FIN mappings explicitly select debit and credit accounts; no codes or default accounting entries are seeded.
- **Billing and payments/refunds:** no approved accounting event/ledger mapping for invoice finalization, collections, refunds, or reversals was found in the committed contracts. These are not auto-posted. An owner-approved source contract and account mapping are required.
- **Assets:** the committed asset workflow exposes a `finance_posting_reference` but no approved journal amount/line contract. No asset journal is fabricated.
- **Procurement/AP:** no approved FR-PRO-to-GL posting contract was found in the inspected baseline. AP auto-posting remains pending.
- No opening balances, numbering convention, period cadence, close/reopen policy, reporting basis, account mapping, or approval-role assignment is supplied by this implementation. API permissions are registered in the IAM permission catalog; demo role grants are read-only for the existing Accountant role. Write/post grants must be explicitly assigned through IAM governance.

The original ERP DOCX and a detailed FR-FIN specification were not present in the inspected checkout. This document describes implemented backend behavior and dependencies found in committed `README.md`, `docs/fr-payroll.md`, `docs/fr-assets.md`, and OpenAPI contracts; it does not claim complete ERP acceptance.
