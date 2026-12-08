> **[HISTORICAL — SUPERSEDED AFTER SPRINT 1]** Archived Task 03D.1 dependency and cleanup inventory preserved for historical audit traceability. Original Category A/C notes predate post-Sprint 1 Decisions A–G recorded in [README.md](../../README.md).

# Software Dependency Verification & Repository Cleanup Approval Inventory

> **Task:** 03D.1 | **Rule:** **ZERO files deleted or packages changed during review.** Deletions in Category A require explicit project owner approval.<br>
> **Companion Registry:** [traceability_matrix.md](../requirements/traceability_matrix.md)

---

## PART I — Software Dependency & Infrastructure Verification

### 1. Runtime & Manifest Inventory (Observed 2026-12-03)
- **Backend Direct Manifest (`backend/requirements.txt`, 17 packages):** `Django>=5.2,<5.3`, `djangorestframework>=3.15,<3.17`, `drf-spectacular>=0.28,<0.29`, `django-cors-headers>=4.6,<5.0`, `channels>=4.2,<5.0`, `channels-redis>=4.2,<5.0`, `celery>=5.4,<6.0`, `redis>=6.1,<7.0`, `psycopg[binary]>=3.2,<4.0`, `reportlab>=4.2,<5.0`, `openpyxl>=3.1,<4.0`, `uvicorn[standard]>=0.32,<1.0`, `gunicorn>=23.0,<24.0`, `python-dotenv>=1.0,<2.0`, `pytest>=8.3,<9.0`, `pytest-django>=4.9,<5.0`, `ruff>=0.8,<1.0`.
- **Backend Lockfile (`backend/requirements.lock`, 59 pinned packages):** Matches `.venv` 1:1 (`Django==5.2.20`, `djangorestframework==3.16.1`, `drf-spectacular==0.28.0`, `celery==5.7.0`, `kombu==5.7.0`, `redis==6.4.0`, `psycopg==3.3.9`, `uvicorn==0.55.0`, `gunicorn==23.0.0`, `reportlab==4.5.1`, `openpyxl==3.1.5`, `pillow==13.0.0`, `pytest==8.4.2`, `pytest-django==4.14.0`, `ruff==0.17.6`). Note: `PyJWT==2.15.1` and `jsonschema==4.26.0` appear in lockfile as resolved dependencies (`jsonschema` used for schema tooling) while not listed directly in `requirements.txt`.
- **Frontend (`frontend/package.json` + `package-lock.json`):** React `^19.0.0`, TypeScript `~5.7.2`, Vite `^6.0.6`, Tailwind CSS `^3.4.17`, `lucide-react ^0.468.0`, `recharts ^2.15.0`, `react-router-dom ^7.1.1`, `class-variance-authority`, `clsx`, `tailwind-merge`, `tailwindcss-animate`, Vitest `^3.2.7`, Testing Library, ESLint 9, Prettier 3.4.2.
- **Keep unused-for-now locked packages (`reportlab`, `openpyxl`, `recharts`):** Needed in upcoming Sprints 2–11; **do NOT remove** just because Sprint 1 hasn't called them yet.

### 2. Observed Dependency, CI & Container Consistency Issues (Task 03D.2 Classification — No Infra/App Edits Here)

| # | Location | Observed Issue | Classification | Impact & Recommended Resolution |
|---:|---|---|---|---|
| 1 | `docker-compose.yml` + `infra/nginx/default.conf` + `base.py` | Nginx exposes `http://127.0.0.1:8080`, but `docker-compose.yml` omits `CSRF_TRUSTED_ORIGINS` & `CORS_ALLOWED_ORIGINS` env vars on `api-web`/`realtime-asgi` (defaulting to `:5173`) | **Integration blocker** (isolated Docker `:8080` mode) & **Deployment blocker** *(NOT a local hybrid `:5173` blocker)* | Browser `POST /api/v1/auth/login/` through Docker Nginx `:8080` fails CSRF origin check; add `:8080` / target origins in `docker-compose.yml` before Docker E2E/deploy |
| 2 | `infra/docker/backend.Dockerfile` vs `.github/workflows/ci.yml` | Dockerfile installs unpinned `requirements.txt` while CI installs `requirements.lock` | **Deployment blocker** | Causes image build package drift vs CI; switch `backend.Dockerfile` to `-r /app/backend/requirements.lock` with owner approval |
| 3 | `docker-compose.yml` + `infra/nginx/default.conf` | Isolated Docker `api-web`/`realtime-asgi` commands do not run `migrate` or `collectstatic`; Nginx has no `/static/` block | **Deployment blocker** *(Manual step works for local Compose dev)* | Add controlled migration/static startup handling & Nginx `/static/` location before staging/production deploy |
| 4 | `backend/config/urls.py` vs `apps/iam/admin.py` | `django.contrib.admin` is in `INSTALLED_APPS` and models registered in `admin.py`, without `admin.site.urls` mounted | **Future improvement** | Confirm whether `contrib.admin` stays disabled or is mounted behind a hardened admin path |
| 5 | Proposed Future Packages (NOT Installed) | `playwright` (`@playwright/test` — evaluated in Task 03E for reproducible headless/headed browser E2E & Session C UI QA where interactive Chrome DevTools fails), security audit CLI (`pip-audit`/`bandit`), virus-scan adapter (`clamd` / ClamAV service), and conditional DICOM (`pydicom`, `Orthanc`, `OHIF Viewer` / `Cornerstone3D`) | **Future improvement** *(Blocked until Sprint 1/2/3+ & explicit owner/hardware approval)* | Keep uninstalled during Task 03E; add `@playwright/test` (or Python Playwright) via dedicated approved dependency PR before automated E2E gates; AV + `FR-RAD` S3; DICOM post-conformance. **Technext Deployment Server Note (`Task 03E` §23):** Technext will provide a separate deployment server; preserve Docker/Compose/Nginx/native deployment options while leaving hardware sizing & production approval outside dev baselines. |

---

## PART II — Repository Cleanup Approval Inventory

Inspection scanned all **169** non-ignored/visible repository workspace files (excluding `.git/`, `.venv/`, `node_modules/`, `__pycache__/`, `.pytest_cache/`, `dist/`, `.vite/`) via SHA-256 hashing and semantic reference comparison.

### Category A — Approved Removal Completed in Task 03D.2

| Exact Path | Type | Current Purpose | Reason for Removal | Canonical Replacement | Ref / Import Check | Status | Unique Content Preserved? | Recoverability | Risk | Action Taken |
|---|---|---|---|---|---|---|---|---|---|---|
| `D:\Nextcare\NextCare_Option_B_Documentation\` (`5` files: `README.md`, `MASTER_IMPLEMENTATION_PLAN.md`, `BUSINESS_WORKFLOWS.md`, `MEMBER_B_LOCAL_SETUP.md`, `ADOPTION_AND_EXECUTION_PROMPTS.md`) | Untracked Folder (`5` `.md` files) | Temporary external Option B review package staged prior to Task 03D.1 reconciliation | Redundant / semantically superseded once all unique roadmap, workflow, Member B onboarding, and sprint prompt requirements were reconciled | [option_b_master_implementation_plan.md](../../prompts/sprint/option_b_master_implementation_plan.md), [option_b_sprint_prompts.md](../../prompts/sprint/option_b_sprint_prompts.md), [03_roles_and_workflows.md](../specifications/03_roles_and_workflows.md), [setup.md](../runbooks/setup.md), [traceability_matrix.md](../requirements/traceability_matrix.md) | **0** code imports, **0** CI/Docker refs, **0** active doc links | Was untracked (`??` in git status) | **Yes — 100%** consolidated during Task 03D.1–03D.2 | Removed post-owner authorization in Task 03D.2 | **Low** | **Removed** after safety checks passed |

### Category B — Documents Consolidated in Task 03D.1 *(Retain)*

| Exact Path | Type | Purpose & Consolidation Result | Recommended Action |
|---|---|---|---|
| `docs/archive/00_SHARED_REPO_PROTOCOL.md` | Tracked Markdown | Historical V1 protocol superseded by `ADR-001` & `06_git_workflow_and_collaboration.md`; already cleanly isolated under `docs/archive/` | **Retain** under `docs/archive/` for audit history (`ADR-001` & §28) |
| `docs/specifications/01..07`, `prompts/sprint/option_b_master_implementation_plan.md`, `accelerated_dec7_sprint_plan.md` | Tracked Markdown | Updated in place without creating parallel competing specifications (`accelerated_dec7_sprint_plan.md` kept distinct from full Option B plan) | **Retain all** |

### Category C — Protected Files & Directories *(NEVER Delete or Alter Unapproved)*

- **V4 Design Freeze (`ADR-001` & `Task 03E-R`):** `docs/design/nextcare_v4.html` (historical unchanged), `docs/design/nextcare_v4_revised.html` (revised baseline without `Pause motion` toggle/handler), `docs/design/NextCare_V4_traceability.md` (unchanged), `docs/design/README.md`
- **Authoritative Confidential Source (Relocated Outside Repo):** Moved from `D:\Nextcare\Nextcare-private-requirements\` to `D:\Nextcare-private-requirements\LAKSHMI KISHORE SUPER SPECIALITY HOSPITAL.docx` (`*.docx` also ignored in `.gitignore` line 52 — **keep external & never commit/push**).
- **Active Backend Code & Migrations:** `backend/manage.py`, `backend/config/*`, `backend/apps/{common,administration,audit,integration,iam}/*` (including all 5 migration modules), `backend/requirements.{txt,lock}`
- **Active Frontend Code & Planned Feature Anchors:** `frontend/package*.json`, `frontend/src/{app,components,lib,styles,features/iam,features/public}/*`, **and** `.gitkeep` folders (`frontend/src/features/{administration,billing,clinical,diagnostics,pharmacy,portal}/.gitkeep`, `frontend/src/mocks/.gitkeep`, `tests/{contracts,e2e,integration}/.gitkeep`) — these are planned module/test anchors (SHA-256 empty file duplicates intentionally placed for clean Git directory structure).
- **Local Env, Secrets, Tooling & Caches:** `.env`, `.env.example`, `secrets/demo_seed_password.txt` (gitignored), `.venv/`, `frontend/node_modules/`, PostgreSQL `nextcare_dev` / `test_nextcare_dev`, Docker `nextcare-redis`, `.git/`, CI `.github/workflows/ci.yml`, `docker-compose.yml`, `infra/`.

### Category D — Items Requiring Owner Approval Before Execution

1. Removal of untracked `NextCare_Option_B_Documentation/` (`5` files) after verifying Task 03D.1 consolidated docs satisfy review.
2. Fixing `docker-compose.yml` (`CSRF_TRUSTED_ORIGINS` `:8080`, `migrate` startup) and `backend.Dockerfile` (`requirements.lock`) on a clean fix branch.
3. Hospital stakeholder sign-off on missing BRD §§68–70 (`Client Requirements Confirmation`, `Change Management`, `Client Approval & Sign-Off`), `FR-MOR` Portal `19` vs `20`, `FR-INV` `P0` vs Portal `18` `P2`, dedicated Radiology staff role extension vs permission bundle, and `[POL]` / `[COND]` items listed in [traceability_matrix.md](../requirements/traceability_matrix.md) §6.
4. Any future installation of `@playwright/test`, `pip-audit`, ClamAV client, or conditional DICOM packages (`pydicom`, `Orthanc`, `OHIF Viewer`, `Cornerstone3D`).

### Category E — Optional Local Cache Cleanup *(Safe Developer-Side Only When Needed)*
- Local Python `.pytest_cache/`, `__pycache__/`, `.ruff_cache/`, and `frontend/dist/` are already Git-ignored and untouched; do **not** run broad cache sweeps or `git clean -fdx`.

### Category F — Proposed Final Clean Repository Directory Tree *(Post-Approved Removal of Category A)*

```text
D:\Nextcare/
├── .github/                  # CODEOWNERS, PR template, ci.yml (ubuntu-24.04)
├── backend/                  # Django 5.2 LTS monolith (config/ + apps/{common,administration,audit,integration,iam})
├── frontend/                 # React 19 + TS + Vite + Tailwind + shadcn/ui (V4 baseline)
├── contracts/
│   ├── events/               # billing.charge_requested.v1, realtime.envelope.v1, integration_register.md
│   └── openapi/              # nextcare-v1.yaml, sprint1_reception_contracts.md, api_coverage_matrix.md
├── docs/
│   ├── adr/                  # ADR-001..003
│   ├── archive/              # 00_SHARED_REPO_PROTOCOL.md (historical)
│   ├── design/               # nextcare_v4.html (historical frozen), nextcare_v4_revised.html (revised baseline), NextCare_V4_traceability.md
│   ├── requirements/         # README.md (custody), traceability_matrix.md (44-mod ownership/effort/deps + approvals)
│   ├── runbooks/             # setup.md (incl. Member B onboarding), verification.md, scaffolding_plan.md, dependency_and_cleanup_inventory.md
│   ├── specifications/       # 01..07 technical specs
│   └── module_register.csv   # Canonical 44-module CSV register
├── infra/                    # Dockerfiles & Nginx reverse proxy
├── prompts/
│   ├── member_a/             # backend_and_integration.md
│   ├── member_b/             # frontend_and_design.md
│   ├── shared/               # session_start.md, contract_handoff.md, pr_review.md
│   └── sprint/               # option_b_master_implementation_plan.md, option_b_sprint_prompts.md, accelerated_dec7_sprint_plan.md, sprint1_*.md
├── scripts/                  # validate_repo.py, check_env.ps1
├── tests/                    # contracts/, integration/, e2e/ (.gitkeep anchors for Sprints 1–12)
├── .env.example              # Safe template only (.env & secrets/ git-ignored)
├── docker-compose.yml
├── AGENTS.md
├── MEMBER_A.md
├── MEMBER_B.md
└── README.md
```
