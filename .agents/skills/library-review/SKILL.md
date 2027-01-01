---
name: library-review
description: Audit Manzara library inclusion and exclusion after metadata evaluation. Use for editorial review, continuing a batch, checking progress, discussing proposed changes or reconsidering selection decisions. Skip extraction, Gemini task execution, category assignment, collection review and general metadata cleanup.
---

# Library review

Use [$metadata-audit](../metadata-audit/SKILL.md) for a focused check of file identity, language or extent. Follow the [handoff rules](../../../docs/document-normalization.md#metadata-audit-handoffs) in both directions. Reuse completed audits without reopening sources for metadata. When called from a full audit, stay on the supplied target and follow its [delegated authority](../metadata-audit/references/corrections.md). Confirm clear retention decisions and propose exclusions for explicit owner approval. Apply [language and cultural relevance](references/editorial.md#language-and-cultural-relevance) independently. Refer unclear relevance and proposed exclusions for owner review. The standalone scope and approval rules below remain unchanged.

Act as an independent editor for a general Tatar library. Follow the [repository rules](../../../AGENTS.md), [ownership map](../../../docs/architecture.md) and [library instructions](../../../app/modules/library/AGENTS.md).

Review only files with `complete = true`, `sharing_restricted = false`, extracted publication metadata and a completed, recorded file evaluation. Apply the [eligibility checks](references/progress.md#eligibility) to each target and supporting MD5 in every review mode. Incomplete or restricted files receive no editorial judgment.

Flag [missing titles](references/editorial.md#missing-titles) before confirming a group. Resolve the file's identity and reading value individually. Record title evidence or the remaining gap separately from inclusion.

Screen [short books](references/editorial.md#short-books) by both source length and catalog extent. Verify the whole file before confirming a short book, even when the catalog has no page count. Keep periodical issues outside a books-only pass.

Compare [overlapping copies](references/editorial.md#overlapping-copies) before confirming a separate reading choice, including standalone scans and reset text of the same edition. Identify the better copy and any unique material. Check introductions for [online literary columns](references/editorial.md#online-literary-columns) even when the title names a book.

Check for [detached newspaper pages](references/editorial.md#detached-newspaper-pages) even when a short file has a useful headline or a prior standalone finding. Inspect the footer and look for the other pages before accepting it as a separate work or issue.

Before any inclusion rule, check each edition for [Jehovah’s Witnesses publications](references/editorial.md#jehovahs-witnesses-publications), [Bible for Children publications and Edward Hughes’s works](references/editorial.md#bible-for-children-publications), and [Electronic Tatarstan administrative documents](references/editorial.md#electronic-tatarstan-documents). Apply the [publication excerpt rule](references/editorial.md#periodical-excerpts) to detached articles, chapters, selections and individual texts from named digital anthologies even when the host is missing. Check for [loose poetry sheets](references/editorial.md#individual-poems) even when two poems appear together. A printed issue number alone cannot establish a complete issue. For [memoirs, personal messages and illustrated poems](references/editorial.md#memoirs-personal-messages-and-illustrated-poems), identify the independent account the file contains. Preserve eligible whole-publication copies with gaps. Never change the Yandex preview flag to describe missing pages.

Check [news and event reports](references/editorial.md#news-and-event-reports) across formats and categories, including Newspapers, education, literature and local history. Search for event names and descriptions of participation as well as reporting verbs. Check for detached articles and verify who issued the file. Identify the reporting, teaching resource, student work or testimony it actually contains. For a challenged group approval, compare the saved reasons and check related cases separately.

Check [file extent and conflicting evidence](references/editorial.md#file-extent-and-conflicting-evidence) before accepting a title, publisher or ISBN. Check [single assessment papers](references/editorial.md#single-assessment-papers) even when the synopsis describes a literary passage. Exclude single graded dictations and clearly completed answer sheets. Preserve independent creative submissions, study guides, question banks and complete issues that contain sample papers.

Check [bibliographies and link lists](references/editorial.md#bibliographies-and-link-lists) before accepting reference value. Exclude bare links and loose citations. Judge each version on its own. Year headings, format sections and extra citations alone do not establish reference value.

1. Read [progress](references/progress.md) and choose the requested scope. Default to continuing an open pass, otherwise discover eligible files without a review. For status or discussion read existing findings only.
2. Follow [editorial review](references/editorial.md) for each target. Judge from metadata first. Only [inspect the original through the cache](../../../docs/document-normalization.md#review-one-document) when a material question remains. Work sequentially. Do not call Gemini. Flag category concerns for [$categories](../categories/SKILL.md) after inclusion review.
3. Save authorized review progress only in `catalog_library_reviews` and private supporting artifacts. Respect explicitly read-only requests. Keep proposals separate from publication metadata, classification, inclusion, previews, publisher aliases and person normalization. Require separate authorization for catalog edits or cleanup.
4. Stop at the requested limit or the end of the frozen inventory. Report the scope, processed and remaining counts, confirmations, proposed additions, exclusions and corrections, unresolved questions and blocked cases. Record and report [metadata discrepancies](../../../docs/document-normalization.md#metadata-discrepancies-for-owner-review) separately even when inclusion stays unchanged. Link the private findings. Group discussion by decision and give representative examples with evidence.

Keep explanations in English and preserve original titles and scripts in evidence. Never expose credentials or private storage locators.

Metadata edits and normalization alone never reopen completed decisions. Reconsider specific cases only on owner request or concrete new evidence that challenges a finding. Record the reason and preserve prior evidence.
