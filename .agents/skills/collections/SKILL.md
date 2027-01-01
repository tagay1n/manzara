---
name: collections
description: Discover and review bibliographic collections in Manzara’s Tatar library. Use for series, historical periodical names and issue assignments, consistent publication titles, Tatar Cyrillic title corrections, editions, duplicate detection, ISBN conflicts and cleanup reviews, preferred copies, missing issues, progress reports, or checking new arrivals against past reviews. Skip generic programming collections.
---

# Collections

Use [$metadata-audit](../metadata-audit/SKILL.md) for a focused check of uncertain PDF titles, issue details or editions. Follow the [handoff rules](../../../docs/document-normalization.md#metadata-audit-handoffs) in both directions. Reuse completed audits without reopening sources for metadata. When called from a full audit, stay on the supplied target and use its [delegated authority](../metadata-audit/references/corrections.md) for publication titles, verified links to existing collections and issue details, without starting duplicate or ISBN discovery.

Review the owner's library as a bibliographer. Give the owner traceable findings, a finite workload and a way to resume in a fresh conversation.

Maintain collections that help readers navigate, including documented incomplete sets that would do so with further holdings. [Publish verified periodicals from the first issue](references/relationships.md#single-file-collections). Skip incidental relationships and direct book links. Keep file checkpoints, duplicate screening and edition identification independent of collection membership. For new arrivals, retrieve matching evidence only.

Apply the [language significance rules](../../../app/modules/library/guidance/metadata.md#extraction-evidence-and-validation) independently to each issue, supplement and edition. Do not copy a neighboring issue’s language or infer it from a historical title. Record smaller contributions privately with page locators. Refer disputed tags to metadata audit and [cultural relevance](../library-review/references/editorial.md#language-and-cultural-relevance) to library review. Retain membership and numbering when correcting language alone.

## Choose the task

Read [progress](references/progress.md) first. **Require `complete = true` on every MD5, including supporting files, private duplicate comparisons and ISBN candidates.** For public collection work also require inclusion, `sharing_restricted = false`, extracted publication metadata, recorded file evaluation and a completed [$library-review](../library-review/SKILL.md) judgment on that same MD5. Apply [file eligibility](references/eligibility.md) before use and immediately before saving. For “continue”, resume the open review. For a status request, report saved coverage without starting a review.

Use [private duplicate review](references/duplicates.md) for all duplicate candidates, including restricted or excluded peers. This skill owns ISBN discovery and resolution. Discover conflicts directly from the catalog during full, incremental or dedicated ISBN investigations. For “new only”, limit editorial review to arrivals, new conflicts and directly affected matches. A shared ISBN alone proves neither duplication nor collection membership. During authorized investigations close proven keep-all ISBN cases with `cleanup keep-all`. Bring proposed removals, material quality losses and unresolved cases to the owner in groups.

For investigations, check the [knowledge index](knowledge/index.md) and consult matching entries before repeating historical research. Use them to interpret the item, then follow [methodology](references/methodology.md). Screen each target for [duplicate copies](references/copies.md), including standalone works. Check earlier keep-both decisions across both files, even when only one has an ISBN. Compare printed sides or ordered text when PDF layouts differ. Keep every eligible edition and printing. Recommend a preferred copy per format only within the same edition, printing and unit. Preserve useful alternatives and require separate authorization for cleanup. Consult [relationship rules](references/relationships.md) when assigning positions or assessing gaps, [evidence](references/evidence.md) when weighing sources, and [examples](references/examples.md) for ambiguous cases.

Start with metadata and prior findings. Only [inspect originals through the cache](../../../docs/document-normalization.md#review-one-document) when a question in the requested review still needs evidence, such as issue identity, copy equivalence or scan quality. Record metadata discrepancies encountered along the way. Do not open more documents or revisit historical proposals solely to audit metadata unless the owner explicitly requests that review.

For every periodical duplicate screen, [check repeated year–issue combinations and overlapping issue numbers](references/copies.md#screen-periodical-issues). Both checks are mandatory in full, incremental and targeted periodical reviews.

When a full or incremental audit includes books, [screen for duplicates across the book inventory](references/copies.md#screen-books-across-the-catalog). Include ungrouped books and unresolved earlier comparisons across publication IDs. In incremental work compare changed or newly eligible files with the existing book inventory.

For [every duplicate decision](references/copies.md#recommend-retention), preserve useful content first, then prefer an unrestricted copy over a restricted one, then compare visual quality. OCR may help compare copies but carries no weight in retention. Check both records for verified metadata worth preserving.

When the owner authorizes automatic decisions for a book review, record the scope and permitted changes in its private manifest. On continuation, honor that instruction within the same review unless the owner changes it. Apply high-confidence recommendations without asking again only after direct comparison confirms the same edition, printing, unit and format, a clear preferred copy and no loss of useful content. A screening score alone is insufficient. Apply only authorized, source-verified metadata corrections. Report saved decisions together and bring unresolved conflicts, protected fields and meaningful tradeoffs to the owner. Preserve distinct editions, originals, selection and MD5 entries. This authorization never covers permanent cleanup.

Before excluding or retiring approved ISBN or other duplicates, [reconcile the retained publication](references/copies.md#reconcile-confirmed-duplicates-before-retirement). Resolve conflicts against the retained copy. Keep its own file artifacts and never archive the discarded metadata. Metadata approval does not resume paused file cleanup.

During public collection reviews [compare titles, credits and imprints across the collection](references/methodology.md#compare-collection-members-over-time). Automatically [correct publication titles](references/titles.md) for eligible targets. Write verified Tatar titles in modern Tatar Cyrillic, including standalone works. Check shared names and numbering against the same collection run. Keep other languages untranslated. Report changes and group uncertainties for discussion. Refer imprint discrepancies to [$publishers](../publishers/SKILL.md) and disputed author or editor roles to [$metadata-audit](../metadata-audit/SKILL.md).

During full and incremental public reviews, [assign historical periodical names](references/progress.md#assign-historical-periodical-names) to verified issues in scope, including new arrivals. Automatically fill missing links to reviewed names when the evidence is unambiguous. Use the [periodical naming rules](references/relationships.md#newspapers-and-magazines) when proposing a collection title. Renaming an existing collection requires separate approval.

Check newspapers and magazines for issues distributed as separate page files. Compare mastheads and editorial footers with related files before counting a single sheet as an issue.

Compare source observations with the existing library evidence. When an apparent book is only an imprint leaf or a story is a graded passage, [flag the conflict for library review](../library-review/references/editorial.md#file-extent-and-conflicting-evidence). Record the MD5, publication, prior library batch and decisive locator in the findings and owner report. Report the conflict even for standalone files. Leave inclusion changes to the editorial review.

Apply the [publication excerpt rule](../library-review/references/editorial.md#periodical-excerpts) before counting holdings or confirming standalone status. Check [periodical names in publisher credits](../library-review/references/editorial.md#periodical-names-in-publisher-credits) even when the catalog shows a book with no host. Flag detached articles, chapters, proceedings papers and individual texts in named digital anthologies for editorial exclusion even when the source is missing. Preserve verified leads for the whole publication. Keep eligible issues and volumes with page gaps. Keep withdrawals outside the duplicate and archive queues.

Use the [current catalog](references/progress.md#check-catalog-membership) for approved collections and publication memberships. Report proposed changes separately from saved relationships. Standing approval covers publication title corrections and filling missing masthead links on verified issue memberships. Creating a membership or changing shared name history requires separate authority.

## Keep these boundaries

**Keep identifiable issues with confirmed or suspected page gaps accessible without individual approval.** Preserve their metadata, collection role, issue number, inclusion and selection. Record page gaps and confidence only in [private collections evidence](references/progress.md#keep-supporting-artifacts-small). Keep this information out of the database and public export. Follow the [coverage rules](references/relationships.md#maintain-two-completeness-assessments) when comparing new copies. Do not reopen an unchanged gap for discussion.

**Never edit `catalog_documents.complete` in this skill.** Yandex Disk sync uses this flag to identify limited previews. Keep the existing eligibility checks for every file.

- Follow the repository [instructions](../../../AGENTS.md) and [ownership map](../../../docs/architecture.md). Read the catalog in read-only transactions. Keep status reports and explicitly read-only investigations free of database writes. Never run upstream tasks or alter eligibility or editorial judgments to qualify a file.
- Save public review checkpoints only in `catalog_collection_reviews`. Use the guarded [ISBN commands](../../../docs/document-cleanup.md#review-commands) to refresh `library_isbn_duplicate_reviews` and save verified keep-all decisions. Keep supporting evidence and missing lists under the configured `artifacts_root`. Keep credentials, private locations, source files and review data out of Git. Separate correction recommendations from catalog changes. Require separate authorization for all other database mutations.
- Allow multiple memberships. Except for verified periodicals, recommend a public collection only when it provides meaningful navigation between distinct holdings for a reader.
- Preserve the original Tatar titles and scripts in private evidence. Write explanations in English. Distinguish files, publications, numbered positions and readable content in every count.

Close with coverage, changes since the previous checkpoint, copy recommendations, uncertainties, gaps worth searching for and links to the saved findings. Record and report [metadata discrepancies](../../../docs/document-normalization.md#metadata-discrepancies-for-owner-review) separately, including those found in supporting files. State the next unfinished scope or that the selected review is complete.

Metadata edits and normalization alone never reopen completed decisions. Reconsider specific cases only on owner request or concrete new evidence that challenges a finding. Record the reason and preserve prior evidence.
