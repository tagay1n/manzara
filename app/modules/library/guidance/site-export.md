# Static Library export

The separate public site consumes only `library.site_export` bundles, never Manzara tables. The task requires complete inventory, rejects source/retry controls, and checks catalog schema/revision read-only. Publication uses the configured primary S3 endpoint and credentials and the private `documents.primary_storage.bucket.site_export` bucket. Owners: `site_export.py` (public records), `site_export_bundle.py` (archives/verification), `site_export_repository.py`, `runtime/run_site_export.py`.

## Eligibility and publication

Export included complete unrestricted selected PDF files (`application/pdf`) of unmerged publications with verified primary locations in the configured public bucket and no active cleanup. Other file formats are excluded from publication and counted under `non_pdf` when otherwise eligible through the sharing checks. Verification means catalog checkpoints, not remote probes. One read-only repeatable-read snapshot includes ordered bibliography/accessibility/references, identities, taxonomy, collections, and successful preview assets. Collection publication is independent; content URLs require verified configured content-bucket locations.

Require extracted publication metadata, a recorded nonblank file evaluation method, and a completed [library review](../../../../.agents/skills/library-review/references/eligibility.md) on the same MD5. All three persisted review outcomes count as processed; current file inclusion must independently be `included`. Missing stages are counted as `metadata_not_extracted`, `not_evaluated` or `not_library_reviewed`. Review checkpoint details remain private.

Exclude source paths/upstream evidence, private/encrypted/signed URLs, credentials/checksums/workflow state. Invalid metadata remains repair state; restricted previews never export. Manzara owns eligibility, Schema.org validation, contextual identity resolution, joins, and public URLs.

Stage beside artifact `durable/library/site-exports/`, verify archive members/metadata/counts/checksums/unique IDs/paths/relation targets, then atomically replace `library-export-v1.tar.gz`. Stop/failure before replacement retains prior export; after replacement preserves the new bundle. Snapshot reads check stop between queries/batches with a 60-second statement timeout; preparation uses safe boundaries. Summary records path/checksum/revision/counts/exclusions.

After local replacement, upload the bundle to the fixed key `library-export-v1.tar.gz` on every run and verify the object's size and SHA-256 metadata through authenticated HEAD. The final publication step completes at a safe boundary even if stop is requested during upload. Upload or verification failure fails the task and retains the local bundle for inspection; the next run republishes a fresh snapshot. The summary includes the S3 URI. The configured credentials require write and read access to the export bucket. Backblaze may retain older object versions according to the bucket lifecycle policy.

## Bundle v1

Stable member order: `manifest.json`, `documents.jsonl`, `entities.jsonl`, `collections.jsonl`, `classifications.jsonl`, `redirects.jsonl`. Manifest identifies `manzara-library-export` version 1, metadata contract, counts, SHA-256, semantic revision, exclusions; records/arrays are deterministic.

Documents use `work` for JSON-LD and `file`/`relations`/`facets`/optional `preview` for build data. IDs are opaque namespaced strings; stable MD5/short suffix distinguish paths. Contributor/publisher routes remain role projections of `catalog_entities`; contributor role never changes organization kind. Only confirmed active entities plus confirmed contributions receive entity links. Contributor credits use confirmed display names where available. Publisher credits retain the edition imprint. Alias lists contain confirmed aliases and never resolve credits by spelling. The v1 bundle carries at most one classification and the visible collection with the lowest ID per document. Read all memberships from the catalog when a complete set is required. Latest successful public previews survive failed regeneration.

Personal contributor links also require a recorded identity-level personality review on the linked person. Any saved outcome counts. Credits without that review retain their names and use a null `entity_id`. The document stays eligible, and its unlinked person has no personality route in the bundle. Publisher and organization contributor links follow their existing approval rules.

When known, `work.isPartOf` carries the [host publication](../../../../docs/catalog-model.md#relations-and-constraints) title and type. It creates no entity route or collection membership.

Every newly exported collection record includes `kind`. A catalog `periodical` exports as `periodical`; all other [catalog collection kinds](../../../../docs/catalog-model.md#collection-membership) export as `collection`. IDs, paths and membership projection stay stable. Existing v1 bundles without `kind` remain verifiable.

A document whose projected collection is a periodical and whose membership role is `issue` includes `periodical_issue` with `number` (printed position), `number_status` (`confirmed`, `reported` or `provisional`), `year` (publication year as an integer), `date`, `date_end` and `cumulative_number`. Dates preserve the catalog's `YYYY-MM` or `YYYY-MM-DD` precision and inclusive ranges. Missing values are null; no numbering or dates are inferred. This optional object is outside the Schema.org `work` and uses the existing collection relationship. The export requires catalog revision `20261227_0087` or later. Optional [composition and edition dates](../../../../docs/database-reference.md#primary-tables-and-fields) travel in `work`. Only `datePublished` feeds the publication year facet and issue year. New bundles declare `schema-org.v9`. The verifier also accepts existing v1 bundles declaring `schema-org.v7` or `schema-org.v8`.

### Publisher credits

Render `work.publisher.name` on the edition. Link it through `relations.publisher_id` to the canonical publisher page. An unresolved credit keeps its spelling and has no link. The entity's `name` and path remain canonical. Search both that name and all confirmed `aliases`. A spelling difference alone does not imply a rename.

Publisher entities can include `name_history`, an ordered array of objects containing only `name`, `start_year` and `end_year`. Use the [period rules](../../../../docs/catalog-model.md#publisher-name-history). Only confirmed periods on confirmed aliases of an active confirmed publisher reach its timeline. No evidence references or review details are public. The field is absent without publishable history and on personality routes. Older bundles remain valid. A reader can show the current name alongside an established former name. Preserve the edition credit even when the year is absent, periods overlap or the evidence conflicts.

Additive optional fields/ignorable records are compatible; removed fields/semantic changes require a new version. `site_export_bundle.py:verify_export_bundle` verifies an existing bundle without database/storage/site build access.
