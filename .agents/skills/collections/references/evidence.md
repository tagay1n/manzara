# Evidence and corrections

## Start with the catalog

Read normalized publication facts, host, contextual credits, identifiers and document metadata. Use existing Gemini-derived observations where available and join `library_upstream_metadata` by eligible MD5. Record which source supplied each disputed value. A generated projection of the same metadata provides no independent corroboration. Avoid assuming that historical Gemini responses are archived.

Preserve original Tatar Cyrillic, Arabic and Latin spellings in private evidence. Follow the [publication title rules](titles.md) for catalog names. Generate additional search forms using Unicode normalization, case folding, spacing, punctuation, historical orthography and plausible transliterations. Search series titles without volume markers while retaining the markers as separate evidence. Ambiguous transliterations, similar titles, filenames and shared ISBNs are leads. Verify identity before grouping.

## Escalate only as needed

- If metadata and earlier findings leave a material question, use the [shared inspection procedure](../../../../docs/document-normalization.md#review-one-document). Choose the relevant masthead, title or series page, colophon, contents, preface or final page. Check visually when OCR confuses numerals or scripts. Cite the file and page or EPUB section.
- Prefer the masthead for issue identity and the imprint for edition details. Distinguish original composition date, source edition, reprint date, cover year and digitization date. Keep conflicting observations visible. A catalog year may refer to a different event.
- For external verification prefer publisher archives, national library bibliographies, institutional catalogs and contemporary indexes. Cite a direct public link and the supported claim. Search with public bibliographic facts only. External records may establish publication but cannot establish library ownership.
- Use the [copy comparison procedure](copies.md) to separate edition identity, content overlap and recommendations for retention.

## Describe the decision

Use **confirmed** for direct or converging evidence that distinguishes alternatives, **plausible** for a supported lead needing confirmation and **unresolved** for insufficient or contradictory evidence. Keep unconfirmed links out of confirmed totals. Record the observation, interpretation, competing explanation if material and a useful next check.

Follow the [metadata discrepancy checklist](../../../../docs/document-normalization.md#metadata-discrepancies-for-owner-review). For a proposed correction, preserve the publication ID, affected MD5, field, current value, proposed value, confidence and source locator. On a matching case check earlier proposals in `corrections.jsonl` under the collections artifact root against the current catalog and any later verified edits. Carry open findings forward for discussion. Never count the historical proposal list as an outstanding backlog.
