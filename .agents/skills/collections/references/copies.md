# Duplicate copies and retention

Keep each eligible edition and printing in the library. Preserve bibliographic distinctions between editions, issues, printings and revisions. Never merge, delete, move, exclude or change `selected` during discovery. Keep the [cleanup workflow](../../../../docs/document-cleanup.md) separate and require explicit owner authorization for any cleanup.

## Identify the edition and printing

Keep distinct editions and printings even when their texts match exactly. A later, revised or expanded edition does not displace an earlier one. Record the distinguishing evidence for both. Never recommend exclusion or archiving on publication order alone. Keep a standalone book and its appearance in a collected volume separate.

Check title pages, edition statements, imprints, colophons, print orders and contents. Compare the same unit within a set and preserve separate volumes, course levels and issues. Ignore scan and upload dates. A shared title, author or ISBN cannot establish a single printing. If the edition or printing is uncertain, keep both pending review.

## Screen books across the catalog

For a full book audit, freeze the eligible book inventory by MD5 across all publications. Include standalone works and books cataloged as generic creative works. Exclude periodical issues and bound runs using type, all memberships and prior source evidence. Set suspected periodical material aside for editorial review. For incremental work use only new or changed targets against the full eligible inventory.

Generate candidates independently of collection and ISBN review status. Compare both the full title and the main title with case, punctuation and spacing normalized. Try initials, reversed name order, spelling and script variants, aliases and compiler credits. Use approximate author and title matches to find leads. Preserve the original language, numbering, part, grade, volume, edition and printing for comparison. Treat a short generic title as weak evidence.

Follow historical matches on either MD5. Distinguish an earlier decision to keep different editions from two scans of one printing left visible without a preferred copy. Reuse supported distinctions. Rank unresolved pairs by imprint, credit and extent agreement, including pairs with missing dates or different pagination. Compare each alternative directly with the proposed keeper. Similarity through a third file proves no equivalence.

Save a resumable private queue with both MD5s, publication IDs, revisions, earlier batch references and the reason for comparison. Report sampled leads separately from fully checked copies. Text normalization can hide changed front matter, and equal page counts can hide repeated or missing leaves. Apply the coverage and retention checks below before proposing any exclusions. Keep discovery read-only.

## Screen periodical issues

For each in-scope periodical, compare [eligible files](duplicates.md#separate-private-comparisons-from-public-discovery) across publication IDs, including fragments and alternate copies of the same publication. Use the stable collection ID across masthead changes. Check unlinked candidates against the same publication history. In incremental or targeted work compare each target with the existing run, including earlier decisions.

1. **Repeated numbers.** Flag every pair of distinct MD5s with the same publication year and annual issue number or combined label. Use `date_published` and the membership’s `position`. Normalize spacing, dash variants and leading zeros for matching only.
2. **Overlapping numbers.** Compare all numbers covered by each label within the year. Treat verified ranges as inclusive and explicit lists as listed. For example, 7–8 overlaps 7, 8 and 8–9. Check both single issues and combined issues. Count a file pair only once and record every shared number.

Keep the cumulative number separate. Check missing or conflicting years, ambiguous labels, provisional positions and cross-year issues against the masthead, dated neighbors and imprint. Recheck affected years after a correction. Report unresolved positions separately. Never infer a year or number from sort order.

Treat each match as a strong lead. Compare issue dates, cumulative numbers, languages, supplements, editions and [known numbering errors](../knowledge/disambiguation.md). Follow the [page comparison rules](#compare-the-evidence) to distinguish complete copies, contained fragments, partial overlaps and distinct issues. Record the evidence and any unique content. A match alone never authorizes renumbering, exclusion or cleanup.

## Screen each target

First require `complete = true` on every file. The content checks below address defects discovered inside eligible scans. Never inspect a file marked incomplete to compare coverage, fill a gap or recommend a keeper.

Search the index across grouped and standalone records, including files linked to different publications. Use [private duplicate review](duplicates.md) for targeted peer lookups beyond the public index. Recheck [public eligibility](eligibility.md) before relying on any copy for the library. An old preferred copy can lose eligibility. Combine work and host aliases, author, publisher, imprint, date, edition, issue or volume, ISBN and extent. Check earlier copy links and available content matches for misleading titles or missing metadata. Compare plausible pairs only. A shared ISBN, title, page count or series position alone cannot confirm duplication.

Look up **both MD5s** in historical pair and preference records. A later comparison may supersede an earlier standalone screen on just one side. Search the main title with and without subtitles, credit variants including compiler versus author, year and imprint. Missing ISBN, mismatched work type, different pagination or a generic title with a variant author spelling must not rule out a comparison. Follow prior pair links to other copies of the printing, including cropped files with longer titles. Verify the imprint and colophon on the originals. Distinguish the year signed for printing from the stated publication year.

The catalog MD5 identifies the file. Compare different scans using their content. Use the actual file format, checking the source when its extension and MIME type disagree. Keep PDF, EPUB, FB2, DOCX and other formats in separate preference groups. Different scan layouts within PDF are still one format.

## Repeated scans within one PDF

Compare the printed content and layout, including marks, inserts and folds. Matching page numbers alone are insufficient. Preserve meaningful variants such as views with and without a correction slip. Keep uncertain pairs open.

For confirmed repeats, record the MD5, both PDF page ranges, known printed folios and comparison evidence privately for future restoration. Count each distinct printed page once for coverage and bibliographic extent. Account for spreads and gaps before reporting a total. Preserve the actual PDF page count and the original file. Repeats alone leave inclusion and issue membership unchanged. Any restored copy requires a separate restoration decision.

## Compare the evidence

1. Establish the edition, printing and exact unit from title pages, imprint, contents, masthead, local and cumulative numbering. Separate differently scoped objects such as a bound year, a single issue and a loose article. Record a cross-format link when the underlying edition matches. If only the work matches, leave edition identity open.
2. Start with the beginning, end and interior samples. Use normalized text passages for searchable files, page images for scans and ordered sections for reflowable books. Preserve meaningful differences in scripts, wording, illustrations and notes. Shared boilerplate, OCR errors and normalized text matches can mislead.
3. Before confirming redundancy, align the full contents in both directions. Account for spreads, inserts, blanks, cropping, page order, repeated leaves, covers and supplements. Inspect discrepancies at sufficient resolution. Record compared versus expected spans for each file and any unverified material. Samples can support a probable match. They cannot establish full equivalence.

For single pages versus spreads, map the actual printed sides. Split only genuine spreads. Account separately for single covers, blank sides, foldouts, plates, introductions, contents and the colophon. Check the physical order and inspect every unmatched side or changed offset visually. A page-count ratio or a failed image match cannot settle coverage.

Check inside covers and both halves of the first and last spreads for unique illustrations, identifiers and credits. In the 1993 edition of «Бишек җырлары», the left half of PDF page 2 in publication 25774 supplies an illustrated credit page absent from the single-page files. Match relocated plates separately from the numbered text. Inspect printed folios on both sides of each gap, even if the table of contents lists the missing pages.

For reset text, align the complete text in reading order across page breaks. Check each section, stage directions, footnotes, illustrations and end matter in both originals. Inspect gaps visually to separate OCR loss from omissions in print. Record any unique passages and unresolved gaps before recommending one listing.

Compare the last nonblank pages and account for any unmatched text after a shared ending. A file with fewer PDF pages can contain an extra work. Check punctuation, headings and reading order before interpreting a normalized prefix match.

Check formatting that conveys meaning. In the 2004 literature olympiad guide, publications 19596 and 41243 have identical extracted text, but one marks answers in bold on rendered page 18. Inspect changed emphasis, diagrams and answer keys before treating files as equivalent. When a repository inserts a banner or moves a citation sheet, isolate the added material and verify the remaining pages, portraits and navigation in order.

## Decide the relationship first

| Finding | Record when |
| --- | --- |
| Confirmed duplicate | Same edition, printing, unit and format with equivalent content verified throughout. Note whether the scans differ. |
| Probable duplicate | Same edition, printing and format appear likely but comparison is incomplete. Record the missing check. |
| Partial overlap | One file contains only part of another or each contributes unique material. Identify the direction, pages or sections, including fragments and previews. |
| Distinct | Evidence establishes different works, issues, volumes, printings or revisions. Record the discriminating fact. |

Record **alternate format** separately when the edition is verified across formats. Keep both formats even when their text matches exactly. For conflicting evidence without a defensible decision, leave the pair unresolved and state what would settle it. Do not infer equivalence through chains of partial or probable matches.

## Recommend retention

Apply this order to **all duplicate matches**, regardless of how they were found. Compare only within the same edition, printing, unit and format.

1. Establish completeness, legibility and page order first, including covers, plates, inserts and supplements. Preserve unique material. If the unrestricted copy lacks useful content or is unreadable where the restricted copy is legible, retain both for discussion. Never replace a complete copy with a fragment.
2. Among equally complete, legible equivalents prefer `sharing_restricted = false` over true, even over an earlier preferred scan. If the restricted scan has materially better detail, recommend the unrestricted copy for readers subject to public eligibility. Preserve the better scan and bring the visible loss to the owner before any retirement. If all copies are restricted, recommend a private keeper only.
3. Within the same sharing status apply the visual rules below. Compare images at comparable scale across sharing statuses too, so potential losses are visible. Explain the differences. File size, nominal resolution and automated similarity scores alone cannot decide quality.

| Scan comparison | Retention decision |
| --- | --- |
| B1. Same scan, different compression | Confirm that all pages align. Prefer the less compressed version when it preserves detail or avoids visible artifacts. Check fine lettering and illustrations. |
| B2. Different scans, one visually superior | Prefer the complete scan with clearer lettering, intact margins, faithful color and better illustration detail. Check cropping, damage, markings and legibility throughout. |
| B3. Better images versus searchable text | Keep the visually superior complete scan even when only the other copy has OCR. Use extracted text to investigate identity or gaps. Give searchability no weight, even in a tie. OCR alone does not justify retaining a second scan. |

Revisit earlier keep-both findings based on OCR, unresolved layout or incomplete coverage when the pair comes up for review. Preserve the earlier evidence. If the images leave a genuine tradeoff, describe it and retain both pending review.

Record a public recommendation for the whole group. Compare each alternative directly with the proposed keeper and list the MD5s, page mapping, unique material and reader tradeoffs. Check where embedded links lead. Distinguish useful navigation from links back to the same page. If multiple listings are warranted, explain what each adds or what remains unresolved. Track the recommendation, owner decision and verified catalog result separately.

Compare both catalog records before recommending exclusion. Verify missing title details, dates, edition statements and credits against the publication. Record proposed additions and source pages in private evidence. With authorization for metadata changes, fill verified gaps on the retained publication before excluding its duplicate. Preserve conflicting values for review and keep file-specific facts with their source.

- Name one preferred MD5 per unit and format where the evidence allows it. After completeness, sharing and visual quality tie, honor a suitable prior preference, then consider useful navigation, accessibility and catalog accuracy. If still equivalent, prefer the smaller file, then the lower publication ID. Identify the best available incomplete copy as partial and leave its gaps open.
- Distinguish the public listing from the files to preserve. A handwritten inscription or different layout can justify private preservation without a second public listing. Record its location and reader value, and keep it out of retirement plans. Retain complementary copies, useful alternate layouts and uncertain cases for discussion. Never trade away an improvement in one feature without checking what would be lost elsewhere.
- Flag a file of the same edition, printing, unit and format as a **cleanup candidate** only after direct comparison with the preferred file proves that the latter covers every useful part at equal or better quality. A fully contained inferior scan may qualify. Keep independent excerpts and previews separate. Exclude probable matches and unverified containment from cleanup candidates. Check every linked unit before flagging a combined file. A duplicate finding alone does not authorize removal.

When separately authorized to exclude confirmed duplicates, change only the redundant files' library inclusion. Verify that a publicly eligible keeper remains included. Preserve selection and storage, and verify both sides after saving. Record both publication IDs and MD5s, the choice and the evidence in private evidence. For an approved replacement with unrestricted files, show the read-only [archive plan](../../../../docs/document-cleanup.md#archive-approved-replacements) for the retained and retired MD5s. Leave restricted files in place. Keep duplicates, superseded editions and reconstruction inputs distinct. Applying a plan queues permanent removal and requires separate owner authorization.

## Reconcile confirmed duplicates before retirement

Reconcile before editorial exclusion as well as retirement. Check the keeper’s own title page, verso and colophon for missing ISBN, printed extent, authorship, compiler and production roles. Check genre and category against the contents. Record each proposed correction with its source pages. Apply the same procedure to ISBN and other confirmed duplicates. Group every approved donor by retained publication. Recheck the exact pairs, completeness, sharing, library decisions, cleanup state and publication identities. Do not mix in older editions, alternate formats or reconstruction inputs. A keeper decision alone authorizes neither a metadata change nor cleanup.

1. Compare all donors together against the current retained publication. Use the approved comparison and [source evidence](evidence.md). Treat raw upstream data as evidence. Extract verified bibliographic facts without attributing another file's provenance to the keeper.
2. With merge authorization, fill verified gaps in the live catalog. Preserve existing facts, ordered groups, nested roles and confirmed resolutions. Check identifiers, edition, year, printed extent, descriptions, languages, genres, subjects, audiences, host and source-work references. Check each contributor's role, person or publisher identity, classification and collection position. Reuse shared identities and aliases. A matching name alone cannot resolve a credit. Preserve a whole issue's role when a redundant fragment belongs to the same position.
3. Investigate disagreements against the retained file first. Check the imprint, masthead, credit pages or contents as appropriate. Distinguish original composition from publication, signed-for-print from issue year, page count from PDF sheets, and publisher from printer. With authorization correct clear errors even when the retained field is populated. Never concatenate competing descriptions or union credit lists blindly. Bring only unresolved or protected decisions to the owner, grouped by cause. Hold affected retirements until reconciliation is complete. Respect protected fields, pending proposals and other files on each publication. Recheck facts and revisions under lock when saving, then verify the retained record and projection.
4. Keep only the retained file's own previews, extracted text, images, accessibility information, source and storage records, processing states and file reviews. Even a missing extraction on the keeper does not justify copying one from a different MD5. Let separately approved cleanup remove the duplicate's derivatives. Do not archive old metadata in storage, reports or database rows. Track progress with pair IDs, field names, evidence locators and decisions only.
5. Before [archive execution](../../../../docs/document-cleanup.md#archive-approved-replacements), verify the reconciled records again. Never resume a paused archive as part of reconciliation. The original file archive and independent MD5 registry remain separate.

For multiple approved pairs, prepare a [private duplicate batch](../../../../docs/document-cleanup.md#prepare-a-private-batch) from the verified post-reconciliation revisions. Match every excluded MD5 to its final retained copy. Give the owner the batch name and preview command. Running the batch with `--apply` requires separate authorization for permanent cleanup.

## Resume without repeating comparisons

Follow [progress](progress.md) for saves. In batch evidence, distinguish unchecked, screened without a plausible match, and compared. Record each examined pair once by sorted MD5s, with both publication IDs, edition and unit, formats, method, coverage, source locators, sharing status, finding, confidence and remaining questions. Keep direction explicit for containment. Link both index entries only for publicly eligible pairs. Keep other comparisons in private evidence. An eligible peer may lack a collection review. Keep its comparison in the target’s evidence without advancing the peer’s collection status. Record the preferred MD5, alternatives to retain, any cleanup candidates and reasons per edition and format. Keep page fingerprints in the configured cache and temporary renderings in workspaces. Do not store pair lists, page data or new outcome codes in the PostgreSQL review ledger.

Reuse supported positive and negative decisions when evidence still applies. Compare a new candidate directly with the preferred copy and check any complementary material. Revisit only affected recommendations when relevant facts, eligibility or the preferred file change. If a preference changes, recheck every proposed redundant file against the new choice before carrying it forward. Report unchecked older files separately. Do not restart the entire collection review.
