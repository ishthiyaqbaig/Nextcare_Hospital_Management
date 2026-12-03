# NextCare Hospital Management & ERP

Private single-hospital ERP for Lakshmi Kishore Super Speciality Hospital (`INR`, `Asia/Kolkata`). **NextCare V4** ([nextcare_v4.html](docs/design/nextcare_v4.html)) is the final selected UI/UX baseline (`ADR-001`); 44 functional modules, 16 baseline roles, and 24 portal experiences.

> **Current Phase:** Task 02 Foundation Complete — PostgreSQL schema migrated, centralized Django IAM/RBAC (`iam.User`) & `seed_demo` verified, Channels ASGI & Linux Celery worker verified, and V4 24-portal gateway + department-specific logins implemented in React. Prepared for Sprint 1 (`FR-PAT`, `FR-APT`, `FR-QUE`). **Demo milestone only — never use for patient care or production.**

## Entry Points
- Governance & Rules: [AGENTS.md](AGENTS.md)
- Team Briefs: [Member A](MEMBER_A.md) | [Member B](MEMBER_B.md)
- Architecture Decisions: [ADR-001 (V4 Baseline)](docs/adr/ADR-001-v4-baseline-and-spec-reconciliation.md) | [ADR-002 (Centralized IAM)](docs/adr/ADR-002-centralized-iam-and-custom-user-model.md) | [ADR-003 (Demo Scope & Stack)](docs/adr/ADR-003-accelerated-demo-scope-and-stack.md)
- Canonical Module Register & Traceability: [docs/module_register.csv](docs/module_register.csv) | [Requirements Traceability & Dependency Matrix](docs/requirements/traceability_matrix.md) | [API Coverage Matrix](contracts/openapi/api_coverage_matrix.md)
- Design Baseline: [docs/design/README.md](docs/design/README.md) | [docs/design/NextCare_V4_traceability.md](docs/design/NextCare_V4_traceability.md)
- Specifications: [docs/specifications/01_architecture_and_db.md](docs/specifications/01_architecture_and_db.md) through [07_diagnostic_imaging_and_radiology.md](docs/specifications/07_diagnostic_imaging_and_radiology.md)
- Runbooks: [Windows Clean-Clone & Member B Setup](docs/runbooks/setup.md) | [Sprint Audit Protocol](docs/runbooks/sprint_audit_protocol.md) | [Verification Log](docs/runbooks/verification.md) | [Scaffolding Plan](docs/runbooks/scaffolding_plan.md) | [Dependency & Cleanup Inventory](docs/runbooks/dependency_and_cleanup_inventory.md)
- Sprint Contracts & Plans: [Sprint 1 Reception/Doctor Contracts](contracts/openapi/sprint1_reception_contracts.md) | [Accelerated Dec 7–8 Sprint Plan](prompts/sprint/accelerated_dec7_sprint_plan.md) | [Option B Master Implementation Plan](prompts/sprint/option_b_master_implementation_plan.md) | [Option B Sprint Prompts](prompts/sprint/option_b_sprint_prompts.md)

## Locked Technology Stack
- **Backend:** Python 3.11.9, Django 5.2 LTS, Django REST Framework, Django Channels, Celery (Linux container / WSL on Windows)
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts, Lucide Icons
- **Data & Cache:** PostgreSQL 18.1 (`nextcare_dev`), Redis (`nextcare-redis`)
- **Reporting & Infra:** ReportLab, openpyxl, Docker Compose, Nginx, Gunicorn (Linux/Docker) + Uvicorn ASGI

Original `TN-LKSH-NC-BRD-FRD-001` controls all hospital requirements ([docs/requirements/README.md](docs/requirements/README.md)). Confirm hospital permission before staging or pushing source-derived confidential documents.
