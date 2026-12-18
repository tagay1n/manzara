# Library document normalization

Use this guide to review a document once across several normalization tasks. Start with the shared checklist, then follow the detailed rules for each field. Add new sections using the [task template](#template-for-another-task).

**Status** — The [publishers skill](../.agents/skills/publishers/SKILL.md) uses this guide. Other checklist entries are prompts for shared inspection. Review does not authorize catalog changes.

## Review one document

1. **Select eligible files.** For publishers, require extracted publication metadata, recorded evaluation, inclusion and a current [library review](../.agents/skills/library-review/SKILL.md) on the same MD5. Apply the [full file filter](../.agents/skills/publishers/references/fingerprint.md#file-gate) before considering any identity, spelling or publication. Count each publication once and use only qualifying files.
2. **Read the current catalog entry.** Compare observed names with resolved identities. Note existing hosts, classifications, protected fields, confirmed credits, pending proposals and admin validation. Record the publication and file revisions for any proposed changes.
3. **Reuse earlier page findings.** For unanswered questions, open the verified original through the MD5-verified source cache. Inspect the cover, title page, reverse, imprint, contents, first and last pages of the item, signatures, source lines and colophon. Use text search to locate clues, then check the page image, especially for historical scripts, columns and footnotes. Follow references to interior pages when necessary.
4. **Identify what the file represents.** Distinguish an article, chapter, whole issue, book, translation, reprint or excerpt. If files share a publication, check whether they represent the same edition. A shared title alone cannot settle this. Flag conflicting editions before editing shared facts.
5. **Work through the checklist while the document is open.** For each field, keep the current value, propose a correction, mark it inapplicable or record a specific question. Distinguish missing information from pages you could not inspect.
6. **Review the changes together.** Separate corrections to this publication from decisions affecting other publications. Apply authorized changes using the [save and verification rules](#save-and-verify). Reopen a file only when new evidence or an unresolved question requires it.

### Shared checklist

| Area | What to look for |
| --- | --- |
| Item and title | Identify the item being described. Check title, subtitle, volume, issue, edition, punctuation and OCR errors against the title page or article heading. |
| Authors | Read bylines and signatures. Check initials, pseudonyms, collective authorship, missing names and order. Distinguish a person discussed in the text from its author. |
| Other contributors | Look for explicit editor, translator, compiler, illustrator and other credits. Preserve the wording needed to distinguish their roles. |
| [Publisher and host](#publisher-normalization) | Identify who issued this edition and where the item appeared. Resolve each independently. |
| Dates and identifiers | Distinguish publication year from composition, copyright, earlier editions and digitization dates. Check ISBN, ISSN and page numbering against the correct edition. |
| Language and script | Inspect actual content, including multilingual sections. Distinguish Tatar Cyrillic, Яңалиф, Zamanalif and Arabic script. |
| Categories and genre | Use the contents and representative passages to check the main subject, DDC, category path, genre and audience. Flag taxonomy changes for catalog-wide review. |
| Description | Check factual claims, scope, language and script. Remove unsupported claims from proposed descriptions. |
| Library applicability | Reconsider the file's eligibility if its contents contradict the existing decision. Keep file restrictions and publication-level classification separate. |
| File quality and duplicates | Check legibility, missing or repeated pages, incomplete scans and possible duplicate editions. Flag suspected duplicates for comparison. File cleanup follows the [separate cleanup process](document-cleanup.md). |

## Publisher normalization

**Goal** — A reader filtering by publisher should find works that person or organization actually issued. A reader looking for articles from a newspaper should be able to identify the newspaper independently.

### Three decisions

| Question | Catalog destination | Scope |
| --- | --- | --- |
| Who issued this edition? | `publisher`, a person or organization | One publication credit |
| Which larger publication contains the item? | `isPartOf`, a host type and title | One publication |
| Which verified identity or approved group represents the credited name? | Publisher identity, alias link or contextual resolution | One occurrence or multiple publications, depending on evidence |

Decide the first two questions before resolving the name. A verified identity can have an incorrect credit. The same organization may write one work, issue another and do both for a third.

### Establish the publishing role

1. Look for an explicit statement identifying who issued this edition. A conventional title-page imprint can be sufficient without a literal publisher label. Check the colophon for separate publisher and printer lines.
2. Match the statement to the item, place, date and edition. Exclude credits belonging to a cited book, an earlier edition, a translation source or an advertisement. For a reprint, distinguish the original appearance from the edition in hand.
3. If evidence conflicts, compare the exact issue or edition with a reliable library record, archival description or publisher catalog. Record the matching details and a direct link for any unresolved question. General institutional history can corroborate identity but rarely establishes a particular credit.
4. Decide whether to retain, add, correct or remove the publisher credit. Leave an unknown publisher empty. If pages are missing or the role remains ambiguous, preserve the current record pending review. A failed search alone is insufficient grounds to erase a credit.

| Evidence on the page | Recommended treatment |
| --- | --- |
| A title-page imprint names Татарстан китап нәшрияты | Record the press as publisher. Preserve the printed spelling for name resolution. |
| A teacher signs a lesson plan and gives a school as employer | Credit the teacher when authorship is clear. The affiliation alone establishes no publishing role. |
| A ministry explicitly prepares and issues a report | Record both roles when independently supported. A letterhead, approval stamp or supervising ministry alone is insufficient. |
| A named person explicitly publishes their own book | The same `Person` may be author and publisher. |
| A signed article ends with a periodical title, date and issue | Record the periodical as host. Check separately for evidence of an issuer. |
| An editorial office issues a separate book under its own imprint | Retain the editorial office as publisher of that book. Assess its article credits individually. |
| A translation names its translator and lists a website as the source | Record the translator. Hosting or digitizing a copy alone establishes neither authorship nor publication. |
| A printer, sponsor, copyright holder, distributor or project appears on the cover | Look for a separate publishing statement. Avoid assigning an unrelated contributor role just to retain a name. |
| Two publishers are explicitly credited | The current metadata field holds one publisher. Flag the case and preserve both readings for review. Avoid collapsing independent organizations into one identity. |

### Record the host

Use one `isPartOf` object when the document identifies a containing publication. Keep the title in its original script and spelling. Keep issue numbers, dates and page references separate from the title. The current host field supports only `@type` and `name`.

| Containing publication | Host type |
| --- | --- |
| Newspaper | `Newspaper` |
| Magazine or scholarly journal | `Periodical` |
| Book containing a chapter | `Book` |
| Anthology containing an individual work | `Collection` |
| Clearly identified containing work of uncertain type | `CreativeWork` |

An issue can belong to a periodical. A standalone work has no host. Keep a cited work, translation source (`isBasedOn`), download site and curated library collection separate. When the evidence supports both host and publisher, keep both.

**Worked example — «Авылларда»**

The article ends with the signature М. Солтангалиев followed by «Тормыш», 25 May 1914, issue 68. The line identifies where the article appeared. It provides no basis for expanding «Тормыш» into an editorial office. Preserve the author and year, remove the misassigned publisher credit after review and record the following field.

```json
{
  "isPartOf": {"@type": "Newspaper", "name": "Тормыш"}
}
```

### Resolve names and groups

- **Observed spelling.** Preserve the credited spelling, script, abbreviations and historical forms. Compare punctuation, OCR confusions and transliterations for matching. Never overwrite an alias merely to improve the display name.
- **Canonical name.** Prefer a readable Tatar Cyrillic name. Retain clearly foreign names and established brands in their original form where appropriate. A canonical rename changes the display name only. In review notes, always show the name alongside any numeric ID.
- **Identity.** Check known aliases, place, dates, imprints, branches, reorganizations and existing separation decisions. Similarity suggests a candidate. Confirm identity before merging. A genuine publisher with one spelling can have its own group.
- **Ambiguity.** A spelling can refer to several entities. For example, Татарстан, Казан and Идел require context. Resolve the individual occurrence when possible. Avoid assigning all uses of a shared word to one publisher.
- **Existing groups.** Мәгариф оешмалары and Совет чоры дәүләт һәм партия оешмалары are publisher groups. Use them only after establishing the publishing role and group fit. School affiliation, Soviet publication date or Яңалиф spelling alone is insufficient. Preserve distinct presses where appropriate.
- **Global changes.** Before merging or retiring an identity, inspect all roles, aliases, confirmed and unconfirmed credits, proposals, separations and references outside the library. Report any wider impact separately. Archive a redundant publisher-only identity only after all legitimate uses are accounted for. Preserve people and organizations that retain other roles.

### What to bring to review

For an unresolved case, use this short format so the next reviewer can decide without repeating the full inspection.

| Detail | Include |
| --- | --- |
| Item | Title, year, publication ID and file identifier |
| Current attribution | Observed spelling, verified publisher name if any, and existing host |
| Source | PDF page and printed page if different, location on the page, short transcription in the original script |
| Proposed correction | Publisher and host decisions separately, with the reason for each |
| Uncertainty | Competing interpretation, missing evidence and one concrete question |
| Impact | Other roles, linked publications, protections or decisions that would be affected |

### Save and verify

| Finding | Action |
| --- | --- |
| Evidence agrees with the catalog | Keep the record unchanged. |
| Clear correction within authorized scope | Prepare the smallest change. Preserve unrelated credits, ordering, aliases and file decisions. |
| Protected, admin-validated or conflicting credit | Follow the [metadata protection rules](../app/modules/library/guidance/metadata.md#persistence-and-protections). Route a confirmed credit removal or rewrite through review. |
| Uncertain role, identity or edition | Record the page, short supporting phrase, conflicting readings and the decision needed. Continue independent checks. |

Recheck revisions, eligibility, file membership, protections and pending reviews before writing. Apply related approved corrections together in a short transaction. Update the normalized PostgreSQL records and advance the relevant revisions. A conflict requires a fresh read. Keep research and document downloads outside the transaction.

Read back the generated metadata and compare it with the intended change. Check the host, publisher, author and other credits, file inclusion and protections. After an identity change, verify the active publisher inventory and any affected alias reviews. Report distinct publications corrected separately from publisher identities merged or archived.

The [catalog model](catalog-model.md) owns current facts. Keep review questions concise and avoid archiving model responses, duplicate metadata snapshots or fallback values. [Publisher clustering](../app/modules/library/guidance/publisher-merges.md#inventory-and-scope) can identify related names. It cannot establish who issued an individual work.

## Suggested pilot and progress tracking

Start with a small mix of articles, whole issues, books, school materials, historical imprints and digital copies. Include at least one genuine publisher, one missing publisher and one ambiguous case. Compare proposed changes with the source pages before expanding the review.

Follow the [publisher checkpoints](../.agents/skills/publishers/references/progress.md) for identity, spelling and credit decisions. Save [shared page findings](../.agents/skills/publishers/references/evidence.md) once per inspected source for reuse across tasks. Track which fields the evidence covers. A completed publisher check alone does not mean the whole document has been reviewed.

## Template for another task

Copy this section for authors, titles, classification or another task. Add a link from the shared checklist.

1. **Goal and scope** — What should a reader be able to find? Which facts belong to the file, publication or shared identity?
2. **Evidence** — Which pages and external sources resolve the question? What commonly misleads reviewers?
3. **Decision rules** — When should a value be kept, added, corrected, removed or deferred?
4. **Representation** — Which existing fields hold the result? How should spelling, script, ordering and multiple values be handled?
5. **Worked examples** — Include a clear case, an easily confused case and a case requiring judgment.
6. **Wider effects** — Which related records and protections need inspection before a change?
7. **Verification** — What should change on readback? What must remain untouched? When should this check be reopened?
