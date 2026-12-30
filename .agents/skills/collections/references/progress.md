# Progress and incremental review

Use PostgreSQL for review progress. Keep supporting research artifacts beneath `artifacts_root/durable/library/collections/` using the [storage contract](../../../../docs/operations.md#local-storage). Keep earlier investigations intact. Check the [deployed ledger contract](../../../../docs/database-reference.md#primary-tables-and-fields) before saving. If unavailable, report the blocker. Never substitute SQLite or an artifact ledger.

## Choose a mode

[File eligibility](eligibility.md) governs public collection work in every mode. Run [private duplicate review](duplicates.md) alongside full and incremental discovery, with its own frozen ISBN scope and separate counts. Keep those findings outside the public ledger. A dated historical report may use saved totals without opening cases. Recheck eligibility before reporting current coverage or discussing specific files.

| Request | Action |
| --- | --- |
| Initial investigation | Freeze the eligible MD5 inventory and its publication mapping. Seed from earlier findings. Queue all uncovered files and prior collections. |
| ISBN review only | Run [ISBN discovery](duplicates.md#discover-isbn-groups), freeze eligible groups and inspect complete direct matches privately. Leave public discovery progress unchanged. |
| Resume | Continue the latest unfinished scope from its last complete batch. Skip already reviewed evidence. Keep later arrivals outside that scope. |
| New arrivals only | Compare current eligible identities with the last saved inventory. Queue only unreviewed newly eligible MD5s, including files that became eligible through a fresh library judgment or regained eligibility. Compare with the index and one another. Keep older unrelated backlog separate. |
| Reassessment | Limit work to requested cases, specific new evidence challenging a decision or explicitly selected uncertain decisions. Record what changed. |
| Progress report | Read PostgreSQL decisions for the saved scope and check the matching evidence manifest. Report its date and scope. Refresh inventory only when requested. Do not change review state. |

If there is no baseline, explain that “new” cannot be determined. For a new-only request, use a supplied import list or ask for a baseline before investigating. If the index is incomplete, disclose its coverage and use targeted catalog lookups to check older candidates. For an initial or general continuation request, look for earlier reviews under `durable/library/`, including periodical inventories, newspaper follow-ups and numbered review directories.

Keep the original scope and its historical totals intact. On resume, check the selected batch and its supporting files, including entries frozen under earlier inclusion-only rules. Skip ineligible files and track withdrawals without resetting the queue. For a first new-only comparison against an inclusion-only baseline, distinguish older backlog from newly eligible files using prior eligibility evidence. If that distinction is unavailable, report the ambiguity and establish the first gated baseline without treating older backlog as arrivals.

## Check catalog membership

Use the [collection model](../../../../docs/catalog-model.md#collection-membership) from revision `20261221_0079`. For [issue title normalization](titles.md#what-to-normalize) use revision `20261222_0081` or later and read the membership’s cumulative number and dates alongside its position. For each target and directly relevant match, follow `catalog_documents.publication_id` through `catalog_collection_members` to `catalog_collections`. Retrieve every membership, including hidden groups when checking identity. Count visible collections by distinct `collection_id` with `include_in_library` true. Count reviewed files separately by MD5. Multiple memberships must never multiply the review queue.

For a new file of an existing publication, check its inherited memberships before proposing new links. For a new publication, compare matching titles, historical aliases, sections and gaps with the catalog. Keep a proposed link in the evidence until approved. Record the catalog ID alongside the research group ID when known. A private shortlist or a historical `member` outcome cannot establish a current link.

For periodical reassessments, build the candidate list **by eligible file before filtering by historical group decisions**. Compare prior issue evidence (including issue witnesses, compiled issues and supplements) with live memberships across grouped and standalone records. Include groups previously deferred as “Source only”, “One position” or “One holding”. A group can contain a clipping and an independently browsable issue. Two copies of one issue still establish one position. Neither an article type nor a completed member review settles the file's identity or proves the link was saved.

Verify the [file extent](relationships.md#newspapers-and-magazines) from the masthead, running heads, printed page sequence, references to absent pages and closing imprint where available. Record confirmed gaps separately from unknown extent. A watermark alone cannot distinguish a sampler from a whole issue. Refer selected pages to [library review](../../library-review/references/editorial.md#periodical-excerpts). Check for changes of date, numbering and masthead inside compilations before assigning a run or position.

Reconcile each candidate with **all** current memberships. For individual issues check `PublicationIssue`, a visible `periodical` with role `issue`, and the [printed issue details](titles.md#what-to-normalize). Check compiled issues separately for a matching `bound_volume` link. Account for each file as linked, proposed, withdrawn, ruled out with evidence or unresolved. Count distinct positions independently. Report missing, hidden or conflicting links, including when a lower-ID visible collection would displace the intended link in the [site export](../../../../app/modules/library/guidance/site-export.md#bundle-v1). Repeat this reconciliation after authorized edits and report remaining exceptions.

When the owner authorizes catalog edits, recheck eligibility and the affected rows immediately before saving. Apply only the approved changes in one transaction. Preserve unrelated memberships, stable IDs and visibility. Follow the model for kind, section, role, position, position status and sort order. Verify the affected rows after commit and refresh only the corresponding evidence and gap lists. Never replace the full catalog during incremental review.

### Assign historical periodical names

For each eligible issue in a public collections review, check the [membership and periodical history](../../../../docs/catalog-model.md#collection-membership) even when the publication title needs no correction. Work once per `(collection_id, publication_id)` with `role = 'issue'`. A new copy inherits the publication’s link. Keep incremental work to arrivals and directly affected matches.

1. Read the current `periodical_name_id` and that collection’s `catalog_periodical_names` rows. Verify the printed masthead using [issue evidence](evidence.md) and the [periodical history](relationships.md#newspapers-and-magazines). A title or year alone is insufficient. Resolve midyear changes, parallel branches and resumed names with issue-specific evidence such as dated numbering, an imprint or the publisher’s archive.
2. Reuse a matching link. With one verified run, automatically fill a null link with its `name_id`. Include it when saving a separately authorized new issue membership. For a proposed membership, record the proposed name alongside it. Leave ambiguous cases unassigned and flag conflicting existing links without overwriting them.
3. If the run is missing, document the name, supported boundaries and sources in private evidence. Propose additions or corrections to shared history separately. When authorized, save the period and verified assignments together under the catalog contract.
4. Record the MD5, publication, collection, name ID and decisive source in the evidence batch. Follow the [save safeguards](#bound-each-run-and-resume-safely), locking and rechecking the collection, membership and selected period before writing. Guard the update on a still-null link, bump the collection revision and timestamp in the same transaction, then verify the saved links. Report newly assigned, already linked and unresolved memberships separately. Keep read-only requests and focused handoffs within their original authority.

## Carry forward evidence

Use documented incomplete sets and pending recommendations as leads. Treat older internal and direct-link recommendations as archived. Do not load their full reports, refresh them or create a separate rejection index. For a new arrival, search file keys and qualifying gaps first. Retrieve only matching records. Leave checkpoints and referenced evidence intact. Reuse earlier gap evidence only for a qualifying set.

For new judgments, count only qualifying collections toward membership, including documented incomplete ones. A completed search finding only incidental relationships counts as standalone. A skipped relationship requires no separate record or uncertainty. Preserve independent copy and edition findings.

Read earlier summaries and structured tables together. Map IDs to current eligible files before using any earlier evidence. Apply the same restriction to supplied import lists, index matches and recovery after interruption. Reuse an explicit decision when the identity and supporting evidence still match. Publication-only references can establish bibliography but cannot identify which of several files was inspected. Preserve ambiguous mappings for review. Screening counts, aggregate matches and absence from a candidate list never establish standalone status.

Apply documented corrections only to the affected records or positions. Retain provenance for superseded conclusions. Resolve remaining conflicts from evidence or flag uncertainty. Compare old collection IDs with independently assessed groups, including renamed and rejected groups.

## Record the latest review in PostgreSQL

Use `catalog_collection_reviews` from revision `20261218_0078`. Join eligible files to reviews by MD5 with a left join. An absent review means unreviewed. Reuse all saved outcomes if eligibility returns. Never write placeholders. Look up publication IDs and existing memberships in the catalog. Review decisions do not edit those facts.

Keep only one row per reviewed MD5. Save `outcome` (member, standalone or uncertain), `evidence_batch` (UUID of the supporting evidence directory) and `reviewed_at` (database time). Keep runs, prose, source metadata, missing entries, duplicates of existing fields and history out of the table.

Metadata normalization never reopens collection or copy decisions. On resume use frozen MD5s and committed batch references. Ignore legacy metadata hashes and use the current eligibility query.

## Keep supporting artifacts small

- **Scope manifest** — Save the frozen inventory once per scope with the review mode, timestamp and predecessor. Use a lightweight eligible MD5 list to distinguish arrivals from older backlog, including files with no review row. Keep the last complete inventory separate from unfinished work.
- **batches/<UUID>/evidence.jsonl** — Write only changed findings keyed by MD5. Include rationale, source locators, conflicts, open questions, copy links and proposed corrections. Reference previous evidence when a finding changes. Keep referenced batches intact.
- **index.jsonl** — Maintain a searchable, rebuildable index of all eligible files, including standalone candidates. Combine catalog keys with research aliases, groups, memberships, positions, coverage and prior collection decisions. Preserve stable group IDs. Keep outcome and progress queries in PostgreSQL.
- **missing.jsonl** — Use one list for missing issues and gaps within held issues. Use `kind=edition` for an unlocated edition and `kind=content` for missing material. For a held issue, record the group ID, run, issue and cumulative number when known, affected publication and MD5, missing printed pages or parts, evidence with file locations, confidence and search terms. Seek the missing span or a complete copy. Keep one active entry per gap and link all partial copies. Never create missing catalog rows.
- **searches.tsv**, **partial-holdings.jsonl** and **coverage.tsv** — Keep the search row, matching files and per-file coverage consistent with the shared list and index. Check relevant gaps on new arrivals. Record resolving MD5s in the evidence and remove resolved spans from active searches. Preserve earlier evidence and assess [edition and content coverage](relationships.md#maintain-two-completeness-assessments) separately.

## Bound each run and resume safely

1. Save a scope ID, snapshot time, frozen target MD5s, review mode and ordered pending work. Compare eligible MD5s with committed keys. Fetch current evidence only for targets and candidate matches.
2. Search the index by aliases, title cores, identifiers, host, edition and position. Reopen an older decision only when specific new evidence could change it. Record the trigger. Deduplicate work by identity and evidence. Recompute just the affected groups and gaps. Keep pending work from earlier scopes in the manifest. Resume an interrupted new-only batch before advancing its baseline.
3. Recheck eligibility before using a file. Retire newly ineligible records from active membership and coverage, preserve history and flag affected groups. Track withdrawals separately from reviews.
4. For authorized saves, prepare the evidence batch first. In a short transaction lock the affected publication, document and library review rows in stable order. Repeat the [eligibility query](eligibility.md) for all relied-on files. Verify their library judgment identities, decisive facts used in this batch and prior collection review identities before writing. Roll back if any fail or change. Skip unchanged decisions and evidence. Insert or update only reviewed rows, advancing the timestamp on change. On a conflict, roll back and requeue the affected work. Never promote screenings to reviews.
5. After commit, refresh affected index entries, gap lists and scope counts. Publish completed manifests atomically. If interrupted or a commit is uncertain, check batch UUIDs in PostgreSQL before retrying. Recover derived files from committed references. Treat unreferenced drafts as uncommitted. Report missing evidence rather than resetting progress. A read-only investigation can produce a draft but must not advance saved coverage.

## Finish and report

Use one outcome per eligible MD5 in reports. **Member** requires a confirmed link. **Standalone** requires a completed search with adequate evidence and no supported link. **Uncertain** requires a documented unresolved question after review. **Unreviewed** includes work that could not be attempted. Copy status and additional uncertain links remain independent. A saved collection decision alone does not establish that copies were compared. Track [copy checks](copies.md) in the supporting evidence and distinguish prior unchecked files from completed comparisons.

Reconcile the frozen total as withdrawals, deferred files, reviewed outcomes and unreviewed files, using disjoint counts. Separate files awaiting extraction, evaluation or completed library review from eligible collection backlog. Report affected older files and outstanding collection or duplicate decisions separately. Show new-only progress separately from library-wide coverage. Count each MD5 once. Report copy comparisons separately by unique pair and count potential redundant files by distinct MD5. Give the numerator and denominator for every percentage. Do not claim full review while deferred eligible files remain.

Close the scope after every target is accounted for, candidate groups and duplicate leads have decisions or explicit uncertainties, and membership links, both coverage measures and gap lists reconcile. Report partial completion for blocked work. New arrivals belong to a future scope. An unchanged completed scope needs no fresh investigation.
