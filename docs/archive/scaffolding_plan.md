> **[HISTORICAL — SUPERSEDED AFTER SPRINT 1]** Archived post-Sprint 1 historical scaffolding document. See [README.md](../../README.md) and [setup.md](../runbooks/setup.md) for current active baseline documentation.

# Django and React Scaffolding Plan (Task 01B Preview)

**Status:** Executed in Task 01B (historical Task 01A planning baseline preserved; see [verification.md](../runbooks/verification.md) for applied scaffolding checks).

## 1. Backend Scaffolding (`backend/`)
- **Runtime:** Python `3.11.9` (`py -3.11 -m venv .venv`).
- **Core Packages:** `Django>=5.2,<5.3`, `djangorestframework`, `drf-spectacular`, `django-cors-headers`, `channels`, `channels-redis`, `celery`, `psycopg[binary]`, `redis`, `reportlab`, `openpyxl`, `python-dotenv`, `gunicorn`, `uvicorn[standard]` (or `daphne`), `pytest`, `pytest-django`, `ruff`.
- **Settings Layout (`backend/config/settings/`):**
  - `base.py`: `AUTH_USER_MODEL = "iam.User"`, `TIME_ZONE = "Asia/Kolkata"`, `USE_TZ = True`, `NEXTCARE_CURRENCY = "INR"`, DRF JSON envelopes + session/CSRF authentication, Channels Redis layer, Celery JSON serializer.
  - `local.py`: Reuses local PostgreSQL 18.1 (`nextcare_dev` on `127.0.0.1:5432`) and local Docker Redis (`nextcare-redis` on `127.0.0.1:6379`) via `.env`.
  - `docker.py`: Connects to Compose `db` / `redis` or `host.docker.internal` depending on Compose profile without port conflicts.
  - `test.py`: Isolated test settings for `pytest` against PostgreSQL.
- **Initial Apps (Task 01B Phase 0):**
  - `apps/common/` (`BaseUUIDModel`, `/api/health/`, `/api/ready/`, exception & response envelope, idempotency helper).
  - `apps/iam/` (Custom `User` + `Role` + `Permission` + `RolePermission` + `UserRole` + `Workspace` + `WorkspaceGrant` + `UserSession` + `/api/v1/auth/*` endpoints validating requested V4 portal `workspace_slug`).
  - `apps/administration/` (`HospitalProfile`, `Department`, `ServiceCatalog`, `Tariff`, `DocumentNumberSequence`).
  - `apps/audit/` (Append-only `AuditEvent`).
  - `apps/integration/` (`IntegrationOutbox`, `IntegrationInbox`).
- **Pre-Migration Gate:** Review `apps/iam/models.py` and `apps/iam/migrations/0001_initial.py` jointly **before** running `manage.py migrate`.

## 2. Frontend Scaffolding (`frontend/`)
- **Runtime:** Node `v24.12.0`, npm `11.6.2`.
- **Core Packages:** `react`, `react-dom`, `react-router-dom`, `typescript`, `vite`, `@vitejs/plugin-react`, `tailwindcss`, `lucide-react`, `recharts`, `clsx`, `tailwind-merge`, `class-variance-authority`, plus shadcn/ui primitives and `vitest` + `@testing-library/react`.
- **Design Baseline (V4):**
  - Exact tokens from `docs/design/nextcare_v4.html` and `docs/specifications/04_ui_ux_design_system.md`: `#F8FAFC` background, `#087F80` primary, `#102D43` secondary, `#16A34A` success, `#F59E0B` warning, `#DC2626` error, Inter font, light/dark theme toggle, reduced-motion / pause-motion toggle, Telugu/English toggle hooks.
  - **24-Portal Gateway & Department-Specific Logins:** Clicking a staff portal opens its V4 department-specific login screen, posting `{ username, password, workspace_slug }` to centralized `POST /api/v1/auth/login/` with `credentials: 'include'` + CSRF token.
  - Separate `FR-POR` Patient Portal login/view and anonymous `FR-WEB` Public Website view.
  - Vite dev proxy forwards `/api` and `/ws` to `http://127.0.0.1:8000` (local) or backend service (Docker).

## 3. Infrastructure & Celery on Windows
- **Local/Hybrid Mode (Recommended for Dec 7 Demo):**
  - PostgreSQL 18.1 runs natively on `127.0.0.1:5432` (`nextcare_dev`).
  - Redis runs in existing `nextcare-redis` container on `127.0.0.1:6379`.
  - Django ASGI (`uvicorn`/`daphne`) and Vite run natively on `127.0.0.1:8000` and `localhost:5173`.
  - Celery worker runs inside a Linux Docker container (or WSL) connected to `nextcare-redis` (`host.docker.internal:6379`) and PostgreSQL (`host.docker.internal:5432`), avoiding Windows Celery `prefork` limitations.
- **Isolated Docker Mode:**
  - Full Compose stack (`postgres` mapped to host `5433`, `redis` mapped to host `6380`, `backend`, `asgi`, `celery-worker`, `frontend`, `nginx`) so there is zero collision with local `5432` and `6379`.
