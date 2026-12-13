# FR-SYS encrypted backup and isolated restore

The FR-SYS backup service stores encrypted PostgreSQL custom-format dumps and configured document objects in a configured Django storage alias. Backup artifacts use OpenSSL AES-256-CBC with PBKDF2 and a separate HMAC-SHA256 integrity tag. Checksums and execution evidence are retained in `SystemBackupRun`; audit events are append-only.

## Required runtime configuration

Backups fail closed unless all settings are supplied through protected deployment configuration:

- `NEXTCARE_FR_SYS_BACKUP_STORAGE_ALIAS`: a configured Django `STORAGES` alias for encrypted artifacts.
- `NEXTCARE_FR_SYS_BACKUP_ENCRYPTION_KEY`: injected secret, at least 32 UTF-8 bytes. Never put it in the database, source control, task arguments, API responses, or logs.
- `NEXTCARE_FR_SYS_DOCUMENT_BACKUP_SOURCES`: JSON list of configured source names, storage aliases, and optional object prefixes. Each source storage must support listing and reading objects.
- `NEXTCARE_FR_SYS_OPENSSL_BINARY`, `NEXTCARE_FR_SYS_PG_DUMP_BINARY`, `NEXTCARE_FR_SYS_PG_RESTORE_BINARY`, and `NEXTCARE_FR_SYS_PSQL_BINARY`: executable paths/names available to the worker.
- PostgreSQL connection settings for Django's `default` database, supplied by the deployment.

Restore additionally requires `NEXTCARE_FR_SYS_RESTORE_TARGETS`, a JSON allowlist. Each target must set `isolated: true`, use an `environment` of `isolated`, `sandbox`, `test`, or `ci`, and provide a target database, host, port, user, `password_env`, isolated document storage alias, and relative document prefix. The password itself must be injected through the named environment variable; a `password` value in target configuration is rejected. Targets matching the configured application database are rejected. Production or unclassified targets are not accepted. Document restore storage must be distinct from backup and source document aliases.

## Operations

- `POST /api/v1/audit/backups/` queues a manual backup. An `Idempotency-Key` is required.
- `GET /api/v1/audit/backups/` reads execution history.
- `POST /api/v1/audit/backups/{id}/verify/` queues checksum, HMAC, decryption, document-manifest and PostgreSQL archive validation.
- `GET` and `PUT /api/v1/audit/backups/schedule/` read or configure the optional schedule. Scheduling is disabled until an authorized operator enables it. Retention can be recorded, but automatic deletion is not implemented.
- `POST /api/v1/audit/restores/` requests a restore of a verified backup to an allowlisted isolated target. A different authorized user must approve or reject it.
- Approval runs PostgreSQL restore only against the configured isolated database and restores documents only into the isolated storage prefix. It records a post-restore schema check and immutable audit evidence.

Permissions are registered centrally under `FR-SYS:backup` and `FR-SYS:restore`. No privileged backup/restore role grants are seeded; IAM governance must assign them. The scheduler poll interval is operational task polling only; this implementation sets no backup retention default, deletion policy, RPO, or RTO.
