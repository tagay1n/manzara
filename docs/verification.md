# Verification

[Root rules](../AGENTS.md) require explicit owner requests to create, modify, or run tests. Implementation, refactoring, documentation, and commits do not authorize test work. No test suite is retained; pytest is not a runtime dependency.

## Default inspection

Review changed contracts, code, dependencies, and configuration; use `git diff --check`. For documentation, inspect local links and owner paths. Do not start the backend or apply migrations to validate docs. Static checks do not establish terminal behavior, provider connectivity, catalog mutations, recovery, or operational readiness.

## Coverage available on request

- **Startup** — Migration waiting, lock cleanup, partial commits and recovery. See [recovery by revision](operations.md#recovery-by-revision) for database inspection.
- **CLI** — Idle launch, task selection, command recall, settings persistence, external edits, failed saves, cancellation, resizing and terminal restoration. Help, listing and completion must work without configuration or initialization.
- **Lifecycle** — Automatic launch, overrides, [exit codes](../README.md#setup-and-launch), safe stop, repeated interrupts, restart and interrupted-run recovery. Verify exclusive foreground ownership through final output drain.
- **Output and state** — Redaction, progress, provider waits, read failures, slow or broken output, scheduled flushing, independent JSON artifacts and [local reset behavior](operations.md#local-runtime-state).

These are coverage targets, not instructions to execute them. Authorized database tests require isolated PostgreSQL matching the catalog and explicit test-only configuration; never fall back to owner credentials/config. Provider/storage/converter smoke checks require an explicit request, configured services, and reviewed cohorts. Restore drills follow [recovery](postgres-backup-recovery.md).
