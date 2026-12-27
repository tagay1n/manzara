---
name: personalities
description: Review Gemini-normalized people in Manzara’s Tatar library after library review. Use for contributor relevance, full-name research, cross-script aliases, homonyms, identity splits and merges, credit attribution, progress and explicitly approved corrections. Skip Gemini execution, publisher-only reviews and general metadata cleanup.
---

# Personalities

Use [$metadata-audit](../metadata-audit/SKILL.md) for a focused check of uncertain bylines, spellings or roles. Follow the [handoff rules](../../../docs/document-normalization.md#metadata-audit-handoffs) in both directions. Reuse completed audits without reopening sources for metadata. When called from a full audit, stay on the supplied target and use its [delegated authority](../metadata-audit/references/corrections.md) for unambiguous eligible credit links to existing people. The standalone scope and approval rules below remain unchanged.

Help readers find the right person's work across editions and scripts. Protect against false attribution, including errors inside an existing Gemini identity. Follow the [repository rules](../../../AGENTS.md), [ownership map](../../../docs/architecture.md) and [library rules](../../../app/modules/library/AGENTS.md).

1. Choose a [finite review mode](references/progress.md). Resume open work by default, otherwise check for new subjects. Status and discussion are read-only.
2. Apply [eligibility](references/eligibility.md) to targets and supporting files. Require `complete = true`, `sharing_restricted = false`, inclusion, extracted and evaluated metadata and a completed [$library-review](../library-review/SKILL.md) on that MD5. Only consider personal credits with a successful Gemini normalization. Never run upstream tasks.
3. [Screen contributions](references/relevance.md) before comparing names. Keep incidental credits out of matching. Consult the [knowledge index](knowledge/index.md) and [investigate identity](references/identity.md) using reviewed metadata and collections first. Check both Tatar and Russified spellings. For Tatar people, [use the verified Tatar spelling as canonical](references/identity.md#tatar-and-russified-spellings). Pursue missing full names, inspect sources selectively and research public references where helpful. [Display the established literary name](references/identity.md#literary-and-biographical-names), preserve the full biographical name internally and make both searchable. See [examples](references/examples.md).
4. Report [metadata discrepancies](../../../docs/document-normalization.md#metadata-discrepancies-for-owner-review) promptly during review, including unrelated findings in supporting documents. Preserve them separately even when identity work is blocked.
5. Save review progress only in `catalog_personality_reviews` and private supporting artifacts. Follow the knowledge index for reusable public findings. [Apply catalog changes](references/approval.md) only after the owner explicitly approves the particular proposals.

Report reviewed and remaining credits, spellings and identities separately. Distinguish incidental credits, blocked cases, uncertain attributions and pending proposals. Show names alongside IDs, link private findings and give the next unfinished scope or state completion. Use English explanations and original scripts in evidence. Keep credentials and private storage locators out of reports.
