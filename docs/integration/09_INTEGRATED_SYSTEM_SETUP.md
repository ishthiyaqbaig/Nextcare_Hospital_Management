# Integrated system setup (development/test)

## Reused integration services

This increment reused the existing Compose project `nextcare-codex-integration` and its `api-web`, PostgreSQL and Redis services. The existing `api-web` image/container was rebuilt in place to load the updated seed command; no additional service/container, database, backup, dump or environment was created. The PostgreSQL inventory currently contains only `nextcare_dev` and the standard `postgres` database; no pytest database exists.

The API image includes the repository `contracts/` directory. API service configuration exposes port 8000 on loopback and trusts the existing Vite origin plus the Playwright origin on port 5174 for local CSRF/CORS checks.

## Isolated database state

Before migration, the Compose project's `nextcare_dev` had no application tables. Repository migrations were applied to that isolated database; `manage.py check --database default` and `makemigrations --check --dry-run` both pass. Synthetic seeding used:

```powershell
docker compose --project-name nextcare-codex-integration exec -T api-web python manage.py seed_demo --skip-public-website
```

The public website was not seeded. Read-only verification found zero `WebsitePage` and zero `WebsiteSettings` rows. The seeder's default behavior preserves existing passwords and permission bindings; there is no `--preserve-existing-permissions` flag because grant preservation is now the default.

The idempotent seed grants the synthetic `demo.billing` R-10 account access to the Insurance workspace, matching existing FR-INS permissions for that role. No existing real-user role or permission binding was changed.

## Frontend checks

```powershell
cd frontend
npm ci
npm run lint
npm run build
npm test -- --no-file-parallelism --maxWorkers=1
npm run test:e2e
```

The authenticated Playwright checks require synthetic account identifiers and passwords via process environment variables. Never print, commit or add these values to reports. The test harness uses Vite on port 5174 and the existing local API on port 8000.

## Backend test constraint

Use `config.settings.test` for Django/pytest. The current isolated PostgreSQL project has no existing test database. The default Django test runner creates a separate database; the active task constraints prohibit additional databases and prohibit destructive tests against `nextcare_dev`. Do not run the backend regression suite against the seeded integration database or create a test database unless the user resolves that conflict. The prior six focused reruns and historical 421/427 baseline are recorded in `07_TEST_EXECUTION_REPORT.md` and are not a substitute for a current complete run.

Do not run migrations, seed data, or perform permission restoration against the shared `D:\Nextcare` database during this integration work.
