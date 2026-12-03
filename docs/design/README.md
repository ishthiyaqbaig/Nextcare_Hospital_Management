# NextCare V4 Design Assets

- **Selected Design Baseline:** NextCare V4 (`ADR-001`)
- **Authoritative Visual Prototype:** [nextcare_v4.html](nextcare_v4.html) (preserved unchanged from original baseline)
- **Design Traceability Document:** [NextCare_V4_traceability.md](NextCare_V4_traceability.md)

## Rules for Implementation

1. Do **not** overwrite `nextcare_v4.html`.
2. Preserve V4 visual identity: `#F8FAFC` background, `#087F80` primary, `#102D43` secondary, semantic status tokens (`#16A34A` success, `#F59E0B` warning, `#DC2626` error), Inter typography, 24 portal cards, department-specific login screens, theme/motion toggles, and print layouts.
3. All authentication, role/department/patient authorization, audit logging, and clinical/financial transitions are enforced by the Django backend (`ADR-002`), never by the prototype's in-memory JS demo arrays.
4. V4.1 is **not** an active requirement and must not be substituted or requested.
