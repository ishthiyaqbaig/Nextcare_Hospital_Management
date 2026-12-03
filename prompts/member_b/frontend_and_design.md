# Member B — Frontend & Design Task Prompt

Implement `[module ID / portal / screen]` on branch `[branch]` using the **NextCare V4** baseline (`docs/design/nextcare_v4.html` and `docs/design/NextCare_V4_traceability.md`).
1. Read `AGENTS.md`, `MEMBER_B.md`, `docs/specifications/04`–`07`, `ADR-001..003`, `docs/runbooks/setup.md` (Frontend-First Onboarding), `prompts/sprint/option_b_master_implementation_plan.md`, and `prompts/sprint/accelerated_dec7_sprint_plan.md`.
2. Preserve V4 visual identity (`#F8FAFC` background, `#087F80` primary, `#102D43` secondary, semantic colors `#16A34A`/`#F59E0B`/`#DC2626`, Inter font, 24 portal gateway, department-specific login screens, theme/motion toggles, accessible focus rings).
3. Never hardcode prototype passwords (`Demo123!`) or client-side authorization as real security. All logins must submit `workspace_slug` to centralized `POST /api/v1/auth/login/` using `credentials: 'include'` + CSRF.
4. Reuse existing implemented components (`AppShell`, `Sidebar`, `Topbar`, `PortalCard`, `DataTable`, `PatientIdentityBanner`, `CurrencyDisplay`, `FormField`, `SearchInput`, `LoadingState`, `EmptyState`, `ErrorState`, `ConfirmDialog`, `StatusBadge`, `PortalGateway`, `PortalLogin`, `WorkspaceView`). Do not duplicate primitives across features.
5. Handle loading, empty, validation error, `403` access denied, and conflict (`409`) states explicitly.
6. Label any P2 screen clearly as `"Visual preview only — not implemented for transaction processing"`.
7. Add Vitest component/state tests and verify responsive + reduced-motion + keyboard navigation behavior.
8. For any backend task (after priority frontend work), follow Member A's model/service/migration pattern and request A's review before merging.
