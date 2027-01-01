# PostgreSQL catalog contract

Use the [database reference](database-reference.md) for fields and queries. The [baseline SQL](../alembic/sql/baseline_0062.sql) and [forward migrations](../alembic/versions/) define the schema beyond [Python table metadata](../app/catalog/schema.py). Verify deployed objects before repairs. Follow [database tools](operations.md#database-tools) for upgrades and recovery.

[Catalog preflight](../app/catalog/preflight.py) checks required tables, columns and minimum revisions read-only. Flows add key, cascade, extension and candidate checks. Preview inspection uses one query. Preflights never migrate or fall back to legacy views.

## Durable model

| Object | Responsibility |
| --- | --- |
| Publication | Edition/translation/issue, bibliography, languages, identifiers, subjects/audiences, credits, optional host and source-work references and classification |
| Document | Stable MD5 file identity; library inclusion/evaluation, selection, completeness, restrictions, MIME, accessibility, locations |
| Entity / name / alias / contribution | People/organizations, observed spellings, identity aliases, contextual credit resolution |
| Classification | Parent-child taxonomy, stable classification IDs, generated paths/DDC |
| Collection | Reader-facing group with independent visibility and ordered publication memberships |
| Preview request / page | Intent, leases, successful generations, selected assets |
| Proposal | Pending changes and their review context |

Sync creates a publication per new MD5 and preserves existing membership. Matching ISBNs require review. [Cleanup](../app/modules/maintenance/guidance/cleanup.md) removes a publication and its bibliography with the last file. Sync also removes existing empty publications.

New files start pending unless restricted, in which case they start excluded. A publication is included when any file is included. Privacy and completeness still apply. See [file decisions and adapter writes](database-reference.md#primary-tables-and-fields).

One spelling can identify multiple entities. An alias alone resolves no occurrences. Confirm contributions individually. Publisher types derive from publisher mentions, then aliases. Active status and AI success do not imply human confirmation.

## Publisher name history

Use one identity for a publisher with documented continuity through a rename. Keep the current preferred name in `catalog_entities.display_name`. The edition's publisher credit retains its `name_id` even after a rename. Preserve each historical form as an alias. [Name periods](database-reference.md#primary-tables-and-fields) add evidence for the names actually in use over time. An alias alone can also represent an abbreviation, script variant or spelling.

Periods have inclusive bounds from 1 through 9999. Equal endpoints denote one year. Null means the boundary is unknown. A name can recur after a gap, and different names can coexist. Exact duplicate periods are rejected even with missing bounds. Keep unsupported endpoints null. Do not infer date ranges from the oldest and newest holdings. The alias pair is protected against reassignment or deletion while history references it. Check history explicitly before any merge, retirement or split.

The [publisher review](document-normalization.md#historical-publisher-names) owns continuity and evidence. The [site export](../app/modules/library/guidance/site-export.md#publisher-credits) exposes confirmed periods for navigation. A date alone cannot resolve or replace an edition credit.

## Store ownership

PostgreSQL owns domain facts and safety-critical checkpoints; SQLite owns disposable orchestration/provider/retry state under [root rules](../AGENTS.md).

| Workflow | Durable PostgreSQL | Local SQLite |
| --- | --- | --- |
| Personality | Decisions, fingerprints/contracts, identities/conflicts, explicit retries, evidence | Attempts, model exclusions, recovery |
| [Personalities skill](../.agents/skills/personalities/SKILL.md) | Latest editorial judgment per person identity, spelling or credit, independent of Gemini checkpoints and catalog approvals | None |
| Non-PDF | Outputs, unsupported decisions, verified MIME/recipes | Attempts/errors/deferrals |
| Cleanup | Plans, reviews, phases, cancellation/completion | Counts, run IDs, errors |
| [Scan restoration](scan-restoration.md) | Frozen scopes, versioned page decisions, review identities, replacement and archive checkpoints | None |
| Previews | Requests, leases, generations/pages | Attempts/errors |
| Metadata | Normalized facts, methods, protections and reviews | AI attempts/errors/deferrals/exclusions |
| [Library review](../.agents/skills/library-review/SKILL.md) | Latest editorial judgment per MD5, independent of inclusion and classification | None |
| [Metadata audit](../.agents/skills/metadata-audit/SKILL.md) | Independent full and [date](../.agents/skills/metadata-audit/references/dates.md) audit checkpoints per MD5, retained across removal and reimport. Only explicit reassessment replaces it. | None |
| [Collection review](database-reference.md#primary-tables-and-fields) | Latest review per document, independent of curated membership | None |
| [Publishers skill](../.agents/skills/publishers/SKILL.md) | Latest decision per publisher identity, observed name or publication, scoped through current library reviews | None |
| [Categories skill](../.agents/skills/categories/SKILL.md) | Latest review and separate private Gemini suggestion per publication. Only explicitly approved changes affect the public classification. | None |

Never fall back between stores or dual-write. [Adapter views](database-reference.md#read-projections-and-legacy-names) store no duplicate rows. Legacy upserts require `catalog_upsert` because views lack unique indexes.

## Collection membership

A document inherits every direct membership of its publication through `catalog_collection_members`. Use `catalog_collections.collection_id` as the stable identity across title changes. The checked text `kind` allows `periodical`, `multivolume`, `book_series`, `educational`, `literary_cycle` and `proceedings`. Keep source host metadata independent. Check collection visibility and file eligibility separately.

Order members by `sort_order, publication_id`. The optional textual `position` preserves printed numbering, ranges or other labels, including gaps. Its required companion `position_status` distinguishes confirmed numbering from reported and provisional labels. Leave both null for unplaced material. Never infer a printed number from the sort order. A section can distinguish a supplement, historical run, year or course level. A role can distinguish a fragment, draft, teacher guide or other component from a complete unit. Several publications can represent the same position. Membership alone establishes neither completeness nor duplication.

For `role = 'issue'`, keep the issue number in `position` and the publication year in `catalog_publications.date_published`. Since revision `20261222_0081`, the membership can also carry a `cumulative_number` (digits or a range), `issue_date` and inclusive `issue_date_end`. Use ISO text `YYYY-MM` or `YYYY-MM-DD` at the precision given by the source. An end requires a strictly earlier start of the same precision. Leave missing details null. A section may describe a run spanning several years. Never derive dates or numbers from section or order.

From revision `20261229_0089`, use `issue_designation` for the printed label of a special, thematic or anniversary issue. Only an `issue` membership can carry this optional nonblank text. Keep the masthead in the publication name. A designation can accompany a printed number. For an unnumbered issue leave both `position` and `position_status` null and keep its place in the reading order with `sort_order`.

Read those fields alongside the publication name for issue identification. Preserve the historical masthead and distinctive theme in the name. If a number needs correction, keep the printed reading and supporting sources in the review evidence. Bump the collection revision when membership details change.

From revision `20261229_0088`, store only reviewed masthead periods in `catalog_periodical_names`. Assign a positive `sort_order` within the periodical and retain the generated `name_id` across corrections. Record the private `evidence_batch`. Each inclusive year boundary is independently nullable (1–9999 when known). Changes can share a year. Use separate rows for distinct runs under the same name, including resumptions. Leave proposals in private evidence.

Link a verified issue through `catalog_collection_members.periodical_name_id` in the same collection. Leave uncertain links null. Neither the work title nor a year alone establishes the masthead. Save periods and related assignments together and bump the owning collection revision.

The per-file review ledger records investigation progress independently. Keep missing entries and detailed source evidence in the review artifacts. Revision `20261221_0079` requires a reviewed mapping of integer legacy IDs to kinds via Alembic `Config.attributes["collection_kinds"]` on populated legacy catalogs. Upgrade and apply the reviewed membership manifest in one transaction. Empty catalogs need no mapping. The old single membership column cannot represent the new data on downgrade.

## Relations and constraints

Editable facts live in [normalized relations](database-reference.md#ordered-metadata-relations). Generate Schema.org from these rows. JSONB holds proposals, operational checkpoints and manifests. Extraction and evaluation retain current methods without a model-response archive.

Host titles retain the source script and spelling. They describe where an item appeared, independently of `isBasedOn`, publisher credits and curated collection membership. The catalog protects the host type and name together under `part_of`. A title alone makes no identity claim about another catalog record.

Preserve order, repeated values, empty sufficient-mode groups, and absent versus empty URL lists (`urls_present`). `has_metadata` and `metadata_present` differ. Reference authors belong to `catalog_references`; deletion/publication-key changes cascade. Constraints protect credit slots, proposal membership, states, confirmed targets, ages, self-reference/merge status, URL presence, taxonomy/merge cycles, and shared DDC rules.

Use `tt-Latn-x-zaman` for Zamanalif Tatar, including exact-match filters in private YAML. Extraction normalizes former spellings before validation. Publication and reference language columns reject them.

PostgreSQL 18/UTF-8 triggers own `catalog_name_key`, `catalog_title_key`, and `catalog_identifier_key`. Names use Unicode case folding with `pg_unicode_fast`; collection titles replace runs outside the retained Latin/Tatar-Cyrillic allowlist with spaces and trim. ISBN keys retain only uppercased digits/`X`; other identifier values are unchanged. Derived search keys are not identity/uniqueness claims.

Projection scalars can be updatable. Write lists and role labels through their child relations.

## Mutations and privacy

Shared commands live in `app/catalog/`. Mutations check source/reviewed revisions and commit domain facts, proposals and checkpoints transactionally; stale snapshots raise `CatalogConflict`. Metadata needs publication/document revisions and preserves protected fields and confirmed contributions. Protected publication changes become review proposals; file/privacy/collection conflicts require explicit resolution. No general admin or metadata-proposal review CLI exists. Backend metadata validation permanently sets publication `metadata_review_order=-1`; automatic metadata saves preserve the whole validated bibliography and classification. The nonnegative review-order values remain for compatibility. Extraction selects by metadata presence and excludes admin-validated publications. See the [metadata contract](../app/modules/library/guidance/metadata.md).

Preview leases/claim tokens are durable; expired claims recover and failed regeneration retains prior success. Restricted outputs require private storage/authenticated delivery. Restricted files lose public preview eligibility; old object deletion remains guarded Maintenance work. Public automatic previews and static export follow [document](../app/modules/library/guidance/documents.md) and [bundle](../app/modules/library/guidance/site-export.md) contracts.

Any new persisted-data migration or compatibility choice requires owner agreement.
