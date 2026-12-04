## Summary
- Phase / Checkpoint ID (e.g. `Phase 1 / S01-CP01` or `Final Sprint -> main`):
- Source Requirement IDs (e.g. `FR-PAT-01..05`, `BRL-001`):
- Module ID (`docs/module_register.csv`):
- Full-Stack Domain Owner (`A = ERP & Shared Backend` / `B = Clinical HMS & Frontend Foundation`):
- Priority (`P0` / `P1` / `P2`):

## Scope & Changes
- Backend files / Migrations changed (`backend/apps/...`):
- Frontend V4 files changed (`frontend/src/features/...`):
- Shared Contract changes (`contracts/openapi/`, `contracts/events/`, [integration_register.md](../contracts/events/integration_register.md)):

## Security, Integration & Governance Checks
- [ ] Synthetic data only (no real PHI, credentials, `.env`, or `.docx`)
- [ ] Domain ownership & shared boundaries respected (both backend & UI delivered for assigned module; zero unauthorized cross-app DB writes)
- [ ] Shared contracts jointly approved prior to implementation (`contracts/` never altered silently)
- [ ] Backend enforces role, department, workspace grant, and patient scope (`401`/`403`/`404`/`409` tested)
- [ ] Audit event (`AuditEvent`) recorded for sensitive actions
- [ ] Database migrations reviewed for compatibility (`makemigrations --check --dry-run` clean)
- [ ] Live API + PostgreSQL persistence verified (no mock-only flows marked complete; `P2` previews labeled)
- [ ] Ancestry-preserving merge target (`--no-ff`) used into `integration/sprint-NN`

## Tests Executed & Integration Status
- Backend checks (`ruff check .`, `manage.py check`, `manage.py spectacular --validate --fail-on-warn`, `pytest --reuse-db -v`):
- Frontend checks (`npm run lint`, `npx tsc -b --noEmit`, `npm test`, `npm run build`):
- Repo check (`py -3.11 scripts/validate_repo.py`):
- Live API / PostgreSQL / WebSocket / Browser verification status:
- Remaining defects (severity — zero `Critical`/`High` permitted for sprint acceptance):
