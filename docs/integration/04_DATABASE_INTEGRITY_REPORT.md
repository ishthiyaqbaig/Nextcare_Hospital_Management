# Database integrity report

## Database and persistence architecture

The configured persistence layer is PostgreSQL via Django ORM. Domain applications use repository migrations; canonical audit, session, outbox/event, idempotency and workflow models support cross-module state.

## Current isolated database evidence

- Verification used the existing Compose project `nextcare-codex-integration` and its PostgreSQL service. Its database is named `nextcare_dev`, but it is a Compose-isolated database, not the developer database reached from `D:\Nextcare\.env`.
- Before this run, the isolated `nextcare_dev` contained zero application tables. Repository migrations applied successfully there. No migration, seed, password reset or permission restoration was run against the shared/local `D:\Nextcare` database.
- `python manage.py check --database default`: passed, no issues.
- `python manage.py makemigrations --check --dry-run`: passed, no model migration drift.
- `seed_demo --skip-public-website` completed on the isolated DB. Read-only checks found all 16 baseline role codes assigned and zero `WebsitePage` / `WebsiteSettings` rows. Seed reruns do not delete role-permission bindings; the idempotency test preserves a pre-existing R-05 binding. Existing user passwords are not reset by the seeder.
- Browser verification persisted the synthetic Director's successful `last_login_at` and `auth.login` audit record. An isolated Administrator browser context read the timestamp and audit event; refresh kept the same timestamp; a failed-password attempt did not replace it.

## Historical R-05 permission risk

An older seeder version contained a deletion filter for department-scoped R-05 grants on FR-PAT, FR-APT, FR-QUE and FR-ADM. The initial row state and audit history for the original shared `D:\Nextcare` database are not available in this isolated project, so the exact historically affected bindings cannot be established. No guessed permission was restored. The current seeder does not delete permissions; an owner with access to the original database's authoritative audit/history must decide whether any recovery is justified.

## Regression limits

The previous full backend test result was 421/427, and the six initial failures passed focused reruns. The full suite and current focused ICU / clinical-handoff reruns were not executed in this increment: the existing isolated PostgreSQL contains no reusable pytest database, and creating one conflicts with the active no-additional-databases instruction. Destructive backend tests were not run on the migrated isolated `nextcare_dev` or the shared development database.

Foreign-key, financial, stock and complete cross-dashboard reconciliation remain unverified. Website schema tables are empty in the isolated database; no public content was seeded or modified.
