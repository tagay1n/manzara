# Publisher investigation

Apply the [same file gate](eligibility.md) to all work, including older evidence. Load the [catalog contract](../../../../docs/catalog-model.md) and [configured database](../../../../docs/database-reference.md#how-to-connect) for catalog access. Do not mix eligible and ineligible files when a publication has several copies.

## Carry forward work

Start with committed publisher reviews in PostgreSQL and their [private evidence](progress.md). Check owner decisions, application receipts and source notes in the referenced batches.

Map each decision to its current subject. Check surviving IDs, raw spelling, assignment, approval, edition, eligibility and the effect of later corrections. Reuse an explicit decision only at the granularity supported. A display-name receipt supports the name alone. An applied merge may establish an identity and its listed aliases. Neither proves a publishing role. For publication decisions require matching eligible MD5s and edition-specific evidence. Cite the decisive metadata fields or inspected pages and any limitations. Migrate concise findings needed for future work into private batches. Leave unsupported gaps open. Flag conflicting decisions with the precise facts that disagree. Counts, screenings, proposals, a verified flag alone and absence from a candidate list never establish review.

## Compare imprints within a collection

Use the [collection comparison method](../../collections/references/methodology.md#compare-collection-members-over-time) for eligible publications, including missing or unexpected publisher credits. Compare each edition's issuing statement with nearby issues and confirmed publisher history. Distinguish publication place from the printer's location and editorial address. A move alone neither creates a new publisher nor establishes continuity. A stable masthead can outlast a change of issuer.

Recommend consistent links for verified variants of the same publisher while preserving the name printed in each edition. Retain documented changes of issuer and joint imprints. Leave unsupported fields empty. For example, if the imprint is missing between two issues from the same publisher, record that publisher as a lead only. Refer title history to [$collections](../../collections/SKILL.md) and suspect issue authorship or editor roles to [$metadata-audit](../../metadata-audit/SKILL.md).

## Investigate three subjects independently

| Subject | Decision |
| --- | --- |
| Identity (`entity_id`) | Apply the [reader criteria](navigation.md) first. Assess active people and organizations reached from eligible publisher credits. Check canonical display, duplicate identities, succession, group boundaries and explicit separations. Include verified identities. |
| Spelling (`name_id`) | Preserve the observed kind and text. Check actual alias associations, publisher alias reviews and contextual resolutions independently. Do not join the two alias tables by alias ID. |
| Publication (`publication_id`) | Assess the issuer and host together, including publications with no publisher. Use only qualifying files. Conflicting editions or several legitimate issuers require review. |

When an issuing body also appears as an issue author, record the evidence for each role separately. Include any explicit founder or re-founder wording, its page and whether a matching contributor role already exists. Pass these findings to the [organizational author correction rules](../../metadata-audit/references/corrections.md#redundant-organizational-authors) in a full metadata audit. A standalone publisher review leaves authorship unchanged.

Apply the [library rule for printers and issuers](../../../../docs/document-normalization.md#establish-the-publishing-role). Record each supported name, role and source location. When only the printer is established, recommend a separate `Printer` credit and an empty publisher field. For a full audit handoff, follow the [printer correction rules](../../metadata-audit/references/corrections.md#printers-credited-as-publishers). The same standing approval covers printing-only role moves during standalone publisher reviews. Other edits require specific approval.

Follow [publisher normalization](../../../../docs/document-normalization.md#publisher-normalization). Use case, punctuation, OCR, script and transliteration variants for candidate discovery. Compare dates, location, original imprints and institutional history. Check against older candidate names and the new batch. Check explicit separation pairs even for spellings hidden under a canonical name. Keep a documented reason for rejected matches. A single observed spelling can have its own publisher. Shared words can require separate occurrence decisions.

Use readable Tatar Cyrillic display names except established foreign names and brands. Preserve original aliases. Keep Мәгариф оешмалары and Совет чоры дәүләт һәм партия оешмалары as existing publisher groups. Check publishing role and group fit separately. For credits, use [shared inspection](evidence.md) before proposing a correction. For a merge, show the proposed survivor by name, redirected aliases, affected roles and distinct eligible publication count. Show uncertainty and wider effects separately.

## Publisher name history

Use the [historical name rules](../../../../docs/document-normalization.md#historical-publisher-names) during identity, spelling and publication review. Treat the [history table](../../../../docs/database-reference.md#primary-tables-and-fields) as a catalog fact, independent of review coverage. Inspect history for the selected entity, including unconfirmed and overlapping periods. Match aliases by both keys.

```sql
SELECT e.entity_id, e.display_name, n.name_id, n.raw_name,
       a.approval AS alias_approval, h.history_id, h.start_year, h.end_year,
       h.approval, h.evidence_batch, h.revision
FROM catalog_entities e
JOIN catalog_aliases a USING (entity_id)
JOIN catalog_names n USING (name_id)
LEFT JOIN catalog_publisher_name_history h USING (entity_id, name_id)
WHERE e.entity_id = :entity_id
ORDER BY n.name_id, h.start_year NULLS FIRST, h.end_year, h.history_id
```

Record whether the imprint is a historical name, another variant, an unrelated issuer or unresolved. For an existing history row read its private evidence before relying on it. A confirmed alias or historical period alone grants no occurrence resolution. Record recommendations with the relevant existing subject. Never reopen reviews just to populate history.

## Apply requested changes

The owner authorizes automatic application of verified publisher and printer recommendations in current and future periodical groups. Apply edition-specific corrections without asking about each group, including confirmed credits and protected role corrections. Keep status, discussion and other read-only requests read-only.

Verify the issuer and printer independently against the issue and the [credit rules](../../metadata-audit/references/corrections.md#printers-credited-as-publishers). Preserve each correct identity, credit ID, resolution, source spelling and protection when moving a press to Printer or an office to Editorial office. Reuse an existing production credit where possible. Record a supported publisher separately. Preserve unrelated roles, including editor and founder. Save prior values, locators and a verified receipt privately.

When an incorrectly assigned publisher also has a redundant unconfirmed credit for its actual role, the owner authorizes reusing that credit for the independently verified publisher. Verify both roles in the issue and establish that the two credits represent the same party. A repeated name alone is insufficient. Move the confirmed credit to its actual role with its ID, spelling, identity, resolution and protections intact. Reuse only an unprotected, unlinked duplicate with no conflicting review or dependent reference. Preserve both IDs, group order and unrelated roles. If the printed publisher is clear but the identity is uncertain, retain the printed name without an identity link. Save the original records and page evidence before the change, then verify both credits and protections together.

For similarly verified publisher and printer conflicts, the owner also authorizes correcting an erroneous protected identity automatically. Require decisive evidence for this edition and the corrected role. Before writing, save the original spelling, role, identity, resolution, protections and page evidence privately. Keep the credit ID and protections in place. Link a replacement only after independently verifying the identity and its kind. If the printed party and role are clear but its catalog identity is uncertain, keep the source name unlinked and unconfirmed. Verify the resulting metadata, IDs, protections and unrelated assignments on read-back.

Defer uncertain attribution, duplicate consolidation that would lose a credit, other conflicting protections and pending reviews. This grant does not authorize removing protections, merging identities or rewriting shared aliases or name history. Keep other recommendations private until explicitly selected.

1. Recheck the selected recommendations against the current gate, observed values, revisions and prior decisions. Follow [save and verification](../../../../docs/document-normalization.md#save-and-verify) and [administration writes](../../../../docs/database-reference.md#implementing-administration-writes). Check protections, pending work, separations and all references for wider impact. Inspect out-of-scope dependencies only as aggregate safety checks. Never review or edit ineligible files. Defer a shared or global change that would affect them. Prefer a scoped occurrence correction where supported and requested.
2. Keep downloads and investigation outside locks. Use the catalog identity review lock for shared changes, ordered document operation locks for affected files, and stable row locks. Revalidate under lock and apply only the approved facts together. Preserve unrelated credits, aliases, protection and order. A conflict requires a fresh decision.
3. For an explicitly approved history change, save the supporting evidence first in `batches/<UUID>/evidence.jsonl`. Bind `evidence_batch` to that UUID. Lock the continuing entity, exact alias and history rows. Confirm the publisher identity and alias independently. Bind only supported inclusive years as integers, leaving unknown endpoints null. Check period conflicts and affected editions. Use `confirmed` only for documented, approved periods. Insert only missing periods, or update the selected history ID at the expected revision, advancing revision and timestamp. Record the previous values and evidence reference. Never manufacture periods by copying alias lists. Resolve dependent history before redirecting or removing an alias.
4. Read back the resulting facts and check affected references. Save an application receipt in private evidence. Resolve only the selected recommendations. Keep other decisions and library judgments intact. Do not replay an applied change.
