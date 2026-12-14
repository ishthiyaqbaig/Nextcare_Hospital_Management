# Test execution report

## Environment

- Worktree: `C:\Users\ishth\.codex\worktrees\full-stack-integration\Nextcare`
- Branch under development: `codex/full-stack-integration`, targeting `integration/full-stack-44-modules`. Before this MAT follow-up, commit `4c1fbeb` including INV requisition issue/rejection was pushed and `git ls-remote` verified the exact remote ref. GitHub CI status remains unverified: the GitHub CLI is unavailable and the unauthenticated commit-check API returned 404. This increment adds ER triage, GOV authorization decisions, MRD request review/release, IPD discharge, bed cleaning/status transitions, QLT incident review, INV requisition issue/rejection, and MAT delivery outcome recording; its focused verification is listed below.
- Existing isolated Compose project: `nextcare-codex-integration`; existing `api-web`, PostgreSQL and Redis services reused. The `api-web` image and same service were rebuilt in place; no additional service/container was added.
- PostgreSQL inventory after verification: `nextcare_dev` and standard `postgres`. A temporary `test_nextcare_dev` was created and removed for pytest. The application `nextcare_dev` had no application tables before repository migrations and was not used for destructive test execution; it is not the user's local `D:\Nextcare` database.
- Synthetic seeding used `seed_demo --skip-public-website`. Website page and settings tables remain empty. Existing seeded-account passwords are preserved by default; transient E2E credentials were set only for synthetic users inside the isolated database and were not printed or committed.

## Results

| Command / flow | Result |
|---|---|
| `npm test -- --no-file-parallelism --maxWorkers=1` | **36 files passed, 133 tests passed** after adding Pharmacy dispense workflow coverage. Duration 143.57s. jsdom emitted non-failing “navigation not implemented” messages from existing tests. |
| `npm run build` | Passed for the current live-module integration increment (`tsc -b` and Vite build). Existing large-chunk warning remains; largest JS bundle is about 1.38 MB. |
| `npm test -- --run src/features/modules/ModuleDashboards.test.tsx src/features/modules/moduleRegistry.test.ts` | **2 files, 20 tests passed** after adding permission-gated ER triage, GOV authorization decision capture, MRD decision/release forms, IPD discharge, bed status transitions, QLT incident review, INV requisition issue and MAT delivery outcome recording. Tests cover triage/discharge/bed/inventory payloads and idempotency headers, GOV decision payload, MRD decision permission gating/payload, QLT investigation permission/payload, inventory approval permission/payload, and MAT delivery payload. |
| `npm run lint` | Passed with 0 errors and 6 warnings. Warnings are in unchanged `PublicCare.tsx`, diagnostics hook dependencies, and `ThemeProvider`; no public source was changed. |
| `npm audit --audit-level=moderate` | **0 vulnerabilities** after updating the frontend test dependencies. |
| `npm run test:e2e` with synthetic account env | **5 browser tests passed** against the current worktree (31.6s): unauthenticated ICU-route protection; real unified login, workspace selection and logout; separate admin context verifies last login time, `auth.login` audit event, timestamp stability after invalid password and refresh persistence; synthetic billing user opens Insurance and reads live claims/pre-authorization APIs; administrator opens RPT, reads the role-scoped aggregate dashboard and does not call patient drilldown. Pharmacy dispense is covered by component tests, not this browser suite. |
| `docker compose -f docker-compose.yml -p nextcare-codex-integration exec -T api-web pytest --ds=config.settings.test apps/icu/tests.py::test_icu_admission_from_ipd_and_er_bed_occupancy_and_constraints apps/integration/test_clinical_handoffs.py::test_ipd_discharge_emits_valid_bed_cleaning_request -vv` | **2 passed** in 215.92s in the isolated test database. |
| `docker compose -f docker-compose.yml -p nextcare-codex-integration exec -T api-web pytest --ds=config.settings.test --reuse-db apps/website/tests.py::test_seed_demo_can_preserve_frozen_public_website -vv` | **1 passed** in 190.85s after adding the missing `preserve_existing_permissions` command option. The option is compatible with `call_command`; permission preservation remains the default and cannot be disabled. |
| `docker compose -f docker-compose.yml -p nextcare-codex-integration exec -T api-web pytest --ds=config.settings.test --reuse-db --durations=10` | **429 passed, 0 failed** in 1248.16s (20:48). The first complete run exposed the missing seed option (428 passed, 1 failed); after the fix, the final full run passed. Slowest test was the OPD historical migration test (401.21s). |
| Insurance component tests | Passed in the current full frontend run; claims, pre-authorization and detail panels use canonical API response contracts rather than the former local payer-response simulator. |
| Pharmacy component tests | **3 passed**: live finalized prescription queue, FEFO dispense request with idempotency key and refreshed inventory issue history, and backend prerequisite errors surfaced without a false success state. The backend still owns quantity, stock, payer and billing-mapping validation. |
| `python manage.py check --database default` in existing API service | Passed: no issues. |
| `python manage.py makemigrations --check --dry-run` | Passed: no model migration drift. |
| Read-only isolated DB verification | Confirmed R-01 through R-16 role assignments; Director `last_login_at` and successful `auth.login` persisted; public website page and settings counts are both zero. |

The final backend run used the approved temporary test database, which was dropped after verification. Only `nextcare_dev` and the standard `postgres` database remain. No test ran destructively against the application `nextcare_dev` or the shared `D:\Nextcare` database.

## Not executed / not claimed

- All TC-001–TC-040 acceptance scenarios from `LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx`; the source is available, but those full scenarios were not run in this increment.
- Browser sign-in for all 16 roles, or full end-to-end persistence/synchronization for all 43 frontend-scope modules.
- Authenticated browser acceptance for the 12 newly connected workspaces; the existing isolated API/database services are running, but `NEXTCARE_E2E_*` credentials are not set in this shell and no accounts were reset to manufacture them.
- Cross-department ICU observation-to-nursing persistence in a real browser/database workflow.
- External payer, scheme, OTP, email or production-provider flows.
- Complete 44-module functional integration or release readiness.
