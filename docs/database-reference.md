# Library database reference for the administration service

A separate administration backend needs its own PostgreSQL connection. Verify deployed revisions and relations before relying on the schema below. See the [catalog contract](catalog-model.md) for mutation rules and [database tools](operations.md#database-tools) for bootstrap and recovery.

## How to connect

Use [private settings](operations.md#runtime-configuration). Keep credentials, URLs, certificates and access tokens out of both repositories.

| Setting | Meaning |
| --- | --- |
| `database_url` | PostgreSQL URL containing host, port, database, role/password, and TLS options. Retain its TLS parameters and any `sslrootcert` certificate path. |
| `database_schema` | Schema containing the `catalog_*` tables and durable workflow tables. The masked example uses `monocorpus`; read the actual configured value. |
| `migration_version_schema` | Schema containing the migration version table, `alembic_version_manzara`; it can differ from the catalog schema. |
| `database_pool_size` | Explicit per-process pool bound, an integer from 1 through 8. Separate service workers each consume their own pool budget. |
| `postgres.connect_timeout_seconds`, `postgres.pool_recycle_seconds` | Required by the shared engine constructor. Other operation timeout fields are listed in the example configuration. |
| `database_ca_certificate_base64` | Optional CA provisioning input. Setup can materialize it into a private certificate file; the engine itself uses the TLS options in `database_url`. |
| `local_state_path` | SQLite runtime database path. Required by Manzara settings, but this is not the library catalog connection. |

Within Manzara, acquire and release the [shared engine](../app/postgres_engine.py). A separate service must configure its own connection budget and set `search_path` to the validated catalog schema followed by `public`.

Read-only example from the Manzara checkout

```python
from sqlalchemy import select, text

from app.catalog.schema import build_metadata
from app.postgres_engine import acquire_postgres_engine, release_postgres_engine
from app.settings import load_settings

settings = load_settings()
engine = acquire_postgres_engine(
    settings.database_url,
    schema=settings.database_schema,
    pool_size=settings.database_pool_size,
)
try:
    tables = build_metadata(settings.database_schema).tables
    publications = tables[f"{settings.database_schema}.catalog_publications"]
    with engine.begin() as conn:
        conn.execute(text("SET TRANSACTION READ ONLY"))
        rows = conn.execute(
            select(
                publications.c.publication_id,
                publications.c.name,
                publications.c.metadata_present,
                publications.c.revision,
            ).order_by(publications.c.publication_id).limit(20)
        ).mappings().all()
finally:
    release_postgres_engine(engine)
```

Use Alembic for schema changes. SQLAlchemy metadata omits database functions, triggers and views. Never call `create_all()` on the catalog.

## Main relationships

A **publication** is an edition, translation, or issue with shared bibliography. A **document** is a particular file, identified by its MD5. An **entity** is a person, organization, or unresolved identity. These are different identifiers and should remain distinct in routes and forms.

```mermaid
erDiagram
    catalog_publications ||--o{ catalog_documents : has_files
    catalog_documents ||--o| catalog_collection_reviews : last_review
    catalog_documents ||--o| catalog_library_reviews : editorial_review
    catalog_entities o|--o| catalog_publisher_reviews : identity_review
    catalog_names o|--o| catalog_publisher_reviews : spelling_review
    catalog_publications o|--o| catalog_publisher_reviews : issuer_review
    catalog_entities o|--o| catalog_personality_reviews : identity_review
    catalog_names o|--o| catalog_personality_reviews : spelling_review
    catalog_contributions o|--o| catalog_personality_reviews : credit_review
    catalog_documents ||--o{ catalog_locations : stored_at
    catalog_collections ||--o{ catalog_collection_members : contains
    catalog_publications ||--o{ catalog_collection_members : belongs_to
    catalog_classifications o|--o{ catalog_publications : classifies
    catalog_publications ||--o{ catalog_credit_groups : has_credits
    catalog_credit_groups ||--o{ catalog_contributions : contains
    catalog_names ||--o{ catalog_contributions : observed_as
    catalog_entities o|--o{ catalog_contributions : resolved_to
    catalog_names ||--o{ catalog_aliases : has_alias_links
    catalog_entities ||--o{ catalog_aliases : named_by
    catalog_aliases ||--o{ catalog_publisher_name_history : dates
```

Each file belongs to one publication. Changing collection membership affects all its files. [Sync and cleanup](catalog-model.md#durable-model) govern publication creation and removal.

## Primary tables and fields

All tables in this section live in `database_schema`. Integer IDs are PostgreSQL `bigint`; document `md5` is text and application validation requires 32 lowercase hexadecimal characters. Versioned records carry `revision` and `updated_at`; revision-aware commands check the reviewed state before applying changes.

| Table / primary key | Contents and important fields |
| --- | --- |
| `catalog_publications` / `publication_id` | Bibliography: `name`, `work_type`, `description`, `edition`, `date_created`, `date_published`, `page_count`. Nullable links: `classification_id`, `merged_into_id`. Also `audience_array`, `has_metadata`, `metadata_present`, `metadata_review_order` (`-1` admin protected, nonnegative values retained for compatibility), revision/timestamp. |
| `catalog_documents` / `md5` | Required `publication_id`; `mime_type`, `complete`, `restricted`, `selected`, `inclusion`, `evaluation_method`, `content_extraction_method`, `meta_extraction_method`, revision/timestamp. Bibliographic title, ISBN, language, and credits belong to its publication. |
| `catalog_collection_reviews` / `md5` | Optional latest research decision for a file. `outcome` (member, standalone, uncertain), `evidence_batch` UUID and `reviewed_at`. Deleting the document cascades. See [collection review](../.agents/skills/collections/SKILL.md). |
| `catalog_library_reviews` / `md5` | Latest editorial outcome (confirmed, proposed_change, uncertain) and `evidence_batch` UUID. Deleting the document cascades. See [library review](../.agents/skills/library-review/SKILL.md). |
| `catalog_date_audits` / `md5` | Revision `20261227_0084`. Independent [dates-only](../.agents/skills/metadata-audit/references/dates.md) checkpoint with the same keys, outcomes and retention as full audits. Neither ledger grants credit in the other. |
| `catalog_metadata_audits` / `md5` | Revision `20261227_0083`. Latest [full audit](../.agents/skills/metadata-audit/references/progress.md) per lowercase MD5 with terminal `outcome` (verified, corrected, proposed_change, uncertain), `evidence_batch` UUID and `audited_at`. Deliberately independent of document deletion, publication links and specialist reviews. Join to currently eligible documents for current coverage. |
| `catalog_publisher_reviews` / `review_id` | Latest publisher decision. Exactly one unique subject FK (`entity_id`, `name_id` or `publication_id`) with cascading deletion. `outcome` (confirmed, proposed_change, uncertain), `evidence_batch` UUID and `reviewed_at`. Only [eligible subjects](../.agents/skills/publishers/references/eligibility.md) count toward current coverage. |
| `catalog_personality_reviews` / `review_id` | Revision `20261222_0082`. Latest editorial judgment for exactly one unique cascading FK (`entity_id`, `name_id` or `contribution_id`), `outcome` (confirmed, proposed_change, uncertain), `evidence_batch` UUID and `reviewed_at`. [Credit screening](../.agents/skills/personalities/references/progress.md) can finish without resolving a person. A judgment grants no alias, identity or contribution approval. |
| `catalog_category_reviews` / `review_id` | Unique publication FK, terminal outcome (confirmed, proposed_change, uncertain), evidence_batch UUID and reviewed_at. See [eligibility](../.agents/skills/categories/references/eligibility.md). |
| `catalog_category_suggestions` / `publication_id` | Private hint with evidence md5, nullable classification_id (null means unsure), reason, method and suggested_at. A suggestion never counts as a review. |
| `catalog_locations` / `location_id` | File location and integrity checkpoint: `md5`, `provider`, `purpose`, `locator`, `source_path`, `resource_id`, `public_url`, `public_key`, `size`, `etag`, `verified_at`, revision/timestamp. Unique `(md5, provider, purpose)`; size is bytes and can be unknown. File bytes are outside PostgreSQL. |
| `catalog_collections` / `collection_id` | `title`, `notes`, independent `include_in_library` boolean, derived `normalized_title`, checked `kind`, source and creation timestamps, revision/timestamp. |
| `catalog_periodical_names` / `name_id` | Reviewed periodical runs with `collection_id`, generated `kind`, `name`, nullable `start_year` and `end_year`, unique per-collection `sort_order` and private `evidence_batch` UUID. |
| `catalog_collection_members` / (`collection_id`, `publication_id`) | One row per direct membership. Positive `sort_order`, optional `section`, `role`, `position` and `position_status`. Only issues may carry a same-collection `periodical_name_id`, `issue_designation`, `cumulative_number`, `issue_date` and `issue_date_end`. Deleting the collection or publication cascades to its memberships. Unlink issues before deleting a referenced name. See [ordering and issue details](catalog-model.md#collection-membership). |
| `catalog_classification_nodes` / `node_id` | Taxonomy tree: `parent_id`, `ddc`, `label_en`, `label_tt`, revision/timestamp. Triggers prevent cycles and enforce DDC consistency. |
| `catalog_classifications` / `classification_id` | Stable classification identity attached to a unique `node_id`; `status`, `created_by`, `created_at`, revision/timestamp. Publications reference this ID rather than a label/path. |
| `catalog_entities` / `entity_id` | Identity: `kind`, `display_name`, `approval`, `status`, nullable `merged_into_id`, derived `normalized_name`, `identity_key`, `notes`. Structured person fields: `surname_full`, `surname_initials`, `name_full`, `name_initials`, `father_name_full`, `father_name_initials`, `title`, `sex`. Also source timestamps, revision/timestamp. |
| `catalog_entity_roles` / `(entity_id, role)` | Identity roles. There are no independent author/publisher identity tables; people and organizations share `catalog_entities`. |
| `catalog_names` / `name_id` | Observed spelling: `kind`, `raw_name`; unique `(kind, raw_name)`. A spelling is not proof of identity. |
| `catalog_aliases` / `alias_id` | Link from `name_id` to `entity_id`, with `approval`, revision/timestamp. Unique `(name_id, entity_id)` allows a spelling to be linked to multiple identities. |
| `catalog_publisher_name_history` / `history_id` | Revision `20261227_0086`. Each period references an existing `(name_id, entity_id)` alias pair. The name is its `catalog_names.raw_name`. Inclusive integer `start_year` and `end_year` may independently be null. `approval` defaults to `unconfirmed`. Required `evidence_batch` UUID links private publisher evidence. Revision and timestamp track changes. |
| `catalog_alias_reviews` / `alias_id` | Name review/normalization record: `name_id`, `entity_type`, nullable `entity_id`, `decision_status`, script/name decomposition, counts, confidence, reason, model/contract fields. Unique `(entity_type, name_id)`. Its IDs are separate from `catalog_aliases.alias_id`; do not join them by matching ID values. |
| `catalog_credit_groups` / `(publication_id, role, position)` | Outer credit group and optional custom `role_name`. Positions preserve the bibliographic grouping. |
| `catalog_contributions` / `contribution_id` | A particular credit occurrence: `publication_id`, `role`, `position`, `nested_position`, required `name_id`, nullable resolved `entity_id`, `resolution`, revision/timestamp. Unique `(publication_id, role, position, nested_position)`; references its parent credit group. |

`catalog_documents.inclusion` is `pending`, `included`, or `excluded`. PostgreSQL requires restricted files to be `excluded`; restricting a previously included file revokes its inclusion, and explicitly including a restricted file is rejected. Removing a restriction does not automatically include the file. New unrestricted files start pending. Publication inclusion is derived with `EXISTS` over included files; no `inclusion` or `evaluation_method` column remains on `catalog_publications`. Entity `kind` is `person`, `organization`, or `unknown`; entity `status` is `active`, `merged`, or `archived`. Entity/alias `approval` and contribution `resolution` are independently `unconfirmed` or `confirmed`. A confirmed contribution requires an entity ID; a merged entity requires a merge target. Active status and successful AI processing do not mean human confirmation.

Credit roles supported by the metadata envelope are `author`, `editor`, `translator`, `illustrator`, `publisher`, and `contributor`. A custom role label belongs to the credit group. Resolving one contribution does not resolve every occurrence of its spelling, and adding an alias does not automatically resolve matching credits.

Composition and edition dates are independently nullable text fields. The catalog envelope supports composition year spans.

| Publication column | Envelope | Evidence |
| --- | --- | --- |
| `date_created` | `dateCreated` | Original composition, `YYYY` or an explicit inclusive span `YYYY-YYYY` with strictly increasing endpoints. |
| `date_published` | `datePublished` | This edition or issue, `YYYY`. Sole source for publication year filters and issue years. |

Use four ASCII digits per year. Composition must start by the edition year. Serialization can begin before composition ends. A range of guesses is unknown. Dates of components, sources and cited works belong outside the whole item's dates.

`page_count` must be positive when supplied. Some source/historical timestamp fields are text; inspect actual column types before imposing a single timestamp serializer.

`has_metadata` determines whether the legacy metadata record exists. `metadata_present` determines whether its Schema.org payload is present. The legacy `public.metadata` view has no row when `has_metadata=false`, and can have a row with a null payload when `metadata_present=false`. Use the publication/document tables for complete inventory.

From revision `20261012_0067`, `public.metadata.lib` reflects only the individual file's `inclusion` (`included` → `true`, `excluded` → `false`, `pending` → null), with a defensive privacy gate. `lib_eval_method` comes from that file's `evaluation_method`. Files of one publication can have different decisions. Public export additionally requires the conditions in [export eligibility](../app/modules/library/guidance/site-export.md#eligibility-and-publication), including a recorded library review on the same file.

`catalog_publication_metadata.inclusion` remains a derived, read-only legacy projection: `included` if any file is included, otherwise `pending` if any file is pending, otherwise `excluded` (including empty publications). Its legacy `evaluation_method` selects one non-null file method, preferring included files then MD5; use the file field for exact provenance. These view values store no duplicate decisions. All other editable publication facts remain publication-owned.

Writing `public.metadata.lib` changes only that file, never its siblings. Restricted files reject `true` and retain `excluded` for false/null writes. Use `catalog_documents.inclusion` for normalized backend commands; attempts to write derived inclusion/evaluation through publication commands fail. `RETURNING` uses the same file projection as reads.

### Ordered metadata relations

Editable lists are stored in child rows, not inside a master JSON document. Preserve `position`, repeated values, nested groups, and absent-versus-empty distinctions when reading and writing.

| Table / primary key | Values |
| --- | --- |
| `catalog_publication_languages` / `(publication_id, position)` | `language`; ordered language strings. |
| `catalog_identifiers` / `(publication_id, kind, position)` | `value`, derived `normalized`; ISBN is one identifier kind. Equal normalized ISBNs are not a uniqueness/merge rule. |
| `catalog_genres` / `(publication_id, position)` | Genre `value`. |
| `catalog_subjects` / `(publication_id, position)` | Defined term: `name`, `term_code`, `set_name`, `set_url`, `set_is_url`. |
| `catalog_audiences` / `(publication_id, position)` | `kind`, `audience_type`, `min_age`, `max_age`; ages are nonnegative and minimum cannot exceed maximum. Publication `audience_array` preserves envelope shape. |
| `catalog_references` / `publication_id` | At most one supporting/source-work record: `work_type`, `name`, `language`, `urls_present`. This is not a foreign key claiming another publication is the same work. |
| `catalog_publication_hosts` / `publication_id` | Optional `isPartOf` record with a nonblank `name` and `work_type` of `Newspaper`, `Periodical`, `Book`, `Collection` or `CreativeWork`. Deleting the publication cascades to its host record. |
| `catalog_reference_urls` / `(publication_id, position)` | Reference `url`; requires `urls_present=true`. Empty URLs with presence true and absent URLs with presence false are distinct. |
| `catalog_reference_authors` / `(publication_id, position)` | Reference-author `kind`, `name`; owned by the reference, not the main publication's credit list. |
| `catalog_document_access_modes` / `(md5, position)` | `mode`: `auditory`, `tactile`, `textual`, or `visual`. |
| `catalog_sufficient_modes` / `(md5, position)` | Outer accessibility group; a group can have no child items. |
| `catalog_sufficient_mode_items` / `(md5, group_position, position)` | Ordered mode within a sufficient-mode group, using the same mode vocabulary. |

### Locations and privacy

Current location combinations include:

| Provider / purpose | Meaning |
| --- | --- |
| `yandex` / `source` | Upstream Yandex Disk path/resource identity and optional public sharing metadata. |
| `s3` / `primary` | Primary source file locator and verified size/ETag/time. |
| `s3` / `content` | Generated content locator. |

A locator is not necessarily an anonymously fetchable URL. Restricted documents can use encrypted `enc:` locators. Interpret them through [app/document_storage.py](../app/document_storage.py) and the [document contract](../app/modules/library/guidance/documents.md); storage credentials and encryption settings are separate from the database connection.

File inclusion does not override `restricted`, `complete`, `selected`, or collection decisions. Raw location rows can contain sensitive links even when a document is restricted. The legacy `public.document` projection suppresses restricted Yandex public links, but direct table reads need backend access control. Unknown source privacy fails closed. Restricted documents and previews require private storage and authenticated delivery; never return raw locators or tokens to a public client.

## Reviews, provenance, and previews

| Table / primary key | Responsibility |
| --- | --- |
| `catalog_protections` / `(record_kind, record_key, field)` | Human-protected fields and responsible `actor`. |
| `catalog_proposals` / `proposal_id` | Pending changes: `kind`, `status`, `display_name`, JSONB `evidence`/`field_changes`, optional `publication_id`, revision/timestamp. Metadata and identity use catalog proposals; historical collection proposals are also retained. Inspect the kind/source contract before interpreting payloads. |
| `catalog_proposal_members` / `member_id` | Proposal member snapshot and `reviewed_revision`; exactly one of `entity_id` or `name_id` is present. Partial unique indexes prevent duplicate members of either type within a proposal. |
| `catalog_separations` / `(left_key, right_key)` | Explicit identity pairs that must remain separate, with `actor`; ordered keys satisfy `left_key < right_key`. |
| `catalog_imports` / `import_id` | Import provenance: unique `source_fingerprint`, JSONB `manifest`, `state`, creation timestamp. |
| `catalog_preview_requests` / `request_id` | Durable generation intent: `md5`, `idempotency_key`, `recipe`, `status`, `private`, `actor`, `claim_token`, `lease_until`, `source_page_count`, creation timestamp. Unique `(md5, idempotency_key)`. |
| `catalog_preview_pages` / `(request_id, role)` | Selected page number, `small_key`/`large_key` assets, and optional verified pixel `dimensions` for the small, medium, and large variants. Roles are `first`, `second`, and `last`. Page numbers are one-based. |

Preview handlers use `pending`, `processing`, `ready`, and `failed`. Claims have tokens and leases; expired work is recoverable. Read `catalog_selected_previews` to choose the latest successful privacy-compatible generation, then join its `request_id` to pages for asset keys. A newer failed regeneration does not erase prior success. This projection does not itself establish public eligibility; apply the document/publication rules as well.

## Other durable tables

[Scan restoration](scan-restoration.md) uses revision `20261227_0085`. `scan_scopes` freezes inventories. `scan_books` tracks current review per source MD5, `scan_pages` retains one current decision per one-based source page plus superseded history, and `scan_changes` protects both file identities through staging, switch, queued retirement and private archival. The `scan_inactive` view identifies staged or retired files that ordinary discovery must skip. Archived files have no live locations.

These PostgreSQL records are checkpoints, review evidence, or preserved history. They are not replacements for the catalog model above.

| Table | Responsibility / key |
| --- | --- |
| `document_cleanup_queue` | `cleanup_id`; planned move/delete, scope, MD5/resource/path, status, resumable phase, JSONB evidence, lifecycle timestamps. Use the guarded cleanup executor, not direct row deletion, for remote cleanup. |
| `library_isbn_duplicate_reviews` | `review_id`; ISBN cohort/hash, candidates/evidence/keep decisions, status/timestamps. |
| `public.isbn_keep_many` | `(isbn_key, md5)`; explicit keep-many exceptions for ISBN cleanup. This table lives in `public`. |
| `library_non_pdf_extraction_state` | `md5`; durable `ready`/`unsupported`/`detected` decision, recipe version, verified source MIME, output timestamp/reason. |
| `library_upstream_metadata` | `md5`; original external metadata object in JSONB `payload_json`. It has no document FK and can exist before discovery; it is evidence rather than edited catalog truth. |
| `personality_normalization_checkpoints` | `raw_name`; source fingerprint, contract versions, decision/evidence, nullable `canonical_id` referencing an entity, successful model/timestamps. |
| `normalization_suggestions` | Preserved normalization review contract. Identity facts live in catalog entities/names/aliases/contributions. |
| `library_collection_signatures`, `library_collection_proposals`, `library_collection_proposal_items` | Preserved historical collection proposal and validation records. |

Row revisions support concurrency checks. The catalog keeps no per-change audit snapshots. Keep machine-local SQLite state out of the administration service. See [store ownership](catalog-model.md#store-ownership).

## Read projections and legacy names

| View / function | Use |
| --- | --- |
| `catalog_publication_metadata` | Publication scalars plus languages reconstructed in order. |
| `catalog_document_metadata` | Document scalars plus reconstructed access modes. |
| `catalog_sufficient_mode_metadata` | Reconstructed sufficient-mode groups. |
| `catalog_reference_metadata` | Reference scalars plus ordered URLs. |
| `catalog_contribution_metadata` | Contributions with group-owned role labels. |
| `catalog_selected_previews` | Latest successful generation compatible with document privacy. |
| `catalog_schema_org(md5)` | PostgreSQL function producing the bibliographic Schema.org JSONB envelope from normalized facts. |
| `public.document`, `public.metadata`, `public.classification` | Legacy adapter views; no independent domain rows. |
| `normalization_canonicals`, `normalization_aliases` | Legacy adapter views in the catalog schema. |

For `publisher`, the SQL projection and both exports preserve the observed edition name. The resolved entity remains independently available through `catalog_contributions.entity_id`. See [publisher history](catalog-model.md#publisher-name-history).

Schema.org JSON is generated transport, not the authoritative document to overwrite. [app/catalog/metadata.py](../app/catalog/metadata.py) maps supported envelope fields to normalized relations; [app/catalog/schema_org.py](../app/catalog/schema_org.py) validates the envelope. JSONB remains appropriate for evidence, proposals, snapshots, and manifests.

Adapter views have trigger-backed command contracts and no unique indexes for ordinary `ON CONFLICT` upserts. New admin code should use normalized relations and reviewed backend commands rather than relying on legacy writes. Python table metadata does not describe every deployed function, trigger, view, or historical table; consult the frozen SQL as well.

## Query examples

These SQL snippets assume a connection with the configured `search_path` and a read-only transaction. `:publication_id`, `:md5`, and `:schema` are SQLAlchemy bind parameters; provide values separately, never interpolate user input into SQL. They are backend browsing queries, not public-access eligibility filters.

A publication with its files and independently controlled collections returns one row per file and membership.

```sql
SELECT p.publication_id, p.name, p.date_published,
       EXISTS(SELECT 1 FROM catalog_documents included
              WHERE included.publication_id=p.publication_id
                AND included.inclusion='included') AS publication_in_library,
       p.revision AS publication_revision,
       c.collection_id, c.title AS collection_title, c.kind, c.include_in_library,
       m.section, m.role, m.position, m.position_status, m.sort_order,
       m.periodical_name_id, m.issue_designation, m.cumulative_number, m.issue_date, m.issue_date_end,
       d.md5, d.mime_type, d.complete, d.restricted, d.selected, d.inclusion,
       d.revision AS document_revision
FROM catalog_publications p
LEFT JOIN catalog_collection_members m ON m.publication_id = p.publication_id
LEFT JOIN catalog_collections c ON c.collection_id = m.collection_id
LEFT JOIN catalog_documents d ON d.publication_id = p.publication_id
WHERE p.publication_id = :publication_id
ORDER BY d.md5, c.collection_id;
```

Credits with observed spelling and optional resolved identity:

```sql
SELECT cr.contribution_id, cr.role, cr.position, cr.nested_position,
       g.role_name, n.name_id, n.raw_name, n.kind AS observed_kind,
       e.entity_id, e.display_name, e.approval, e.status,
       cr.resolution, cr.revision
FROM catalog_contributions cr
JOIN catalog_credit_groups g
  ON (g.publication_id, g.role, g.position)
   = (cr.publication_id, cr.role, cr.position)
JOIN catalog_names n ON n.name_id = cr.name_id
LEFT JOIN catalog_entities e ON e.entity_id = cr.entity_id
WHERE cr.publication_id = :publication_id
ORDER BY cr.role, cr.position, cr.nested_position;
```

Generated bibliographic envelope, preserving missing-payload semantics:

```sql
SELECT d.md5, p.publication_id, p.has_metadata, p.metadata_present,
       CASE WHEN p.metadata_present THEN catalog_schema_org(d.md5) END AS schema_org
FROM catalog_documents d
JOIN catalog_publications p USING (publication_id)
WHERE d.md5 = :md5;
```

Inspect deployed relations and columns without modifying data:

```sql
SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema IN (:schema, 'public')
ORDER BY table_schema, table_name;

SELECT table_name, column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = :schema
ORDER BY table_name, ordinal_position;
```

Read `version_num` from `"<migration_version_schema>".alembic_version_manzara`. Use a validated, quoted schema identifier. [Catalog preflight](../app/catalog/preflight.py) defines the table name shared by [startup](../app/migrations.py) and [Alembic](../alembic/env.py).

## Implementing administration writes

Refer to [CatalogRepository](../app/catalog/repository.py) and the [metadata](../app/catalog/metadata_store.py), [preview](../app/catalog/previews.py) and [sync](../app/catalog/document_sync.py) stores for transaction examples. Manzara has no general administration or metadata proposal review API.

An admin write handler must validate its controls, check reviewed revisions, acquire the appropriate row/document locks, preserve protected fields and confirmed contributions, update normalized children in order, and advance the owning record revision in the same transaction. [app/catalog/contracts.py](../app/catalog/contracts.py) defines validation and `CatalogConflict`/`CatalogNotFound`; on a stale revision, reload and request a fresh review. Direct SQL updates bypass application protections even when database constraints still pass. Automatic changes to protected facts become proposals rather than silently replacing reviewed values.

Deletion needs explicit domain handling: publication references from documents use `ON DELETE RESTRICT`; document-owned locations/accessibility/previews cascade; publication-owned metadata children cascade; referenced identities are generally restricted. Cleanup and storage operations also coordinate through [app/document_operation_lock.py](../app/document_operation_lock.py). Do not infer that deleting a database row deletes remote file objects.

Search keys are derived by database triggers (`catalog_name_key`, `catalog_title_key`, `catalog_identifier_key`). They support lookup, not uniqueness or automatic identity merging. Prefer backend-owned domain decisions and send clients explicit display DTOs and revision tokens. Any new persisted-data migration or compatibility policy requires owner agreement.
