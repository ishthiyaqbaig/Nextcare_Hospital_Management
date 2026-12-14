# Backend integration blockers

The consolidated backend provides APIs for the modules below; the frontend still renders clearly labelled, local synthetic previews instead of calling those APIs: ER, IPD, BED, ICU, OT, MAT, INS, GOV, PRO, INV, MOR, TEL, RUR, MRD, QLT, and RPT. These are frontend integration gaps, not missing backend applications.

Additional partial gaps:

- IAM has workspace grants and role/resource catalogs, but no effective module/action permission list for the signed-in user.
- BBK request processing exists; unit inventory/release screens need approved screening, quarantine, compatibility, and release policies.
- PHM has a prescription-backed queue, but the frontend does not call the backend dispensing and inventory batch operations.
- FIN has collections/refund screens; configurable posting APIs exist but journal and settlement screens are not connected. Expenses remain unsupported and are shown as unavailable.
- HSK exposes housekeeping and linen resources, but its full laundry workflows are not represented by the live screen.
- COM exposes notification delivery, not template management.
- SYS has an audit view; backup/verification/restore APIs exist but are not connected to a frontend client. Runtime configuration and isolated restore acceptance remain required.
- WEB displays public content but has no website administration API.
- AMB's existing API requires the Facilities workspace grant even though the V4 design register assigns AMB to Emergency.
- The supplied source did not include the referenced BRD/FRD/SRS or role-dashboard UX specification. Confirm detailed requirements before replacing demos with production workflows.

These gaps are visible in [the implementation matrix](MODULE_IMPLEMENTATION_MATRIX.md) and [API integration matrix](API_INTEGRATION_MATRIX.md). No module silently falls back from an API error to mock data.
