# Finite audit passes

Use the [shared PostgreSQL engine](../../../../docs/database-reference.md#how-to-connect) and configured schema at revision `20261227_0086` or later for full audits and publisher checks. Dates-only reviews require `20261227_0084` or later. [catalog_metadata_audits](../../../../docs/database-reference.md#primary-tables-and-fields) owns completed audits. Keep private supporting files under `artifacts_root/durable/library/metadata-audit/`. Stop on missing required schema, manifest or referenced evidence. Never reconstruct completion from drafts, specialist judgments or SQLite.

These are the full audit defaults. For [dates only](dates.md), use the same safety, recovery and stop rules with its own directories and ledger. Resolve the requested mode before looking for an open scope.

## Choose a mode

- **Default** resumes the one open scope, otherwise starts a new-only pass. **Continue** resumes unfinished work only. If closed, report completion and stop. **New** takes one snapshot after closure. Never extend an open scope.
- **Status or discussion** reads dated manifests, committed references and saved findings only. No inventory refresh, source access or writes. A read-only investigation never advances coverage or applies edits.
- **Apply saved corrections** uses the [full audit limits](corrections.md#full-audit-authority) when the owner requests action on existing findings. Recheck live eligibility, revisions and prior decisions. Apply verified corrections together where related, link receipts for the specific findings and keep other questions open. Preserve the pause, pending drafts and audit checkpoints.
- **Focused check** uses the [handoff contract](../../../../docs/document-normalization.md#metadata-audit-handoffs). For an audited MD5 return saved evidence only unless the owner explicitly requests reinspection. Even an explicit field check earns no full-audit checkpoint.
- **Reaudit** requires explicit owner direction. Freeze only requested eligible MD5s or a clearly specified subset, with prior evidence UUID and reason. A targeted lookup, changed data, new evidence, policy change or another skill's reassessment never implies reaudit.
- **Retry** only named or explicitly requested unfinished blocks or conflicts. Resolving a proposal from saved evidence requires no new audit.

For owner decisions after a completed audit, link the new evidence and verified receipts from the scope manifest. During discussion, resume and reconciliation, apply those resolutions to the specific findings they cover. Preserve the original receipts and audit outcomes. Check subsequent file revisions against the linked receipts, including decisions that now exclude a file. Keep unrelated questions open.

## Inventory

Use the [shared file query](../../library-review/references/eligibility.md) including the current active cleanup predicate. Add `AND d.inclusion = 'included' AND d.mime_type = 'application/pdf'` inside the file query before grouping, ordering or limiting. Keep both reviewed and unreviewed PDFs. Require complete, unrestricted, evaluated files with extracted metadata and an unmerged publication. No language, selection or public-export filter.

Apply this gate to targets and supporting files during discovery, resume, retry, focused handoffs, explicit reaudit and precommit checks. A PDF preview, conversion or sibling cannot qualify another format. Return out of scope for non-PDF requests without inspecting sources or writing checkpoints. Preserve all earlier judgments and historical scope totals, including non-PDF audits. Count only eligible PDFs in current coverage.

Use a short read-only repeatable-read transaction for discovery. Substitute that query for `{{included_files}}`. For targeted lookups and explicit reaudit bind keys inside the file query and omit the final null filter so previous decisions are visible. For a reaudit keep only requested files with an existing audit.

```sql
WITH files AS ({{included_files}})
SELECT f.md5, f.publication_id, f.library_batch, a.evidence_batch AS prior_batch
FROM files f
LEFT JOIN catalog_metadata_audits a USING (md5)
WHERE a.md5 IS NULL
ORDER BY f.publication_id, f.md5
```

All committed outcomes exclude the MD5 permanently from ordinary discovery, even after removal and reimport. Never open previously audited peers as new evidence. Use existing findings and current relationships for matching. Older specialist reviews alone do not count as a full audit.

Exclude parked blocks and conflicts from ordinary passes until requested. Deduplicate MD5s. Atomically save `scopes/<UUID>/manifest.json` before research with mode, scope date, authorization, predecessor, ordered targets and prior references, parked keys with reasons, current phase and batch references. Carry unresolved exceptions across scopes. On an empty delta report completion and any outstanding exceptions without creating a batch. Research only frozen targets, one at a time.

## Commit and recover

1. Recheck eligibility and the expected audit UUID before source access, on resume and under lock before saving. Withdraw externally ineligible files. Defer a changed publication mapping or conflicting decision. If a normal target already has a committed audit, skip it. A reaudit must match its frozen predecessor.
2. Save page notes and completed steps promptly. Before any write, atomically publish immutable `batches/<UUID>/evidence.jsonl` and link the prepared UUID from the manifest. Include scope, MD5, publication, prior batch, decisive facts and revisions, locators, findings, proposed changes, questions and specialist references. Keep receipts alongside evidence. Record specialist commits separately as they finish.
3. Choose one terminal outcome after all applicable checks. Use `uncertain` for unresolved judgment after investigation, otherwise `proposed_change` for outstanding proposals, `corrected` for verified changes or `verified` for agreement. Report applied fixes independently of outcome. Never turn an operational failure into a judgment.
4. In a short guarded transaction follow [correction rules](corrections.md#save-and-verify). Recheck the file and prior decisions under lock. Commit final changes, including any audit-directed exclusion, with the audit row. Insert only if absent. For explicit reaudit update only where MD5 and prior UUID match, setting a fresh UUID, outcome and database timestamp even if unchanged. Require exactly one affected row. Roll back on conflict.
5. Read back committed facts and the exact MD5 and batch UUID before advancing. After interruption or uncertain commit, reconcile PostgreSQL first, including excluded files by frozen key. An exact match means finish verification and receipts without replay. With the original predecessor still in place, reuse prepared work after fresh guards and reconcile earlier specialist commits. Defer unexpected changes. Ignore unreferenced drafts.

## Pause and finish

On a pause request or positive integer limit, start no new target. Finish or roll back the current transaction, persist the exact phase, observations, outstanding checks and prepared references, then stop. Resume only unfinished steps from the manifest. Never rediscover the inventory on resume.

If the owner also requests applying high-confidence findings before stopping, keep discovery and source inspection paused. Finish only already investigated targets with complete, linked evidence and fresh write guards. Reconcile each commit and receipt as usual. Preserve partial investigations and unresolved proposals, and record the first unfinished target. A pause alone does not authorize finishing a prepared batch.

Record operational blocks and conflicts once with the reason and next action. Continue independent work. Reconcile each frozen target exactly once as committed, already completed elsewhere, blocked, deferred, withdrawn or unfinished. Close when none remain unfinished, distinguishing partial coverage from success. Report open questions and missing evidence separately. Never start another pass on exhaustion.
