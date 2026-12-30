# Static Library export

The separate public site consumes only `library.site_export` bundles, never Manzara tables. The task requires complete inventory, rejects source/retry controls, and checks catalog schema/revision read-only. Publication uses the configured primary S3 endpoint and credentials and the private `documents.primary_storage.bucket.site_export` bucket. Owners: `site_export.py` (public records), `site_export_bundle.py` (archives/verification), `site_export_repository.py`, `runtime/run_site_export.py`.

## Standalone export

Run `.venv/bin/python -m app export-library` to publish the complete bundle without opening SQLite, recovering runs or applying migrations. The catalog must already meet the export preflight. This command has no interactive run history. It logs to stdout and saves its summary under `workspaces/library/site-exports/`. SIGINT and SIGTERM request a safe stop.

Both this command and the interactive `export_library` task acquire the same nonblocking PostgreSQL advisory lock in the catalog database before reading the snapshot. The same session holds the lock through upload verification, using one pool connection. During preparation and upload, progress callbacks periodically check lock ownership on that session. The exporter also checks immediately before local replacement and upload. A lost session fails the run without reacquiring the lock. A competing export fails immediately. Other operations can continue. Catalog commits after the snapshot starts appear in a later export.

## Eligibility and publication

Export included complete unrestricted selected PDF files (`application/pdf`) of unmerged publications with verified primary locations in the configured public bucket and no active cleanup. Other file formats are excluded from publication and counted under `non_pdf` when otherwise eligible through the sharing checks. Verification means catalog checkpoints, not remote probes. One read-only repeatable-read snapshot includes ordered bibliography/accessibility/references, identities, taxonomy, collections, and successful preview assets. Collection publication is independent; content URLs require verified configured content-bucket locations.

Require extracted publication metadata, a recorded nonblank file evaluation method, and a completed [library review](../../../../.agents/skills/library-review/references/eligibility.md) on the same MD5. All three persisted review outcomes count as processed; current file inclusion must independently be `included`. Missing stages are counted as `metadata_not_extracted`, `not_evaluated` or `not_library_reviewed`. Review checkpoint details remain private.

Exclude source paths/upstream evidence, private/encrypted/signed URLs, credentials/checksums/workflow state. Invalid metadata remains repair state; restricted previews never export. Manzara owns eligibility, Schema.org validation, contextual identity resolution, joins, and public URLs.

Stage beside artifact `durable/library/site-exports/`, verify archive members/metadata/counts/checksums/unique IDs/paths/relation targets, then atomically replace `library-export-v1.tar.gz`. Stop/failure before replacement retains prior export; after replacement preserves the new bundle. Snapshot reads check stop between queries/batches with a 60-second statement timeout; preparation uses safe boundaries. Summary records path/checksum/revision/counts/exclusions.

Completed run summaries include `timings_seconds` for catalog reads, metadata composition, record projection, bundle preparation and verified upload. `snapshot_total` includes the catalog and metadata composition timings. `bundle_total` includes JSONL serialization, compression and archive verification.

After local replacement, upload the bundle to the fixed key `library-export-v1.tar.gz` on every run and verify the object's size and SHA-256 metadata through authenticated HEAD. The final publication step completes at a safe boundary even if stop is requested during upload. Upload or verification failure fails the task and retains the local bundle for inspection; the next run republishes a fresh snapshot. The log distinguishes verified upload from completion after lock release. If release fails, the run fails even though the upload passed verification. The summary includes the S3 URI. The configured credentials require write and read access to the export bucket. Backblaze may retain older object versions according to the bucket lifecycle policy.

## Bundle v1

Stable member order: `manifest.json`, `documents.jsonl`, `entities.jsonl`, `collections.jsonl`, `classifications.jsonl`, `redirects.jsonl`. Manifest identifies `manzara-library-export` version 1, metadata contract, counts, SHA-256, semantic revision, exclusions; records/arrays are deterministic.

Documents use `work` for JSON-LD and `file`/`relations`/`facets`/optional `preview` for build data. IDs are opaque namespaced strings; stable MD5/short suffix distinguish paths. Contributor/publisher routes remain role projections of `catalog_entities`; contributor role never changes organization kind. Only confirmed active entities plus confirmed contributions receive entity links. Contributor credits use confirmed display names where available. Publisher credits retain the edition imprint. Alias lists contain confirmed aliases and never resolve credits by spelling. The v1 bundle carries at most one classification and the visible collection with the lowest ID per document. Read all memberships from the catalog when a complete set is required. Latest successful public previews survive failed regeneration.

Personal credits require a confirmed contribution to an active confirmed person, a successful [Gemini normalization](../../../../.agents/skills/personalities/references/eligibility.md) of the credited person spelling and an identity-level personality review of the linked person. The compact NFC spelling must have a current `succeeded` checkpoint with a non-null canonical ID. The confirmed contribution determines the actual person, since editorial review can correct the Gemini candidate. Any saved identity review outcome counts. A spelling or credit review alone does not qualify.

Omit ineligible personal credits from both `work` and `relations.contributors`. They contribute no personality routes or document counts. The document stays eligible even if all personal credits are removed. Omit empty credit roles from `work` and keep an empty `relations.contributors` array when no contributors remain. Publisher and organization credits follow their existing rules.

In `entities.jsonl`, person records on personality routes now replace `name` with `display_name` and `name_components` in v1. Publishers and organizations retain `name`. Use `display_name` for reader-facing labels and fall back to `name` when reading earlier v1 bundles. When the canonical display starts with the stored surname and given name (or initials), the label puts the given name first and omits the patronymic and title. Otherwise it preserves the display name. The canonical catalog name still determines the path.

`name_components` contains nullable strings for `surname_full`, `surname_initial`, `name_full`, `name_initial`, `father_name_full`, `father_name_initial`, `sex` (M or F) and `title`. These come from the entity. When both father fields are missing, a single confirmed alias ending in the sex-matched `улы` or `кызы` can supply the full surname, given name and father's name together. It must contain exactly three alphabetic names of at least two letters each before the suffix. Ambiguous forms leave the stored components unchanged. The alias remains searchable in `aliases`.

When known, `work.isPartOf` carries the [host publication](../../../../docs/catalog-model.md#relations-and-constraints) title and type. It creates no entity route or collection membership.

Every newly exported collection record includes `kind`. A catalog `periodical` exports as `periodical`; all other [catalog collection kinds](../../../../docs/catalog-model.md#collection-membership) export as `collection`. IDs, paths and membership projection stay stable. Existing v1 bundles without `kind` remain verifiable.

A periodical in `collections.jsonl` can carry `name_history` in reviewed display order. Each entry has a stable `id` such as `periodical-name:1`, a `name`, and inclusive `start_year` and `end_year` integers or null. A null boundary supplies no year. The [catalog periods](../../../../docs/catalog-model.md#collection-membership) can include the current name and periods without exported issues. The canonical collection name and path stay unchanged.

In `documents.jsonl`, optional `periodical_issue.name_id` references exactly one entry in the history of `relations.collection_id`. Resolve by ID even when names repeat or years overlap. Preserve `work.name` for the individual issue. Omit the link for unassigned issues and omit the history for collections without reviewed periods. Earlier v1 bundles remain valid. The verifier rejects duplicate period IDs and missing or cross-collection targets. Publisher history retains its separate format.

A document whose projected collection is a periodical and whose membership role is `issue` includes `periodical_issue` with `number` (printed position), `number_status` (`confirmed`, `reported` or `provisional`), `year` (publication year as an integer), `date`, `date_end` and `cumulative_number`. Dates preserve the catalog's `YYYY-MM` or `YYYY-MM-DD` precision and inclusive ranges. Missing values are null; no numbering or dates are inferred. This optional object is outside the Schema.org `work` and uses the existing collection relationship. The export requires catalog revision `20261229_0088` or later. Optional [composition and edition dates](../../../../docs/database-reference.md#primary-tables-and-fields) travel in `work`. Only `datePublished` feeds the publication year facet and issue year. New bundles declare `schema-org.v10`, which allows `numberOfPages` on both books and individual periodical issues. The verifier still accepts v1 bundles declaring `schema-org.v7`, `schema-org.v8` or `schema-org.v9` with their original page-count rules.

### Category translations

Every newly published classification carries parallel root-to-leaf arrays in `labels.en` and `labels.tt`. Tatar labels use Cyrillic. English labels still determine URL slugs. Classification IDs, DDC and the managed Schema.org category code remain stable. Readers should display `labels.tt`.

The bundle writer checks every classification referenced by eligible documents, including pending classifications. It rejects missing or unequal paths, blank levels, Tatar labels lacking Cyrillic and direct English copies before staging or uploading. Unused vocabulary does not block publication. Standalone verification still accepts historical v1 bundles.

On failure, open the run's `library.category_translation_issues` artifact for classification IDs, DDC, both paths, one-based invalid levels and document counts. Correct the [catalog translations](../../../../.agents/skills/categories/references/taxonomy.md#tatar-translations) and rerun the export. Wording quality requires editorial review.

### Publisher credits

Render `work.publisher.name` on the edition. Link it through `relations.publisher_id` to the canonical publisher page. An unresolved credit keeps its spelling and has no link. The entity's `name` and path remain canonical. Search both that name and all confirmed `aliases`. A spelling difference alone does not imply a rename.

Publisher entities can include `name_history`, an ordered array of objects containing only `name`, `start_year` and `end_year`. Use the [period rules](../../../../docs/catalog-model.md#publisher-name-history). Only confirmed periods on confirmed aliases of an active confirmed publisher reach its timeline. No evidence references or review details are public. The field is absent without publishable history and on personality routes. Older bundles remain valid. A reader can show the current name alongside an established former name. Preserve the edition credit even when the year is absent, periods overlap or the evidence conflicts.

The person name change is an in-place v1 exception. Other removed fields or semantic changes require a new version. Additive optional fields and ignorable records are compatible. `site_export_bundle.py:verify_export_bundle` verifies an existing bundle without database/storage/site build access.
