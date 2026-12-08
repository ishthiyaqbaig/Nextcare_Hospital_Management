# OpenAPI Contracts (`contracts/openapi/`)

This directory holds the reviewed REST API contracts published by Member A before Member B frontend integration.

## Active Baseline
- Specification authority: [../../docs/specifications/02_api_and_socket_specs.md](../../docs/specifications/02_api_and_socket_specs.md)
- Authentication contract (`ADR-002`): V4 department-specific login routes submit `username` (or email where configured), `password`, and `workspace_slug` to `POST /api/v1/auth/login/`, validated server-side against `iam_users`, `iam_user_roles`, and `iam_workspace_grants`.
- Response envelopes: `data`, `meta` (`request_id`, `timestamp`, `pagination`), `links`, and standardized `error` envelope.

## Contract Artifacts
- [nextcare-v1.yaml](nextcare-v1.yaml) — generated directly from implemented Django views via `drf-spectacular` (**`84`** implemented API paths exported after Sprint 1 closure; unimplemented Phase 2–8 draft routes are never claimed here).
- [canonical_api_mapping_register.md](canonical_api_mapping_register.md) — normalized `METHOD + path` mapping register reconciling Spec `02` legacy routes, the Phase 0 `8`-op baseline in `nextcare-v1.yaml`, and all `44` Sprint 1 initial draft operations (`CR-01`).
- [api_coverage_matrix.md](api_coverage_matrix.md) — canonical 44-module planned vs implemented REST/WS coverage matrix (`483` unique backticked / `501` expanded Spec `02` ops; **`498` backticked / `514` expanded** canonical union baseline vs initial `8` implemented paths prior to Sprint 1 `84`-path expansion; neither `498` nor `514` is a final immutable project-wide count prior to Phases `2–8` `G2` reviews).
- [sprint1_reception_contracts.md](sprint1_reception_contracts.md) — Sprint 1 `FR-PAT` (`5`) / `FR-APT` (`7`) / `FR-QUE` (`8`) = **`20`** REST draft operations & WS contract baseline (`CON-DRAFT`).
- [sprint1_admin_billing_contracts.md](sprint1_admin_billing_contracts.md) — Sprint 1 `FR-ADM` (`15`) / `FR-IAM` (`2`) / `FR-BIL` (`7`) = **`24`** REST draft operations (`CON-DRAFT`).
- [sprint1_notifications_contract.md](sprint1_notifications_contract.md) — Sprint 1 shared persistent notifications & ReportLab/openpyxl helper baseline.
