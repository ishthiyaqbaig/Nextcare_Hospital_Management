# Backend integration blockers

This frontend branch does not change backend business rules or APIs. The following modules lack an app/API contract here and therefore use clearly labelled, local synthetic previews: ER, IPD, BED, ICU, OT, MAT, INS, GOV, PRO, INV, MOR, TEL, RUR, MRD, QLT, and RPT.

Additional partial gaps:

- IAM has workspace grants and role/resource catalogs, but no effective module/action permission list for the signed-in user.
- BBK request processing exists; unit inventory/release screens need approved screening, quarantine, compatibility, and release policies.
- PHM has a prescription-backed queue, but pharmacy stock and batch-expiry APIs are absent.
- FIN has collections/refund screens, but general-ledger, expenses, and reconciliation APIs are absent.
- HSK exposes housekeeping and linen resources, but its full laundry workflows are not represented by the live screen.
- COM exposes notification delivery, not template management.
- SYS has an audit view but no backup provider/status contract.
- WEB displays public content but has no website administration API.
- AMB's existing API requires the Facilities workspace grant even though the V4 design register assigns AMB to Emergency.
- The supplied source did not include the referenced BRD/FRD/SRS or role-dashboard UX specification. Confirm detailed requirements before replacing demos with production workflows.

These gaps are visible in [the implementation matrix](MODULE_IMPLEMENTATION_MATRIX.md) and [API integration matrix](API_INTEGRATION_MATRIX.md). No module silently falls back from an API error to mock data.
