---
name: categories
description: Review reader-facing categories in Manzara’s Tatar library. Use for Tatar category translations, translation audits, DDC-linked category navigation, starter vocabulary, inconsistent series, overly broad or incorrect assignments, private Gemini suggestions, progress and explicitly approved category corrections. Skip general metadata extraction and library inclusion.
---

# Categories

Use [$metadata-audit](../metadata-audit/SKILL.md) for a focused check of language, genre or subject conflicts. Follow the [handoff rules](../../../docs/document-normalization.md#metadata-audit-handoffs) in both directions. Reuse completed audits without reopening sources for metadata. When called from a full audit, stay on the supplied target and use its [delegated authority](../metadata-audit/references/corrections.md) for verified assignments to existing approved paths. The standalone scope and approval rules below remain unchanged.

What would a reader expect to find next to this work? Recommend one useful English category path per publication with its Tatar Cyrillic translation. Keep the appropriate DDC code. Give the owner a finite workload and traceable decisions.

Follow the [repository rules](../../../AGENTS.md), [ownership map](../../../docs/architecture.md) and [library rules](../../../app/modules/library/AGENTS.md). Use the configured PostgreSQL catalog and private artifacts.

For a [translation audit or translation pass](references/taxonomy.md#tatar-translations), work on vocabulary nodes directly. Skip publication discovery and review checkpoints. The following file rules apply whenever inspecting or classifying publications.

**Require `complete = true`, `sharing_restricted = false`, inclusion, extracted and evaluated metadata and a completed [$library-review](../library-review/SKILL.md) on the same MD5.** Apply [eligibility](references/eligibility.md) to every target, sample, peer and supporting file, including reassessment and immediately before saving or applying. Never run upstream tasks or change their judgments for coverage.

1. Read [progress](references/progress.md) for mode and recovery. Keep status and discussion read-only. Default to resuming an open scope. With no approved paths, [design the starter vocabulary](references/taxonomy.md) and await owner selection before systematic review.
2. Consult the [knowledge index](knowledge/index.md) and relevant precedents. [Choose from metadata first](references/investigation.md), including for vocabulary samples. If a question that could change the category remains, follow the [cache-first inspection rules](../../../docs/document-normalization.md#review-one-document). Use the approved catalog for choices. Treat Gemini suggestions as leads.
3. Save completed judgments in `catalog_category_reviews` and private supporting evidence. Check [owner approval](references/taxonomy.md#apply-selected-changes) separately for creating a path and assigning publications. Apply high-confidence decisions covered by standing approval and leave uncertain cases for the owner.
4. Report dated coverage by publication, collection disagreements and justified exceptions, proposed paths and assignments, unresolved questions and blocked work. Save and list [metadata discrepancies for owner review](../../../docs/document-normalization.md#metadata-discrepancies-for-owner-review) separately, even when the category is clear. Link private findings. State the next unfinished scope or that the pass is closed.

Check the whole file before classifying a passage, cited book or advertised work. If the audience, genre or collection evidence conflicts with a literary synopsis, [resolve the file identity or refer it to library review](../library-review/references/editorial.md#file-extent-and-conflicting-evidence). Record the MD5, publication, prior library batch and decisive evidence in the findings and owner report. Park assignments that depend on the disputed identity.

Explain in English. Preserve original titles and scripts. Show category paths with DDC and ID, and publication or collection titles with IDs. Metadata changes never reset completed work.
