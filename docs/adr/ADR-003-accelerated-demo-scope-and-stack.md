# ADR-003: Accelerated December 7–8 Demo Scope, Locked Stack, and Module Prioritization

- **Status:** Accepted (Task 01A)
- **Date:** 2026-12-03
- **Target:** Integrated Demo on **2026-12-07** (**2026-12-08** contingency)

## Context

File 05 schedules 44+ engineering weeks across Phases 0–6 for all 44 FRD modules. The immediate milestone is a live integrated demonstration on December 7, 2026 by two developers (Member A: Backend/Integration Lead; Member B: Frontend/Design Lead) using the locked stack on Windows.

## Decision

1. **Preserve All 44 Modules, Prioritize via P0 / P1 / P2:**
   - All 44 modules (FRD §§9–52) and 16 baseline roles (`R-01`–`R-16`) remain registered in `docs/module_register.csv` and the long-term backlog.
   - **P0 (Essential Demo Workflow):**
     Portal Gateway → Authorized Staff Login (`FR-IAM`, `FR-ADM`, `FR-SYS` audit) → Patient Registration (`FR-PAT`) → Appointment (`FR-APT`) → Queue/Token (`FR-QUE`) → Doctor Consultation (`FR-OPD`, `FR-EMR` core) → Prescription (`FR-RX`) → Laboratory (`FR-LAB`) → Pharmacy (`FR-PHM`, `FR-INV` batch/expiry core) → Billing (`FR-BIL`) → Simulated Payment (`FR-PAY`).
   - **P1 (If Time Permits):**
     Read-only Patient Portal (`FR-POR` own released lab report & invoice/receipt), Public Hospital Website (`FR-WEB` landing + service summary), Management KPI summary (`FR-RPT` basic counts), Communication delivery log (`FR-COM` in-app notification log).
   - **P2 (Clearly Labeled Visual Previews & Future Backlog):**
     Remaining 29 modules (ER, IPD, Ward/Bed, Nursing, ICU, OT, Maternity, Radiology, Blood Bank, Insurance, Gov Schemes, Finance, HRMS, Attendance, Payroll, Procurement, Assets, Housekeeping, Dietary, CSSD, Ambulance, Mortuary, Telemedicine, Rural Access, MRD, Quality). Visual previews must explicitly state *"Preview only — not implemented for transaction processing"* and never claim clinical/production completeness.
2. **Locked Stack & Local Environment:**
   - Python **3.11.9**, Django **5.2 LTS**, DRF, Django Channels, Celery (run in Linux Docker container or WSL on Windows), PostgreSQL **18.1**, Redis **7**, React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts, Lucide Icons, ReportLab, openpyxl, Docker Compose, Nginx, Gunicorn + ASGI server (`uvicorn`/`daphne`).
   - Single hospital (`LKSH`), currency **INR**, timezone **`Asia/Kolkata`**, synthetic data only.
   - Reuse existing local PostgreSQL DB `nextcare_dev` (`127.0.0.1:5432`) and existing Redis container `nextcare-redis` (`127.0.0.1:6379`) in local/hybrid mode, while supporting isolated Docker Compose mode without port collisions.
3. **Temporary Accelerated Team Allocation:**
   - Member A delivers Django foundation, PostgreSQL models, IAM/RBAC, API/WS contracts, clinical + lab backend, AND core pharmacy/inventory/billing/payment backend services for the Dec 7 demo.
   - Member B delivers React foundation, V4 design system, department-specific logins, portal gateway, shared components, and Reception/Doctor/Lab/Pharmacy/Billing frontend screens + API integration + frontend tests. *(Historical supersession note: Task 03E temporarily locked horizontal backend/frontend ownership; **Task 03E-R permanently establishes Domain-Based Full-Stack Development**: Developer A owns ERP & Shared Backend [`22` modules] and Developer B owns Clinical HMS & Frontend Foundation [`22` modules], each full-stack within assigned domains using shared contracts.)*
   - Historical File 05/06 accountability tables remain preserved solely as historical records; active ownership lives in `AGENTS.md`, `MEMBER_A.md`, `MEMBER_B.md`, and `docs/module_register.csv`.
