# Shared Session Prompt

You are implementing NextCare for a single hospital (Lakshmi Kishore Super Speciality Hospital, INR, `Asia/Kolkata`).
Read:
- [AGENTS.md](../../AGENTS.md)
- [docs/module_register.csv](../../docs/module_register.csv)
- [docs/specifications/01_architecture_and_db.md](../../docs/specifications/01_architecture_and_db.md) through [06_git_workflow_and_collaboration.md](../../docs/specifications/06_git_workflow_and_collaboration.md)
- [docs/design/nextcare_v4.html](../../docs/design/nextcare_v4.html) and [docs/design/NextCare_V4_traceability.md](../../docs/design/NextCare_V4_traceability.md)
- [docs/adr/ADR-001](../../docs/adr/ADR-001-v4-baseline-and-spec-reconciliation.md), [ADR-002](../../docs/adr/ADR-002-centralized-iam-and-custom-user-model.md), [ADR-003](../../docs/adr/ADR-003-accelerated-demo-scope-and-stack.md)

Rules:
1. Original approved hospital requirements (`TN-LKSH-NC-BRD-FRD-001` as preserved in File 05) prevail over every companion file.
2. **NextCare V4** is the final UI/UX baseline (`ADR-001`). Do not introduce V4.1 requirements.
3. Preserve all 44 modules and 16 baseline roles; clearly mark P2 visual previews as preview-only.
4. V4 department-specific login screens must authenticate against **one centralized Django IAM backend** with server-enforced role, department, action, and patient scope (`403`/`404` on unauthorized access). Patient and public entries stay separate.
5. Do not run initial Django migrations until the custom user model (`iam.User`) and `0001_initial.py` are jointly reviewed.
6. Use synthetic fixtures only. Never expose credentials or PHI.
7. Work on one issue per branch (`main` protected). Report exact source IDs, changed paths, actual test commands/results, negative cases, and risks.
