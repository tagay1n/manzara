# Operations

## Runtime configuration

Selected private YAML is the sole settings source: `config.yaml` or the explicit `MANZARA_CONFIG_PATH`, with no alternative-file search or environment value overrides. [config.example.yaml](../config.example.yaml) is masked structure only. Duplicate keys, masks, missing consumed fields, and invalid types fail with paths without printing values. Parsing refreshes after edits; stop work and restart because initialized pools/clients/policies retain their snapshots.

Database/TLS/schema/pool, artifact/SQLite paths, provider policies, converter/preview limits, integrations, budgets, and timing are explicit YAML. Completed checkpoints and cached outputs follow their owning recipe or contract, which must be updated when semantics change. Unconfigured integrations may use explicit nulls and fail if invoked. `database_ca_certificate_base64: null` retains the URL's certificate path, and setup privately materializes a supplied PEM.

Actions use `scripts/prepare_workflow_config.py PROFILE` to combine `.github/config/` defaults with existing credentials into private YAML. Setup never loads the local/example config.

| Profile / workflows | Credentials and inputs |
| --- | --- |
| `maintenance`: daily cleanup/sync and transfer | Secrets `MANZARA_MAINTENANCE_CONFIG_BASE64`, `MANZARA_DATABASE_URL`, optional `MANZARA_AIVEN_CA_CERT_BASE64` |
| `export`: Google Sheets | Secrets `MANZARA_DATABASE_URL`, `GOOGLE_OAUTH_TOKEN_JSON_BASE64`, optional `MANZARA_AIVEN_CA_CERT_BASE64` |
| `backup`: logical dumps | Secrets `MANZARA_DATABASE_URL`, `MANZARA_AIVEN_CA_CERT_BASE64`, `MANZARA_LOGICAL_BACKUP_S3_ACCESS_KEY_ID`, `MANZARA_LOGICAL_BACKUP_S3_SECRET_ACCESS_KEY`; variables `MANZARA_LOGICAL_BACKUP_S3_ENDPOINT`, `MANZARA_LOGICAL_BACKUP_S3_REGION`, `MANZARA_LOGICAL_BACKUP_S3_BUCKET` |
| `link-checker` | No configuration secrets |

Maintenance YAML supplies `documents.primary_storage` (endpoint, region, credentials, five buckets), `yandex.disk` (token/paths), and `encryption_key`. Supplied policy fields recursively override profile defaults; explicit nulls/invalid values remain and fail when consumed. Unrelated sections of older full-config secrets are ignored. Dedicated secrets always supply database/CA; profiles always supply runner artifact/state/cache paths. No additional configuration secrets are required. Maintenance defaults use a 1 GiB cache/four connections; export uses one connection.

Profiles use `${RUNNER_TEMP}/manzara`; setup expands only `${RUNNER_TEMP}` in storage paths. CA secrets replace `sslrootcert` while preserving other TLS options; backup requires the CA, while maintenance/export can retain URL TLS settings. Config/certificates use mode 0600 and are removed at workflow exit. Google OAuth provisioning is separate. Keep backup credentials separate from document credentials; private YAML/base64 files belong under artifact `private/credentials/` with restrictive permissions. Base64 is not encryption:

```bash
umask 077
base64 -w 0 < ~/.manzara/private/credentials/maintenance/actions.yaml > ~/.manzara/private/credentials/maintenance/actions.base64
```

## Saved task defaults

`/settings` saves defaults for the selected idle task in the same private YAML. Candidate limits live under `terminal.task_limits`. An omitted or null entry means unlimited. Complete-inventory tasks require an unlimited setting. `--limit` takes precedence at launch. A successful save applies the selected task's saved defaults to its next run and subsequent launches, replacing its launch limit. Cohort and retry flags stay session-specific and survive saving defaults.

See [launch behavior](../README.md#setup-and-launch) for automatic runs and exit codes. YAML keys use internal task IDs.

Numeric fields and validation live in [task settings](../app/task_settings.py). Task contracts describe the editable [metadata evidence settings](../app/modules/library/guidance/metadata.md#evidence-settings) and [personality response deadline](personality-normalization.md#response-deadline).

Saving validates inputs and atomically replaces YAML off the UI loop while preserving comments, unrelated values, and file permissions. A failed save keeps the form open and the previous options active. Reopen the form after an external edit to take a fresh snapshot. Cancel discards the form's edits. YAML owns the saved defaults.

## Local storage

YAML `artifacts_root` contains `cache/`, `workspaces/`, historical `logs/`, `state/`, `durable/`, and `private/`. `app/artifacts.py` writes `STORAGE_LAYOUT.txt` with removal guidance. The MD5-verified source cache uses `documents.cache_path`, bounded by `documents.cache_max_gib`.

Tasks use redacted stdout, never log files/events. JSON artifacts at `workspaces/task-runs/<task_id>/run-<run_id>/artifact-<sequence>.json` are linked in local summaries; detailed flow outputs use dedicated workspaces. Existing files remain. Remove SQLite only with all Manzara processes stopped; it is never reconstructed from PostgreSQL. CLI controls: [README](../README.md#controls-and-lifecycle).

## Scheduled sync and cleanup

[daily-sync-cleanup.yml](../.github/workflows/daily-sync-cleanup.yml) runs at 09:37 UTC / 12:37 Moscow or manual dispatch. `python scripts/run_daily_maintenance.py` plans cleanup for non-document formats and known non-Tatar publications, then executes persisted cleanup and Yandex Sync sequentially without candidate limits. Preparation failure, stop or deferral prevents Sync. The [collections skill](../.agents/skills/collections/references/duplicates.md) owns ISBN discovery and decisions. Sync still checks the authorization of already queued cleanup and reconciles missing files after deletion.

The shared batch runtime owns local session locking/recovery, read-only preflight, signals, status snapshots, and artifacts. SIGINT/SIGTERM or `maintenance.daily_budget_seconds` request safe stop; failed/stopped/deferred/unfinalized work returns nonzero. The six-hour Actions limit can interrupt finalization. Durable cleanup phases resume; uncommitted discovery buffers rebuild. No automatic migrations run.

## Backblaze document transfer

[backblaze-document-transfer.yml](../.github/workflows/backblaze-document-transfer.yml) follows successful same-repository default-branch `Yadisk sync`, including empty discovery runs, or manual default-branch dispatch. Both execute trusted default-branch code; the workflow must be deployed there for chaining.

`scripts/run_backblaze_transfer.py` is an internal Actions runner, absent from CLI selectors. It uses the same maintenance profile/runtime and `maintenance.transfer_budget_seconds` within a six-hour job. It reads missing/incomplete PostgreSQL primary checkpoints directly, verifies B2 before download, processes one document at a time, and removes owned temporary bytes. Complete checkpoints are skipped; invalid/protected/privacy-inconsistent checkpoints need review. [Storage guidance](../app/modules/maintenance/guidance/storage.md) owns integrity, recovery, and cache details.

Unavailable Yandex sources are skipped without failing the workflow, counted as `skipped_download`, and left pending for a later run; the workflow summary reports these skips. Other independent item failures continue but return nonzero; busy documents defer. Empty work succeeds. Confirmed uploads with failed commits can recover from deterministic objects without redownload when identity/size evidence suffices. Sync needs at least three pool connections, transfer two; profiles supply the bound. Shared document locks coordinate conflicting operations across machines.

## Maintenance workflow diagnostics

Daily maintenance and transfer have separate non-canceling concurrency groups, install their minimal dependencies from `requirements.txt`, and start with fresh local orchestration. PostgreSQL remains checkpoint truth; never restore SQLite from Actions artifacts/caches.

Shared stdout logs flush immediately. `runtime.status_interval_seconds` emits run/elapsed/last-log/progress/provider-wait snapshots; advancing counters establish progress. GitHub summaries report outcomes/counters/job status. JSON results and SQLite diagnostics have seven-day retention, including available failure files; setup failures may have none. Credentials, document bytes, and caches are excluded. Final steps remove private config; transfer also removes its temporary workspace. Credential-backed runs require explicit owner authorization; [verification](verification.md) defines inspection limits.

## Scheduled Google export

[nightly-google-export.yml](../.github/workflows/nightly-google-export.yml) runs at 00:07 UTC or manual dispatch using `python -m app.modules.maintenance.runtime.dump_state --validate-sharing`. YAML `google.sheets` selects the target; the former `tt` worksheet is renamed in place. OAuth token JSON lives at artifact `private/credentials/google-drive/personal_token.json` with Sheets refresh authorization; no Drive API scope/archive is used.

`app/catalog/export.py` reads normalized relations in bounded batches within one read-only repeatable-read snapshot. The sharing gate uses that snapshot: restricted-folder descendants require `sharing_restricted=true`, `enc:` links when present, and blank `ya_public_url`. Errors report MD5/rules without links; no decryption occurs. Prepare all cells and validate lengths before RAW worksheet replacement.

Columns: `md5`, `mime_type`, `ya_path`, `ya_public_url`, `publisher`, `author`, `title`, `isbn`, `publish_year`, `language`, `translated`, `page_count`, `full`, `sharing_restricted`, `document_url`, `content_url`, `meta`, `size`. `meta` is generated Schema.org JSON; `size` is persisted primary S3 bytes in binary units, blank if unknown. Action summaries report counts/failure; check deployed run history for execution evidence.

## Local runtime state

On initialization, SQLite schema version 8 clears older local history, Gemini coordination, exclusions, attempts, errors and SQLite caches. Current versions retain state. Future versions fail. PostgreSQL checkpoints, artifacts and source caches are unaffected.

Under `local_state_path`, `operational_items` stores the selected task and command history in `cli.session`. Only registered commands are saved. Reads must succeed at startup. Write failures warn without blocking the session. Normal quit drains pending writes. Forced exit can lose them.

## Database tools

**0085, scan restoration.** Stop old writers before upgrading. Deploy the matching Sync, metadata and transfer workers together. Back up the [private scan evidence and archive](scan-restoration.md) with the catalog. Only the new Sync executor preserves reversible file identities during retirement.

### Startup and upgrades

Before an upgrade, pause external catalog writers and check service disk space for row versions, indexes and WAL. Database size alone understates Aiven disk usage. Never run manual upgrades alongside CLI startup.

Interactive startup uses [a session advisory lock](../app/migrations.py) to serialize upgrades. It applies pending revisions and verifies the code heads before initializing SQLite and enabling tasks. Normal quit waits for cleanup. Failed upgrades block tasks and return a nonzero exit status. Scheduled runners, task preflights and cleanup subcommands never migrate.

| Command from the repository root | Effect |
| --- | --- |
| `PYTHONPATH=. .venv/bin/alembic heads` | Inspect the code chain offline |
| `PYTHONPATH=. .venv/bin/alembic current` | Read the deployed revision using private YAML |
| `PYTHONPATH=. .venv/bin/alembic upgrade head` | Apply pending migrations without launching the CLI |

A current database can pass the migration check read-only. Pending changes require normal write access. Resolve storage pressure or recovery mode first. After interruption or connection loss, inspect deployed revisions and affected objects before restarting. Some steps commit separately. Never infer commit state from a client response, force writes or manually stamp revisions.

### Recovery by revision

- **0066, publication years.** Committed batches can leave the revision at `0065` with some dates already normalized. Resume with normal writes. Verify `ck_catalog_publication_year` is validated and every non-null publication date matches `YYYY`.
- **0068, Zamanalif.** Check publication and reference language constraints, projected metadata and structured historical language fields against the [canonical tag](catalog-model.md#relations-and-constraints).
- **0069, metadata queue.** Alembic accepts compatible manual steps and backfills metadata-present rows still at zero. It preserves positive positions and admin protection (`-1`). The [manual script](../alembic/sql/metadata_review_queue_0069_manual.sql) targets `monocorpus` and permits per-statement commits. Verify the schema and stop writers first. For partial work, repeat the [remaining script](../alembic/sql/metadata_review_queue_0069_remaining.sql)'s first query until it returns zero before running its sequence statements. Restart the CLI to verify and record the revision.
- **0072, hosts.** Apply before updated metadata, sync or export jobs. A missing host alone does not queue extraction or evaluation.
- **0073, evidence removal.** Stop older metadata workers. Back up `catalog_evidence` before upgrading if you need its history. The migration drops that table and retains current facts, methods, protections, proposals and review status.
- **0074–0076, reviews.** The [review tables](database-reference.md#primary-tables-and-fields) start empty. Foreign keys briefly lock documents for collection and library reviews, then entities, names and publications for publisher reviews. Reconcile historical evidence separately. Preserve [private evidence batches](postgres-backup-recovery.md#backup-contract) with backups.
- **0078, persistent reviews.** Stop older skill writers before upgrading. The migration drops metadata fingerprints from all three review tables and preserves decisions and batch references. Resume existing scopes by subject key and batch UUID. Ignore obsolete metadata hashes in private artifacts. Metadata edits alone never reopen completed reviews.
- **0087, original publication year removal.** Stop older metadata writers before upgrading. Save any recorded original publication years by publication ID in private recovery storage before dropping the column. Composition and edition years remain in the catalog.
- **0079, collection membership.** Stop older catalog writers. Back up legacy groups, links and dependent proposal targets before upgrading. For populated catalogs, supply the [reviewed kind mapping](catalog-model.md#collection-membership) and apply approved memberships in the same transaction. The bootstrap fails closed if any legacy kind is missing. Restore a backup to recover the former single membership model.
- **0080, reader categories.** Stop older evaluators before upgrading. This adds empty review and suggestion tables without changing assignments or approving paths. Evaluation requires this revision. Start with [vocabulary design](../.agents/skills/categories/references/taxonomy.md). Inclusion works with an empty approved vocabulary. Preserve the private evidence directory with the database for recovery.
- **0088, periodical names.** Upgrade before running the standalone site export. The migration creates an empty [period history](catalog-model.md#collection-membership) and leaves existing issue links null. Preserve reviewed periods and links before rollback.

### Bootstrap and historical recovery

The single parentless baseline is `20261008_0062`, frozen in `alembic/sql/baseline_0062.sql`, including durable relations/views/functions/triggers/constraints and `pg_trgm` in `public`. Bootstrap requires PostgreSQL 18+, UTF-8, an empty catalog schema, and no existing `public.document`, `public.metadata`, `public.classification`, or `public.isbn_keep_many`. Configure URL/schema, then separately run `PYTHONPATH=. .venv/bin/alembic upgrade head`. Bootstrap is transactional, refuses domain objects, and creates no corpus/local rows. The role needs schema/extension creation rights, or an administrator must preinstall `pg_trgm` in `public`.

Below `0062`, use commit `c9782d1` and its original chain before switching checkouts. Historical `scripts/reduce_postgres_storage.py --apply` supplies the final verified local transfer/recovery receipt; upgrade cannot bypass it. Never stamp older/populated unversioned schemas as baseline. Older restores require historical code and a reviewed upgrade plan.

Existing cutover artifacts remain at `durable/postgres-storage-cutover/<timestamp>/`. Archive listing is not a restore drill. Historical import/cutover/manual helpers are absent; retrieve corresponding code only for planned recovery after reviewing schema/target assumptions. Pause writers, preserve manifests/index definitions, and verify restoration before restart. See [backup/recovery](postgres-backup-recovery.md).

## Scheduled README link checker

[check_links.yml](../.github/workflows/check_links.yml) runs at 15:52 UTC. It uses the `link-checker` profile's timeout; schedule and broken-link branch behavior remain workflow-owned.
