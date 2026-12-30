# Investigation method

## Establish scope

Read the [catalog model](../../../../docs/catalog-model.md), [file inclusion contract](../../../../docs/database-reference.md#primary-tables-and-fields) and [runtime configuration](../../../../docs/operations.md#runtime-configuration). Use the selected private YAML and configured schema. Check the deployed relations before querying. Use a short read-only repeatable-read transaction for the inventory. End it before inspecting documents or researching sources.

Start public discovery from [eligible MD5s](eligibility.md) only. Use the separate [private duplicate scope](duplicates.md) for ISBN reviews and direct copy matches. A missing usable title does not disqualify an otherwise eligible file. Keep the publication ID for shared bibliography. Distinguish the catalog completeness flag from page gaps discovered during inspection. Selection for public export, publication type and a collection's publication switch do not determine file eligibility. Stop and report unavailable configuration or unverified eligibility.

## Build and adjudicate candidates

1. Load the relevant inventory and earlier findings as described in [progress](progress.md). On initial review, evaluate existing collections independently. Record retain, rename, combine, split, reject or uncertain with reasons and affected members. Account for groups without eligible members separately.
2. Check the [knowledge index](../knowledge/index.md) for verified histories, naming conflicts, edition boundaries and numbering exceptions. Apply each finding only within its documented scope. Cite it alongside the evidence for the specific document.
3. Collect work and host titles, issue labels, series statements, credits, edition details, identifiers, dates and prior names. Compare normalized variants against both grouped and standalone records, open gaps and other files in the batch. Keep raw labels alongside search forms.
4. Look beyond title matches. An article heading may conceal a newspaper page. A named work can also be a numbered volume of an author's collected works or a publisher series. Search for evidence of a set even if there is only one holding.
5. Evaluate the strongest candidates against [relationship rules](relationships.md). Use [evidence](evidence.md) to resolve conflicting dates, numbering, edition identity and partial copies. Record why a plausible match was rejected so it need not be investigated again without new evidence.
6. Apply [copy review](copies.md) to plausible matches across the inventory, including different publication IDs. Compare new arrivals with earlier preferred copies and with one another. A second copy alone does not turn a standalone work into a series.
7. Assign each reviewed file a primary review outcome and record memberships and copy relationships independently. Update affected positions and gaps. Save the batch and report the remaining workload. Identify reusable discoveries for [knowledge maintenance](../knowledge/index.md). Keep unverified leads in private research notes.

## Compare collection members over time

For each in-scope member, compare eligible catalog records and prior evidence for comparable editions or issues. In a full review, order members by date and position. For a new arrival or a delegated check, use relevant neighbors and documented history as context only. Keep the existing scope, source inspection limits and correction permissions.

- Compare the shared title, numbering, publisher identity and printed imprint, publication place, authors and editorial roles. For books, distinguish an author's collected works from a series with different authors. Preserve individual volume titles and responsibilities.
- For periodicals, follow each field independently. A masthead change, move, new publisher and editor succession can occur at different times. Compare the nearest verified issues on either side when available. Record the last and first observed values with issue references. Leave the transition date open across gaps. Preserve concurrent regional editions, special issues and supplements.
- An issue can have editors and no issue-level author. Require explicit evidence of responsibility for the whole issue before accepting personal or corporate authorship. Keep editors in their actual roles and distinguish article bylines, cited works and advertisements from issue credits. Preserve genuine individual contributions. Never copy a staff list from a neighboring issue.

Use recurring patterns to locate discrepancies. A majority spelling or repeated extraction error cannot establish a fact. For each exception, record the target, relevant peers, decisive source or missing evidence, and whether it is a verified variation, a supported correction or unresolved. Group repeated discrepancies in the report and distinguish applied corrections from referrals.

## Bound the investigation

Start with metadata. Inspect relevant source pages if the answer could change a decision. Research a specific unresolved fact when a reliable external source is likely to help. Stop once evidence supports the decision or accessible sources are exhausted. Record the precise missing evidence for unresolved cases. Do not keep searching for unrelated publications to finish a fixed review.
