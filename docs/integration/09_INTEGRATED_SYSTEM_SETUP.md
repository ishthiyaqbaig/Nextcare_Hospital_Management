# Integrated system setup (development/test)

## Reused integration services

This increment reused the existing Compose project `nextcare-codex-integration` and its `api-web`, PostgreSQL and Redis services. The existing `api-web` image/container was rebuilt in place to load the updated seed command; no additional service/container, backup, dump or environment was created. Pytest used a temporary isolated `test_nextcare_dev` database, which was dropped after verification. The current PostgreSQL inventory contains only `nextcare_dev` and the standard `postgres` database.

The API image includes the repository `contracts/` directory. API service configuration exposes port 8000 on loopback and trusts the existing Vite origin plus the Playwright origin on port 5174 for local CSRF/CORS checks.

## Isolated database state

Before migration, the Compose project's `nextcare_dev` had no application tables. Repository migrations were applied to that isolated database; `manage.py check --database default` and `makemigrations --check --dry-run` both pass. Synthetic seeding used:

```powershell
docker compose --project-name nextcare-codex-integration exec -T api-web python manage.py seed_demo --skip-public-website
```

The public website was not seeded. Read-only verification found zero `WebsitePage` and zero `WebsiteSettings` rows. The seeder's default behavior preserves existing passwords and permission bindings. The `--preserve-existing-permissions` compatibility option is supported for explicit callers; preservation remains enabled by default and cannot be disabled.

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

## Backend test execution

Use `config.settings.test` for Django/pytest. The complete 429-test suite passed in the temporary isolated `test_nextcare_dev` database; the seed preservation regression, ICU occupancy test and clinical handoff test also passed in focused runs. The temporary test database was dropped after verification. Do not run backend tests destructively against the seeded application `nextcare_dev` or the shared `D:\Nextcare` database.

Do not run migrations, seed data, or perform permission restoration against the shared `D:\Nextcare` database during this integration work.
