# Implementation map

Search this file by task ID or concern, for example `rg -n -F 'maintenance.monocorpus_meta_evaluate' docs/architecture.md`. Open the matching entry point, nearest `AGENTS.md`, and relevant contract section. Flow internals live in `app/modules/<flow>/` and shared contracts in `app/`. [README](../README.md) owns the CLI task list and [operations](operations.md) owns runners and configuration. Retained code must be reachable from CLI, workflow runners, or separate Alembic bootstrap.

| Concern | Owner / guidance |
| --- | --- |
| YAML settings/provisioning | `app/runtime_config.py`, `app/settings.py`, `scripts/prepare_workflow_config.py`, `.github/config/`; [configuration](operations.md#runtime-configuration) |
| CLI composition/interaction | `app/__main__.py`, `app/cli/`; `task_registry.py` composes flow-owned typed registrations, unique short names, and supported options for CLI and scheduled stages; `app/cli/__init__.py` resolves `--task` names to stable IDs and supplies task listing/argcomplete before runtime initialization; `app/task_runtime/contracts.py` validates options before run creation |
| CLI picker/settings presentation | `app/cli/picker.py`, `app/cli/settings_form.py`, `app/cli/styles.py` (shared palette and terminal-only transcript emphasis); `app/cli/terminal.py` owns interaction/settings, `app/cli/lifecycle.py` owns foreground start/stop/finalization through output drain |
| CLI selection/command persistence | `app/cli/state.py` owns records in the existing local operational store; [local runtime state](operations.md#local-runtime-state) |
| CLI saved task defaults | `app/cli/settings.py` owns editable fields and input parsing. `app/task_settings.py` owns task-specific paths, fields and validation. `app/runtime_config.py` owns private-YAML snapshots and atomic writes. [Saved task defaults](operations.md#saved-task-defaults) |
| Task contracts, session/batch lifecycle | `app/task_runtime/contracts.py`, `session.py`, `batch.py`; [task rules](../app/task_runtime/AGENTS.md) |
| Execution, logs, artifacts, states | `app/tasks.py`, `app/task_runtime/logging.py`, `artifacts.py`, `reporting.py`, `app/runtime_states.py` |
| PostgreSQL facade/repositories/pools | `app/db.py`, `app/repositories/`, `app/postgres_engine.py`; core preflight and publisher session locking use the shared SQLAlchemy engine directly |
| Catalog commands/schema | `app/catalog/`; shared read-only column/revision checks and version-table identity: `app/catalog/preflight.py`; [catalog contract](catalog-model.md) |
| Metadata discovery, atomic saves, and admin validation | `app/catalog/metadata_processing.py`, `app/catalog/metadata_eligibility.py` (pending review guard), `app/catalog/metadata_save.py`, `app/catalog/metadata_save.sql`, `app/catalog/repository.py`. [Discovery](../app/modules/library/guidance/metadata.md#discovery-and-ownership), [persistence](../app/modules/library/guidance/metadata.md#persistence-and-protections), [retries](../app/modules/library/guidance/metadata.md#retry-state-and-output) |
| Shared Library metadata contracts | Core vocabulary: `app/catalog/metadata_vocabulary.py`; validation: `app/catalog/schema_org.py`; envelope types: `app/catalog/metadata_records.py`; pure row/classification projection shared by discovery, saves, and exports: `app/catalog/metadata_projection.py`; Library wire schemas/normalization: `app/modules/library/metadata_schema.py`, `metadata_normalization.py`, `metadata_urls.py` |
| `library.metadata_extract` | `app/modules/library/runtime/run_metadata_extract.py` delegates to `app/modules/library/runtime/run_metadata_processing.py`. Data owner `app/catalog/metadata_processing.py`. [Extraction evidence](../app/modules/library/guidance/metadata.md#extraction-evidence-and-validation) |
| `maintenance.monocorpus_meta_evaluate` | Library entry point `app/modules/library/runtime/run_meta_evaluate.py` delegates to `app/modules/library/runtime/run_metadata_processing.py`. Data owner `app/catalog/metadata_processing.py`. [Evaluation evidence](../app/modules/library/guidance/metadata.md#evaluation-evidence-and-validation) |
| `library.extract_non_pdf` | `app/modules/library/runtime/run_extract_non_pdf.py`, `app/catalog/non_pdf.py`, `app/modules/library/non_pdf_types.py` (recipes), `app/modules/library/non_pdf_converters.py` (LibreOffice), `app/modules/library/non_pdf_publication.py` (verified uploads). [Extraction and publication](../app/modules/library/guidance/documents.md#extraction-and-publication) |
| `library.collection_detect` | `app/modules/library/runtime/run_collection_detect.py`, `app/modules/library/collection_detection.py`, `app/catalog/collection_discovery.py`. [Collection proposals](../app/modules/library/guidance/collections.md#proposals-and-refresh) |
| `library.site_export` | `app/modules/library/runtime/run_site_export.py`, `app/modules/library/site_export_repository.py` (snapshot), `app/modules/library/site_export.py` (public records), `app/modules/library/site_export_bundle.py` (archive). [Eligibility and publication](../app/modules/library/guidance/site-export.md#eligibility-and-publication) |
| `library.suggest_publisher_merges` | `app/modules/library/runtime/run_suggest_publisher_merges.py`, `app/catalog/publisher_analysis.py`, `app/modules/library/publisher_merge_contract.py`, `app/modules/library/publisher_codex.py`. [Publisher proposals](../app/modules/library/guidance/publisher-merges.md#inventory-and-scope) |
| `library.normalize_personalities` | `app/modules/library/runtime/run_normalize_personalities.py`, `app/catalog/personality_candidates.py`, `app/catalog/personality_normalization.py`. [Checkpoints and review](personality-normalization.md#checkpoints-and-review) |
| One-message pooled catalog commands | `app/catalog/command_batch.py`; metadata and personality commands share connection cleanup and uncertain-commit handling |
| `library.generate_book_previews` | `app/modules/library/runtime/run_generate_book_previews.py`, `app/catalog/book_previews.py`, `app/catalog/previews.py`. [Preview contract](../app/modules/library/guidance/documents.md#sources-and-previews) |
| Local orchestration/flow state | `app/local_state.py`, `app/operational_state.py`; personality store composition: `app/repositories/personality_checkpoints.py` |
| Gemini quota/transport/pacing | `app/gemini_*.py`, `app/repositories/gemini*.py`; [contract](gemini-runtime.md) |
| Flow composition | `app/modules/library/tasks.py`, `app/modules/library/collection_tasks.py`, `app/modules/maintenance/tasks.py`. [Library rules](../app/modules/library/AGENTS.md), [Maintenance rules](../app/modules/maintenance/AGENTS.md) |
| `library.prepare_document_cleanup` | `app/modules/library/runtime/run_prepare_document_cleanup.py`, `app/modules/library/document_cleanup_service.py`, `app/modules/library/cleanup_cli.py` (review commands), `app/repositories/document_cleanup.py`. [Cleanup review contract](document-cleanup.md) |
| `maintenance.monocorpus_sync` | `app/modules/maintenance/runtime/sync_monocorpus.py`, `app/modules/maintenance/monocorpus_sync_repository.py`, `app/catalog/document_sync.py`, `app/catalog/document_sync_bulk.py`. [Yandex catalog sync](../app/modules/maintenance/guidance/storage.md#yandex-catalog-sync) |
| PostgreSQL locking | `app/postgres_session_lock.py` owns the shared advisory session lock lifecycle. `app/catalog/document_locks.py` owns the single-document operation/advisory/row lock sequence. Callers own transactions and batch locking. |
| Restricted sharing URLs | `app/document_sharing.py` owns encryption/decryption for core storage and Maintenance |
| `maintenance.sync_documents_s3` | `app/modules/maintenance/runtime/sync_documents_s3.py`, `app/catalog/document_transfer.py`, `app/document_operation_lock.py`, `scripts/run_backblaze_transfer.py`. [Backblaze transfer](../app/modules/maintenance/guidance/storage.md#backblaze-transfer) |
| Source integrity/eligibility | `app/document_storage.py`, `app/s3_transfer.py` (caller-owned S3 clients and sequential transfer policy), `app/s3_cleanup.py` (permanent version deletion; caller-owned domain guards/key selection), `app/document_sync_filter.py`, `app/document_cleanup_paths.py` |
| Schema/bootstrap and CLI startup upgrades | `app/migrations.py`, `alembic/env.py`, `alembic/versions/`, `alembic/sql/baseline_0062.sql`; [database tools](operations.md#database-tools) |
| Backups/Sheets | `.github/workflows/`, `scripts/backup_postgres_to_b2.py`, `app/modules/maintenance/dump_state.py`, `app/catalog/export.py`; [recovery](postgres-backup-recovery.md) |
| Daily composition | `scripts/run_daily_maintenance.py`; [scheduled operations](operations.md#scheduled-sync-and-cleanup) |

## Database ownership

Repositories share `app/postgres_engine.py`'s bounded engine per database/schema within a process; never create independent engines. One task worker processes items sequentially; I/O/lease support threads share the YAML `database_pool_size` bound. Standalone processes have separate budgets; local task/Gemini reads use SQLite.

| Operation | Minimum pool | Reserved connection |
| --- | --- | --- |
| Yandex Sync | 3 | Schema advisory lock plus document remote-operation lock |
| Backblaze transfer / previews | 2 | Document operation lock |
| Publisher clustering | 2 | Session advisory lock |

Per-document locks serialize conflicting storage/catalog changes while unrelated documents may proceed. Interactive CLI startup uses Alembic to apply pending PostgreSQL migrations before enabling tasks and initializing SQLite. Task preflights, daily maintenance, and transfer inspect the catalog read-only; scheduled runners do not migrate. `app/migrations.py` owns interactive upgrades; `app/local_state.py` owns SQLite initialization. Inspect deployment rather than inferring it from migration files. [Verification](verification.md) records readiness limits. Update this map when ownership moves.
