# NextCare V4 Design Assets

- **Selected Design Baseline:** NextCare V4 (`ADR-001`, proposed V5 consolidation rejected in Task 03E-R)
- **Historical Visual Prototype (Unchanged):** [nextcare_v4.html](nextcare_v4.html) (`SHA-256 DFAF8A21...`, retained for historical comparison)
- **Revised V4 Prototype (Active Visual Reference):** [nextcare_v4_revised.html](nextcare_v4_revised.html) — removes only the `Pause motion` button and toggle JS/CSS handler while preserving `@media (prefers-reduced-motion: reduce)` and all 24 portal structures.
- **Design Traceability Document:** [NextCare_V4_traceability.md](NextCare_V4_traceability.md)

## Rules for Implementation

1. Do **not** overwrite `nextcare_v4.html` or `NextCare_V4_traceability.md`.
2. Preserve V4 visual identity: `#F8FAFC` background, `#087F80` primary, `#102D43` secondary, semantic status tokens (`#16A34A` success, `#F59E0B` warning, `#DC2626` error), Inter typography, 24 portal cards, department-specific login screens, light/dark theme toggle, OS `prefers-reduced-motion` accessibility, and print layouts.
3. All authentication, role/department/patient authorization, audit logging, and clinical/financial transitions are enforced by the Django backend (`ADR-002`), never by the prototype's in-memory JS demo arrays.
4. V4.1 and V5 are **not** active requirements and must not be substituted or requested.
