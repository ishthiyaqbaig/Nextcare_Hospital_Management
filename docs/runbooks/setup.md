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

Under **Domain-Based Full-Stack Development (`Task 03E-R` / `Task 04A.1`)**, Developer B owns full-stack delivery (Django models, migrations, APIs, business logic, `pytest` tests + V4 React frontend, Vitest tests) for all **22 Clinical HMS, Diagnostics, Pharmacy, Portal & Public modules** plus the shared frontend foundation (`app/`, `components/`, `styles/`, `lib/`).

> **Important Readiness & Branching Rules (`Task 04A.2`):**
> - **Wait Before Coding:** Functional module implementation (`FR-PAT`, `FR-APT`, `FR-QUE`, `FR-BIL`, etc.) starts **ONLY** after explicit owner approval of the Phase 0 baseline PR on `main` and Sprint 1 kickoff confirmation.
> - **Same Approved Baseline:** Both developers must synchronize to the **current approved `main` commit after the Phase 0 PR merges** (do not lock onto an outdated commit or begin work on pre-Phase-0 refs).
> - **Integration Branch Governance:** **Developer A** publishes the `integration/sprint-NN` branch (`--no-ff` checkpoint merges). **Developer B must not create competing integration branches**; B branches module feature work from the approved baseline/integration branch after coordination.
> - **Shared Files & Migrations:** Both developers maintain completely **independent local PostgreSQL databases** (`nextcare_dev` + `test_nextcare_dev`). Schema changes propagate strictly through **jointly reviewed Django migrations**, and shared backend/frontend/contract edits require coordination per `.github/CODEOWNERS`.
> - **Phase 0 Frontend Changes to Note (`Task 04A.1` / `Task 04A.2`):** Developer A performed authorized Phase 0 V4/accessibility/lint fixes on shared UI prior to B's kickoff — removing `motionOff`/`Pause motion` from `App.tsx`, `Topbar.tsx`, and `tokens.css` (preserving `@media (prefers-reduced-motion: reduce)`), adding `aria-current="page"` in `Sidebar.tsx`, adding `Escape` close on `ConfirmDialog` (`StateViews.tsx`), fixing `safeActiveTab` & synthetic billing labels in `WorkspaceView.tsx`, separating Fast Refresh non-component helpers out of `AuthContext.tsx`, and updating regression tests in `App.test.tsx`.

- **Required Prerequisites:** Git for Windows, accepted GitHub collaborator invite on `ishthiyaqbaig/Nextcare_Hospital_Management` (`main` after Phase 0 baseline merge), Google Antigravity, **Python 3.11.9**, **Node.js 24.x** (24.12.0 baseline) + **npm**, **PostgreSQL 18.1** (`nextcare_dev` + `test_nextcare_dev` local databases), **Docker Desktop + Redis (`nextcare-redis` on `127.0.0.1:6379`) + `celery-hybrid` (or WSL2)**, Chrome or Edge.
- **Database Isolation Rule:** Developer B runs their own local PostgreSQL `nextcare_dev` and `test_nextcare_dev` instances and their own `.env`. **Developers never merge local PostgreSQL databases or share `.env`/passwords** — Git shares source code, migrations, contracts, approved seed scripts, and tests only.

1. **Inspect Existing Clone First vs. Fresh Clone (No Unnecessary Re-Cloning):**
   - **Developer B confirmed local development workspace (`Session B`):** `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare_Hospital_Management` (never confuse with Developer A's host path `D:\Nextcare` or the separate integration audit worktree `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`).
   - **Always inspect and preserve an existing checkout first** (`Test-Path "C:\Users\ABHIRAM T SHETTY\Documents\Nextcare_Hospital_Management"`; `git status -sb`, `git remote -v`, `git log -1 --oneline`). Preserve any valid work cleanly (`git fetch origin; git checkout main; git merge --ff-only origin/main`). Clone fresh **only** if no usable checkout exists:
   ```powershell
   git clone https://github.com/ishthiyaqbaig/Nextcare_Hospital_Management.git "C:\Users\ABHIRAM T SHETTY\Documents\Nextcare_Hospital_Management"
   cd "C:\Users\ABHIRAM T SHETTY\Documents\Nextcare_Hospital_Management"
   git config user.name "Abhiramtshetty"
   git config user.email "<YOUR_VERIFIED_GITHUB_EMAIL>"
   git fetch origin
   git checkout main
   git pull --ff-only origin main
   ```
   - When Developer A publishes `integration/sprint-01` and the owner confirms **Sprint 1 kickoff**, branch cleanly from that approved integration baseline (without creating competing integration branches):
   `git checkout -b feat/b-patient-appointment-queue origin/integration/sprint-01` *(or approved updated `origin/main`; keep old `feat/b-reception-doctor-ui` archived/reconciled)*.
2. **Initialize Private Env, Databases, Locked Deps, Migrations & Synthetic Seed (`Section 2` steps 2–4):**
   - Copy `.env.example` → `.env` with private `DJANGO_SECRET_KEY` and local `POSTGRES_PASSWORD`.
   - Create least-privilege PostgreSQL role `nextcare_dev` + separate runtime database `nextcare_dev` and test database `test_nextcare_dev`.
   - Create `.venv` with Python `3.11.9`, install locked packages (`pip install -r backend/requirements.lock`), run `manage.py migrate` and `manage.py seed_demo` (password saved locally in gitignored `secrets/demo_seed_password.txt`).
3. **Install Locked Frontend Deps & Run Both Test Suites:**
   - Run `ruff check .`, `manage.py check`, `manage.py makemigrations --check --dry-run`, `manage.py spectacular --validate --fail-on-warn`, and `pytest --reuse-db -v` in `backend/`.
   - Install locked packages (`npm ci`) and run `npm run lint`, `npx tsc -b --noEmit`, `npm test`, and `npm run build` in `frontend/`.
4. **Local Runtime Startup, Redis/Celery & Live Browser Verification:**
   - Start Redis (`nextcare-redis` `:6379`) + `docker compose --profile hybrid up -d celery-hybrid` (`celery -A config inspect ping` → `pong`).
   - Run Django ASGI (`uvicorn config.asgi:application --host 127.0.0.1 --port 8000`) + React Vite (`npm run dev` on `:5173`), then test Gateway (`24` cards, no `Pause motion` button), `/public`, staff login (`/login/reception`, `/login/doctor`), reload persistence, and logout in Chrome/Edge.
5. **Parallel Governance, Contract Handoff & Phase Acceptance (`G0`–`G8`):**
   - Review V4 design ([nextcare_v4_revised.html](../design/nextcare_v4_revised.html), [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md), [04_ui_ux_design_system.md](../specifications/04_ui_ux_design_system.md)), integration contracts ([integration_register.md](../../contracts/events/integration_register.md), [sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md)), shared-file governance ([06_git_workflow_and_collaboration.md](../specifications/06_git_workflow_and_collaboration.md)), Contract-First 18-point handoff ([contract_handoff.md](../../prompts/shared/contract_handoff.md)), and mandatory `G0`–`G8` gates in [sprint_audit_protocol.md](sprint_audit_protocol.md).
   - Submit Clinical Django migrations and shared backend hooks for Developer A review on PRs targeting `integration/sprint-NN` (`--no-ff`); never modify `backend/config/`, `iam/`, `requirements*`, or ERP tables without mutual agreement.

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
2. **Linux Celery worker & Beat scheduler (containerized, queue-isolated):**
   ```powershell
   docker compose --profile hybrid up --build -d celery-hybrid celery-beat-hybrid
   docker logs --tail 20 nextcare-celery-hybrid-1
   docker logs --tail 20 nextcare-celery-beat-hybrid-1
   ```
   - `celery-hybrid` consumes only `${CELERY_TASK_DEFAULT_QUEUE:-celery}` (`-Q "$${CELERY_TASK_DEFAULT_QUEUE:-celery}"`).
   - `celery-beat-hybrid` runs as a separate scheduler process (never embedded via `worker -B`, using `CELERY_BEAT_SCHEDULE_FILENAME` e.g. `/tmp/celerybeat-schedule` inside containers) to trigger `recover-pending-billing-charge-outbox` every `NEXTCARE_OUTBOX_RECOVERY_INTERVAL_SECONDS` (default `30`s, batch size `NEXTCARE_OUTBOX_RECOVERY_BATCH_SIZE=50`).
   - Stop cleanly when switching workspaces (without `-v`): `docker stop nextcare-celery-beat-hybrid-1 nextcare-celery-hybrid-1 nextcare-redis`.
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

### Outbox Dispatch & Broker Outage Recovery Semantics (`IM-01`)
- Producer modules enqueue `billing.charge_requested.v1` inside the domain transaction (`IntegrationOutbox`, `PENDING`) and call `apps.integration.services.schedule_outbox_dispatch(outbox_id)` inside `transaction.on_commit(...)`.
- Immediate dispatch routes exclusively to `CELERY_TASK_DEFAULT_QUEUE` (`retry=False, ignore_result=True`). Expected broker/transport failures log a zero-PHI warning (`outbox_id`, `event_type`, `correlation_id`, `queue`, error class) and return `False` without rolling back or failing the committed HTTP response; durable `PENDING` rows are picked up automatically by Beat + `consume_pending_charge_outbox` (`select_for_update(skip_locked=True)`) once the broker recovers.

### Isolated Full Docker Mode (Optional / CI Parity)
To run a completely isolated stack without touching local PostgreSQL (`5432`) or `nextcare-redis` (`6379`):
```powershell
docker compose config --quiet
docker compose up --build -d
```
Nginx listens on `http://127.0.0.1:8080`, isolated PostgreSQL on `127.0.0.1:5433`, and isolated Redis on `127.0.0.1:6380` (with dedicated `celery-worker` and `celery-beat` containers). Never run `docker compose down -v` unless intentionally discarding synthetic data.

---

## 3A. Approved Dual Session C Integration Environments (`Session C-A` & `Session C-B` — Not Provisioned Yet)

> **Status (`Task 04B.2-G` / `Task 04B.2-G-R-ADDENDUM` — `OD-04`, `OD-07`, `OD-09` in [hospital_policy_register.md](../requirements/hospital_policy_register.md) §3):** **Approved architecture across the 44-module lifecycle (`Session C-A` on Developer A's host + `Session C-B` on Developer B's host, synthetic data only). NOT provisioned yet** — **do NOT create `Session C-A` / `Session C-B` worktrees, `integration/sprint-*` branches, integration databases, PG `btree_gist` installs, or integration Redis/Docker containers until Sprint 1 kickoff / integration branch creation.**

NextCare uses a strict **four-workspace model**:
1. **Session A (Developer A development workspace on `ISHTHIYAQ`):** `D:\Nextcare` (`nextcare_dev` / `test_nextcare_dev`, Redis `:6379`, ASGI `:8000`, Vite `:5173`).
2. **Session C-A (Developer A's independent integration audit workspace on `ISHTHIYAQ`):** `D:\Nextcare-integration` — verifies Developer B's merged checkpoints + end-of-sprint `G6` audit.
3. **Session B (Developer B development workspace on Developer B's computer):** `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare_Hospital_Management` (`nextcare_dev` / `test_nextcare_dev`, Redis `:6379`, ASGI `:8000`, Vite `:5173`).
4. **Session C-B (Developer B's independent integration audit workspace on Developer B's computer):** `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration` — verifies Developer A's merged checkpoints + end-of-sprint `G6` audit.

Every rule below applies identically inside each developer's isolated integration workspace (`Session C-A` / `Session C-B`). **Every candidate checkpoint SHA on `integration/sprint-NN` MUST be verified in BOTH `Session C-A` and `Session C-B`** against the exact same SHA (author's Session C = integrated regression + affected dependency tests, never independent acceptance; non-author's Session C = mandatory baseline + affected deps + independent reciprocal functional, security/RBAC, PG, and browser verification; neither Session C field may ever be `N/A`), and neither integration session may ever touch `nextcare_dev`, `test_nextcare_dev`, port `8000`/`5173`/`6379`, or unmerged development commits ([post_merge_sprint_audit.md](../../prompts/shared/post_merge_sprint_audit.md), [sprint_audit_protocol.md](sprint_audit_protocol.md)):
- **Isolated Worktree Paths (Provisioned Only at Sprint Kickoff):**
  - **Session C-A (Developer A):** `git worktree add D:\Nextcare-integration integration/sprint-01` (tracking `origin/integration/sprint-01`; always `git checkout <candidate_integration_SHA>` cleanly before verifying).
  - **Session C-B (Developer B):** `git worktree add "C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration" integration/sprint-01` (fetching `origin` first; never create competing integration branches).
- **Developer B Workstation Capacity & Sequential Runtime Protocol (`GOV-02`):**
  - Verified host resources on Developer B's workstation: **15.65 GB RAM** (`2.32 GB` available during active dev runtime), **12 logical CPUs**, **27.65 GB free `C:` disk**.
  - **Mandatory Initial Sequential Operation for Developer B:**
    - Keep **both worktrees preserved** (`C:\Users\ABHIRAM T SHETTY\Documents\Nextcare_Hospital_Management` `Session B` and `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration` `Session C-B`), and keep the host PostgreSQL 18 service running cleanly for both DB pairs (`nextcare_dev`/`test_nextcare_dev` and `nextcare_integration`/`test_nextcare_integration`).
    - **Before `Session C-B` verification:** Stop `Session B` runtime processes (Django `:8000`, Vite `:5173`, dev Celery worker, `docker stop nextcare-redis` / `nextcare-celery-hybrid`).
    - **Before resuming `Session B` feature work:** Stop `Session C-B` runtime processes (Django `:8010`, Vite `:5183`, integration Celery worker, `docker stop nextcare-redis-integration`) and start `Session B` runtime processes cleanly.
    - **Initial Celery Worker Concurrency on Developer B:** Limit `Session C-B` Celery worker concurrency initially (`--concurrency=2`), subject to empirical memory/CPU verification at Sprint 1 execution.
    - **Safe Start/Stop Only (Never Destroy Data/Volumes):** Stop/start containers only (`docker stop <container>` / `docker start <container>` or `docker compose ... stop` / `start`); **NEVER** run `docker compose down -v`, `docker rm -v`, or `DROP DATABASE` unless intentionally resetting synthetic test state.
- **Least-Privilege PostgreSQL Database Isolation:**
  - Dedicated role **`nextcare_integration_user`** (`NOSUPERUSER NOCREATEDB NOCREATEROLE`) owning **only** runtime database **`nextcare_integration`** and dedicated test database **`test_nextcare_integration`** (so `pytest --reuse-db` never overwrites runtime rows or touches `nextcare_dev` / `test_nextcare_dev`), with a separate integration password unrelated to `nextcare_dev`.
  - Explicitly isolate privileges on both workstations so dev and integration roles cannot cross-connect:
    ```sql
    REVOKE ALL ON DATABASE nextcare_dev FROM PUBLIC;
    REVOKE ALL ON DATABASE test_nextcare_dev FROM PUBLIC;
    REVOKE ALL ON DATABASE nextcare_integration FROM PUBLIC;
    REVOKE ALL ON DATABASE test_nextcare_integration FROM PUBLIC;
    GRANT CONNECT ON DATABASE nextcare_dev, test_nextcare_dev TO nextcare_dev;
    GRANT CONNECT ON DATABASE nextcare_integration, test_nextcare_integration TO nextcare_integration_user;
    ```
- **Independent Python `.venv`, Frontend `node_modules` & Isolated Docker Compose Project:**
  - Dedicated `<SESSION_C_DIR>\.venv` (`pip install -r backend/requirements.lock`) and dedicated `<SESSION_C_DIR>\frontend\node_modules` (`npm ci`).
  - Dedicated Redis container **`nextcare-redis-integration`** on **`127.0.0.1:6381`** (`REDIS_URL=redis://127.0.0.1:6381/0`, `CELERY_BROKER_URL=redis://127.0.0.1:6381/1`, `CELERY_RESULT_BACKEND=redis://127.0.0.1:6381/2`, `CHANNEL_LAYERS_URL=redis://127.0.0.1:6381/3`).
  - If running Docker Compose containers for integration, enforce a separate project name and explicit env-file flag (`docker compose --project-name nextcare_integration --env-file .env.integration ...` with distinct volume/container names `nextcare_integration_*`), never reusing the dev Compose project, `nextcare-redis` (`:6379`), or `nextcare_pg_data` (note: current `docker-compose.yml` line 131 hardcodes `env_file: .env` on `celery-hybrid`; overriding via isolated worktree `.env` or dedicated integration Compose override is a provisioning prerequisite).
- **Verified Environment-Loading & Celery Queue Compatibility Boundaries (`GOV-02` / `Task 04B.2-G2-F` Prerequisite Clarification):**
  - *Existing Runtime Isolation Achievable WITHOUT App Code Changes (Currently Supported on `main`):*
    1. **Isolated Worktree `.env` & Process Env Vars:** `backend/manage.py`, `backend/config/asgi.py`, `backend/config/wsgi.py`, and `backend/config/celery.py` call `load_dotenv(root_dir / ".env")` (`override=False`), so `.env.integration` is **not auto-detected by filename**. Each `<SESSION_C_DIR>` worktree (which starts cleanly with no `.env`) stores `.env.integration` (gitignored) and copies it to its own `<SESSION_C_DIR>\.env` (or exports vars into the PowerShell process before launch) without touching `Session A` / `Session B` `.env`.
    2. **Isolated Celery Broker & Queue Worker Invocation:** `backend/config/settings/base.py` currently reads `CELERY_BROKER_URL`/`CELERY_RESULT_BACKEND` from env vars **without** `CELERY_TASK_DEFAULT_QUEUE` or `CELERY_TASK_ROUTES` (default Celery queue = `"celery"`). Pointing `CELERY_BROKER_URL=redis://127.0.0.1:6381/1` (separate container/port from dev `:6379/1`) and running `-Q integration_sprint,celery --concurrency=2 -n integration@%h` isolates integration tasks from dev workers today.
    3. **Isolated DB, Redis & Frontend Proxy:** Separate least-privilege `nextcare_integration_user`, separate DBs `nextcare_integration`/`test_nextcare_integration`, separate Redis `:6381`, separate ASGI `:8010`, and `VITE_DEV_PROXY_TARGET=http://127.0.0.1:8010` on `:5183` work cleanly today.
  - *Unimplemented Enhancements Remaining Assigned to `P01-A-CP01` (Do NOT Claim Already Present During Session C Provisioning):*
    1. **`NEXTCARE_ENV_FILE` selector** across `manage.py`, `asgi.py`, `wsgi.py`, and `celery.py` (for explicit `--env-file` / env-var path switching without copying `.env.integration` -> `.env`).
    2. **`CELERY_TASK_DEFAULT_QUEUE` / `CELERY_TASK_ROUTES`** configuration in `backend/config/settings/base.py` (for strict `-Q integration_sprint` queue-only routing).
  - *Mandatory Checks to Repeat After `P01-A-CP01` Lands:* Once `P01-A-CP01` implements those two enhancements, re-verify (`a`) explicit `NEXTCARE_ENV_FILE=.env.integration` startup without mutating `Session A`/`Session B` `.env`, and (`b`) Celery task dispatch/consumption over the configured `CELERY_TASK_DEFAULT_QUEUE` under both `Session C-A` and `Session C-B`.
- **Non-Conflicting Application Ports & Isolated Worktree Integration Config:**
  - **Django ASGI:** **`127.0.0.1:8010`** · **React Vite Frontend:** **`127.0.0.1:5183`** (`VITE_DEV_PROXY_TARGET=http://127.0.0.1:8010`)
  - **Dedicated Integration Credentials/Origins:** Separate `DJANGO_SECRET_KEY`, `POSTGRES_USER=nextcare_integration_user`, `POSTGRES_PASSWORD=<distinct_integration_pw>`, `POSTGRES_DB=nextcare_integration`, `CORS_ALLOWED_ORIGINS=http://127.0.0.1:5183,http://localhost:5183`, `CSRF_TRUSTED_ORIGINS=http://127.0.0.1:5183,http://localhost:5183`, Redis `:6381` URLs.
- **Windows Startup & Sequential Switch Sequence (After Sprint Kickoff Provisioning):**
  ```powershell
  # Dev B: stop Session B runtime first (keep PG18 running; never docker compose down -v)
  docker stop nextcare-redis
  docker start nextcare-redis-integration  # or first time: docker run -d --name nextcare-redis-integration -p 127.0.0.1:6381:6379 redis:7-alpine
  cd <SESSION_C_DIR>
  Copy-Item .env.integration .env -Force  # worktree-local .env inside <SESSION_C_DIR> ONLY (gitignored)
  cd backend
  ..\.venv\Scripts\python.exe manage.py migrate
  ..\.venv\Scripts\python.exe manage.py seed_demo
  ..\.venv\Scripts\uvicorn.exe config.asgi:application --host 127.0.0.1 --port 8010
  ```
  ```powershell
  # Separate terminal — integration Celery worker (Dev B concurrency=2) & Vite :5183
  cd <SESSION_C_DIR>\backend
  ..\.venv\Scripts\celery.exe -A config worker -l info -Q integration_sprint,celery --concurrency=2 -n integration@%h
  cd <SESSION_C_DIR>\frontend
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
   - **Important `CODEOWNERS` & Permanent Approval Policy Clarification (`NC-DEC7-OWNER-GOVERNANCE-REVISION-002`):** Under the permanent owner governance revision, GitHub repository **`required approvals = 0`** on `main` and `integration/sprint-*` until separately revised by the owner (additional collaborator PR approval is no longer a mandatory merge-blocking gate). Listing both `@ishthiyaqbaig` and `@Abhiramtshetty` in `CODEOWNERS` documents domain stewardship and shared `/contracts/` responsibility without altering either developer's access or module ownership; independent peer review remains **recommended** (especially on high-risk clinical, security, financial, schema/migration, and `/contracts/` edits).
   - **Preserve commit ancestry on repeated checkpoint merges:** Use **merge commits (`--no-ff` / GitHub Merge Commit)** when merging long-lived feature branches (`feat/a-*`, `feat/b-*`) into `integration/sprint-NN` — **never repeatedly squash-merge long-lived feature branches**. Keep short-lived `fix/*` auto-delete optional; retain active feature branches until phase/sprint acceptance.
   - Configure GitHub Branch Protection / Repository Rulesets for `main` and `integration/sprint-*`: require PR before merging, keep **`required_approving_review_count = 0`** (permanent owner revision `NC-DEC7-OWNER-GOVERNANCE-REVISION-002`), require conversation resolution where reviewed, block force pushes and branch deletion, enforce mandatory integration verification + explicit Project Owner `G7` acceptance prior to `main` merges, and require exact `.github/workflows/ci.yml` checks (`3/3` green):
     - `register-and-docs`
     - `backend`
     - `frontend`
   - *Plan note:* Private-repository CODEOWNERS/ruleset enforcement depends on the active GitHub plan; if unavailable, enforce these exact rules manually on every PR before merge, and verify CI integration-branch triggers (`branches: [main, "integration/sprint-*"]`) remain green.
4. **Phase 1 Domain Feature Branches (created from updated `main`, separate checkouts per developer):**
   - Developer A (`@ishthiyaqbaig`): `feat/a-billing-foundation` *(supersedes `feat/a-patient-appointment-queue`)*
   - Developer B (`@Abhiramtshetty`): `feat/b-patient-appointment-queue` *(consolidates `feat/b-reception-doctor-ui` for full-stack clinical Phase 1)*
