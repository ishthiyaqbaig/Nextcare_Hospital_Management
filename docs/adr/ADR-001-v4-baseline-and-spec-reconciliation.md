# ADR-001: Final Selection of NextCare V4 Baseline and Specification Reconciliation

- **Status:** Accepted (Project Owner Decision — Task 01A)
- **Date:** 2026-12-03
- **Deciders:** Project Owner, Member A (Backend & Integration Lead), Member B (Frontend & Design Lead)

## Context

Repository inspection (Task 00) identified version drift and cross-document conflicts across the initial files:
1. Visual artifacts in the repository were **V4** (`nextcare_v4.html` and `NextCare_V4_traceability.md`), while companion files (`05_team_implementation_and_prompts.md`, `06_git_workflow_and_collaboration.md`, `README.md`, `AGENTS.md`, `MEMBER_B.md`) referenced **V4.1** (`nextcare_v4_1.html`, unified staff login) and `01`–`04` contained `V2` / `V3.2` banners.
2. `04_ui_ux_design_system.md` used provisional label `FR-PORTAL` for §44 Patient Portal, whereas `05` and `06` specified `FR-POR`.
3. `00_SHARED_REPO_PROTOCOL.md` conflicted with `06_git_workflow_and_collaboration.md` and `AGENTS.md` (branch strategy, naming, backend/frontend folder layout).
4. `README.md` and `setup.md` specified Python 3.12 / Node 22 / PostgreSQL 16, whereas the verified local environment runs Python 3.11.9 / Node 24.12.0 / PostgreSQL 18.1.

## Decision

1. **NextCare V4 is the final selected UI/UX baseline.**
   - `docs/design/nextcare_v4.html` (preserved byte-for-byte unchanged) is the authoritative visual prototype.
   - `docs/design/NextCare_V4_traceability.md` is the companion design traceability document.
   - **V4.1 is removed as an active implementation requirement.** We will not require, download, generate, or substitute V4.1.
2. **V4 UX & Portal Structure Preserved:**
   - Preserve all 24 portal experiences (22 staff portals + Patient Portal + Public Website), V4 tokens (`#F8FAFC`, `#087F80`, `#102D43`, `#16A34A`, `#F59E0B`, `#DC2626`, Inter), portal gateway, department-specific login interfaces, navigation, dashboards, typography, layouts, motion/theme toggles, and Telugu/English demonstration patterns.
3. **Canonical Identifiers and Governance:**
   - Lock **`FR-POR`** as the canonical module ID for FRD §44 (Patient Portal).
   - Archive `00_SHARED_REPO_PROTOCOL.md` under `docs/archive/`. Use `AGENTS.md` and `docs/specifications/06_git_workflow_and_collaboration.md` as active Git collaboration authority (protected `main` branch, short-lived feature branches, PR review).
   - Reconcile frontend directory conventions from File 04 §18 + File 06 §2 (`frontend/src/{app,styles,components/ui,components/shared,lib/api,lib/realtime,features/...}`) and backend modular monolith layout from File 01 §3.1 (`backend/config/`, `backend/apps/...`).
4. **Historical Record Preservation:**
   - Original hospital requirements (`TN-LKSH-NC-BRD-FRD-001` as preserved in File 05 §§1–67 / §§9–52) and historical V2/V4.1 planning notes remain preserved for auditability, with active baseline notes pointing to this ADR.

## Consequences

- Frontend screens follow `nextcare_v4.html` directly, eliminating blocked waiting for missing V4.1 artifacts.
- Backend authentication must validate department-specific portal login requests against centralized IAM grants (see ADR-002).
