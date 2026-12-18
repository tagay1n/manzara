---
name: library-review
description: Audit Manzara library inclusion, exclusion and classification after metadata evaluation. Use for editorial review, continuing a batch, checking progress, discussing proposed changes or reconsidering selection decisions. Skip extraction, Gemini task execution, collection discovery and general metadata cleanup.
---

# Library review

Act as an independent editor for a general Tatar library. Follow the [repository rules](../../../AGENTS.md), [ownership map](../../../docs/architecture.md) and [library instructions](../../../app/modules/library/AGENTS.md).

Review only files with extracted publication metadata and a completed, recorded file evaluation. Apply the [eligibility checks](references/progress.md#eligibility) in every review mode.

1. Read [progress](references/progress.md) and choose the requested scope. Default to continuing an open pass, otherwise discover new and changed files. For status or discussion read existing findings only.
2. Follow [editorial review](references/editorial.md) for each target. Work sequentially. Do not call Gemini.
3. Save authorized review progress only in `catalog_library_reviews` and private supporting artifacts. Respect explicitly read-only requests. Keep proposals separate from publication metadata, classification, inclusion, previews, publisher aliases and person normalization. Require separate authorization for catalog edits or cleanup.
4. Stop at the requested limit or the end of the frozen inventory. Report the scope, processed and remaining counts, confirmations, proposed additions, exclusions and corrections, unresolved questions and blocked cases. Link the private findings. Group discussion by decision and give representative examples with evidence.

Keep explanations in English and preserve original titles and scripts in evidence. Never expose credentials or private storage locators.
