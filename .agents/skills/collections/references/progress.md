# Progress and incremental review

Use PostgreSQL for review progress. Keep supporting research artifacts beneath `artifacts_root/durable/library/collections/` using the [storage contract](../../../../docs/operations.md#local-storage). Keep earlier investigations intact. Check the [deployed ledger contract](../../../../docs/database-reference.md#primary-tables-and-fields) before saving. If unavailable, report the blocker. Never substitute SQLite or an artifact ledger.

## Choose a mode

[File eligibility](eligibility.md) governs every mode. A dated historical report may use saved totals without opening cases. Recheck eligibility before reporting current coverage or discussing specific files.

| Request | Action |
| --- | --- |
| Initial investigation | Freeze the eligible MD5 inventory and its publication mapping. Seed from earlier findings. Queue all uncovered files and prior collections. |
| Resume | Continue the latest unfinished scope from its last complete batch. Skip already reviewed evidence. Keep later arrivals outside that scope. |
| New arrivals only | Compare current eligible identities with the last saved inventory. Queue newly eligible MD5s, including files that became eligible through a fresh library judgment or regained eligibility. Compare with the index and one another. Keep older unrelated backlog separate. |
| Reassessment | Limit work to requested cases, relevant evidence changes or explicitly selected uncertain decisions. Record what changed. |
| Progress report | Read PostgreSQL decisions for the saved scope and check the matching evidence manifest. Report its date and scope. Refresh inventory only when requested. Do not change review state. |

If there is no baseline, explain that “new” cannot be determined. For a new-only request, use a supplied import list or ask for a baseline before investigating. If the index is incomplete, disclose its coverage and use targeted catalog lookups to check older candidates. For an initial or general continuation request, look for earlier reviews under `durable/library/`, including periodical inventories, newspaper follow-ups and numbered review directories.

Keep the original scope and its historical totals intact. On resume, check the selected batch and its supporting files, including entries frozen under earlier inclusion-only rules. Skip ineligible files and track withdrawals without resetting the queue. For a first new-only comparison against an inclusion-only baseline, distinguish older backlog from newly eligible files using prior eligibility evidence. If that distinction is unavailable, report the ambiguity and establish the first gated baseline without treating older backlog as arrivals.

## Carry forward evidence

Read earlier summaries and structured tables together. Map IDs to current eligible files before using any earlier evidence. Apply the same restriction to supplied import lists, index matches and recovery after interruption. Reuse an explicit decision when the identity and supporting evidence still match. Publication-only references can establish bibliography but cannot identify which of several files was inspected. Preserve ambiguous mappings for review. Screening counts, aggregate matches and absence from a candidate list never establish standalone status.

Apply documented corrections only to the affected records or positions. Retain provenance for superseded conclusions. Resolve remaining conflicts from evidence or flag uncertainty. Compare old collection IDs with independently assessed groups, including renamed and rejected groups.

## Record the latest review in PostgreSQL

Use `catalog_collection_reviews` from revision `20261217_0074`. Join eligible files to reviews by MD5 with a left join. An absent review means unreviewed. A stale digest means reassessment is due. Neither requires a placeholder. Look up publication IDs and existing memberships in the catalog. Review decisions do not edit those facts.

Keep only one row per reviewed MD5. Save `outcome` (member, standalone or uncertain), `input_sha256` (32 raw bytes), `evidence_batch` (UUID of the supporting evidence directory) and `reviewed_at` (database time). Keep runs, prose, source metadata, missing entries, duplicates of existing fields and history out of the table.

Check the separate library digest first. Never substitute the collection fingerprint for it or add the library batch UUID to the collection digest. A renewed editorial judgment can restore eligibility without invalidating unchanged collection findings.

Collection fingerprint version 1 uses SHA-256 of canonical UTF-8 JSON with sorted keys, compact separators and explicit nulls. Include the MD5, eligibility, publication ID, relevant bibliography, host, identifiers, credits, upstream and available extraction evidence. Preserve meaningful order and sort unordered lists. Save the exact field mapping and normalization version once in the scope manifest and reuse them. Exclude timestamps, review outputs and operational changes.

## Keep supporting artifacts small

- **Scope manifest** — Save the frozen inventory once per scope with the review mode, timestamp and predecessor. Use a lightweight eligible MD5 list to distinguish arrivals from older backlog, including files with no review row. Keep the last complete inventory separate from unfinished work.
- **batches/<UUID>/evidence.jsonl** — Write only changed findings keyed by MD5. Include rationale, source locators, conflicts, open questions, copy links and proposed corrections. Reference previous evidence when a finding changes. Keep referenced batches intact.
- **index.jsonl** — Maintain a searchable, rebuildable index of all eligible files, including standalone candidates. Combine catalog keys with research aliases, groups, memberships, positions, coverage and prior collection decisions. Preserve stable group IDs. Keep outcome and progress queries in PostgreSQL.
- **missing.jsonl** — Record group, run, edition, position, content span, publication evidence (confirmed, inferred or planned), search terms and resolving MD5s. Keep resolved entries outside active searches. Never create missing catalog rows.

## Bound each run and resume safely

1. Save a scope ID, snapshot time, frozen target MD5s, review mode and ordered pending work. For large inventories, compare eligible MD5s and digests before loading detailed collection evidence. Fetch detailed evidence only for targets and candidate matches. A revision alone is a change hint. During new-only runs defer unrelated metadata changes to reassessment.
2. Search the index by aliases, title cores, identifiers, host, edition and position. Reopen an older decision only when specific new evidence could change it. Record the trigger. Deduplicate work by identity and evidence. Recompute just the affected groups and gaps. Keep pending work from earlier scopes in the manifest. Resume an interrupted new-only batch before advancing its baseline.
3. Recheck eligibility before using a file. Retire newly ineligible records from active membership and coverage, preserve history and flag affected groups. Track withdrawals separately from reviews. Defer changed inputs that invalidate the frozen evidence to a named follow-up queue.
4. For authorized saves, prepare the evidence batch first. In a short transaction lock the affected publication, document and library review rows in stable order. Repeat the [eligibility query](eligibility.md) for all relied-on files. Verify their library judgment identities, collection input digests and prior collection review identities before writing. Roll back if any fail or change. Skip unchanged decisions and evidence. Insert or update only reviewed rows, advancing the timestamp on change. On a conflict, roll back and requeue the affected work. Never promote screenings to reviews.
5. After commit, refresh affected index entries, gap lists and scope counts. Publish completed manifests atomically. If interrupted or a commit is uncertain, check batch UUIDs in PostgreSQL before retrying. Recover derived files from committed references. Treat unreferenced drafts as uncommitted. Report missing evidence rather than resetting progress. A read-only investigation can produce a draft but must not advance saved coverage.

## Finish and report

Use one outcome per eligible MD5 in reports. **Member** requires a confirmed link. **Standalone** requires a completed search with adequate evidence and no supported link. **Uncertain** requires a documented unresolved question after review. **Unreviewed** includes work that could not be attempted. Copy status and additional uncertain links remain independent. A saved collection decision alone does not establish that copies were compared. Track [copy checks](copies.md) in the supporting evidence and distinguish prior unchecked files from completed comparisons.

Reconcile the frozen total as withdrawals, deferred files, reviewed outcomes and unreviewed files, using disjoint counts. Separate files awaiting extraction, evaluation or current library review from eligible collection backlog. Report affected older files and outstanding collection or duplicate decisions separately. Show new-only progress separately from library-wide coverage. Count each MD5 once. Report copy comparisons separately by unique pair and count potential redundant files by distinct MD5. Give the numerator and denominator for every percentage. Do not claim full review while deferred eligible files remain.

Close the scope after every target is accounted for, candidate groups and duplicate leads have decisions or explicit uncertainties, and membership links, both coverage measures and gap lists reconcile. Report partial completion for blocked work. New arrivals belong to a future scope. An unchanged completed scope needs no fresh investigation.
