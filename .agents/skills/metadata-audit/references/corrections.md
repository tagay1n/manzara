# Correct verified discrepancies

A requested [dates-only pass](dates.md) grants the same evidence, protection and transaction rules for composition and edition dates alone. Use its independent checkpoint. A focused lookup or request for examples stays read-only.

## Full audit authority

The owner's full-audit instruction delegates the following high-confidence actions for frozen targets. Record the grant and subsequent limits in the manifest. Honor narrower requests and revocations immediately. Focused checks and status requests grant no edits. Standalone specialists follow their own approvals, including the separate title grant for public collection reviews.

Automatically apply supported, non-disruptive corrections without asking about each group. This includes filling verified gaps and correcting factual errors while preserving the original readings in evidence. Require explicit owner approval before excluding documents, removing metadata outside the standing decisions below, dropping a credit or relationship, merging records or making other disruptive changes. Check the entire resulting change, including fields that normalization would clear. Defer the dependent edit if information would be lost. Apply independent safe corrections and report what remains.

- Correct unprotected bibliographic facts supported by the edition. Apply the [publication title rules](../../collections/references/titles.md) to the current target. Record the printed form, prior name, new name, locator and any collection precedent before saving. A Cyrillic catalog title leaves the source language tags intact.
- Preserve raw contributor names except for the [issue editor correction](#issue-editor-corrections) below. Preserve credit order, unrelated fields and provenance. Reconcile the description with a changed primary language.
- Resolve an unconfirmed credit to one existing active, verified publisher or person when the relevant specialist's criteria are met. Preserve the observed spelling even when a publisher has since changed its name. Never create or change shared publisher name history under occurrence-level authority. A matching alias alone is insufficient. Limit the change to the specific occurrence. Never propagate it across a spelling.
- Link a publication to verified existing collections, including multiple memberships and supported issue details. Follow the [membership contract](../../../../docs/catalog-model.md#collection-membership). Preserve existing ordering and unrelated members. Bump affected collection revisions. Apply an existing approved [category assignment](../../categories/references/taxonomy.md#apply-selected-changes) only when path and DDC are established.
- Confirm retention under [library review](../../library-review/references/progress.md). Propose exclusions for owner approval. For an explicitly approved exclusion preserve prior inclusion, method and review batch in evidence. Change inclusion and evaluation method together only for an actual decision change. Attribute the new method to the delegated audit. Keep the document, selection, sharing and completeness flags intact.

## Standing language decision

For this and subsequent periodical groups, automatically apply all supported [language corrections](investigation.md#determine-languages-independently) without individual approval. Add, remove, replace or reorder language and script tags. When the primary language changes, update the description in the same transaction to match its language and script while preserving its meaning. This includes Russian catalog descriptions when Russian is primary.

Keep the prior values, page evidence and reasons privately. Verify the resulting metadata and language facets. Respect protections and existing review checkpoints. Investigate uncertain cases and defer only unresolved changes. This grant leaves inclusion, selection, unrelated fields and read-only requests unchanged.

## Standing issue decisions

The owner approves these specific corrections in this and future groups. Apply them during authorized reviews and when asked to apply saved findings. Keep status and discussion read-only. Do not reopen completed audits merely to apply a new policy. Record the original normalized values and ordered children in private evidence before changing the catalog. Retain the source review UUIDs, verify the resulting projection and link a receipt.

- For a verified individual issue with a confirmed membership, convert Book to PublicationIssue. First reconcile any issue numbering, year and cumulative number in bookEdition with the structured issue fields. Preserve a genuine edition statement, ISBN conflict or uncertain numbering for discussion. Keep numberOfPages on the issue. When bookEdition repeats structured issue numbers, retain the original value in the private evidence and clear bookEdition. Preserve illustrator credits as Illustrator contributor groups with the same IDs, names, order, entity links, protections and resolutions. Defer a conversion that would lose a credit.
- Apply the minimum age and incorrect source-work rules below. A missing title alone does not prove a false reference.
- Apply the printing-only rule below, including confirmed links where the identity and resolution stay intact. Defer duplicate printer credits that would require consolidation.
- Follow the [shared spelling approval](../../personalities/references/approval.md#standing-spelling-decision) for verified aliases.

These decisions do not authorize any document removal, exclusion, identity merge or unrelated field removal.

## Incorrect source-work relationships

During a full audit the owner authorizes removing an unprotected `isBasedOn` from a periodical issue when the entire reference describes only the serial's former title, the issue itself, a publication or subscription website, or a contributor to an individual item. Verify the reference against the issue's masthead, contents and relevant text. A similar title, a URL or an author match alone is insufficient.

Keep genuine source works, including originals of translations or adaptations. Defer mixed references, uncertain derivations and cases where removal would lose an independent credit or historical title evidence. Record the original reference, ordered children and supporting locations privately. Remove only the erroneous reference and its owned rows. Verify that publication credits, serial history, memberships, host and unrelated metadata remain intact. This grant does not reopen completed audits.

## Printers credited as publishers

Follow the [library rule for printers and issuers](../../../../docs/document-normalization.md#establish-the-publishing-role). During a full audit, when the current publisher is explicitly credited only for printing and the issuer is unknown, move the credit, including a confirmed credit with unchanged identity and resolution, to a `Printer` contributor role and leave `publisher` empty. Keep the credit ID, name, entity link and resolution. Append the role after existing contributors. If the printer is already recorded separately, defer any removal or consolidation that would lose a credit.

When the edition explicitly identifies a separate issuer, verify both lines. For an unprotected, unconfirmed occurrence, retain the publisher slot and ID for the corrected issuer and preserve the printer as a separate `Printer` credit. Check the [publisher evidence](../../publishers/references/methodology.md#publisher-name-history), dates and exact issuer spelling against a confirmed alias of an existing active publisher. A nearby issue can corroborate an attribution but cannot establish it alone.

Record the original credit and page evidence privately. Verify the printer role, the absence or supported historical spelling of the publisher, and all unrelated credits in the projection. Keep shared identities, aliases and name history intact. Defer disputed roles, incomplete imprints, uncertain matches and pending proposals. Preserve all protections. For periodical groups, automatically apply the [standing publisher and printer decision](../../publishers/references/methodology.md#apply-requested-changes), including confirmed role corrections. Outside that grant the standing printing-only approval covers a role change only. Require specific owner approval for other changes to confirmed credits or protected fields. A policy change never reopens a completed audit.

## Redundant organizational authors

The owner authorizes automatic removal of a redundant organizational author on an individual periodical issue during a full audit. Verify that the masthead or imprint identifies the organization as the issuing body, the same organization has a confirmed publisher credit on this issue, and the issue provides no independent evidence of whole-issue authorship. Matching names alone are insufficient. Preserve both roles when the organization also authored the issue. Defer ambiguous cases.

Ordinarily remove only an unprotected, unconfirmed author occurrence. Preserve its spelling, ID, role, position, prior links and supporting pages in private evidence. Check dependent reviews before removal. Preserve the publisher credit, its historical wording, all other credit IDs and ordering, article bylines and reference authors. Omit the author field if no authors remain. Verify the resulting publication and links. This approval does not change shared identities, authorize publisher replacements or reopen audited documents.

### Organizational authors credited as founders

During a full audit, check for a founder role before removing a redundant author. The owner authorizes automatic correction even for a confirmed author when the author and confirmed publisher are the same active, verified organization. Require an explicit founder or re-founder statement in this issue's masthead or imprint, independent support for publishing responsibility and no evidence of whole-issue authorship. Preserve the exact founding statement and page privately. A shared spelling, a related printer or another issue cannot establish the role.

- If this organization has no founder credit, move its issue-level author credit to a `Founder` contributor role after the existing contributors. Keep the credit ID, printed spelling, entity link and resolution. Preserve the order of the remaining authors and omit the author field if empty.
- If a single matching founder credit already exists, keep its ID and spelling. Confirm its link to the same organization if unassigned, then remove only the redundant organizational author in the same transaction. Never add a duplicate founder.

Verify the publisher, printer, article bylines, reference authors and all unrelated credits remain unchanged. Defer protected changes, dependent reviews, competing links, ambiguous roles and pending proposals. This exception grants no publisher change, identity edit or repeat audit.

## Minimum age

The owner authorizes automatic removal of `suggestedMinAge` during full metadata audits. Omit it from every audience entry, even when the publication prints an age. Never populate it from an age mark, a reader group, upstream metadata or an estimate. Preserve the previous value and any observed printed mark with its page in private evidence.

Keep audience labels, types, order, `suggestedMaxAge`, classifications and all unrelated metadata intact. If the minimum was the only information in an entry, omit the empty entry and omit the audience field if none remain. Verify the normalized rows and generated metadata before and after saving. Respect protections and pending proposals. This exception grants no other removals and does not reopen completed audits.

## Issue editor corrections

The owner authorizes automatic correction of a misattributed editor on an individual periodical issue. Require an unambiguous printed name and editorial role in that issue's masthead, imprint or signature. Distinguish the editor from a press namesake, board member or article author. Preserve the exact title in evidence, including acting or deputy status. Never expand initials or infer the name from nearby issues.

For a spelling change, inspect the original lettering at a scale that distinguishes the disputed characters, especially Tatar vowels such as а and ә. Check the role and spelling on each affected issue. If the scan, thumbnail or OCR leaves a letter uncertain, retain the existing spelling and record the uncertainty. Repetition in other issues cannot resolve an illegible credit.

Correct only the affected unprotected, unconfirmed editor occurrence. Keep its ID and slot. Record the original name and person link, printed wording, page, corrected spelling and revisions privately. Clear an incorrect unconfirmed link when replacing a misattribution. Leave identity unassigned unless independently verified under the [personalities rules](../../personalities/references/approval.md#apply). Preserve shared identities, aliases, prior reviews and all unrelated credits. An incidental role review alone does not verify a spelling. Defer ambiguous readings, confirmed assignments and changes to other roles. This authority does not reopen completed files.

## Owner decisions

Apply [language and cultural relevance](../../library-review/references/editorial.md#language-and-cultural-relevance) independently. Absence of a Tatar tag alone never triggers an exclusion or a question. Correct supported language facts within the grant. For disputed relevance or a proposed exclusion, preserve inclusion and evaluation method, record the title, publication ID, MD5, languages, evidence and recommendation, then continue the pass. On explicit resolution verify the saved facts, record the decision and link its receipt without reopening the audit.

Defer ambiguous readings, conflicting sources, explicit prior owner choices, protected or admin-validated changes, pending proposals, confirmed credit rewrites and wider effects. Propose new identities, shared aliases, merges, splits, taxonomy or collection creation and disputed membership changes separately. Report MIME discrepancies to the storage owner and duplicate leads to collections. No file cleanup, selection change, archival or removal.

## Save and verify

- Follow [administration writes](../../../../docs/database-reference.md#implementing-administration-writes), [metadata protections](../../../../app/modules/library/guidance/metadata.md#persistence-and-protections) and [save and verification](../../../../docs/document-normalization.md#save-and-verify). Check all affected siblings and dependencies. Defer shared edits affecting ineligible, previously audited or out-of-scope holdings. Never inspect an ineligible source for a dependency check.
- Prepare the smallest normalized change outside locks. Record exact keys, before and after values, reasons and prior evidence. Follow the relevant specialist's lock order, including [person resolution](../../personalities/references/approval.md#apply) and [publisher checks](../../publishers/references/methodology.md#apply-requested-changes). Revalidate decisive evidence, revisions, protections, eligibility and prior review UUIDs under lock. If the required safeguards cannot be met, leave a proposal.
- Commit related changes atomically. Preserve unaffected contribution IDs and resolutions, ordered children and existing specialist judgments. Advance owning revisions and timestamps. Validate the projected metadata. Keep the [audit checkpoint](progress.md#commit-and-recover) independent of any specialist's earlier completed steps.
- Read back the generated bibliography, affected relationships, review references and file decisions. Save private receipts with before and after revisions and verification. On a mismatch stop dependent work, record a reconciliation issue and never blindly retry. Keep owner decisions and receipts linked to the original evidence.
