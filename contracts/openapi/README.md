# OpenAPI Contracts (`contracts/openapi/`)

This directory holds the reviewed REST API contracts published by Member A before Member B frontend integration.

## Active Baseline
- Specification authority: [../../docs/specifications/02_api_and_socket_specs.md](../../docs/specifications/02_api_and_socket_specs.md)
- Authentication contract (`ADR-002`): V4 department-specific login routes submit `username` (or email where configured), `password`, and `workspace_slug` to `POST /api/v1/auth/login/`, validated server-side against `iam_users`, `iam_user_roles`, and `iam_workspace_grants`.
- Response envelopes: `data`, `meta` (`request_id`, `timestamp`, `pagination`), `links`, and standardized `error` envelope.

## Contract Artifacts
- [nextcare-v1.yaml](nextcare-v1.yaml) — generated directly from implemented Django views via `drf-spectacular`.
- [api_coverage_matrix.md](api_coverage_matrix.md) — canonical 44-module planned vs implemented REST/WS coverage matrix (`480` unique planned ops vs `8` implemented paths).
- [sprint1_reception_contracts.md](sprint1_reception_contracts.md) — finalized Sprint 1 `FR-PAT` (`5`) / `FR-APT` (`7`) / `FR-QUE` (`8`) = **`20`** REST operations & WebSocket contract baseline.
