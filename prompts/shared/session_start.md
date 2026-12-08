# Shared Session Prompt (`Task 03E-R`)

You are implementing NextCare for a single hospital (Lakshmi Kishore Super Speciality Hospital, INR, `Asia/Kolkata`).
Read:
- [AGENTS.md](../../AGENTS.md)
- [docs/module_register.csv](../../docs/module_register.csv)
- [docs/specifications/01_architecture_and_db.md](../../docs/specifications/01_architecture_and_db.md) through [07_diagnostic_imaging_and_radiology.md](../../docs/specifications/07_diagnostic_imaging_and_radiology.md)
- [docs/design/nextcare_v4.html](../../docs/design/nextcare_v4.html) (historical), [docs/design/nextcare_v4_revised.html](../../docs/design/nextcare_v4_revised.html) (revised baseline), and [docs/design/NextCare_V4_traceability.md](../../docs/design/NextCare_V4_traceability.md)
- [docs/adr/ADR-001](../../docs/adr/ADR-001-v4-baseline-and-spec-reconciliation.md), [ADR-002](../../docs/adr/ADR-002-centralized-iam-and-custom-user-model.md), [ADR-003](../../docs/adr/ADR-003-accelerated-demo-scope-and-stack.md)
- [contracts/events/integration_register.md](../../contracts/events/integration_register.md)

Rules:
1. Original approved hospital requirements (`TN-LKSH-NC-BRD-FRD-001` as preserved in File 05) prevail over every companion file.
2. **NextCare V4** is the final UI/UX baseline (`ADR-001`, revised in `nextcare_v4_revised.html` to remove only `Pause motion`). Do not introduce V4.1 or V5 redesigns.
3. Preserve all 44 modules (`22` Developer A / `22` Developer B) and 16 baseline roles; clearly mark P2 visual previews as preview-only.
4. V4 department-specific login screens must authenticate against **one centralized Django IAM backend** with server-enforced role, department, action, and patient scope (`403`/`404` on unauthorized access). Patient and public entries stay separate.
5. Do not run initial Django migrations until custom user model integrity (`iam.User`) is preserved; Developer A reviews all Django migrations across both domain streams.
6. Use synthetic fixtures only. Never expose credentials or PHI.
7. Follow **Domain-Based Full-Stack Development with Contract-First Parallel Implementation and CI** (`AGENTS.md`): integrate domain feature branches (`feat/a-*`, `feat/b-*`) via ancestry-preserving PRs (`--no-ff`) into `integration/sprint-NN`; **BOTH `Session C-A` (`D:\Nextcare-integration`) AND `Session C-B` (`C:\Users\ABHIRAM T SHETTY\Documents\Nextcare-integration`)** verify Candidate SHAs (author = integrated regression only; non-author = independent reciprocal `G6`; zero `N/A` fields per [post_merge_sprint_audit.md](post_merge_sprint_audit.md)) alongside `3/3` CI checks and mandatory Project Owner `G7` acceptance before `main` (`NC-DEC7-OWNER-GOVERNANCE-REVISION-002`: GitHub `required approvals = 0` permanently; independent peer review recommended for high-risk clinical, security, financial, and migration diffs without altering Developer B access or ownership). Report exact source IDs, changed paths, actual test outputs, negative cases, and risks.
