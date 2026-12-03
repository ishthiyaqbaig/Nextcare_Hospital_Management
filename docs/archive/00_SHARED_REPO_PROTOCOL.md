> **ARCHIVED / SUPERSEDED:** This earlier V1 protocol (`Person A/B`, `develop` branch, `DESIGN_SYSTEM.md`, `IMPLEMENTATION.md`) is archived for historical reference only. Use [AGENTS.md](../../AGENTS.md), [06_git_workflow_and_collaboration.md](../specifications/06_git_workflow_and_collaboration.md), and [ADR-001](../adr/ADR-001-v4-baseline-and-spec-reconciliation.md) as the active repository authority.

# NextCare shared repository protocol

**Read this before creating branches or changing shared files.**  
**Team:** Person A — Backend Lead; Person B — Frontend Developer (beginner, mentored).

## 1. Repository principles

- One shared GitHub repository.
- `main` is the stable branch. No direct commits or pushes to `main`.
- Use feature branches and pull requests for all changes.
- Keep the project a modular monolith unless a documented architecture decision approves a change.
- Follow `DESIGN_SYSTEM.md` and `IMPLEMENTATION.md`.
- The requirements document is the baseline for scope; unresolved workflow details must be recorded, not guessed.
- Never commit patient data, credentials, `.env` files, database dumps or private keys.

## 2. Ownership boundaries

| Area | Owner | Collaboration rule |
|---|---|---|
| `backend/` | Person A | Person B may report API needs but does not change backend files without coordination |
| `frontend/` | Person B | Person A may review integration/security concerns but does not overwrite frontend work |
| `docs/api/` | Person A proposes; both approve | Frontend contract feedback required before contract is treated as stable |
| `docs/ui/` and UI tokens | Person B proposes; both approve | Backend reviews only where API behavior affects UI |
| `docs/architecture/`, `IMPLEMENTATION.md` | Shared | Changes require discussion and a PR |
| Root config, CI, `.gitignore`, dependency lock files | Shared | Announce proposed changes before editing; avoid simultaneous edits |
| `docs/testing/` | Shared | Each owner documents tests for their code; both maintain end-to-end evidence |

Person A owns backend architecture, database schema, API contracts, server-side validation, business logic, authorization and backend tests. Person B owns React application structure, reusable UI components, pages, forms, API client integration, responsive behavior and frontend tests.

Person B is a beginner: tasks should be small, reviewable and paired with an example or acceptance checklist. Person A should not block frontend progress by postponing all API definitions; publish small, stable contracts early.

## 3. Suggested repository structure

Adapt this structure to the existing repository after inspecting it. Do not delete or reorganize existing code merely to match this proposal.

```text
NextCare/
├── backend/
│   ├── config/
│   ├── core/
│   ├── patients/
│   ├── appointments/
│   ├── encounters/
│   ├── diagnostics/
│   ├── pharmacy/
│   ├── billing/
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── types/
│   │   └── styles/
│   ├── package.json
│   └── .env.example
├── docs/
│   ├── api/
│   ├── architecture/
│   ├── database/
│   ├── decisions/
│   ├── testing/
│   └── user-workflows/
├── DESIGN_SYSTEM.md
├── IMPLEMENTATION.md
├── 00_SHARED_REPO_PROTOCOL.md
├── PersonA_Implementation_Plan.md
├── PersonB_Implementation_Plan.md
├── .gitignore
└── README.md
```

## 4. Branch naming

Create branches from the latest `develop` branch if the repository uses one. If it does not, use `main` as the integration base until the team explicitly creates `develop`.

Format:

```text
feature/person-a-phase-01-core-auth
feature/person-b-phase-01-app-shell
fix/person-a-patient-duplicate-validation
docs/shared-api-contracts
```

Use lowercase kebab-case. One branch should represent one coherent task or phase.

## 5. Exact work cycle

1. Check working tree: `git status`.
2. Sync the integration branch:
   ```bash
   git checkout develop
   git pull origin develop
   ```
   If no `develop` branch exists, sync `main` instead.
3. Create a feature branch:
   ```bash
   git checkout -b feature/person-a-phase-02-patient-api
   ```
4. Implement only the task described in the phase plan.
5. Run relevant tests and formatting/lint checks.
6. Inspect changed files:
   ```bash
   git diff --check
   git status
   git diff
   ```
7. If tests fail, stop and fix the implementation. Do not hide a failure by weakening or deleting a valid test.
8. Commit only your own intended files:
   ```bash
   git add <specific-files>
   git commit -m "feat(patients): add patient registration API"
   ```
9. Push the branch and open a PR into the agreed integration branch:
   ```bash
   git push -u origin feature/person-a-phase-02-patient-api
   ```
10. PR description must include purpose, scope, screenshots or API examples where relevant, tests actually run, known limitations and migration/configuration notes.
11. Request review from the other person for shared contracts, security-sensitive changes and cross-module changes.
12. Merge only after review and green checks. Prefer squash merge for a focused feature.
13. Pull the updated integration branch before beginning the next phase.

## 6. Pull request checklist

- [ ] PR is small and focused.
- [ ] No unrelated formatting or file moves.
- [ ] Tests were run and actual results are reported.
- [ ] No secrets, credentials, real patient data or database dumps.
- [ ] API/schema changes are documented.
- [ ] Frontend handles loading, empty, success and error states.
- [ ] Backend enforces validation and permissions.
- [ ] Audit requirements have been considered.
- [ ] Screenshots or sample requests are synthetic/de-identified.
- [ ] README/setup instructions remain correct.

## 7. API contract protocol

Person A publishes endpoint contracts before Person B integrates a feature. A contract must specify:

- HTTP method and versioned path.
- Authentication and required permission.
- Request fields, types, required/optional status and validation.
- Success response shape.
- Error response shape and relevant HTTP status codes.
- Pagination, filtering and search behavior.
- Whether the action is idempotent or may create a duplicate.
- Audit and transaction behavior where relevant.

Use OpenAPI/Swagger as the machine-readable contract where practical. Do not make the frontend infer field names or backend state transitions.

## 8. Shared-file changes

Before changing shared files such as root dependency configuration, environment templates, CI workflows, URL routing, API conventions or shared types:

1. Explain the reason in the PR or team discussion.
2. Identify the other person's impact.
3. Agree on the change and owner.
4. Make the smallest safe change.
5. Run tests for both affected applications.

Never resolve a conflict by blindly choosing “ours” or “theirs” for a shared configuration file. Read the conflict and preserve both valid changes.

## 9. Error-rectification rule

If a test fails, a migration conflicts, an API contract breaks, a merge conflict appears or implementation differs from acceptance criteria:

- Stop work on dependent tasks.
- Preserve the failing output and reproduction steps.
- Fix the implementation or correct a demonstrably invalid test with explanation.
- Re-run the relevant tests.
- Re-run integration tests after merge/conflict resolution.
- Proceed only when the agreed acceptance criteria are met.

Do not push a known-broken phase merely to keep the schedule moving.

## 10. Environment and data safety

- Commit `.env.example`; ignore `.env`.
- Keep local virtual environments and `node_modules/` out of Git.
- Use synthetic patient records only.
- Do not include screenshots with real patient details in PRs.
- Do not place secrets in source code, logs, test fixtures or issue descriptions.
- Use separate development, testing/UAT and production configurations.
- Database migrations must be reviewed and tested against a disposable development database before merge.

## 11. Communication and handoff

At the end of each work session, each person posts:

1. What was completed.
2. Branch and PR link.
3. Tests run and actual outcome.
4. Files or contracts changed.
5. Blockers and decisions needed.
6. Next task.

Person A should provide Person B with a short API example and expected response for each frontend feature. Person B should provide Person A with required screen states, form fields and validation feedback before API contracts are finalized.

## 12. Definition of done

A task is done only when its implementation, tests, documentation, review and integration are complete. “Code written” or “page renders” alone is not done.
