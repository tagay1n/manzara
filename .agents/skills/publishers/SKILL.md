---
name: publishers
description: Review reader-facing publisher navigation and normalize publisher identities, aliases and publication credits in Manzara’s Tatar library after library review. Use for new publishers and spellings, renames, historical imprints, mergers, host attribution, progress, recommendations and explicitly requested corrections. Skip general metadata extraction.
---

# Publishers

Use [$metadata-audit](../metadata-audit/SKILL.md) for a focused check of a disputed imprint, host or edition. Follow the [handoff rules](../../../docs/document-normalization.md#metadata-audit-handoffs) in both directions. Reuse completed audits without reopening sources for metadata. When called from a full audit, stay on the supplied target and use its [delegated authority](../metadata-audit/references/corrections.md) for verified occurrence-level links to existing publishers. The standalone scope and approval rules below remain unchanged.

Start with the reader’s question. Would someone choose this publisher to find more works, and what would they discover beyond an existing collection? Follow the [reader criteria](references/navigation.md) for each identity. Preserve factual credits independently from navigation recommendations. For [renames](../../../docs/document-normalization.md#historical-publisher-names), keep the edition imprint and resolve documented continuity to one publisher. Check the edition year against confirmed name history. Follow the [repository rules](../../../AGENTS.md), [ownership map](../../../docs/architecture.md) and [library rules](../../../app/modules/library/AGENTS.md).

**Only use included documents with `sharing_restricted = false`, extracted publication metadata, recorded file evaluation and a completed [$library-review](../library-review/SKILL.md) judgment on that same MD5.** Apply the [eligibility query](references/eligibility.md) to all three queues in every mode. A reviewed sibling never qualifies another file. Never run upstream tasks or change their judgments to obtain coverage.

1. Read [progress](references/progress.md) for mode, scope and checkpoints. Default to continuing an open pass, otherwise discover unreviewed subjects. Keep status and discussion read-only.
2. Follow [methodology](references/methodology.md) and the [shared publisher rules](../../../docs/document-normalization.md#publisher-normalization). Start with metadata and [existing evidence](references/evidence.md). For collection members, [compare imprints over time](references/methodology.md#compare-imprints-within-a-collection). Only [inspect the original through the cache](../../../docs/document-normalization.md#review-one-document) when a material question remains. Consult [examples](references/examples.md) for ambiguous decisions.
3. Save completed investigations and recommendations in `catalog_publisher_reviews` and private supporting artifacts. Respect read-only requests. Apply the [standing printing-only approval](../metadata-audit/references/corrections.md#printers-credited-as-publishers) in authorized reviews. Other catalog edits require specific owner approval. Do not write to another review queue as a shortcut.
4. Report coverage separately for identities, observed spellings and publications. Give the next unfinished scope or state that the pass is complete. List pending corrections, open questions and blocks separately. Record and report [metadata discrepancies](../../../docs/document-normalization.md#metadata-discrepancies-for-owner-review) even when unrelated to the publisher. Link the private findings.

Use English for explanations. Keep original spellings and scripts. Always show a publisher’s name alongside its ID.

Metadata edits and normalization alone never reopen completed decisions. Reconsider specific cases only on owner request or concrete new evidence that challenges a finding. Record the reason and preserve prior evidence.
