# Document cleanup review

[Daily maintenance](operations.md#scheduled-sync-and-cleanup) prepares plans before Sync executes them. Preparation never changes files or deletes catalog rows. It needs source and filtered-out paths without storage credentials.

- Plan removal of non-document formats and publications with known languages that exclude Tatar. Keep unknown languages and multilingual works containing Tatar.
- Include files without Yandex paths. Refresh reviewed facts for matching unexecuted automatic plans while preserving their targets.
- Defer busy plans into `plans_deferred` and continue independent work. Incomplete preparation blocks Sync.

## Review commands

The [collections skill](../.agents/skills/collections/references/duplicates.md) discovers and reviews ISBN conflicts on demand, independently of scheduled planning. Close the interactive CLI before these JSON commands because they share its session lock.

```bash
python -m app cleanup discover-isbn
python -m app cleanup discover-isbn --apply
python -m app cleanup reviews
python -m app cleanup reviews --status decided --limit 100
python -m app cleanup keep-all REVIEW_ID --snapshot REVIEW_SNAPSHOT
python -m app cleanup confirm-exclusion REVIEW_ID --snapshot REVIEW_SNAPSHOT --keep MD5 [--prior-review ID]
python -m app cleanup decide REVIEW_ID --snapshot REVIEW_SNAPSHOT --keep MD5 [MD5 ...]
python -m app cleanup undo REVIEW_ID
python -m app cleanup queue --limit 100
```

`discover-isbn` previews undecided groups from the current catalog. It considers complete documents outside active cleanup, including private peers. It skips merged publications, unknown sharing status, non-document formats and known non-Tatar works. Equivalent ISBN-10 and ISBN-13 identifiers match. Only identical candidate sets consolidate.

`discover-isbn --apply` refreshes the review inventory in one transaction. It creates new groups, reuses unchanged pending reviews, supersedes obsolete pending groups and preserves decided history. A returning superseded group can become pending again. Neither command selects a keeper or queues cleanup.

Use the listed `review_snapshot`. Decisions lock the review, verify the snapshot and check publication, file and source revisions before saving. For changed or incomplete snapshots refresh ISBN discovery and recheck evidence. Read back the saved decision before retrying.

- Use `keep-all` when every candidate should be preserved. It derives the full set from the locked review, rejects pending groups with incomplete files or active document cleanup and records the decision with `queued: 0`. It cannot enqueue removal.
- Use `confirm-exclusion` only after owner approval of an existing keeper and excluded peer. It requires a pending pair of complete unrestricted files of the same MIME type, a reviewed included keeper and no active cleanup. It records the chosen MD5 without changing inclusion, storage or the cleanup queue. Conflicting decisions block confirmation. For an explicitly approved change of keeper, `--prior-review` can acknowledge a historical pair for the same ISBN that kept the now excluded file, provided its other file was removed by that completed ISBN cleanup. The earlier decision stays intact.
- Use `decide` only with explicit cleanup approval. Supply every retained MD5 in full. **Every omitted candidate is queued for permanent cleanup by Sync** in the decision transaction.

Mutation transactions explicitly request read-write even under read-only database defaults. Inspection inherits defaults. Undo requires exclusive plans still reversible. Execution-phase failures cannot be undone as unstarted work. Decided reviews remain audit history.

## Archive approved replacements

For a version managed by [scan restoration](scan-restoration.md#replacement-and-undo), use its reversible retirement commands. The ordinary archive flow below permanently removes the retired catalog row.

Use this after editorial approval, registration and review of the retained file, and exclusion of the originals. The command takes one retained MD5 and one or more original MD5s. It never selects a winner, constructs a PDF, or changes inclusion. Reconcile bibliography, credits and memberships before retirement. Deleting the last file removes its publication.

For duplicates, finish [metadata reconciliation](../.agents/skills/collections/references/copies.md#reconcile-confirmed-duplicates-before-retirement) before applying the archive plan, including on resume. The archive command does not merge publications. Keep the retained file's own previews and extractions even when the duplicate has different artifacts. Sync removes the retired file's derivatives. Do not create a metadata backup or sidecar. Retain the original file and the operational identifiers needed to verify retirement.

Run the read-only plan first. Replace the uppercase placeholders with full MD5s.

```bash
python -m app cleanup archive --reason reconstructed --keep KEEP --retire ORIGINAL1 ORIGINAL2
```

| Reason | Use |
|---|---|
| `duplicates` | Redundant copies of the same edition |
| `superseded` | Earlier editions of the same work |
| `reconstructed` | Inputs to a repaired PDF |

Use an owner-only bucket at `documents.primary_storage.bucket.archive` in the same S3 account and region. Allow archive reads, ACL inspection and copies into it. Disable automatic expiration. Keys are `<reason>/<retained-md5>/<original-md5>.<extension>`. Metadata stores `archive-reason`, `retained-md5` and `original-md5`. Later replacements leave earlier keys intact.

Both sides must have verified unrestricted primary storage and entries in `downloaded_documents`. Where an original has a Yandex source, verify both its path and resource ID. If both are absent, Sync begins at storage cleanup after archive verification. An incomplete identity blocks retirement. The keeper must be complete, selected, included and cataloged. Reconstructed PDFs need ready previews. Review the plan's `inherit` entries against the reconstructed file. Only missing upstream evidence and accessibility groups from a single matching publication and format can carry over. Existing values win. Other files' OCR, previews and reviews stay with their respective identities.

Deploy the updated Sync worker before queuing work. With separate approval for permanent cleanup, close the interactive CLI and repeat the command with `--apply`. It verifies retained bytes, stages any missing reconstructed PDF under `reconstructed/<retained-md5>.pdf` inside the synchronized Yandex root, and verifies each private archive copy by MD5. Other keepers need an existing Yandex source. A conflicting object or source stops the operation. Successful staging registers the source, carries reviewed fields and queues all originals together. A failure before commit may leave verified copies for reuse. Check `cleanup queue` before retrying.

**Queued plans authorize permanent removal by daily Sync.** Sync rechecks the keeper and archive before retiring original Yandex resources, managed S3 versions, previews and catalog rows. Original share links cease working. The private archive and independent MD5 registry survive. Check the completed plans and retained source after Sync.

## Run a duplicate batch

Use the standalone command after [reconciling confirmed duplicates](../.agents/skills/collections/references/copies.md#reconcile-confirmed-duplicates-before-retirement). Close the interactive CLI first. Use the same private configuration as Sync. Run from the repository root in an activated virtual environment. For a long run, use a persistent terminal such as `tmux`.

1. Preview the reviewed batch with `python -m app cleanup archive-batch NAME`. This checks source identities, storage and catalog revisions for new plans, and identifies matching resumable plans. It writes local run results only.
2. With explicit approval for permanent cleanup, run `python -m app cleanup archive-batch NAME --apply`. Add `--limit 1` to either command to process just the next unfinished original.
3. Press Ctrl+C once to stop after the current file. Repeat the same command to resume. A plan run never retires files. An apply run archives and **permanently removes** the listed originals from their former locations and the catalog. It runs only the named pairs, with no full Sync traversal or unrelated queue execution.

The worker holds the Sync lock and processes one original at a time. It verifies the retained copy and private archive, queues the current file, executes its cleanup phases, then checks the PostgreSQL result. A completed plan with the original absent is skipped. A matching active plan resumes at its saved phase. **Daily Sync can also finish a queued file after an interruption.** Unstarted files remain outside the queue. Deploy the same archive guards to scheduled Sync before applying a batch.

Stdout includes timestamped milestones, a progress bar, elapsed time and an estimated time remaining for the selected run. The final output links the per-file JSON report under `workspaces/task-runs/maintenance.archive_batch/` in the configured artifacts root. A safe stop returns 130. The first failure stops the run with a nonzero exit code. Inspect the reported original and cleanup ID, correct the cause and rerun. Recheck changed identities or revisions against the approved decision before preparing a replacement manifest. Never advance progress by editing reports.

### Prepare a private batch

Save a new owner-only JSON file under `durable/library/collections/duplicate-exclusions/batches/NAME.json` in the configured artifacts root. Use a short lowercase name made of letters, digits, hyphens and underscores, beginning with a letter or digit. Keep it out of Git. The file is a nonempty ordered array of pairs. Each pair contains exactly two objects, `keep` and `retire`. Each object has these fields from the reviewed catalog snapshot.

| Field | Source |
|---|---|
| `md5` | Lowercase file MD5 |
| `publication_id`, `publication_revision` | Publication ID and revision |
| `document_revision` | Document revision |
| `source_revision` | Yandex source location revision, or null for an S3-only original |
| `primary_storage_revision` | Primary S3 location revision |

Use positive JSON integers for IDs and revisions. Each original occurs once. A keeper can repeat with identical facts and cannot itself be retired. Both files must have the same MIME type, be unrestricted and complete, have reviewed library decisions and have no pending or deferred publication proposals. Keep the approved included file and retire only its excluded peer. The [archive requirements](#archive-approved-replacements) also apply.

## Execution and recovery

Safe stops occur at persisted item boundaries. Reruns reuse active plans and reviews. Preparation and review never execute the queue.

Document cleanup preserves `non_tatar` and explicitly reviewed `duplicate_isbn` files in Yandex before removing S3 objects or catalog state. Move an existing source to its immutable filtered-out target; if absent, restore MD5-verified primary S3 bytes there. Source-less plans use an empty source path and `filtered_out/<reason>/s3_only/<md5><extension>` targets. Upload without overwrite or publication and verify MD5/size; errors or mismatched destinations retain S3/catalog state for retry. Other source-less reasons use deletion plans with no target and begin at storage cleanup. Confirmed missing Yandex files do not prevent those deletions. Resource-scoped cleanup still requires source paths. Existing canceled plans remain suppressed. Archive upload/reuse counters appear in Sync summaries. All retries recheck required archives before destructive storage work.

Sync executes plans and removes empty publications before discovery, and may perform resource cleanup during traversal under [Maintenance rules](../app/modules/maintenance/guidance/cleanup.md). Newly discovered files enter the next preparation cohort.
