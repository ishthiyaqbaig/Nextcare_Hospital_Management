# Frontend permission matrix

| Screen type | Workspace entry rule | Action authorization |
|---|---|---|
| API-backed module | A matching workspace grant from `/auth/workspaces/`; deep links must match the module's registered workspace | Existing backend API permission and scope checks remain authoritative. API errors remain visible; they do not fall back to mocks. |
| Partial module | A matching workspace grant and a backend effective `view` permission for at least one displayed resource | The UI gates create actions using the matching effective resource/action grant. The API independently checks permissions, role/workspace constraints, and record scope. Missing lifecycles remain unimplemented and are listed in the integration matrix. |
| Public website | Public route | No authenticated workspace is required for public information. |

The authenticated role and effective module/action permissions come from the active server-resolved workspace grant and `/auth/me/`. Client-side gating is a usability measure only; the server validates every read and write. There is no parallel frontend role allowlist for these module screens.

The generated [role-module action matrix](../integration/ROLE_MODULE_ACTION_MATRIX.md) records the 16 baseline roles' seeded permissions from the backend source. It is not a substitute for live grant checks; actual user grants may differ. No action is inferred from a role label.
