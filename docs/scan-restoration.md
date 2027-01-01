# Scan restoration

Use [$scan-restoration](../.agents/skills/scan-restoration/SKILL.md) for supervised work. The CLI exposes the same steps without a terminal. Run commands from the Manzara checkout with the project environment. Follow the [database upgrade procedure](operations.md#database-tools) to the current head. Scan tables arrive in revision `20261227_0085` and inventory uses the current site export schema. Upgrade Sync and transfer workers together before using any scan changes. A full snapshot needs at least two pool connections and version changes need at least three. Stop other local CLI sessions before writing.

## Separate newspaper issues

After confirming each issue boundary from the mastheads and closing imprints, run
`python -m app scan split-issues SOURCE --start 3` for two issues beginning on PDF pages 1 and 3.
Replace SOURCE with the selected original's MD5. Page 1 is implicit. Repeat `--start` in increasing
order for more issues. The last issue ends on the last page.

The command copies whole pages, checks rendering and searchable text against the verified source,
and saves the PDFs and `report.json` in `durable/library/issue-splits/<report UUID>/` under the
configured artifact root. The report maps page ranges to file hashes and exact catalog matches.
Review the output and compare other copies by printed content, since different scans can have
different hashes. Reuse an existing complete issue when appropriate.

Preparation leaves the source, storage, catalog and scan review queue unchanged. Register new
issues separately with their own file reviews and [membership details](catalog-model.md#collection-membership).
Keep the original available until every issue is accounted for. The same-publication replacement
commands cannot register a compilation as several publications.

After confirming individual issue records, public previews and the export projection, plan
`python -m app scan archive-split SOURCE --report REPORT_UUID`. This path requires the exact
split PDFs, each registered as a separate reviewed issue of the original periodical.
Review the listed publication IDs, dates and numbers. With owner approval, close the interactive
CLI and repeat the command with `--approval DIGEST --apply`, using the plan's approval digest.
It checks the source pages against the issues, verifies primary storage, and copies the original
to the owner-only archive under `issue-splits/<report UUID>/<source MD5>.pdf`. Only after byte
verification and a locked catalog recheck does it exclude the compilation from future exports.
Its publication, selected file, metadata, reviews and original storage remain intact. Existing
direct links still work. No cleanup is queued. Run `python -m app export-library` to refresh
the public bundle. On interruption rerun the plan. A verified copy can be reused. An archived
status requires both the verified private copy and the expected catalog exclusion.

## Finite reviews

```bash
python -m app scan status
python -m app scan start --md5 ORIGINAL
python -m app scan next
python -m app scan propose DRAFT --recipe '{"deskew":1.25}'
python -m app scan decide NEW_DRAFT corrected --note "Level lines, intact folio and margins" --reference "tilted text"
python -m app scan next
```

Replace uppercase identifiers with the exact MD5 or UUID returned by the preceding command. Repeat `--md5` for several books in the desired review order. The scope retains the first occurrence of each eligible file. Omitting the option freezes **all newly eligible public PDFs** in publication order using the same snapshot and checks as site export. Only one scope can be open. Generated versions, previous decisions and blocked books stay out of ordinary discovery.

- `next` opens one page, returns the current draft unchanged, finishes one book, or reports closure. Use the returned directory for `before.png`, any `after-N.png` and `candidate.pdf`. Stop between commands to pause. After interruption check status and resume with `next`.
- `decide ... --next` commits one inspected draft and then performs one `next` step in the same CLI session. The response includes the decision and either the next draft or the book result. After a lost response check status before proceeding. A failure opening the next page leaves the decision committed.
- `scan survey SCOPE --books N` measures up to N untouched books in the open supervised pass, one at a time. It releases both locks between books and waits up to one minute for a busy session. This optional preparation renders at 1024 pixels on the longer edge. Under the private scope workspace, `survey-ANALYSIS_VERSION/summary.json` lists measured books, approximate defect counts and errors. The adjacent files store per-page measurements. Repeating the command skips saved results and continues a partial file from the last group of 16 pages. Surveying never writes a draft, approves a repair, closes a page or replaces a PDF. Use `scan next` for full-resolution review. It includes `survey_hints` when available for that page and version.
- Proposals replace the active draft UUID. Work from the original each time. The budget is an initial proposal and three revisions. Commit only the current UUID. The available outcomes are `clean`, `corrected`, `preserved`, `unrepairable` and `question`. Only a corrected decision substitutes a reviewed fragment. All five close the page.
- A verified donor can substitute a whole damaged image-only side with `scan propose DRAFT --donor OTHER --donor-page 12 --printing-evidence "..." `. The reviewer must establish identical printing, side and content. Use a distinct eligible source and an unaudited donor page. Do not replace meaningful unique markings or fill missing letters by inference.
- For a missing folded center sheet, use the [supervised center recovery](#missing-center-sheet) only after verifying both sides of the gap against a second copy of the same printing.
- Review unchanged material and report gaps when no safe correction exists. No automatic deletion, reordering or insertion of absent leaves. The renderer rejects encrypted and signed changes, unsupported searchable transformations, annotated replacements and splits that would invalidate page labels or forms. Geometry-only changes to searchable pages move the original PDF content together. Verify alignment visually.
- `scan status --md5 ORIGINAL` reads the book, report identity and version transitions. After the current scope closes, use `scan retry ORIGINAL` for an explicitly requested operational retry or `scan reaudit ORIGINAL PAGE --reason "..."` for one expressly reopened source page. A changed recipe is never authority to revisit completed work.
- `scan start --unattended` is gated by method promotion. It refuses to open a pass while no method is approved. Once promoted, `scan next --pages N` runs up to the limit or one book boundary. An unattended outcome records the automated decision only. Uncertain pages are preserved. No automatic publication.

PostgreSQL owns scope, decisions, draft identity, report digest and version phases. Private working renderings are under `artifacts_root/workspaces/library/scan-restoration/UUID/`. Keep active workspaces until decisions commit. Back up `artifacts_root/durable/library/scan-restoration/` alongside the database. Accepted fragment directories are named by decision UUID. Report directories are named by report UUID and contain `report.json` plus one `reader.pdf` only for changed books. A report links each source page to output numbers, decisions, candidate evidence, donors and unresolved issues. Missing or modified accepted artifacts block assembly. Do not edit the database to simulate progress.

`book_context.matches_scan` identifies the earliest previous source scan in this book with an identical saved before-image checksum. Check the sequence using recorded notes and folios. Repeated blank sides can be intentional. Preserve each position and flag unexplained repetition or missing content. Differently rendered copies can evade this check.

`findings.check_footer_edge` gives normalized boxes around small isolated marks close to the bottom edge or either side of the footer, including centered page numbers. `findings.check_text_edge` reports lines of aligned marks that approach either side, including captions. Check these boxes at native resolution for clipped folios or letters. Repeated decorations can also trigger a warning. Compare the source and proposed output, check the embedded image bounds for recoverable margins and record any loss. A neighboring page number cannot supply missing ink.

The `check_edge_streaks` finding lists runs of nearly constant dark strokes at an edge, in fractions along the side from top or left. Inspect the embedded scan for smeared line endings or captions. Barcodes and ruled material can produce similar runs. Preserve the source when streaking has replaced part of the type and no matching copy exists.

`check_fading_ends` marks a band where several aligned lines have unusually weak strokes at the ends, even with a wide margin. The detector skips thin, dark horizontal strokes such as intact dialogue dashes. It also skips groups where every line end still has dark ink. Inspect the last characters at native resolution. Other repeated punctuation or a narrow column of numbers can trigger the same warning. Preserve gaps if the embedded image is already missing ink.

## Missing center sheet

Use this PDF-only procedure for a left-to-right book whose middle scan shows the two sides beside a missing four-page sheet. Confirm visible folios, the missing sequence and the exposed binding. Inspect the matching copy's three consecutive middle spreads. Match the first left and last right against the original, including typography, line breaks, illustrations and imprint. If the evidence is uncertain, preserve the original and report the gap.

Supply the first of those three donor scans and the measured horizontal fold positions on the original, first donor and last donor. For example, with an original of 15 scans and a donor of 17 scans, use the measured values in place of these illustrative fractions.

```bash
python -m app scan propose DRAFT --donor OTHER --donor-page 8 --printing-evidence "EVIDENCE" --recipe '{"center_sheet":{"source":0.50,"first":0.49,"last":0.50}}'
```

The original must have an odd number of scans. The other copy must have exactly two additional scans. The three donor scans must be unaudited. Only unrotated, unannotated image-only spreads are supported. Inspect all five outputs in order. The original left side is followed by the first donor's right side, the complete center illustration, the last donor's left side and the original right side. Check seams, paper differences and all printed matter. Record the source of the inserted pages in the review note. Assembly accepts a five-part fragment only for the explicitly reviewed center. Portable callers pass `center_sheets={source_page}` to `assemble` for that fragment.

## Recipes

The [portable engine](../app/modules/library/scan_restore/) accepts RGB uint8 arrays. Use `analyze(rgb)`, `correct(rgb, recipe)`, and `assess(before, after, recipe)` with measurements for the source and each result. Copy the package directory intact into another Python 3.12+ project with the same NumPy, OpenCV, PyMuPDF and Pillow versions in [requirements.txt](../requirements.txt). No catalog, credentials or model are needed. `prepare(page, folder, recipe)` produces a candidate and measurements. `assemble(source, destination, replacements)` takes one-based indices mapped to (fragment path, SHA-256). `restore_pdf(source, destination, workspace)` uses promoted methods only and returns diagnostics without writing a duplicate PDF if nothing changes. Supply a fresh workspace and a new destination.

Coordinates are fractions of the current image measured from the top left. Apply rotation before all other operations. A split takes left and right subrecipes in their respective coordinates.

| Key | Input |
|---|---|
| rotate | Clockwise 0, 90, 180 or 270 degrees |
| split | Object with `at` between 0.25 and 0.75 at mid-height, optional `tilt` from −4 to 4 degrees, optional `left`, `right` recipes and `order` of `ltr` or `rtl` |
| backdrop | List of confirmed near-black scanner edges (`left`, `top`, `right`, `bottom`) or an object mapping edges to depth limits |
| faded | One object or a list of up to 16 objects with `box` [left, top, right, bottom], `strength` from 0 to 2 and optional `background` of `paper` (default), `newsprint`, `worn`, `glare`, `textured`, `pastel`, `color`, `light_line`, `light_type`, `patchy_type` or `aged_type`. The last four limit strength to 1. Combined area is limited to 15% of the image except for supervised blocks of body type |
| margin | [left, top, right, bottom] entirely inside the outer margin, visually confirmed empty behind an obstruction |
| finger | Object with `box` [left, top, right, bottom] touching an outer edge and `paper` [left, top] for a separate, equally sized blank sample on the same scan. Optional `protect` [left, top, right, bottom] preserves a small visible mark touching the shadow. Use full scan coordinates and keep it inside `box`. Verify the protected pixels are unchanged. This cannot recover hidden marks or authorize work over print. |
| crop | [left, top, right, bottom] preserving at least 65% of each dimension |
| despeckle | Boolean true for a limited median filter |
| lighting | 0 to 1 for low-frequency luminance correction preserving paper hue |
| contrast | −0.25 to 0.35 relative to local paper luminance |
| perspective | Eight numbers for clockwise corner pairs starting at upper left on the cropped image |
| deskew | Measured slope in degrees from −8 to 8, positive for lines descending to the right |
| dewarp | Five measured vertical offsets in page heights at equally spaced horizontal positions, each within ±0.045 |

When deskewing an image-only PDF page with `deskew` alone or aligning an image-only spread, the renderer fills only the exposed corners of the enlarged canvas. It samples paper along each edge to follow local shading and samples each leaf separately for deskew after splitting. The brightness limit applies to all channels together to preserve the color of shaded paper. Check the edges for visible color steps on uneven or illustrated stock.

On an unrotated image-only scan, `crop` alone or with `deskew` clips the original PDF image before rotation without resampling. This also applies to an individual leaf of an image-only spread with zero fold tilt. Check the entire strip at native size for printed or handwritten marks and keep a clear margin. If a partial facing page intrudes, verify that its text, pictures and unique marks are present in full on the adjoining scan before clipping the overlap. Use this only when the edge intrudes on the reading view. Clipping does not remove underlying PDF data.

```bash
python -m app scan propose DRAFT --recipe '{"split":{"at":0.51,"left":{"deskew":1.2},"right":{"deskew":-0.7}}}'
python -m app scan propose DRAFT --recipe '{"backdrop":["left","bottom"],"split":{"at":0.4937,"tilt":0.72}}'
python -m app scan propose DRAFT --recipe '{"backdrop":{"bottom":[[0,0.02],[0.2,0.005],[0.3,0]]}}'
python -m app scan propose DRAFT --recipe '{"faded":{"box":[0.54,0.49,0.76,0.73],"strength":1.5},"split":{"at":0.5}}'
python -m app scan propose DRAFT --recipe '{"finger":{"box":[0,0.45,0.06,0.56],"paper":[0,0.30]}}'
```

Treat `findings.possible_spread` as a gap estimate and `findings.fold` as a line estimate. The fold detector checks for clear margins on both sides to reject aligned paragraph edges. For a nearly full-height central crease, it can also check beyond stained binding holes. Look for vertical printer marks on the seam before choosing a cut. It compares weaker candidates with fainter creases near the center. On center spreads, `findings.staples` estimates the seam from two pairs of short vertical strokes or two diamond shapes formed by bent staple legs. The detector excludes strokes connected to tall frames before looking for paired legs. A conflicting fold estimate is suppressed. Verify that the marks are binding staples. Artwork can mislead all three detectors. Check both ends of the physical seam, headings and reading order. Positive `tilt` means the bottom of the seam lies left of the top. The engine aligns the seam on an expanded canvas before splitting. Measure additional per-side deskew relative to that alignment. Keep deliberately tilted verse and captions.

Approve `backdrop` only after checking the entire selected edge for printed black. It masks near-black runs from the exterior with white canvas and leaves the paper tone alone. If a dark illustration meets the bed, bound the mask with 2 to 64 increasing [position, maximum depth] points per side. Positions run top to bottom on vertical sides and left to right on horizontal sides. Depth is a fraction of the perpendicular dimension up to 0.12. The limit interpolates between points and is zero outside their span. Inspect dark corners and the narrowest marks at native resolution.

`findings.backdrop_jumps` lists intervals along each edge where the measured depth changes abruptly. A corner or a printed shape touching the scanner bed can cause such a jump. Check the original around each interval and use explicit limits where needed.

When a reflective scanner rail breaks a confirmed black strip into fragments, a side may use `{"limit":[[0,0],[0.8,0.004],[1,0.005]],"threshold":110}` in place of its point list. The integer threshold from 42 to 145 applies to the brightest RGB channel. The extension follows a near-black run and stops at the first pixel above the threshold. A reflective outer edge must lead continuously to a near-black core within the first 0.4% of the page dimension. Reviewed limits always apply. Inspect the extended strip at native scale. Avoid this extension beside dark artwork.

Use `faded` only on visually isolated text. On aged paper with diffuse show-through, `"background":"newsprint"` limits darkening to existing strokes with a sharp local luminance drop. Compare the reverse-side print, diacritics and thin strokes at native size. On uniform colored panels, place the box entirely inside the panel and select `"background":"color"`. This darkens pixels only where both brighter color channels fall below the panel background. Overlapping boxes use the stronger effect at each pixel. Check for amplified speckle and retain gaps in missing ink. Avoid drawings, shadows and patterned paper. Both `faded` and `backdrop` use the whole scan coordinates before a split. For unrotated image-only spreads with these adjustments and optional per-side deskew, the PDF keeps the original compressed artwork under transparent overlays and clips each side separately. The RGB replay uses raster geometry and can differ at edges. These methods require individual review.

Use `--reference LABEL` on a clean control or accepted repair to save a separate private image example. `scan reference UUID` replays the RGB recipe from those pixels into a new workspace for comparison. It does not execute PDF reconstruction, re-open an original, update audit results or promote a method. Follow [review criteria](../.agents/skills/scan-restoration/references/review.md) for algorithm changes.

For a full block of prose that is difficult to read at normal viewing width because the type is faint throughout, use a single `"background":"light_type"` box with strength up to 1. Include only body text and a small border of bare paper. Keep stamps, artwork and marginal notes outside. The box can cover up to 80% of the scan, with each dimension between 256 and 4096 pixels. The method checks for rows of weak print on consistent light paper. It darkens only marks with local contrast and neighboring ink. Compare the weakest and strongest lines at reading width and native resolution. Leave already legible print unchanged.

For patches of faint text among stronger lines on nearly white paper, use `"background":"patchy_type"` with the same single-box limits. This supervised method measures the contrast of nearby strokes and reduces the adjustment near darker print. It requires multiple rows and evidence of weak ink. In washed-out areas it can strengthen lighter traces supported by neighboring pixels. Leave room for the adjustment to taper in blank margins. Check the transition across the faded area, the interiors of letters and any speckle at native size. Preserve missing strokes as gaps.

For unevenly faded prose on older, lightly tinted stock, use `aged_type` only if lines are difficult to follow. It estimates local paper tone and nearby ink density, then strengthens clustered midtones while limiting changes to dark strokes. If the 21-pixel median varies too much, it also measures the background with a 31-pixel median to include more paper around dense lines. Both use the same limits on paper tone and ink coverage. Inspect broken letters and faint line ends closely. For `light_type`, `patchy_type` and `aged_type`, a landscape spread can have two separately reviewed boxes within the same 80% total area limit. Keep the left box wholly within the first 49% and the right box within the last 49% of the scan, clear of the actual binding. Check each side independently.

For a single washed-out heading or line on nearly white paper, use `"background":"light_line"` only if ordinary adjustment is insufficient. Include blank space above and below. The box must be 32–256 pixels tall and at least three times as wide, up to 4096 pixels. The script measures nearby ink over the height of the line. Check for amplified speckle and thin strokes at native size, especially in the palest words.

For a few worn characters that still show traces of ink on uniform paper, use `"background":"worn"` only if ordinary adjustment is insufficient. Include some dark type in the box and keep each dimension within 512 source pixels. The stronger curve acts only on pixels more than 16 gray levels darker than the estimated paper and reduces its effect near surviving dark strokes. Compare nearby letter widths and gaps at native size. Reject an adjustment that thickens intact type, joins letters or emphasizes compression artifacts.

For washed-out line endings on white paper, `"background":"glare"` uses the local difference between surviving strokes and the surrounding paper. Restrict each box to 512 pixels per side with some dark type, median gray at least 245 and 90th percentile at least 250. It suppresses changes around intact dark letters. For an isolated glyph without dark type, use a box up to 96 pixels per side on nearly white paper (median gray at least 252). It requires clustered marks across multiple rows. Exclude grid lines. Check for amplified speckle and broken strokes at full resolution. Preserve missing ink as gaps and flag residual damage.

For broken dark type on scuffed or textured stock, `"background":"textured"` estimates the local paper with a 17-pixel median. Only darker pixels with nearby dark marks and support along a line can be strengthened. Select complete words or lines with a little paper around them, 24 to 1536 source pixels per side. Inspect grain, spaces and punctuation at native resolution. Report any gaps that remain. Never use this mode to infer missing strokes.

For white type on a dark background, `"background":"reverse_type"` brightens existing strokes. Use boxes of 24 to 512 pixels per side, one per line, clear of illustrated marks. Keep white and dark lettering in separate proposals. Compare the weakest characters and any light speckle at native size. Reject the proposal if it merely makes scattered fragments more prominent. Missing labels must stay unresolved without a verified copy.

For pale colored letters on light, nearly neutral paper, try `"background":"pastel"` with a low strength such as 0.5. This mode measures ink in the most affected color channel and limits darkening by local brightness and color. Select isolated lines and check the first and last letters, spaces, dots and faint marks at native resolution. Reject color smears or amplified compression noise.

If a visually verified donor has intact but faint letters, the next proposal may repeat the exact donor, page and evidence with `--recipe '{"faded":...}'` using boxes measured on the donor. Only image-only donors support this adjustment. It counts toward the same four proposals. The renderer verifies pixels outside the mask against the donor. Compare the result against both copies and record any paper or color differences.

### Fingertips in empty margins

`findings.possible_finger` suggests warm shapes at the edge, including small arcs on discolored paper and bright nails on cool covers. When sparse saturated red appears across most of the sheet, the detector lists predominantly red edge shapes separately under `possible_edge_art` to reserve space for other candidates. A high-contrast shape with at least three other nonoverlapping matches along the same margin is also listed as possible edge art. Review both groups and inspect the entire scan. For a pale side nail, the detector looks for a curved rim and a pink shift relative to nearby paper. If a stained margin obscures the rim, it checks for smaller warm regions inside the stain using their overlap with the stain, since the center of a crescent may fall outside it. When a glossy nail merges into a long scanner edge, the detector looks for a compact pink reflection with a curved darker rim between a bright center and near-white paper. On yellowed paper it checks for pink near a highlight and compares the color with the adjacent stock even when the brightness is similar. Pale nails can still be missed, and stains or artwork can trigger hints. Leave inconspicuous slivers alone. Confirm that the obstruction, its shadow and the paper sample are clear of text, folios, stamps, handwriting and artwork. If content may be hidden, follow the donor review procedure. Never guess at missing strokes.

When a warm shape fills a corner, the detector also compares it with a wider area of nearby green paper. Inspect beyond the alert box for a worn or folded cover edge before deciding. The mask compares pink highlights with the chosen paper sample and requires a connected warm core. On green stock a bright highlight can occupy most of the obstruction. The mask still requires a darker warm rim. Check the repaired edge for residual pink, changes in paper grain and accidental removal of a thin page edge.

Leave clear paper around the fingertip on all interior sides of the box. Keep the box within the outer 12% of the width or 10% of the height, with neither dimension exceeding 28% of the scan. Inspect both regions at native resolution. The supervised method follows a warm rim and its connected shadow, encloses nail highlights against the edge and blends tone-matched paper only over that mask. For glossy nails on near-white paper, a partly colorless rim must form a continuous curve that touches the side at both ends and encloses enough dark pink pixels. Inspect both ends at native resolution. The mask shortens the soft blend near a separate dark mark and rejects a mark too close to the solid patch.

On an unrotated image-only PDF using the original scan with overlays, the renderer verifies the patch and all pixels outside its mask before applying geometry. It keeps paper color and opacity separate to avoid a dark outline when rotating the page. Deskew corners sample the corrected margin. Inspect the final tilted edge and nearest printed marks at the same scale. Reject any residual arc, copied speck, or loss of detail.

## Directed reconstruction

For an owner-approved structural correction identified by a complete copy comparison, use
`scan reconstruct` on simple image-only PDFs. The source must be outside scan inventories.
Neither input may have version history or be an existing scan result.
This operation leaves the open audit and its page coverage unchanged. It never discovers edits.
Inspect both printings, the affected sides and their neighbors first. Check for marks, gaps, readable
credits and any unique material before choosing the exact pages.

```bash
python -m app scan reconstruct SOURCE --donor OTHER --page 3 --page 4 --printing-evidence "EVIDENCE"
python -m app scan reconstruct SOURCE --donor OTHER --donor-scope UUID --page 8 --printing-evidence "EVIDENCE"
python -m app scan reconstruct SOURCE --repeat 42 43 --printing-evidence "EVIDENCE"
```

By default the donor must also be outside scan inventories. For a donor already waiting in an
open supervised pass, check `scan status --md5 OTHER` and supply its exact `--donor-scope` UUID
on both plan and apply. The donor must still belong to the same publication recorded in that
scope and have no draft, page count, page judgments, retry reason, redo, report or result.
The report binds the scope to the donor and page instructions. Staging rechecks eligibility
under the scan lock. If the donor review has started, leave its progress intact and stop.
Borrowing a page leaves the donor selected and preserves its place in the pass.

For an insert scanned at the end of two different issues, verify the printed parent number,
both closing boundaries and every insert page. Use `scan reconstruct SOURCE --donor OTHER --omit-shared-tail FIRST --printing-evidence "EVIDENCE"`
only when OTHER is the correct parent and the PDFs have equal length. FIRST is the one-based start
of the misplaced insert. The operation checks alignment with the same positions in OTHER and keeps
all preceding pages of SOURCE. Verify the empty output mappings and repeat the option on apply.
The parent remains unchanged.

For two verified consecutive parts of one printing, use `scan reconstruct SOURCE --donor OTHER --append --printing-evidence "EVIDENCE"`.
This preserves every source page and appends every donor page in order. Review both `mapping` and
`donor_mapping` in the report. Repeat `--append` on apply. The donor still requires separate archival.

For directed reconstructions with separately assembled Markdown, verify the reading order, footnote
identifiers and every image against the page mapping. Publish independent images under the target
MD5 and a ZIP named `TARGET.zip` containing `TARGET.md` in the content bucket. Only after inspecting
that archive, pass its lowercase SHA-256 as `--content-sha256 DIGEST` on both switch commands.
The switch verifies the digest and registers the new content location and assembly method atomically
with selection. It refuses to overwrite an existing extraction. Omit this option for a PDF alone.

The default donor operation copies the same one-based PDF positions. To limit one listed page to a rectangle,
add e.g. `--patch '{"page":3,"from":[0.4,0,0.8,0.2],"to":[0.4,0,0.8,0.2]}'`.
Use measured donor and destination rectangles in normalized left, top, right, bottom order.
The overlay preserves the underlying scan and scales the donor rectangle to the destination.
For a sparse heading on light paper, an optional `"match_paper":true` in the patch adjusts the
donor crop's RGB gains to match the median background before embedding it. Check the ink and
seams at reading resolution. Use `--repeat FIRST LAST`
only when the inclusive range duplicates the immediately preceding run of equal length.
The alignment check rejects poor matches. Verify every folio and both boundaries yourself.

The plan writes a private report and reader, verifies every output rendering and previews the
archive stage. Inspect the mapping and PDF in the report directory. With approval, repeat the
same command adding `--report REPORT_UUID --target TARGET --review "RATIONALE" --apply`.
It rebuilds the exact result and rechecks the report, revisions and bytes before staging.
Continue at step 2 below. This approval never queues permanent cleanup. Preserve separately
listed alternative scans independently, following the [replacement archive rules](document-cleanup.md#archive-approved-replacements).

## Replacement and undo

Every operation below refers to exactly two file identities belonging to the same publication. Inspect each plan without `--apply`. The current publication, protection, review, primary location, archive and preview checks must pass. If the owner declines or a guard fails, keep the current version and report the phase. After a lost acknowledgement check `scan status --md5 SOURCE` and `cleanup queue` before any retry.

1. Run `python -m app scan replace SOURCE TARGET`. Review the current report, source coverage, accessibility, unresolved cases and output. Confirm that file-specific access modes still apply. If the library or accessibility judgment is uncertain, hold the change. With the owner's approval for this exact replacement, repeat with `--report REPORT_UUID --review "fresh editorial and accessibility rationale" --apply`. This verifies a private original, publishes the target bytes to primary storage, and stages the new document as included but unselected. The target URL can be accessible before site listing.
2. Run `python -m app --task book_previews --only-md5 TARGET`. Wait for ready previews. Plan `python -m app scan switch SOURCE TARGET` and apply with `--apply` under the same book approval. The command verifies both files and archive, attaches the reconstructed Yandex resource, selects the target and excludes the source atomically in PostgreSQL.
3. Run `python -m app --task export_library` to refresh the public bundle. Check the downstream site separately when applicable. The site uses MD5-derived paths and offers no automatic redirects.
4. Run `python -m app scan retire SOURCE TARGET`. This checks the verified local bundle against the uploaded export and the expected listing. **Obtain separate approval for permanent public storage cleanup** before repeating with `--apply`. Daily Sync rechecks the approved change, retained file and archive before removing original Yandex resources, managed storage versions and obsolete previews. It preserves the archived document row, its review history and the private original. Verify the archived phase and completed queue item. Never use `cleanup archive` to perform this switch.
5. To undo an archived change, reverse the pair. Run `python -m app scan restore TARGET SOURCE`, then repeat with `--apply` after approval. This stages the immediately preceding archived PDF and preserves the current file privately. Repeat steps 2–4 with the reversed arguments. Current publication metadata remains in place. The restored document retains its own review history and receives fresh locations and previews. Old share links may no longer work.

No transaction spans a provider request. A failed stage can leave verified objects for reuse. Never force a changed source, protected field, stale revision, competing cleanup, missing archive or mismatched object through the workflow. Preserve originals and reconcile the reported conflict before retrying.
