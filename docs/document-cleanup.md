# Document cleanup review

[Daily maintenance](operations.md#scheduled-sync-and-cleanup) prepares plans before Sync executes them. Preparation never changes files or deletes catalog rows. It needs source and filtered-out paths without storage credentials.

- Plan removal of non-document formats and publications with known languages that exclude Tatar. Keep unknown languages and multilingual works containing Tatar.
- Include files without Yandex paths. Refresh reviewed facts for matching unexecuted automatic plans while preserving their targets.
- Require explicit decisions for duplicate ISBNs, even with a recommended complete PDF. A complete scan supersedes obsolete pending groups and can reopen returning groups with fresh facts.
- Defer busy plans into `plans_deferred` and continue independent work. Incomplete preparation blocks Sync.

## Review commands

Close the interactive CLI before these noninteractive JSON commands; they use its session lock:

```bash
python -m app cleanup reviews
python -m app cleanup reviews --status decided --limit 100
python -m app cleanup decide REVIEW_ID --snapshot REVIEW_SNAPSHOT --keep MD5 [MD5 ...]
python -m app cleanup undo REVIEW_ID
python -m app cleanup queue --limit 100
```

Use listed `review_snapshot` and full retained MD5s. Decisions recheck publication/file/source revisions; changed/old incomplete snapshots need preparation and fresh review. Mutation transactions explicitly request read-write even under read-only database defaults; inspection inherits defaults. Decision/plans commit together; identical decisions add nothing, conflicts fail. Undo requires exclusive plans still reversible; execution-phase failures cannot be undone as unstarted work. Decided reviews remain audit history.

## Execution and recovery

Safe stops occur at persisted item boundaries. Reruns reuse active plans and reviews. Preparation and review never execute the queue.

Document cleanup preserves `non_tatar` and explicitly reviewed `duplicate_isbn` files in Yandex before removing S3 objects or catalog state. Move an existing source to its immutable filtered-out target; if absent, restore MD5-verified primary S3 bytes there. Source-less plans use an empty source path and `filtered_out/<reason>/s3_only/<md5><extension>` targets. Upload without overwrite or publication and verify MD5/size; errors or mismatched destinations retain S3/catalog state for retry. Other source-less reasons use deletion plans with no target and begin at storage cleanup. Confirmed missing Yandex files do not prevent those deletions. Resource-scoped cleanup still requires source paths. Existing canceled plans remain suppressed. Archive upload/reuse counters appear in Sync summaries. All retries recheck required archives before destructive storage work.

Sync executes plans and removes empty publications before discovery, and may perform resource cleanup during traversal under [Maintenance rules](../app/modules/maintenance/guidance/cleanup.md). Newly discovered files enter the next preparation cohort.
