# Test execution report

## Environment

- Worktree: `C:\Users\ishth\.codex\worktrees\full-stack-integration\Nextcare`
- Baseline: `ce74402fb7dc39a719b129487d586123d58f9b4d`, local branch `codex/full-stack-integration` based on `integration/full-stack-44-modules`.
- Node dependency install: `npm ci` completed (392 packages); npm reported 3 dependency advisories (1 moderate, 2 critical). No automatic dependency update was applied.
- Isolated Docker Compose project: `nextcare-codex-integration`; PostgreSQL and Redis use separate containers/network/volume.

## Results

| Command | Result |
|---|---|
| `npm run lint` | Exit 0; six existing warnings, including refresh-boundary and missing hook dependency warnings. No public website file was changed. |
| `npm run build` | Exit 0; Vite reports the existing large-chunk warning (largest JS chunk about 1.27 MB). |
| `npm test -- --run --maxWorkers=1 --minWorkers=1` | **34 files passed, 124 tests passed**, exit 0. The serial run also resolves a transient test failure observed when the suite ran alongside the build/lint processes. React `act(...)` warnings were printed for app localization tests. |
| `npm run format:check` | Exit 1; Prettier reports 131 existing frontend files out of format. No mass reformat was applied because it would create broad unrelated churn and touch the user-frozen public website source. |
| `python manage.py check --database default` in isolated API container | Passed: no issues. |
| `python manage.py makemigrations --check --dry-run` in isolated API container | Passed: no changes detected. |
| Initial full `pytest` run in isolated API container | **421 passed, 6 failed, 427 collected.** Four contract tests failed because the image omitted top-level `contracts/`; one integration test used Docker settings instead of test settings, so Celery `on_commit` work was not eager; the ICU and IPD handoff tests exposed issues requiring focused reruns. |
| Focused reruns of the six failures | **6 passed.** After copying `contracts/` into the existing test container, ICU admission/occupancy, IPD discharge-to-cleaning handoff, inventory FEFO, patient outbox contract, and billing schema tests passed. The missing-tariff replay test passed with `--ds=config.settings.test`, which restores eager Celery behavior. |
| `test_seed_demo_can_preserve_frozen_public_website` | **1 passed** in 8.09s on the existing isolated test database. The command seeds synthetic modules while leaving `WebsiteSettings` and `WebsitePage` empty, and `--preserve-existing-permissions` retains a pre-existing role-permission binding. |
| Actual `nextcare_dev` database `check`, migration, and seed | Django check passed, no model migration drift, all pending migrations applied, and `seed_demo --skip-public-website` completed twice with stable summary counts. No additional database/container was created. This is a development-data smoke check, not an isolated full-stack acceptance run. |

## Not executed / not claimed

- Playwright/browser E2E: no project Playwright dependency/script is declared in the frontend package. A full multi-role browser scenario was not run.
- Original SRS tests TC-001–TC-040: source SRS is not in the repository.
- All 16 browser role accounts, cross-context login activity synchronization, all 44 modules' HTTP/database effects, external payer/OTP/provider calls and production deployment checks: NOT VERIFIED.

The full backend suite was **not rerun after the six focused fixes** to avoid redundant testing. The 421/427 result remains the full-suite evidence; the six individual failures now have passing focused reruns.

The full-suite result and focused reruns above are the recorded evidence; the full suite was not repeated after the focused fixes.
