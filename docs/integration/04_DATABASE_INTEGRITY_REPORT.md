# Database integrity report

## Database and persistence architecture

The configured persistence layer is PostgreSQL via Django ORM. Domain applications contain their own models and migrations; the repository also has append-only `AuditEvent`, session, outbox/event, idempotency and workflow models. Isolated Compose mode uses PostgreSQL service `db` and a project-scoped volume.

## Verification performed

- The existing developer database configured by `D:\Nextcare\.env` is `nextcare_dev` on `127.0.0.1:5432`. No backup, dump, extra database, environment, or container was created for the database work.
- `python manage.py check --database default`: **passed**, no issues.
- `python manage.py makemigrations --check --dry-run`: **passed**, no changes detected.
- All pending migrations were reviewed before application and applied successfully. The only `DeleteModel` in the pending plan was `attendance.LeaveRequest`, created and removed within an unapplied migration chain; its table did not exist before migration. Other planned schema changes create tables, add fields/indexes/constraints, or widen/change choices without deleting existing rows.
- `seed_demo --skip-public-website` completed twice with identical reported counts (16 roles, 24 workspaces, 13 departments, 12 users, 35 grants, 1 doctor profile and 6 schedules). User/workspace/role-permission counts were stable on rerun. `WebsitePage` and `WebsiteSettings` each remained at 0 rows.
- The seeder originally contained a legacy `RolePermission.delete()` cleanup for R-05 department-scoped front-office grants. This was identified after the first run against `nextcare_dev`; no pre-run row count was captured, so whether any existing bindings were removed cannot be established. No backup or dump was made. The command now supports `--preserve-existing-permissions`, and a focused test verifies that this option retains an existing binding; this does not reconstruct any possibly removed binding.
- Focused cross-module tests passed for ICU admission/bed occupancy and IPD discharge-to-housekeeping cleaning handoff. These validate backend persistence/event boundaries in the isolated test database, not browser-level synchronization.

## Integrity boundaries

Source inspection shows domain-level tests for transactions, rollback, concurrency and idempotency across modules. The full isolated backend suite produced 421 passes and 6 initial failures; every failure passed its focused rerun after correcting the test image and settings. This is not a substitute for a module-by-module independent database audit. Financial reconciliation, stock reconciliation, foreign-key inspection and full browser-to-dependent-dashboard synchronization remain NOT VERIFIED.

## Migration and production safety

The applied migrations added the pending module schemas to the existing `nextcare_dev` database. Website schema tables are empty; the public website source and stored content were not seeded or modified. Demo seeding remains limited by the existing command to `DEBUG=True`; the local `.env` password is not included in Git or output.
