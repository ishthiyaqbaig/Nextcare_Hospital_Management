## Checkpoint Evidence Record (`17` Mandatory Fields — `sprint_audit_protocol.md`)
- Checkpoint ID (e.g. `Phase 1 / P01-A-CP01` or `P01-B-CP01` or `Final Sprint -> main`):
- Module & Source Requirement IDs (e.g. `FR-PAT-01..05`, `BRL-001`, `TC-001`):
- Developer Owner (`A = ERP & Shared Backend` / `B = Clinical HMS & Shared UI`):
- Dependency Class (`I` / `C` / `H` / `X`) & Priority (`P0` / `P1` / `P2`):
- Feature Commit SHA / Integration Commit SHA (`--no-ff`):
- Outstanding Runtime Prerequisites (if upstream live dependency pending):

## Scope & Changes
- Changed Files (`backend/apps/...`, `frontend/src/features/...`, `contracts/...`):
- Migration Dependencies (`makemigrations --check --dry-run`):

## Security, Integration & Governance Checks
- [ ] Synthetic data only (no real PHI, credentials, `.env`, or `.docx`)
- [ ] Domain ownership & shared boundaries respected (zero unauthorized cross-app DB writes)
- [ ] Shared contracts jointly approved prior to coding (`contracts/` never altered silently)
- [ ] Backend enforces role, department, workspace grant, and patient scope (`401`/`403`/`404`/`409` tested)
- [ ] Audit event (`AuditEvent`) recorded for sensitive actions
- [ ] Database migrations reviewed (`A` reviews `B` clinical migrations; `makemigrations --check --dry-run` clean)
- [ ] Live API + PostgreSQL persistence verified (mocks never mark `G6` complete; `P2` previews labeled)
- [ ] Ancestry-preserving merge target (`--no-ff`) used into `integration/sprint-NN` (never unfinished directly to `main`)
- [ ] Reciprocal local verification check: Peer developer will sync & verify accepted checkpoint locally

## Verification & Approval Status (`G4`–`G7`)
- Automated Tests (`validate_repo`, `ruff`, `check`, `spectacular --validate`, `pytest --reuse-db`, `eslint`, `tsc`, `vitest`, `build`):
- Browser & Permission Verification Results:
- Defects & Retest Results (`0` Critical/High allowed for sprint acceptance):
- Peer-Review (`G5`) / Session C (`G6`) / Owner Acceptance (`G7`) Status:
