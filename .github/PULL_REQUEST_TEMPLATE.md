## Checkpoint Evidence Record (`17` Mandatory Fields — `sprint_audit_protocol.md`)
1. Checkpoint ID (`P<N>-<A|B>-CP<XX>` or `Final Sprint NN -> main`):
2. Module & Source Requirement IDs (`FR-*`, `BRL-*`, `CTL-*`, `TC-*`, `INT-*`):
3. Developer Owner (`A = ERP & Shared Backend` / `B = Clinical HMS & Shared UI`) & PR Number:
4. Dependency Classification (`I` / `C` / `H` / `X`) & Demo Priority (`P0` / `P1` / `P2`):
5. Feature Branch & Feature Commit SHA (`feat/<a|b>-<module>`):
6. Candidate Integration Commit SHA (`integration/sprint-NN` `--no-ff` merge entering Session C):
7. Changed Files & Migration Dependencies (`makemigrations --check --dry-run` clean):

## Scope, Security & Integration Checks
- [ ] Synthetic data only (no real PHI, credentials, `.env*`, or `.docx`)
- [ ] Domain ownership & shared boundaries respected (zero unauthorized cross-app DB writes)
- [ ] Shared contracts jointly approved prior to coding (`contracts/` never altered silently)
- [ ] Backend enforces role, department, workspace grant, and patient scope (`401`/`403`/`404`/`409` tested)
- [ ] Audit event (`AuditEvent`) recorded for sensitive actions
- [ ] Database migrations reviewed (`A` reviews `B` clinical migrations; `makemigrations --check --dry-run` clean)
- [ ] Live API + PostgreSQL persistence verified (mocks never mark `G6` complete; `P2` previews labeled)
- [ ] Ancestry-preserving merge target (`--no-ff`) used into `integration/sprint-NN` (never unfinished directly to `main`)
- [ ] Mandatory Dual Session C executed on the exact same Candidate SHA in **BOTH `Session C-A` (`D:\Nextcare-integration`) AND `Session C-B` (`...\Nextcare-integration`)** (author = integrated regression only; non-author = independent reciprocal verification; zero `N/A` fields; `Session A`/`B` dev DBs never counted)

## Verification & Approval Status (`G4`–`G8`)
8. Author Self-Audit (`G4`) Automated Tests (`validate_repo`, `ruff`, `check`, `spectacular --validate`, `pytest --reuse-db`, `eslint`, `tsc`, `vitest`, `build`):
9. Independent Peer Review (`G5` — *recommended for high-risk clinical/security/financial/migration diffs; GitHub required approvals = 0 permanently per `NC-DEC7-OWNER-GOVERNANCE-REVISION-002`*) & CI Status (`register-and-docs`, `backend`, `frontend`):
10. Session C-A Verified Commit SHA & Environment Evidence (`D:\Nextcare-integration`, `nextcare_integration`/`test_nextcare_integration`, `:6381`/`:8010`/`:5183` — mandatory, never `N/A`; specify Author Regression vs Reciprocal G6 role):
11. Session C-B Verified Commit SHA & Environment Evidence (`C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`, `nextcare_integration`/`test_nextcare_integration`, `:6381`/`:8010`/`:5183` — mandatory, never `N/A`; specify Author Regression vs Reciprocal G6 role):
12. Live API, PostgreSQL Persistence & Negative Permission Results (`401`/`403`/`404`/`409`, `AuditEvent`, `Outbox`/`Inbox`):
13. Browser Verification Results (`Chrome`/`Edge` live on `:5183` or explicit `BLOCKED / UNEXECUTED`):
14. Outstanding Runtime Prerequisites (any pending upstream `INT-*`/`[POL]`/`[COND]` dependency):
15. Defects Found & Retest Results (`0` unresolved Critical/High permitted; retest both Session C-A & C-B if Candidate SHA changes):
16. Feature Branch Synchronization & Reciprocal Confirmation (Both `A` & `B` synced `feat/a-*` & `feat/b-*` to Accepted SHA before dependent work):
17. Accepted Integration Commit SHA & Acceptance Authority (Checkpoint joint `A+B` + Dual C SHAs / Sprint `G7` Project Owner acceptance before `G8` `main` merge):
