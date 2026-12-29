# Resolve a person in context

Apply [eligibility](eligibility.md) before using any holding. Review three questions separately. What does this person call themselves in the sources? Which spellings could represent them? Who contributed to this particular publication?

## Build the case

1. Start with the eligible credit, its exact wording, role, publication, year and language. Distinguish the work, translation, edition, issue and host. Check prior library judgments and page notes for that MD5. Consult the [person knowledge index](../knowledge/index.md) and relevant [collection precedents](../../collections/knowledge/index.md).
2. Read [all catalog memberships](../../../../docs/catalog-model.md#collection-membership) and check related eligible editions, parallel translations, installments, reprints and contributing teams. Look for an expanded byline on the same work, a biography or a consistent attribution to the same translator. A series can change editors. A later edition can change translators.
3. Inspect the Gemini decomposition, observed names, alias approvals, contextual resolutions, pending proposals, explicit separations and prior rejected matches. Look **inside** a putative identity for incompatible groups and **outside** it for missed variants. A single Gemini target can combine homonyms.
4. Generate candidates using word order, punctuation, initials (including digraphs), inflected patronymics, known pseudonyms, OCR confusions and historical script correspondences. Compare modern Tatar Cyrillic, Yañalif, Zamanalif, Arabic and other attested forms. Keep comparison keys separate from source spellings. Neither transliteration nor a shared name key proves identity. A chain of plausible pairs cannot establish a group.

For a large pass, build a private lookup from the frozen relevant names and structured components. Retrieve candidates by surname variants with compatible initials, alternative word order, script equivalents and independently attested aliases. Include work and collection links to find pseudonyms or unexpected spellings. Reuse earlier decisions for the same pair and context. For new arrivals query existing candidates and add the new keys once. Avoid comparing every pair or reopening each earlier book.

## Tatar and Russified spellings

Search in both directions within Cyrillic, even when Gemini returned separate identities. Compare surnames, given names, initials and patronymics. Try forms such as `ә` with `а` or `е`, `ө` with `о`, `ү` with `у`, `җ` with `ж` or `дж`, `ң` with `н` and `һ` with `х`. Also look for conventional spellings that change several sounds or endings. Use these comparisons to retrieve candidates only. Check each attribution against work and role evidence and look for namesakes that the simpler spelling could hide.

For a Tatar person, use verified modern Tatar Cyrillic for the canonical name, even when the Russified spelling is more frequent, more complete or attached to the approved identity. Apply this preference to both [literary and biographical names](#literary-and-biographical-names). Verify the person's background and the spelling from reliable biographical or bibliographic evidence. A book's language, a surname or a single letter alone cannot establish either. If only a partial Tatar form is supported, keep the verified components and investigate the gaps. If the Tatar spelling cannot be established, leave that question open. Never restore letters mechanically or Tatarize other people's names by analogy.

Keep the exact printed credits. Retain attested Russified forms as searchable aliases for the supported person or people. A faithful variant is not a metadata discrepancy. Keep transcription errors out of the aliases. Choose the surviving identity separately from its spelling. If an approved record needs a different display name or components, present the change for [owner approval](approval.md).

## Literary and biographical names

Use the established literary name for public display. This can be a pen name or the familiar form without a patronymic. Verify sustained use in bylines or authoritative bibliographies and an explicit connection to the same person in a reliable source. A single short signature is insufficient. Where no literary name is established, use the best supported canonical form.

Keep the full verified biographical name, its components and their sources in the internal identity evidence. Record the two forms separately. Never combine a pen surname with a birth patronymic to invent a longer name. Keep the printed credit intact.

Propose one identity searchable under both forms. Keep the display name and its catalog components consistent. When the full name differs, include it as a separate confirmed search alias in the [approval proposal](approval.md). Verify the exported name and aliases lead to the same person. A confirmed alias can appear in the public bundle, so include only documented public forms. Keep private evidence internal. If the link is uncertain, a name is shared, or a separate identity already exists, handle the affected occurrences and any merge independently.

## Seek the fullest supported name

Actively investigate initials, abbreviated given names, missing surnames and patronymics where applicable. Compare the candidate against competing namesakes. Verify both the expanded form and its connection to this work and role.

- When metadata leaves a material question, use [verified document inspection](../../../../docs/document-normalization.md#review-one-document). Check relevant pages only. Reuse notes by MD5, edition and page. Inspect doubtful OCR visually. Save short readings, PDF and printed page numbers or precise sections and what they establish.
- If the full name remains incomplete, pursue targeted public web research. Also search when identity, script or a pseudonym needs independent support. Try the exact title and byline, alternate scripts, dates, places, specialist field and coauthors. Search by work without the hypothesized expansion to avoid favoring a guess. Use public bibliographic facts only. Never upload documents or submit private evidence, identifiers or locators.
- Prefer national library catalogs, authority files, scholarly editions, literary encyclopedias, archival descriptions and institution or publisher biographies. Open the records. Check edition, responsibility and dates. Trace copied records to their source. A biography can establish a full name while a separate bibliography connects it to the work. Save direct links, record identifiers, access dates and the precise fact each supports. Search snippets and repeated unsourced metadata supply leads only.
- Stop once the question is settled or accessible independent leads are exhausted. Record attempted routes, remaining gaps and what evidence could decide the case. Retain supported partial names. Never fabricate a patronymic, expand from popularity alone or infer the person's language from the book. Keep a documented pen name distinct from a legal name and verify their relationship before proposing any consolidation.

## Confirm a signed contribution

After checking for fuller names and competing identities, decide attribution separately from biographical enrichment. A missing patronymic or independent biography alone need not block confirmation. When the source clearly identifies the contributor, work and role, an isolated profile matching the verified given name and surname can support that specific credit. Check all existing uses, aliases and alternative profiles. Record the page, signature, role and reasons the match is unambiguous. Keep unsupported components empty and preserve the printed spelling.

An unused profile alone proves nothing. Defer ambiguous initials, competing namesakes, shared spellings with unresolved uses and uncertain name structure. A single signature cannot establish a pen name, justify a merge or authorize links to other works. Follow the [approval and application rules](approval.md) for each change.

## Separate homonyms

Group occurrences by work history, documented roles, collaborators, institutions, place, subject and chronology. Challenge the strongest match with conflicting evidence. Distinguish creation dates from reprints, posthumous publications and later translations. Disciplines, locations and surnames can change. Seek a direct attribution or convergent independent evidence that distinguishes plausible alternatives.

| Finding | Recommendation |
| --- | --- |
| Same person established | Show the evidence joining each spelling and each affected credit. Propose a survivor and scoped resolutions where needed. |
| Different people established | Preserve separate identities. Propose splitting a combined record and list credits for each side. Document the separation even when one or both full names remain unknown. |
| One spelling genuinely shared | Allow multiple alias targets. Resolve only supported occurrences. Keep disambiguating notes such as occupation and period outside the name. |
| Insufficient evidence | Keep an ambiguous credit unresolved. Record competing readings and a precise question. Avoid speculative splits as well as false merges. |

Format each name separately using [build_canonical_name](../../../../app/modules/library/personality_normalization.py) and the [normalizer's script rules](../../../../app/modules/library/personality_normalization_prompt.py). Order surname, given name and father's base name, retaining supported initials. Add `улы` or `кызы` only with a full father's name and known corresponding sex. A title comes last and carries no identity weight. Preserve Latin forms and original Arabic aliases. Prefer an established approved identity as survivor. Follow the [Tatar spelling rule](#tatar-and-russified-spellings) for Tatar people and the [literary name rule](#literary-and-biographical-names) for display.

Report [discrepancies](../../../../docs/document-normalization.md#metadata-discrepancies-for-owner-review) as soon as found. A genuine historical spelling or a correct initial is not an extraction error.
