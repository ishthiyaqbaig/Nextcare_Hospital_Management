# Backend integration blockers

The backend provides APIs for ER, IPD, BED, ICU, OT, MAT, INS, GOV, PRO, INV, MOR, TEL, RUR, MRD, QLT, and RPT. The 12 formerly preview-only workspaces now use authenticated live collection APIs and permission-gated create actions for bounded workflows. They remain partial integrations because not every requirements-defined lifecycle/action, linked-record picker, approval, downstream effect, and role-specific browser flow is connected and verified. See `docs/integration/FRONTEND_BACKEND_INTEGRATION_MATRIX.md`.

Additional partial gaps:

- IAM returns effective grant-scoped module/action permissions through `/auth/me/`; the UI hides ungranted operations and the backend remains authoritative. Role coverage and department scope still need browser verification.
- BBK request processing exists; unit inventory/release screens need approved screening, quarantine, compatibility, and release policies.
- PHM has a prescription-backed queue, but the frontend does not call the backend dispensing and inventory batch operations.
- FIN has collections/refund screens; configurable posting APIs exist but journal and settlement screens are not connected. Expenses remain unsupported and are shown as unavailable.
- HSK exposes housekeeping, linen and laundry batch APIs, but its full laundry workflows are not represented by the live screen.
- COM exposes notification delivery, not template management.
- SYS has an audit view; backup/verification/restore APIs exist but are not connected to a frontend client. Runtime configuration and isolated restore acceptance remain required.
- WEB displays public content but has no website administration API.
- AMB's existing API requires the Facilities workspace grant even though the V4 design register assigns AMB to Emergency.
- The user supplied `LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx` with the BRD/FRD/SRS and role-dashboard requirements. Use it alongside the supplied UX document; do not infer unapproved clinical, payer, financial, or external-provider decisions.

These gaps are visible in [the implementation matrix](MODULE_IMPLEMENTATION_MATRIX.md) and [API integration matrix](API_INTEGRATION_MATRIX.md). No module silently falls back from an API error to mock data.
