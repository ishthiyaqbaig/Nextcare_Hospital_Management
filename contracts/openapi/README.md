# OpenAPI Contracts (`contracts/openapi/`)

This directory holds the reviewed REST API contracts published by Member A before Member B frontend integration.

## Active Baseline
- Specification authority: [../../docs/specifications/02_api_and_socket_specs.md](../../docs/specifications/02_api_and_socket_specs.md)
- Authentication contract (`ADR-002`): V4 department-specific login routes submit `username` (or email where configured), `password`, and `workspace_slug` to `POST /api/v1/auth/login/`, validated server-side against `iam_users`, `iam_user_roles`, and `iam_workspace_grants`.
- Response envelopes: `data`, `meta` (`request_id`, `timestamp`, `pagination`), `links`, and standardized `error` envelope.

## Planned Contract Files (Task 01B+)
- `nextcare-v1.yaml` — generated/maintained via `drf-spectacular` and jointly reviewed before frontend integration.
