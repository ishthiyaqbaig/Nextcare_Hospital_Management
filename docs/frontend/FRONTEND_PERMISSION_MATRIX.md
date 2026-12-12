# Frontend permission matrix

| Screen type | Workspace entry rule | Action authorization |
|---|---|---|
| API-backed module | A matching workspace grant from `/auth/workspaces/`; deep links must match the module's registered workspace | Existing backend API permission and scope checks remain authoritative. API errors remain visible; they do not fall back to mocks. |
| Demo-only module | A matching workspace grant plus the demo-only role allowlist in `moduleRegistry.ts` | Mutations alter synthetic local browser data only. The allowlist is a preview gate, not a security boundary. |
| Partial module | A matching workspace grant; mock-only portion also follows its preview allowlist where defined | Live portion uses existing API checks; missing portion is labelled and local-only. |
| Public website | Public route | No authenticated workspace is required for public information. |

The authenticated role comes from the active server-resolved workspace grant. The current `/auth/workspaces/` response contains workspace, role, and department context; this branch has no effective per-module/action permission response for the UI. Do not treat hidden buttons, route guards, role labels, or demo allowlists as backend authorization. The server must continue validating every read and write.

Demo-only preview role mapping: ER/IPD/ICU/OT/MAT use clinical/front-desk/auditor role codes; BED uses nurse/inventory/auditor; INS/GOV use director/billing/accountant/auditor; PRO/INV use inventory/auditor; MOR uses administrator/nurse/auditor; TEL uses doctor/reception/patient; RUR uses reception/patient/auditor; MRD uses administrator/patient/auditor; QLT uses administrator/director/auditor; RPT uses director/accountant/auditor; SYS uses administrator/auditor/IT administrator. Auditor previews are read-only. Patient roles may add requests in TEL/RUR/MRD but cannot advance workflow states. Exact role codes are in the registry and are preview-only.
