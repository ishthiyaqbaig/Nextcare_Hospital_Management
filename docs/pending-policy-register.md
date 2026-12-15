# NextCare Pending Policy and Contract Register

This register records decisions that are not established by the committed sources currently available. Entries are blockers, not approved defaults or policy proposals.

## FR-ADM — Hospital Administration

| Topic | Confirmed repository evidence | Decision or contract still needed | Safe implementation boundary |
|---|---|---|---|
| Working hours and holidays | `README.md` identifies hospital holidays as partial. `HolidayCalendar` schemas in `contracts/openapi/nextcare-v1.yaml` belong to attendance; no FR-ADM holiday API/model is present. | Confirm whether FR-ADM owns a hospital-wide calendar or consumes the attendance calendar; define holiday categories, optional/closed-day behavior, recurrence, timezone handling, and update authorization. | Do not create duplicate calendar data or choose hospital dates/closures. |
| Departmental approval workflows | `README.md` identifies approval workflows as partial. No FR-ADM approval workflow API or committed approval policy was found. | Identify covered actions, states/transitions, eligible roles, separation-of-duties, delegation, and audit requirements. | Do not add inferred approver roles, limits, or workflow transitions. |
| Extended bed configuration | `README.md` identifies extended bed configuration as partial; FR-BED owns bed operations. | Confirm the FR-ADM configuration boundary and the FR-BED owner-approved API/service contract and fields. | Do not duplicate or directly write FR-BED tables. |
| Store and unit configuration | `README.md` identifies extended store configuration as partial; inventory/procurement own operational inventory data. | Confirm whether administration owns only reference settings or whether FR-INV provides the master-data contract, including fields and lifecycle. | Do not duplicate or directly write FR-INV tables. |
| Branding and logo | `HospitalProfile` contains no logo/branding fields and no applicable API contract was found. | Specify asset formats, storage/size constraints, lifecycle, and authorized update/read behavior. | Do not invent upload/storage behavior or add a schema without an approved contract. |
| Document templates | No FR-ADM template model/API or approved template contract was found. | Specify template types, permitted variables, versioning, approval, and rendering ownership. | Do not create a template system or accept arbitrary templates without requirements. |
| Configuration history | Profile updates already write transactional `AuditEvent` snapshots. No dedicated FR-ADM history endpoint is documented. | Confirm whether existing audit history satisfies the requirement or a separate history API is required, and define visibility/retention if separate. | Preserve the existing audit mechanism; do not duplicate it without a requirement. |

## Source availability

- Available: committed `README.md`, `backend/apps/administration/`, `contracts/openapi/nextcare-v1.yaml`, and current tests.
- Not found in the workspace: original `NextCare Hospital Management & ERP.docx`, `AGENTS.md`, `MEMBER_A.md`, and a separate hospital policy register or current FR-ADM specification.
- The README's module status is evidence of partial scope only; it does not supply the missing policy details above.

## Cross-module decisions still required

| Dependency | Implemented configurable mechanism | Approval or contract still required | Safe boundary |
|---|---|---|---|
| PHM–BIL–PAY | Authorized hospital medicine-to-ServiceCatalog mapping; issued quantities emit canonical BIL outbox events, and BIL resolves tariffs from the configured payer category. | Decide partial/complete return treatment after a charge is invoiced, including credit-note/refund approval and tax reconciliation. | Inventory returns remain recorded; no payment refund or invoice credit is fabricated. |
| PRL–FIN | Hospital-scoped FR-FIN mapping API accepts explicit debit/credit account pairs; newly generated payroll batches contain mapping keys only. | Finance owner must assign the correct hospital account pairs for payroll components. | Missing or inactive mappings reject posting. |
| INS/GOV–FIN | Durable settlement outbox consumers and hospital-scoped account mapping support for settled, withholding and disallowance components. | Finance owner must approve each source/component account pair and accounting treatment. | Missing mappings keep events pending; no account codes are seeded. |
| D18 | Posted journals are immutable; a source-aware clinical cancellation/financial compensating workflow is not yet present. | Approve cancellation eligibility, reviewer separation, destination period treatment, refund/credit-note rules and source-to-ledger mappings. | Do not delete posted history or create guessed compensating entries. |
| D11 | Authorized encounter payer selection supports explicit self-pay or an active linked insurance policy; unresolved encounter payer context is rejected. | Confirm whether policy activation alone is sufficient for tariff categorization or whether outpatient eligibility/preauthorization must also be required. | No inferred self-pay or policy selection; payer selection is not a coverage guarantee. |
| MAT–BBK | Existing compatibility, crossmatch, quarantine, expiry, authorization and release gates remain fail-closed. | Approve required screening/compatibility policy, crossmatch authority and blood release criteria. | No blood unit is issued when mandatory approved clinical policy is absent. |
