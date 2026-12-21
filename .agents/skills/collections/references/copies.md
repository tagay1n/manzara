# Duplicate copies and retention

Recommend one edition per book for the library. Preserve bibliographic distinctions between editions, issues, printings and revisions. Never merge, delete, move, exclude or change `selected` during discovery. Keep the [cleanup workflow](../../../../docs/document-cleanup.md) separate and require explicit owner authorization for any cleanup.

## Choose the library edition

Recommend the latest available edition or printing of the same book, including revised or expanded editions. Establish book identity and publication order from credits, edition statements, imprints and supporting evidence. Ignore scan and upload dates. A shared title and author alone may conceal different works or selections. Compare the same unit within a set and preserve separate volumes, course levels and issues.

Distinct editions are never duplicates of each other, even with identical content. Full text equivalence is unnecessary for edition selection. Apply duplicate checks and format preferences within the same edition and printing. If identity or order is unclear, record the unresolved question. Flag missing content, damage or abridgment in the latest edition for review before any transfer.

List superseded editions in private review evidence for the owner's future separate bucket, with publication IDs, MD5s, edition evidence and the preferred successor. Keep them out of duplicate cleanup. The bucket is pending creation. Do not invent a storage destination, move files or change inclusion as part of this review.

## Screen each target

Search the index across grouped and standalone records, including files linked to different publications. Require [current eligibility](eligibility.md) for both sides before inspection, reuse or a retention recommendation. An old preferred copy can lose eligibility. Combine work and host aliases, author, publisher, imprint, date, edition, issue or volume, ISBN and extent. Check earlier copy links and available content matches for misleading titles or missing metadata. Compare plausible pairs only. A shared ISBN, title, page count or series position alone cannot confirm duplication.

The catalog MD5 identifies the file. Compare different scans using their content. Use the actual file format, checking the source when its extension and MIME type disagree. Keep PDF, EPUB, FB2, DOCX and other formats in separate preference groups. Different scan layouts within PDF are still one format.

## Compare the evidence

1. Establish the edition, printing and exact unit from title pages, imprint, contents, masthead, local and cumulative numbering. Separate differently scoped objects such as a bound year, a single issue and a loose article. Record a cross-format link when the underlying edition matches. If only the work matches, leave edition identity open.
2. Start with the beginning, end and interior samples. Use normalized text passages for searchable files, page images for scans and ordered sections for reflowable books. Preserve meaningful differences in scripts, wording, illustrations and notes. Shared boilerplate, OCR errors and normalized text matches can mislead.
3. Before confirming redundancy, align the full contents in both directions. Account for spreads, inserts, blanks, cropping, page order, repeated leaves, covers and supplements. Inspect discrepancies at sufficient resolution. Record compared versus expected spans for each file and any unverified material. Samples can support a probable match. They cannot establish full equivalence.

## Decide the relationship first

| Finding | Record when |
| --- | --- |
| Confirmed duplicate | Same edition, printing, unit and format with equivalent content verified throughout. Note whether the scans differ. |
| Probable duplicate | Same edition, printing and format appear likely but comparison is incomplete. Record the missing check. |
| Partial overlap | One file contains only part of another or each contributes unique material. Identify the direction, pages or sections, including fragments and previews. |
| Distinct | Evidence establishes different works, issues, volumes, printings or revisions. Record the discriminating fact. |

Record **alternate format** separately when the edition is verified across formats. Keep both formats even when their text matches exactly. For conflicting evidence without a defensible decision, leave the pair unresolved and state what would settle it. Do not infer equivalence through chains of partial or probable matches.

## Recommend retention

Prefer complete, correctly ordered, legible copies with intact margins, covers, original color and illustrations. Compare effective detail, damage, intrusive markings, reliable search text, navigation and accessibility. Explain tradeoffs. File size, nominal resolution and automated similarity scores alone cannot decide quality.

- Name one preferred MD5 per unit and format within the chosen library edition when there is a clear choice. For a genuine tie, keep the existing suitable preference or report the tie. Identify the best available incomplete copy as partial and leave its gaps open.
- Retain complementary copies, unique annotations, useful alternate layouts and uncertain cases. Never trade away an improvement in one feature without checking what would be lost elsewhere.
- Flag a file of the same edition, printing, unit and format as a **cleanup candidate** only after direct comparison with the preferred file proves that the latter covers every useful part at equal or better quality. A fully contained inferior scan may qualify. Keep independent excerpts and previews separate. Exclude probable matches and unverified containment from cleanup candidates. Check every linked unit before flagging a combined file. A duplicate finding alone does not authorize removal.

## Resume without repeating comparisons

Follow [progress](progress.md) for saves. In batch evidence, distinguish unchecked, screened without a plausible match, and compared. Record each examined pair once by sorted MD5s, with both publication IDs, edition and unit, formats, method, coverage, source locators, finding, confidence and remaining questions. Keep direction explicit for containment. Link both index entries to the evidence. An eligible peer may lack a collection review. Keep its comparison in the target’s evidence without advancing the peer’s collection status. Record the preferred MD5, alternatives to retain, any cleanup candidates and reasons per edition and format. Keep page fingerprints in the configured cache and temporary renderings in workspaces. Do not store pair lists, page data or new outcome codes in the PostgreSQL review ledger.

Reuse supported positive and negative decisions when evidence still applies. Compare a new candidate directly with the preferred copy and check any complementary material. Revisit only affected recommendations when relevant facts, eligibility or the preferred file change. If a preference changes, recheck every proposed redundant file against the new choice before carrying it forward. Report unchecked older files separately. Do not restart the entire collection review.
