---
name: metadata-audit
description: Audit and correct metadata for included Manzara library PDFs, including missed languages, publication identity, credits, relationships and inclusion. Use for finite PDF audit passes, dates-only reviews, progress, explicit reaudits or focused PDF checks requested by another editorial skill. Leave ordinary single-domain review to its specialist.
---

# Metadata audit

Follow the [repository rules](../../../AGENTS.md), [ownership map](../../../docs/architecture.md) and [Library rules](../../../app/modules/library/AGENTS.md). Work sequentially. Never run Gemini, extraction, evaluation or cleanup.

1. Choose the [mode and inventory](references/progress.md). **Only audit original PDFs** (`application/pdf`), including for focused checks and reaudits. Require included, evaluated files with metadata, even before local library review. **Never revisit an audited MD5 without explicit owner direction.** Status and discussion are read-only.
2. For **dates only**, follow [work and edition dates](references/dates.md) in a separate scope. Stop after that workflow. Leave full passes and specialist queues untouched. For a [focused handoff](../../../docs/document-normalization.md#metadata-audit-handoffs), answer only the caller's question. Return evidence and any correction to its owner. Do not start a pass, call another skill or advance full-audit coverage.
3. For each full target, [inspect the edition](references/investigation.md). Verify the whole language list independently of extraction. Check [composition and edition dates](references/dates.md) even when the publication year looks plausible. Establish the file's identity and reading value with [$library-review](../library-review/SKILL.md). Complete missing judgments before downstream work.
4. Use the [specialist handoffs](references/investigation.md#specialist-decisions) for eligible subjects. Automatically apply [verified Tatar Cyrillic and collection title corrections](../collections/references/titles.md) to full audit targets. Keep other languages untranslated. Check [historical publisher credits](../../../docs/document-normalization.md#historical-publisher-names) against the edition year while retaining the printed name. Reuse shared page notes. Respect each specialist's eligibility, evidence and checkpoint requirements.
5. Apply [authorized corrections](references/corrections.md), including the [minimum age rule](references/corrections.md#minimum-age), and [checkpoint the result](references/progress.md#commit-and-recover). Judge language independently of library relevance. Use the [owner decision rules](references/corrections.md#owner-decisions) for uncertain cultural relevance and any proposed exclusion. Keep working on independent targets.
6. On pause, limit or exhaustion, reconcile the frozen scope. Report corrections by field, linked identities and memberships, inclusion decisions, outstanding proposals and blocks. Link private evidence and receipts, and state what remains or that the pass is closed.

For every fresh investigation, including a focused check, [compare upstream metadata for that MD5 when available and use Manzara's verified source document cache](references/investigation.md#evidence). Use saved findings alone for completed audits unless the owner explicitly requests another inspection.

Use English explanations, preserve source spellings in evidence and pair names with IDs. Keep credentials, private locators, full pages and raw model responses out of reports and findings.
