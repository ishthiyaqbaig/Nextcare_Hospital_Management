# Clean-Clone Setup, Reproducibility & Collaboration Runbook

## 1. Verified Prerequisites (Windows)
- **Git** (`git --version`)
- **Python 3.11.9** (`py -3.11 --version`)
- **Node.js 24.12.0 / npm 11.6.2** (`node --version`, `npm --version`)
- **PostgreSQL 18.1** running locally (`postgresql-x64-18` service; `psql.exe` at `C:\Program Files\PostgreSQL\18\bin\psql.exe`, port `5432`)
- **Docker Desktop + Compose v2** (`docker compose version`)
- **Redis:** Existing Docker container `nextcare-redis` (`redis:7-alpine`) on `127.0.0.1:6379` (or `docker run -d --name nextcare-redis -p 127.0.0.1:6379:6379 redis:7-alpine`)

### Windows vs Linux Dependency Compatibility & Lockfiles
- **Backend lockfile:** `backend/requirements.lock` records exact cross-platform resolved versions (including `Django==5.2.20`, `celery==5.7.0`, `redis==6.4.0` for Kombu 5.7 compatibility, `psycopg[binary]==3.3.9`, `uvicorn==0.55.0`, `gunicorn==23.0.0`) with zero Windows-only packages (`backend/requirements.txt` is the source manifest).
- **Frontend lockfile:** `frontend/package-lock.json` is committed; always install with `npm ci` for reproducible builds.
- **HTTP/ASGI:** On Windows local development, run `uvicorn config.asgi:application` (serves both HTTP and Channels WebSockets). `gunicorn` is used for Linux/Docker HTTP deployment (`infra/docker/backend.Dockerfile`, `docker-compose.yml`).
- **Celery:** On Windows, run Celery inside the Linux Docker container (`celery-hybrid` service in `docker-compose.yml`) or WSL2.
- **CI:** `.github/workflows/ci.yml` runs `register-and-docs` and `backend` on `ubuntu-24.04` (Python `3.11`) with isolated `postgres:18-alpine` and `redis:7-alpine` containers (`nextcare_test`), and `frontend` on `ubuntu-latest` (Node `24`), completely independent of any local Windows database.

Confirm hospital permission before pushing source-derived documents (`docs/requirements/README.md`).

---

## 2A. Developer B (`@Abhiramtshetty`) — Full-Stack Clinical HMS Onboarding (Windows)

Under **Domain-Based Full-Stack Development (`Task 03E-R`)**, Developer B owns full-stack delivery (Django models, migrations, APIs, business logic, `pytest` tests + V4 React frontend, Vitest tests) for all **22 Clinical HMS, Diagnostics, Pharmacy, Portal & Public modules** plus the shared frontend foundation. **Both developers now require the full-stack local stack:**

- **Required Prerequisites:** Git for Windows, accepted GitHub collaborator invite on `ishthiyaqbaig/Nextcare_Hospital_Management`, Google Antigravity, **Python 3.11.9**, **Node.js 24.x** (24.12.0 baseline) + **npm**, **PostgreSQL 18.1** (`nextcare_dev` + `test_nextcare_dev` local databases), **Docker Desktop + Redis (`nextcare-redis` on `127.0.0.1:6379`) + `celery-hybrid` (or WSL2)**, Chrome or Edge.
- **Database Isolation Rule:** Developer B runs their own local PostgreSQL `nextcare_dev` and `test_nextcare_dev` instances and their own `.env`. **Developers never merge local PostgreSQL databases or share `.env`/passwords** — Git shares source code, migrations, contracts, approved seed scripts, and tests only.

1. **Accept invite, clone & track assigned Phase 1 domain branch (`feat/b-patient-appointment-queue`):**
   ```powershell
   git clone https://github.com/ishthiyaqbaig/Nextcare_Hospital_Management.git D:\Nextcare
   cd D:\Nextcare
   git config user.name "Abhiramtshetty"
   git config user.email "<YOUR_VERIFIED_GITHUB_EMAIL>"
   git fetch origin
   git checkout -b feat/b-patient-appointment-queue origin/main
   ```
   *(If migrating from earlier `feat/b-reception-doctor-ui` after `Task 03E-R` baseline approval, rebase/merge updated `origin/main` cleanly; if `D:\Nextcare` already exists cleanly, run `git fetch origin` and `git merge origin/main`.)*
2. **Initialize full local backend environment & DB (`Section 2` steps 2–4 below):**
   - Copy `.env.example` → `.env` with your own local `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD`.
   - Create least-privilege PG role `nextcare_dev` + databases `nextcare_dev` and `test_nextcare_dev`.
   - Create `.venv` with Python 3.11.9, install `backend/requirements.lock`, run `manage.py migrate`, `manage.py seed_demo`, and verify `pytest.exe --reuse-db -v`.
3. **Install & verify frontend workspace:**
   ```powershell
   cd D:\Nextcare\frontend
   npm ci
   npm run lint
   npx tsc -b --noEmit
   npm test
   npm run build
   ```
4. **Parallel Full-Stack Rules & Design References:**
   - Review V4 design baseline ([nextcare_v4.html](../design/nextcare_v4.html), revised [nextcare_v4_revised.html](../design/nextcare_v4_revised.html), [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md), [04_ui_ux_design_system.md](../specifications/04_ui_ux_design_system.md)), cross-module contracts ([integration_register.md](../../contracts/events/integration_register.md), [sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md)), shared workflow ([06_git_workflow_and_collaboration.md](../specifications/06_git_workflow_and_collaboration.md)), and mandatory [sprint_audit_protocol.md](sprint_audit_protocol.md).
   - Submit all Clinical Django migrations, `backend/config/urls.py` mounts, and `IntegrationOutbox` usage for Developer A review on PRs targeting `integration/sprint-NN`; never write directly to ERP tables (`billing`, `inventory`, `finance`).
   - Run full ASGI + Vite hybrid stack locally (`uvicorn` on `:8000`, `vite` on `:5173`, `nextcare-redis` on `:6379`) to verify end-to-end PostgreSQL persistence before requesting PR review.

## 2. Full-Stack Clean-Clone Initialization (Developer A `@ishthiyaqbaig` & Developer B Local Stack)

1. **Clone & verify clean status:**
   ```powershell
   git clone https://github.com/ishthiyaqbaig/Nextcare_Hospital_Management.git
   cd Nextcare_Hospital_Management
   git status
   py -3.11 scripts/validate_repo.py
   ```
2. **Create private `.env` from `.env.example` (never commit `.env` or share passwords):**
   ```powershell
   Copy-Item .env.example .env
   py -3.11 -c "import secrets; print(secrets.token_urlsafe(48))"
   git check-ignore -v .env
   ```
   Edit `.env` privately to set your own `DJANGO_SECRET_KEY` and local `POSTGRES_PASSWORD`.

3. **PostgreSQL databases (least-privilege — never grant `SUPERUSER` or `CREATEDB` to `nextcare_dev`):**
   Using pgAdmin (or `psql` as PostgreSQL admin):
   - Create login role `nextcare_dev` (no `SUPERUSER`, no `CREATEDB`, no `CREATEROLE`) with a private local password matching `.env`.
   - Create development database `nextcare_dev` and dedicated test database `test_nextcare_dev`, both owned by `nextcare_dev`:
     ```sql
     CREATE DATABASE nextcare_dev OWNER nextcare_dev;
     CREATE DATABASE test_nextcare_dev OWNER nextcare_dev;
     ```

4. **Backend setup, migrations & synthetic demo seed:**
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock
   .\.venv\Scripts\python.exe -m pip check
   cd backend
   ..\.venv\Scripts\python.exe manage.py check --database default
   ..\.venv\Scripts\python.exe manage.py migrate
   ..\.venv\Scripts\python.exe manage.py seed_demo
   ```
   - `seed_demo` runs only when `DEBUG=True`, is idempotent, never overwrites existing passwords, and stores a locally generated development password in gitignored `secrets/demo_seed_password.txt` (never printed to stdout or shared).

5. **Frontend setup:**
   ```powershell
   cd frontend
   npm ci
   npm run lint
   npx tsc -b --noEmit
   npm test
   npm run build
   ```

---

## 3. Running the Application Locally (Hybrid Mode)

1. **Redis:** Ensure `nextcare-redis` is running on `127.0.0.1:6379` (`docker exec nextcare-redis redis-cli ping` → `PONG`).
2. **Linux Celery worker (containerized):**
   ```powershell
   docker compose --profile hybrid up --build -d celery-hybrid
   docker logs --tail 20 nextcare-celery-hybrid-1
   ```
3. **Backend ASGI server (Terminal 1):**
   ```powershell
   cd backend
   ..\.venv\Scripts\uvicorn.exe config.asgi:application --host 127.0.0.1 --port 8000
   ```
4. **Frontend Vite dev server (Terminal 2):**
   ```powershell
   cd frontend
   npm run dev
   ```
5. Open `http://127.0.0.1:5173/` (Vite proxies `/api` and `/ws` to `127.0.0.1:8000`).

### Isolated Full Docker Mode (Optional / CI Parity)
To run a completely isolated stack without touching local PostgreSQL (`5432`) or `nextcare-redis` (`6379`):
```powershell
docker compose config --quiet
docker compose up --build -d
```
Nginx listens on `http://127.0.0.1:8080`, isolated PostgreSQL on `127.0.0.1:5433`, and isolated Redis on `127.0.0.1:6380`. Never run `docker compose down -v` unless intentionally discarding synthetic data.

---

## 3A. Proposed Independent Integration Environment (`D:\Nextcare-integration` — Pre-Approval Proposal)

> **Status:** Proposed baseline only (`Task 03E` §18 & `Task 03F`). **Do NOT create worktrees, branches, containers, or databases during verification/docs tasks until owner approves Phase 1 execution.**

To run clean post-merge checkpoint verification, cross-module outbox/contract tests (`INT-01`–`INT-15`), and Session C independent audits ([post_merge_sprint_audit.md](../../prompts/shared/post_merge_sprint_audit.md)) without disturbing either developer's active work (`D:\Nextcare`, `nextcare_dev`, `test_nextcare_dev`, port `8000`/`5173`/`6379`):
- **Proposed Worktree:** `D:\Nextcare-integration` checked out on `integration/sprint-NN` (`git worktree add D:\Nextcare-integration -b integration/sprint-01 origin/main` once approved).
- **Isolated Databases (Runtime + Test):**
  - Dedicated PostgreSQL runtime database **`nextcare_integration`** (owned by least-privilege `nextcare_dev`) for live browser/API QA and Session C walkthroughs.
  - Dedicated PostgreSQL test database **`test_nextcare_integration`** (owned by `nextcare_dev`, configured via test DB override when running `pytest --reuse-db -v` inside `D:\Nextcare-integration` so automated test runs never overwrite `nextcare_integration` runtime data or collide with local `test_nextcare_dev`).
- **Separate Redis Instance (Port `6381`) + Celery + Channels Isolation:**
  - Prefer running a separate Redis container **`nextcare-redis-integration`** on **`127.0.0.1:6381`** (distinct from dev `nextcare-redis` on `6379` and full-Docker Redis on `6380`) rather than relying solely on logical Redis DBs on `6379`:
    `CACHE_URL=redis://127.0.0.1:6381/0`, `CELERY_BROKER_URL=redis://127.0.0.1:6381/1`, `CELERY_RESULT_BACKEND=redis://127.0.0.1:6381/2`, Channels layer `redis://127.0.0.1:6381/3`.
  - Run an isolated Linux Celery worker identity (`-n integration@%h`) listening on dedicated integration queue (`-Q integration_sprint`) pointing strictly to `redis://127.0.0.1:6381/1`.
- **Non-Conflicting Application Ports & Origin Settings:**
  - **Django ASGI:** **`127.0.0.1:8010`**
  - **React Vite Frontend:** **`127.0.0.1:5183`** (with `VITE_DEV_PROXY_TARGET=http://127.0.0.1:8010`)
  - **Isolated `.env.integration` (gitignored, outside Git):** Dedicated `DJANGO_SECRET_KEY`, `POSTGRES_DB=nextcare_integration`, `CORS_ALLOWED_ORIGINS=http://127.0.0.1:5183,http://localhost:5183`, `CSRF_TRUSTED_ORIGINS=http://127.0.0.1:5183,http://localhost:5183`, Redis `127.0.0.1:6381` URLs, and integration Celery queue settings.
- **Windows Startup Sequence (After Approval):**
  ```powershell
  docker run -d --name nextcare-redis-integration -p 127.0.0.1:6381:6379 redis:7-alpine
  cd D:\Nextcare-integration\backend
  ..\.venv\Scripts\python.exe manage.py migrate
  ..\.venv\Scripts\python.exe manage.py seed_demo
  ..\.venv\Scripts\uvicorn.exe config.asgi:application --host 127.0.0.1 --port 8010
  ```
  ```powershell
  cd D:\Nextcare-integration\frontend
  npm ci; $env:VITE_DEV_PROXY_TARGET="http://127.0.0.1:8010"; npx vite --host 127.0.0.1 --port 5183
  ```

---

## 4. Running Dedicated PostgreSQL Tests (`pytest --reuse-db`)

Because `nextcare_dev` is a least-privilege role without `CREATEDB`, always run database-backed `pytest` against the pre-created `test_nextcare_dev` database using `--reuse-db` (never run destructive tests against `nextcare_dev`):
```powershell
cd backend
..\.venv\Scripts\pytest.exe --reuse-db -v
```
If new migrations are added in a feature branch and `test_nextcare_dev` needs schema refresh, recreate `test_nextcare_dev` as PostgreSQL admin (`DROP DATABASE test_nextcare_dev; CREATE DATABASE test_nextcare_dev OWNER nextcare_dev;`) and rerun `pytest --reuse-db -v`.

---

## 5. GitHub Collaboration, Invitations & Branch Protection

1. **Collaborator setup:** Invite Developer B (`Abhiramtshetty`) via GitHub `Settings > Collaborators` (Write access, least privilege). `.github/CODEOWNERS` configures `@ishthiyaqbaig` and `@Abhiramtshetty`. GitHub recognizes `@Abhiramtshetty` only after the collaborator invite is accepted.
2. **Account security:** Enable MFA on both GitHub accounts and configure local `git config user.name` / `git config user.email`.
3. **Branch protection, Rulesets & CODEOWNERS behavior (`main` & `integration/sprint-*`):**
   - Default branch: `main`; keep repository **private**. Feature PRs target `integration/sprint-NN`; final accepted sprint PR targets `main`.
   - **Important `CODEOWNERS` Clarification:** Listing both `@ishthiyaqbaig` and `@Abhiramtshetty` on a shared rule (such as `/contracts/`) means GitHub accepts **any 1** listed owner's approval — it does **not** automatically force both handles to approve on GitHub. Mutual agreement on shared `/contracts/` changes is enforced by mandatory **18-item Contract-First sign-off + non-author peer review + PR checklist** (never self-approve, and wait for explicit review sign-off from the other developer before merging).
   - **Preserve commit ancestry on repeated checkpoint merges:** Use **merge commits (`--no-ff` / GitHub Merge Commit)** when merging long-lived feature branches (`feat/a-*`, `feat/b-*`) into `integration/sprint-NN` — **never repeatedly squash-merge long-lived feature branches**. Keep short-lived `fix/*` auto-delete optional; retain active feature branches until phase/sprint acceptance.
   - Configure GitHub Branch Protection / Repository Rulesets for `main` and `integration/sprint-*`: require PR before merging, minimum **1** non-author approval (dismiss stale approvals on new commits; do not set 2 required approvals that deadlock a 2-developer team), require conversation resolution, block force pushes and branch deletion, and require exact `.github/workflows/ci.yml` checks:
     - `register-and-docs`
     - `backend`
     - `frontend`
   - *Plan note:* Private-repository CODEOWNERS/ruleset enforcement depends on the active GitHub plan; if unavailable, enforce these exact rules manually on every PR before merge, and verify CI integration-branch triggers (`branches: [main, "integration/sprint-*"]`) remain green.
4. **Phase 1 Domain Feature Branches (created from updated `main`, separate checkouts per developer):**
   - Developer A (`@ishthiyaqbaig`): `feat/a-billing-foundation` *(supersedes `feat/a-patient-appointment-queue`)*
   - Developer B (`@Abhiramtshetty`): `feat/b-patient-appointment-queue` *(consolidates `feat/b-reception-doctor-ui` for full-stack clinical Phase 1)*
