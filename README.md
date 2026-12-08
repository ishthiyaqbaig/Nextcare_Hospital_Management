# NextCare Hospital Management & ERP Platform

**Lakshmi Kishore Super Speciality Hospital (`LKSH`)** — Centralized Single-Hospital Modular Monolith<br>
**UI/UX Baseline:** NextCare V4 (`ADR-001` — [nextcare_v4_revised.html](docs/design/nextcare_v4_revised.html)) · **Currency:** `INR` · **Timezone:** `Asia/Kolkata` (`IST`) · **License:** [MIT](LICENSE) (`OD-10`)

> **Sprint 1 Closed & Accepted on `main` (2026-12-07):** Integration baseline `integration/sprint-01` @ `37f48d9619603450b05e597ab7475c4d40723773` is merged into `main` (PR `#31`) after Dual Session C verification (`384` combined passing test runs, `0` failures, `0` skipped) and explicit Project Owner acceptance (`G7`/`G8`). This repository uses **synthetic fixtures only** (`dev complete != hospital production UAT`).

---

## 1. Mission & Core Principles

NextCare is a full-stack Hospital Management System (HMS) and Enterprise Resource Planning (ERP) modular monolith covering **44 canonical FRD modules** (`FRD §§9–52`) and **24 NextCare V4 portal experiences** backed by a single centralized Django IAM and PostgreSQL database:

- **V4 Department-Specific Portals (`ADR-001`, `ADR-002`):** Staff portals present department-specific login screens (`/login/<slug>`) authenticating against one centralized `iam.User` model (`POST /api/v1/auth/login/`) with server-enforced role, department, workspace grant, action, and patient scope (`401`/`403`/`404`/`409`). Patient Portal (`FR-POR`, `/portal/patient`) and Public Website (`FR-WEB`, `/public`) stay strictly isolated from staff workspaces.
- **UI Accessibility & Localization:** Follows [nextcare_v4_revised.html](docs/design/nextcare_v4_revised.html) tokens (`#F8FAFC` / `#087F80` / `#102D43`), light/dark theme toggle, OS `prefers-reduced-motion` accessibility (without the deprecated `Pause motion` button), and English (`en`) / Telugu (`te`) toggle hooks.
- **No Invented Clinical/Financial Rules:** Authoritative source requirements (`TN-LKSH-NC-BRD-FRD-001`, Specs `01–07`) prevail; unapproved `[POL]` and `[COND]` rules remain explicitly gated for hospital sign-off ([hospital_policy_register.md](docs/requirements/hospital_policy_register.md)).

---

## 2. Sprint 1 Delivery Status (`12 / 44` Modules Implemented — `27.27%`)

### Implemented, Integrated & Owner-Accepted in Sprint 1 (`12` Modules)

| Domain / Track | Canonical Modules | Implemented Capabilities |
|---|---|---|
| **Core Platform & IAM (Dev A)** | `FR-ADM` (§9), `FR-IAM` (§10), `FR-SYS` (§52) | Hospital profile, departments, specializations, service catalog, tariffs, atomic document sequences, 16 canonical roles, 24 V4 workspaces, scoped RBAC + workspace grants, CSRF/session auth, append-only `AuditEvent`, `IntegrationOutbox`/`IntegrationInbox`, `RequestIdempotency` lease fencing, `/api/health/` & `/api/ready/`, and **shared persistent notifications** (`apps.notifications`, **20** Sprint 1 notification producers + `NotificationBell`) |
| **Revenue Cycle (Dev A)** | `FR-BIL` (§28), `FR-PAY` (§29) | Strict `SCH-01` charge inbox consumer (`billing.charge_requested.v1`), reconciliation replay queue, draft/finalize/cancel invoices, immutable financial snapshots, ReportLab invoice PDFs, multi-mode payments, receipt allocation & PDFs, and maker-checker refund workflows |
| **Patient Access & Queue (Dev B)** | `FR-PAT` (§11), `FR-APT` (§12), `FR-QUE` (§13) | Patient registration (optional phone/email, atomic UHID, duplicate warning without auto-merge), PostgreSQL `btree_gist` appointment slot exclusion (`409`), atomic check-in token allocator, walk-in queue desk, server allow-listed counter labels, zero-PHI public token display, and scoped WebSocket updates |
| **Clinical & Nursing (Dev B)** | `FR-OPD` (§14), `FR-EMR` (§15), `FR-RX` (§16), `FR-NUR` (§20) | OPD consultations & encounter lifecycle, longitudinal EMR timeline, allergy & diagnosis tracking, immutable clinical notes + amendments, signed prescriptions & medicine catalog + ReportLab Rx PDFs, nursing worklist, vitals & handoff assessments |

- **OpenAPI Specification:** `84` implemented API paths exported offline and validated via `drf-spectacular` in [nextcare-v1.yaml](contracts/openapi/nextcare-v1.yaml).

### Deferred Beyond Sprint 1 (`32 / 44` Modules)

- **Explicitly Deferred from Sprint 1:** **`FR-LAB` (§24 Laboratory Information System)**.
- **Planned in Phases 2–9 (`31` remaining modules):** `FR-ER` (§17), `FR-IPD` (§18), `FR-BED` (§19), `FR-ICU` (§21), `FR-OT` (§22), `FR-MAT` (§23), `FR-RAD` (§25), `FR-PHM` (§26), `FR-BBK` (§27), `FR-INS` (§30), `FR-GOV` (§31), `FR-FIN` (§32), `FR-HR` (§33), `FR-ATT` (§34), `FR-PRL` (§35), `FR-PRO` (§36), `FR-INV` (§37), `FR-AST` (§38), `FR-HSK` (§39), `FR-DIE` (§40), `FR-CSSD` (§41), `FR-AMB` (§42), `FR-MOR` (§43), `FR-POR` (§44), `FR-TEL` (§45), `FR-COM` (§46), `FR-RUR` (§47), `FR-MRD` (§48), `FR-QLT` (§49), `FR-RPT` (§50), `FR-WEB` (§51).
- Non-implemented V4 workspaces remain explicitly marked preview-only per [module_register.csv](docs/module_register.csv) and [option_b_master_implementation_plan.md](prompts/sprint/option_b_master_implementation_plan.md).

---

## 3. Verified Dual-Environment Test & Acceptance Summary

Verified identically against accepted `integration/sprint-01` SHA `37f48d9619603450b05e597ab7475c4d40723773` in **both** isolated environments (`Session C-A` `D:\Nextcare-integration` and `Session C-B` `C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`):

| Verification Stream | Session C-A (`D:\Nextcare-integration`) | Session C-B (`...\Nextcare-integration`) | Combined Total |
|---|---|---|---|
| **Backend PostgreSQL (`pytest --reuse-db`)** | `137 / 137` passed | `137 / 137` passed | **`274`** passed (`0` failed, `0` skipped) |
| **Frontend Vitest (`npm test`)** | `55 / 55` passed | `55 / 55` passed | **`110`** passed (`0` failed, `0` skipped) |
| **Combined Final Test Runs** | `192 / 192` passed | `192 / 192` passed | **`384`** passed (`0` failed, `0` skipped) |

- Static, migration (`makemigrations --check --dry-run`), OpenAPI (`spectacular --validate --fail-on-warn`), Ruff, ESLint, TypeScript (`tsc -b --noEmit`), and Vite production build checks all passed.
- Owner-performed manual Nursing browser verification passed **`6 / 6`** checks (`/login/nursing` -> `demo.nurse` -> `/portal/nursing` + `NotificationBell` visible + zero unexpected auth errors).

---

## 4. Architecture & Technology Stack

- **Backend:** Python `3.11.9`, Django `5.2` LTS, Django REST Framework, `drf-spectacular`, Django Channels + `channels-redis`, `uvicorn[standard]` ASGI, Celery + Celery Beat, PostgreSQL `18` (`psycopg[binary]`), Redis `7` (`redis:7-alpine`), `reportlab`, `openpyxl`, `pytest` / `pytest-django`, `ruff`.
- **Frontend:** Node `v24.12.0` (`npm 11.6.2`), React `19`, TypeScript `~5.7.2`, Vite `6`, React Router `7`, Tailwind CSS `3`, shadcn/ui utilities (`class-variance-authority`, `clsx`, `tailwind-merge`), `lucide-react`, `recharts`, Vitest + Testing Library, ESLint 9, Prettier.
- **Realtime & Background Processing:** Dedicated Redis channels (`/0` cache, `/1` Celery broker, `/2` Celery result backend, `/3` Django Channels), durable transactional `IntegrationOutbox` + `on_commit` Celery dispatch (`CELERY_TASK_DEFAULT_QUEUE=celery`), and periodic Beat outbox recovery (`recover-pending-billing-charge-outbox`, default `30`s).

---

## 5. Team Ownership & Permanent Governance Policy

Under **Domain-Based Full-Stack Development (`Task 03E-R`)**:
- **Developer A (`@ishthiyaqbaig` — ERP & Shared Backend Lead):** Full-stack ownership of `22` ERP/Shared modules (`FR-ADM`, `FR-IAM`, `FR-SYS`, `FR-BIL`, `FR-PAY`, `FR-INS`, `FR-GOV`, `FR-FIN`, `FR-HR`, `FR-ATT`, `FR-PRL`, `FR-PRO`, `FR-INV`, `FR-AST`, `FR-HSK`, `FR-DIE`, `FR-CSSD`, `FR-AMB`, `FR-MOR`, `FR-COM`, `FR-QLT`, `FR-RPT`) plus `backend/config/`, `iam`, `audit`, `integration`, `notifications` backend, Docker/CI infra, and `requirements*.txt/lock`.
- **Developer B (`@Abhiramtshetty` — Clinical HMS & Shared Frontend Lead):** Full-stack ownership of `22` Clinical/Patient modules (`FR-PAT`, `FR-APT`, `FR-QUE`, `FR-OPD`, `FR-EMR`, `FR-RX`, `FR-ER`, `FR-IPD`, `FR-BED`, `FR-NUR`, `FR-ICU`, `FR-OT`, `FR-MAT`, `FR-LAB`, `FR-RAD`, `FR-PHM`, `FR-BBK`, `FR-POR`, `FR-TEL`, `FR-RUR`, `FR-MRD`, `FR-WEB`) plus `frontend/src/app/`, `components/`, `styles/`, `lib/`, TypeScript config, and `package*.json`.

**Permanent Governance Policy (`NC-DEC7-OWNER-GOVERNANCE-REVISION-002`):**
- GitHub repository **`required approvals = 0` permanently** on `main` and `integration/sprint-*` until separately revised by the project owner (additional collaborator PR approval is not a hard merge-blocking gate).
- **Mandatory Controls Preserved Unchanged:** PR-based merges only (no direct unreviewed pushes to `main`), `3/3` required GitHub CI checks (`register-and-docs`, `backend`, `frontend`), integration verification before sprint closure, all clinical/security/financial/audit controls, Developer B's full 22-module access and ownership, and explicit **Project Owner `G7` acceptance** prior to `main` merges.
- **High-Risk Review Recommendation:** Independent peer review remains strongly recommended for high-risk clinical, security/IAM/RBAC, financial/billing/refund, database schema/migration, and shared `contracts/` changes.

---

## 6. Workspaces, Ports & Environment Layout

NextCare separates **development** workspaces from isolated **integration** workspaces so local developer databases and ports never collide:

| Workspace | Purpose | PostgreSQL DBs (`127.0.0.1:5432`) | Redis Container & Port | Celery Containers | ASGI Port | Vite Port |
|---|---|---|---|---|---|---|
| **Regular Dev (`D:\Nextcare`)** | Feature dev (`main` / `feat/*`) | `nextcare_dev`, `test_nextcare_dev` (`nextcare_dev`) | `nextcare-redis` (`:6379`) | `nextcare-celery-hybrid-1`, `nextcare-celery-beat-hybrid-1` | `8000` | `5173` |
| **Integration (`D:\Nextcare-integration`)** | Sprint verification (`integration/sprint-NN`) | `nextcare_integration`, `test_nextcare_integration` (`nextcare_integration_user`) | `nextcare-integration-redis` (`:6381`) | `nextcare-integration-celery` | `8010` | `5183` |

> Never merge local `nextcare_dev` and `nextcare_integration` PostgreSQL databases or run `pytest` without `--reuse-db` unless intentionally resetting synthetic test state.

---

## 7. Prerequisites & First-Time Setup Overview

Install on Windows 10/11:
- **Git**, **Python `3.11.9`**, **Node.js `24.12.0`** (`npm 11.6.2`), **PostgreSQL `18`** (Windows service `postgresql-x64-18`), and **Docker Desktop** (for Redis & Linux Celery hybrid workers).

For complete step-by-step clean-clone provisioning (creating `.venv`, installing `backend/requirements.lock`, `frontend/npm ci`, copying [.env.example](.env.example) to `.env`, PostgreSQL role/DB grants, and running initial migrations + `seed_demo`), follow [docs/runbooks/setup.md](docs/runbooks/setup.md).

Quick read-only environment sanity check:
```powershell
cd D:\Nextcare
powershell -ExecutionPolicy Bypass -File scripts/check_env.ps1
```

Safe schema & post-update database preparation:
- **Git synchronization does not update PostgreSQL:** Pulling, checking out, or merging Git commits updates source files on disk only — it never applies Django migrations or updates seeded database permissions in `nextcare_dev`.
- **Routine startup vs. post-update preparation:** When no new migrations or IAM updates were pulled, follow Section 8 directly. After pulling or merging repository updates, verify services are stopped first and run the checks below:

```powershell
cd D:\Nextcare\backend
$env:DJANGO_SETTINGS_MODULE = "config.settings.local"
..\.venv\Scripts\python.exe manage.py check --database default
..\.venv\Scripts\python.exe manage.py migrate --check
..\.venv\Scripts\python.exe manage.py showmigrations
..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

> A non-zero exit code from `manage.py migrate --check` indicates either unapplied pending migrations **or** a database/configuration connectivity failure (`DJANGO_SETTINGS_MODULE`, PostgreSQL availability, or credentials). Always resolve connectivity first and inspect `..\.venv\Scripts\python.exe manage.py migrate --plan` before mutating the database.

**Post-update migration & backup procedure (when migrations are pending):**
1. Manually stop Uvicorn (`:8000`), Vite (`:5173`), Celery Beat, Celery worker, and Redis while keeping PostgreSQL `postgresql-x64-18` running (`docker stop nextcare-celery-beat-hybrid-1 nextcare-celery-hybrid-1 nextcare-redis`).
2. Create a timestamped custom-format `pg_dump` backup outside Git (e.g. `D:\Nextcare-archive\database-backups\`), verify archive readability with `pg_restore -l`, and record its SHA-256 hash without exposing database credentials.
3. Run `..\.venv\Scripts\python.exe manage.py migrate` followed by `manage.py migrate --check` (never use `--fake`, `--fake-initial`, or destructive DB resets as routine recovery).
4. **Synthetic demo permission reconciliation:** If pulled modules add new `Permission` or `RolePermission` entries (such as `FR-OPD` / `FR-EMR`), run `..\.venv\Scripts\python.exe manage.py seed_demo` once (`DEBUG=True` local dev only). `seed_demo` is idempotent and transactional, sets passwords only for newly created users, and preserves existing clinical/financial records and sequence counters.

---

## 8. Manual Startup & Shutdown — Regular Dev (`D:\Nextcare`)

> **Database & Secret Note:** Keep PostgreSQL Windows service `postgresql-x64-18` running on `127.0.0.1:5432`. Ensure `D:\Nextcare\.env` is configured from [.env.example](.env.example). Never use destructive `docker compose down -v` or `DROP DATABASE` unless intentionally resetting synthetic test data.

### Startup (3 Steps — Separate Terminals)

**Step 1 — Infrastructure Containers (Redis + Hybrid Celery Worker & Beat):**
```powershell
cd D:\Nextcare
Get-Service -Name "*postgres*" | Select-Object Name, Status
docker start nextcare-redis
docker compose --profile hybrid up -d celery-hybrid celery-beat-hybrid
docker ps --filter "name=nextcare-" --format "table {{.Names}}`t{{.Status}}`t{{.Ports}}"
```
*(Wait until containers show `Up` cleanly; verify logs with `docker logs --tail 20 nextcare-celery-hybrid-1` if needed.)*

**Step 2 — Terminal 1: Django ASGI Server (`127.0.0.1:8000`):**
```powershell
cd D:\Nextcare\backend
..\.venv\Scripts\uvicorn.exe config.asgi:application --host 127.0.0.1 --port 8000
```

**Step 3 — Terminal 2: React Vite Dev Server (`http://127.0.0.1:5173`):**
```powershell
cd D:\Nextcare\frontend
npm run dev
```

Open **`http://127.0.0.1:5173/`** in your browser (Vite automatically proxies `/api` and `/ws` to `http://127.0.0.1:8000`).

### Safe Shutdown (`D:\Nextcare`)

1. Press **`Ctrl+C`** in **Terminal 2** (Vite `:5173`) and wait for the prompt.
2. Press **`Ctrl+C`** in **Terminal 1** (Uvicorn ASGI `:8000`) and wait for the prompt.
3. Stop Docker support containers **without removing containers or volumes**:
```powershell
cd D:\Nextcare
docker stop nextcare-celery-beat-hybrid-1 nextcare-celery-hybrid-1 nextcare-redis
```

---

## 9. Manual Integration Startup & Single-Workspace `NEXTCARE_ENV_FILE` Selection

Keep isolated integration execution (`nextcare_integration` / `test_nextcare_integration`, `:6381`, `:8010`, `:5183`) strictly separate from regular `nextcare_dev` (`D:\Nextcare\.env`). Backend configuration (`backend/config/env.py`) checks **`NEXTCARE_ENV_FILE`** before defaulting to `<root>/.env`:

- **Pre-consolidation (`D:\Nextcare-integration` present):** `nextcare-integration-celery` bind-mounts `D:/Nextcare-integration/backend` → `/app/backend`. Keep `D:\Nextcare-integration` until Stage 018B recreates/updates that container mount.
- **Consolidated single workspace (`D:\Nextcare` only):**
  1. Ensure no regular writers (`:8000`, `:5173`, regular Celery) are active on `D:\Nextcare`, then switch branches sequentially (`git checkout integration/sprint-NN` or `git checkout feat/<topic>`).
  2. Store the preserved integration `.env` file as gitignored **`D:\Nextcare\.env.integration`** (or inside gitignored `D:\Nextcare\local-backups\`) and select it explicitly in your shell before running Django or integration verification:
     ```powershell
     $env:NEXTCARE_ENV_FILE = "D:\Nextcare\.env.integration"
     ```
  3. Confirm isolated target DB identity before running migrations or tests (`& D:\Nextcare\.venv\Scripts\python.exe manage.py check --database default` with `NEXTCARE_ENV_FILE` active verifies `nextcare_integration` instead of `nextcare_dev`).
  4. **Local archive & backup storage:** Keep `Sprint-01-Closure-*.zip` and PostgreSQL `.dump` files inside gitignored **`D:\Nextcare\local-backups\`** (`*.dump` and `local-backups/` are ignored in `.gitignore`). Restore verified custom dumps into the intended DB using PostgreSQL `pg_restore` (never `migrate --fake` or blind truncation).

### Startup (`D:\Nextcare-integration`, 3 Steps — Separate Terminals)

**Step 1 — Integration Redis & Celery Container (`:6381`):**
```powershell
cd D:\Nextcare-integration
docker start nextcare-integration-redis
docker start nextcare-integration-celery
docker ps --filter "name=nextcare-integration" --format "table {{.Names}}`t{{.Status}}`t{{.Ports}}"
```
*(If running Celery manually from the worktree instead of the container, point `CELERY_BROKER_URL` to `redis://127.0.0.1:6381/1` via `D:\Nextcare-integration\.env` per [setup.md](docs/runbooks/setup.md) §3A.)*

**Step 2 — Terminal 1: Integration ASGI Server (`127.0.0.1:8010`):**
```powershell
cd D:\Nextcare-integration\backend
..\.venv\Scripts\uvicorn.exe config.asgi:application --host 127.0.0.1 --port 8010
```

**Step 3 — Terminal 2: Integration Vite Server (`http://127.0.0.1:5183`):**
```powershell
cd D:\Nextcare-integration\frontend
$env:VITE_DEV_PROXY_TARGET = "http://127.0.0.1:8010"
npx vite --host 127.0.0.1 --port 5183
```

Open **`http://127.0.0.1:5183/`** in your browser.

### Safe Shutdown (`D:\Nextcare-integration`)

1. Press **`Ctrl+C`** in the `:5183` Vite and `:8010` ASGI terminals.
2. Stop integration containers safely without deleting volumes or the worktree:
```powershell
docker stop nextcare-integration-celery nextcare-integration-redis
```

---

## 10. Health, Readiness & API Verification Endpoints

Once ASGI is running on `:8000` (or `:8010` for integration):

| Check | Endpoint | Expected Response when Healthy |
|---|---|---|
| **Process Liveness** | `GET http://127.0.0.1:8000/api/health/` | `200 OK` — `data.status: "ok"`, `service: "nextcare-backend"`, `hospital_code: "LKSH"`, `currency: "INR"`, `timezone: "Asia/Kolkata"` |
| **DB & Redis Readiness** | `GET http://127.0.0.1:8000/api/ready/` | `200 OK` — `data.status: "ready"`, `database: "ok"`, `redis: "ok"` (`503` if PostgreSQL or Redis is unreachable) |
| **Swagger / OpenAPI UI** | `GET http://127.0.0.1:8000/api/docs/` | Interactive Swagger UI served from live `drf-spectacular` schema (`/api/schema/`) |
| **Frontend Gateway** | `GET http://127.0.0.1:5173/` | Renders all 24 NextCare V4 portals |

Quick PowerShell verification:
```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health/ | ConvertTo-Json -Depth 4
Invoke-RestMethod http://127.0.0.1:8000/api/ready/  | ConvertTo-Json -Depth 4
```

---

## 11. Synthetic Demo Accounts & Safe Credential Policy

- **No passwords are stored in this README or committed to Git.**
- In local `DEBUG=True` development (`config.settings.local` on `nextcare_dev`), the effective demo password is configured locally via **`NEXTCARE_DEMO_USER_PASSWORD` in gitignored `D:\Nextcare\.env`** (with local fallback file `secrets/demo_seed_password.txt`).
- Re-running `manage.py seed_demo` reconciles roles/permissions safely **without resetting existing users' passwords**. Any intentional common-password update across the `10` synthetic `demo.*` accounts applies only inside local `DEBUG=True` `nextcare_dev`, validates against Django's password policy validators, updates via Django `set_password()` transactionally, revokes stale sessions, and never exposes passwords or hashes.

| Username | Role ID & Name | Department | Default Workspace Grant(s) | Sprint 1 / Refinement Status |
|---|---|---|---|---|
| `demo.admin` | `R-01` Hospital Administrator | Hospital-wide (`None`) | `administration` (`/login/administration`) | Implemented (`FR-ADM`, `FR-IAM`, `FR-SYS`; read-only Audit Explorer in refinement PR) |
| `demo.reception` | `R-05` Receptionist | `REC` | `reception` (`/login/reception`) | Implemented (`FR-PAT`, `FR-APT`, `FR-QUE`; live Overview in refinement PR) |
| `demo.doctor` | `R-03` Doctor | `OPD-GEN` | `doctor`, `emergency` (`/login/doctor`) | Implemented (`FR-OPD`, `FR-EMR`, `FR-RX`; `FR-ER` deferred) |
| `demo.nurse` | `R-04` Nurse | `OPD-GEN` | `nursing` (`/login/nursing`) | Implemented (`FR-NUR` + read-only `FR-EMR`) |
| `demo.billing` | `R-10` Billing Executive | `BIL` | `billing` (`/login/billing`) | Implemented (`FR-BIL`, `FR-PAY`) |
| `demo.finance` | `R-11` Accountant | `BIL` | `finance` (`/login/finance`) | Implemented (`FR-PAY` refunds / collections view) |
| `demo.pharmacist` | `R-06` Pharmacist | `PHM` | `pharmacy` (`/login/pharmacy`) | Read-only finalized `FR-RX` & formulary (`FR-PHM` stock/dispensing deferred) |
| `demo.labtech` | `R-07` Laboratory Technician | `LAB` | `laboratory` (`/login/laboratory`) | Deferred (`FR-LAB`) |
| `demo.labapprover` | `R-08` Laboratory Approver | `LAB` | `laboratory` (`/login/laboratory`) | Deferred (`FR-LAB`) |
| `demo.patient` | `R-14` Patient | Self (`None`) | `patient` (`/login/patient`) | Deferred (`FR-POR`) |

---

## 12. V4 UI Routes, Language Support & Boundaries

- `/` — `PortalGateway`: All 24 NextCare V4 portals (`0..23`) with EN/TE and light/dark toggles
- `/login/:slug` — `PortalLogin`: V4 department-specific (or Patient) login form posting `{ username, password, workspace_slug }`
- `/portal/:slug` — `WorkspaceView`: Role-gated V4 portal workspace + `NotificationBell` (live implemented modules vs explicit deferred layout previews)
- `/public` — `PublicWebsitePage`: Anonymous `FR-WEB` hospital info shell (zero staff sidebar, CMS/booking, or internal PHI)
- **English / Telugu Localization Coverage:** Topbar `తెలుగు` / `English` switch persists selection in browser `localStorage` (`nextcare.ui.language`) across refreshes and workspace switches, covering portal chrome, navigation, logins, gateway, overviews, primary actions, audit table headings, and public info. Patient names, clinician notes/diagnoses/allergies, medicine names/instructions, identifiers (`UHID`, invoice/receipt/audit IDs), and rare technical API error strings intentionally remain untranslated (`dev complete != hospital UAT`).

---

## 13. Repository Layout

```text
Nextcare/
├── .github/                  # CODEOWNERS, PULL_REQUEST_TEMPLATE.md, workflows/ci.yml
├── backend/
│   ├── config/               # Django settings (base/local/docker/test), urls, asgi, wsgi, celery
│   └── apps/                 # administration, appointments, audit, billing, common, emr,
│                             # iam, integration, notifications, nursing, opd, patients,
│                             # payments, prescriptions
├── frontend/
│   └── src/                  # app/, components/, features/, lib/, mocks/, styles/
├── contracts/
│   ├── events/               # integration_register.md, event JSON schemas
│   └── openapi/              # nextcare-v1.yaml (84 paths), module contracts, api_coverage_matrix.md
├── docs/
│   ├── adr/                  # ADR-001..003
│   ├── archive/              # Superseded historical docs (00_SHARED_REPO_PROTOCOL, Sprint 1 prompts/plans)
│   ├── design/               # nextcare_v4_revised.html (baseline), nextcare_v4.html, NextCare_V4_traceability.md
│   ├── requirements/         # README.md, traceability_matrix.md, hospital_policy_register.md
│   ├── runbooks/             # setup.md, sprint_audit_protocol.md, verification.md
│   ├── specifications/       # 01..07 technical specifications
│   └── module_register.csv   # Canonical 44-module register
├── infra/                    # Dockerfiles and Nginx configuration
├── prompts/                  # member_a/, member_b/, shared/, sprint/ (Option B roadmap & prompts)
├── scripts/                  # validate_repo.py, check_env.ps1
├── tests/                    # Contract / integration / E2E placeholders
├── .env.example              # Safe environment variable template
└── docker-compose.yml        # Full-stack + hybrid Celery/Beat profiles
```

---

## 14. Quality, Lint & Verification Commands

Run these checks from `D:\Nextcare` (matches `.github/workflows/ci.yml`):

```powershell
# 1. Repository register & documentation link integrity
D:\Nextcare\.venv\Scripts\python.exe scripts/validate_repo.py

# 2. Backend static checks, migrations, OpenAPI schema & PostgreSQL test suite
cd D:\Nextcare\backend
..\.venv\Scripts\ruff.exe check .
..\.venv\Scripts\python.exe manage.py check --database default
..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
..\.venv\Scripts\python.exe manage.py spectacular --validate --fail-on-warn --file NUL
..\.venv\Scripts\pytest.exe --reuse-db -v

# 3. Frontend lint, TypeScript check, Vitest suite & production build
cd D:\Nextcare\frontend
npm run lint
npx tsc -b --noEmit
npm test
npm run build
```

---

## 15. Essential Documentation Links

- **Repository Rules & Leads:** [AGENTS.md](AGENTS.md) · [MEMBER_A.md](MEMBER_A.md) · [MEMBER_B.md](MEMBER_B.md)
- **Architecture & Decisions:** [ADR-001](docs/adr/ADR-001-v4-baseline-and-spec-reconciliation.md) · [ADR-002](docs/adr/ADR-002-centralized-iam-and-custom-user-model.md) · [ADR-003](docs/adr/ADR-003-accelerated-demo-scope-and-stack.md) · [01–07 Specifications](docs/specifications/01_architecture_and_db.md)
- **Requirements & Traceability:** [module_register.csv](docs/module_register.csv) · [traceability_matrix.md](docs/requirements/traceability_matrix.md) · [hospital_policy_register.md](docs/requirements/hospital_policy_register.md)
- **Contracts:** [OpenAPI Contracts](contracts/openapi/README.md) · [Integration Register](contracts/events/integration_register.md)
- **Runbooks & Audit Protocol:** [Setup Guide](docs/runbooks/setup.md) · [Sprint Audit Protocol](docs/runbooks/sprint_audit_protocol.md) · [Verification Log](docs/runbooks/verification.md)
- **Master Roadmap & Archive:** [Option B Master Plan](prompts/sprint/option_b_master_implementation_plan.md) · [Option B Prompts](prompts/sprint/option_b_sprint_prompts.md) · [Historical Archive Notice](docs/archive/00_SHARED_REPO_PROTOCOL.md)

---

## 16. Custody of Confidential Sources & Offline Archives

- **Original Hospital BRD/FRD Source:** Stored strictly outside this Git repository under `D:\Nextcare-private-requirements\` (`*.docx` ignored in `.gitignore`). Never commit real patient data (PHI), hospital financials, credentials, `.env*`, `secrets/`, or database dumps.
- **Historical & Closure Artifacts:** Sprint 1 closure checkpoints are archived offline at `D:\Nextcare-archive\Sprint-01-Closure-2026-12-07.zip` (outside Git), while superseded repository planning docs are preserved under `docs/archive/` for audit traceability.
