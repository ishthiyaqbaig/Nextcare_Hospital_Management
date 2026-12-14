# Test execution report

## Environment

- Worktree: `C:\Users\ishth\.codex\worktrees\full-stack-integration\Nextcare`
- Branch under development: `codex/full-stack-integration`, based on and containing integration commit `baa78b7116f86858c48233f64a9e3c694e510caf`; pushed to `integration/full-stack-44-modules`. Pharmacy dispensing changes in this worktree are an uncommitted follow-up to that revision.
- Existing isolated Compose project: `nextcare-codex-integration`; existing `api-web`, PostgreSQL and Redis services reused. No new container or database was created.
- PostgreSQL inventory at verification time: `nextcare_dev` and standard `postgres` only. The isolated `nextcare_dev` had no application tables before migrations. Repository migrations were applied there; the database is not the user's local `D:\Nextcare` database.
- Synthetic seeding used `seed_demo --skip-public-website`. Website page and settings tables remain empty. Existing seeded-account passwords are preserved by default; transient E2E credentials were set only for synthetic users inside the isolated database and were not printed or committed.

## Results

| Command / flow | Result |
|---|---|
| `npm test -- --no-file-parallelism --maxWorkers=1` | **36 files passed, 133 tests passed** after adding Pharmacy dispense workflow coverage. Duration 143.57s. jsdom emitted non-failing “navigation not implemented” messages from existing tests. |
| `npm run build` | Passed (`tsc -b` and Vite build). Existing large-chunk warning remains; largest JS bundle is about 1.29 MB. |
| `npm run lint` | Passed with 0 errors and 6 warnings. Warnings are in unchanged `PublicCare.tsx`, diagnostics hook dependencies, and `ThemeProvider`; no public source was changed. |
| `npm audit --audit-level=moderate` | **0 vulnerabilities** after updating the frontend test dependencies. |
| `npm run test:e2e` with synthetic account env | **5 browser tests passed** against the current worktree (31.6s): unauthenticated ICU-route protection; real unified login, workspace selection and logout; separate admin context verifies last login time, `auth.login` audit event, timestamp stability after invalid password and refresh persistence; synthetic billing user opens Insurance and reads live claims/pre-authorization APIs; administrator opens RPT, reads the role-scoped aggregate dashboard and does not call patient drilldown. Pharmacy dispense is covered by component tests, not this browser suite. |
| Insurance component tests | Passed in the current full frontend run; claims, pre-authorization and detail panels use canonical API response contracts rather than the former local payer-response simulator. |
| Pharmacy component tests | **3 passed**: live finalized prescription queue, FEFO dispense request with idempotency key and refreshed inventory issue history, and backend prerequisite errors surfaced without a false success state. The backend still owns quantity, stock, payer and billing-mapping validation. |
| `python manage.py check --database default` in existing API service | Passed: no issues. |
| `python manage.py makemigrations --check --dry-run` | Passed: no model migration drift. |
| Read-only isolated DB verification | Confirmed R-01 through R-16 role assignments; Director `last_login_at` and successful `auth.login` persisted; public website page and settings counts are both zero. |

## Backend regression suite limitation

The requested full pytest rerun and focused ICU / clinical-handoff backend reruns were **not executed** in this increment. The existing Compose database contains only `nextcare_dev` and `postgres`; no pytest database exists to reuse. The Django test runner creates a separate database, which conflicts with the supplied instruction “No ... additional databases.” Running destructive tests against the migrated `nextcare_dev` would also conflict with “Do not perform further destructive operations against `nextcare_dev`.” No new database was created. The previous recorded full-suite baseline remains **421/427 passed**, and its six prior focused reruns passed, but those results do not constitute a complete current regression run.

Earlier focused IAM/seed backend execution recorded 3 passing tests before the latest synthetic-role additions. Do not treat that as validation of all current backend changes.

## Not executed / not claimed

- Full backend regression suite; all TC-001–TC-040 acceptance scenarios.
- Browser sign-in for all 16 roles, or full end-to-end persistence/synchronization for all 43 frontend-scope modules.
- Cross-department ICU observation-to-nursing persistence in a real browser/database workflow.
- External payer, scheme, OTP, email or production-provider flows.
- Complete 44-module functional integration or release readiness.
