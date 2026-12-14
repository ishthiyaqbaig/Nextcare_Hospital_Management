# Integrated system setup (development/test)

## Requirements

- Docker Desktop with Linux containers and Compose v2.
- Node.js/npm as specified by frontend lockfile and Dockerfile.
- For native backend work: Python 3.11.9 and dependencies in `backend/requirements.lock`/`requirements.txt`.
- Synthetic-only development credentials; do not reuse production data or commit secrets.

## Existing isolated test stack

The integration verification used the already-created project `nextcare-codex-integration`; do not start another database or container for this work. For backend tests, use the existing container and reused test database:

```powershell
docker compose --project-name nextcare-codex-integration ps
docker compose --project-name nextcare-codex-integration exec -T api-web pytest --reuse-db --ds=config.settings.test <focused-test-path>
```

The existing Compose project maps PostgreSQL to `127.0.0.1:5433` and Redis to `127.0.0.1:6380`. Its backend image must include the repository `contracts/` directory for schema-contract tests.

## Native frontend / backend

Install frontend dependencies and start the Vite app:

```powershell
cd frontend
npm ci
npm run dev
```

Configure `VITE_API_BASE_URL`, `VITE_WS_URL` and proxy target as documented in `.env.example`. In normal integration mode, leave `VITE_API_MODE` unset so the shared client calls the real backend. Only explicit local demo work may set `VITE_API_MODE=mock`.

For the requested existing development database, use the configured `.env` file only after reviewing migration plans. Do not create another database, take a dump, or seed public website content. The verified command sequence was:

```powershell
cd backend
python manage.py check --database default
python manage.py migrate
python manage.py seed_demo --skip-public-website --preserve-existing-permissions
```

Set `NEXTCARE_ENV_FILE` to the existing local `.env` and `DJANGO_SETTINGS_MODULE=config.settings.local`. The `--skip-public-website` option preserves website page/settings records while seeding synthetic backend demo records. Never expose the configured demo password.

## Synthetic users and verification

`seed_demo` is restricted to `DEBUG=True` and takes a locally configured `NEXTCARE_DEMO_USER_PASSWORD`; it does not print the secret. Use both `--skip-public-website` and `--preserve-existing-permissions` while the public site is frozen and existing grants must remain intact. No default login password is supplied by this branch.

```powershell
cd frontend
npm run lint
npm run build
npm test -- --run --maxWorkers=1 --minWorkers=1
cd ..\backend
pytest
python manage.py makemigrations --check --dry-run
```

For Playwright, install/use the organization's approved test harness after its dependency and browser runtime are supplied. Do not use the absence of browser automation as evidence that a workflow passed.

## Troubleshooting

- HTTP/API errors in real mode should be diagnosed at `/api/v1`; do not enable mock mode to hide them.
- Confirm API base URL, CORS/CSRF trusted origins, cookie settings and `credentials: include` behavior.
- Check isolated service health with `docker compose --project-name <unique-name> ps` and container logs.
- Verify `DJANGO_SETTINGS_MODULE`, DB host (service name `db` inside Compose), and Redis service host in the selected environment.
- Use a unique Compose project when verifying to avoid sharing named volumes with another checkout.
