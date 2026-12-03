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

## 2A. Member B — Frontend-First Local Onboarding (Windows)

Member B (`@Abhiramtshetty`) can start frontend UI work immediately without needing full database/Celery infrastructure on day one:

- **Initially Required:** Git for Windows, accepted GitHub collaborator invite on `ishthiyaqbaig/Nextcare_Hospital_Management`, Google Antigravity, **Node.js 24.x** (24.12.0 baseline) + **npm**, Chrome or Edge.
- **Initially Optional (needed only when running a local backend later):** Python 3.11.9, PostgreSQL 18.1, pgAdmin, Docker Desktop, Redis, Celery.

1. **Accept invite, clone & track assigned branch (`feat/b-reception-doctor-ui`):**
   ```powershell
   git clone https://github.com/ishthiyaqbaig/Nextcare_Hospital_Management.git D:\Nextcare
   cd D:\Nextcare
   git config user.name "Abhiramtshetty"
   git config user.email "<YOUR_VERIFIED_GITHUB_EMAIL>"
   git fetch origin
   git switch --track origin/feat/b-reception-doctor-ui
   git merge origin/main
   ```
   *(If `D:\Nextcare` already exists cleanly, do not re-clone; run `git fetch origin` and `git merge origin/main`.)*
2. **Install & verify frontend workspace:**
   ```powershell
   cd D:\Nextcare\frontend
   npm ci
   npm run lint
   npx tsc -b --noEmit
   npm test
   npm run build
   npm run dev
   ```
3. **Parallel UI Development Rules & Shared Links:**
   - Review V4 design baseline ([nextcare_v4.html](../design/nextcare_v4.html), [NextCare_V4_traceability.md](../design/NextCare_V4_traceability.md), [04_ui_ux_design_system.md](../specifications/04_ui_ux_design_system.md)), API contracts ([sprint1_reception_contracts.md](../../contracts/openapi/sprint1_reception_contracts.md), [api_coverage_matrix.md](../../contracts/openapi/api_coverage_matrix.md)), shared workflow ([06_git_workflow_and_collaboration.md](../specifications/06_git_workflow_and_collaboration.md)), and mandatory [sprint_audit_protocol.md](sprint_audit_protocol.md).
   - Use clearly labeled synthetic fixtures under `frontend/src/mocks/` while backend endpoints are in progress; never treat mock screens as integrated or production-complete.
   - Synchronize regularly with `git fetch origin` and `git merge origin/main` (follow `06_git_workflow_and_collaboration.md` & `prompts/shared/`); never force-push or commit directly to `main`.
   - **Connecting to an Authorized Backend:** Vite dev server proxies `/api` and `/ws` to `http://127.0.0.1:8000` (`VITE_DEV_PROXY_TARGET`). Either connect to an authorized local backend started via Section 2 below (`uvicorn config.asgi:application --host 127.0.0.1 --port 8000` + `nextcare-redis` + private local `.env` & PG DB, or isolated `docker compose up -d`) or follow Member A's shared integration branch review instructions. **Developers never merge local PostgreSQL databases or share `.env`/passwords** — Git shares source code, migrations, contracts, approved seed scripts, and tests only.

## 2. Full-Stack Clean-Clone Initialization (Member A `@ishthiyaqbaig` & Optional Local Stack for Member B)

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

## 4. Running Dedicated PostgreSQL Tests (`pytest --reuse-db`)

Because `nextcare_dev` is a least-privilege role without `CREATEDB`, always run database-backed `pytest` against the pre-created `test_nextcare_dev` database using `--reuse-db` (never run destructive tests against `nextcare_dev`):
```powershell
cd backend
..\.venv\Scripts\pytest.exe --reuse-db -v
```
If new migrations are added in a feature branch and `test_nextcare_dev` needs schema refresh, recreate `test_nextcare_dev` as PostgreSQL admin (`DROP DATABASE test_nextcare_dev; CREATE DATABASE test_nextcare_dev OWNER nextcare_dev;`) and rerun `pytest --reuse-db -v`.

---

## 5. GitHub Collaboration, Invitations & Branch Protection

1. **Collaborator setup:** Invite Member B (`Abhiramtshetty`) via GitHub `Settings > Collaborators` (Write access, least privilege). `.github/CODEOWNERS` configures `@ishthiyaqbaig` and `@Abhiramtshetty`. Note: CODEOWNERS alone does not enforce permissions or mandatory reviews; GitHub recognizes `@Abhiramtshetty` only after the collaborator invite is accepted.
2. **Account security:** Enable MFA on both GitHub accounts and configure local `git config user.name` / `git config user.email`.
3. **Branch protection on `main` (where supported by GitHub plan):**
   - Default branch: `main`; keep repository **private**.
   - Enable squash merging and automatic deletion of merged head branches.
   - Require a pull request before merging with **1** peer approval (dismiss stale approvals on new commits). Do not require 2 approvals or self-approval rules that block a two-member team.
   - Require exact GitHub Actions status checks from `.github/workflows/ci.yml`:
     - `register-and-docs`
     - `backend`
     - `frontend`
   - Require conversation resolution before merging; block force pushes and branch deletion.
   - If private-repository branch protection is unavailable under the current GitHub plan, enforce this PR + peer-review + green-CI workflow manually before every merge.
4. **Sprint 1 Feature Branches (created from `main`, separate checkouts per developer):**
   - Member A (`@ishthiyaqbaig`): `feat/a-patient-appointment-queue`
   - Member B (`@Abhiramtshetty`): `feat/b-reception-doctor-ui`
