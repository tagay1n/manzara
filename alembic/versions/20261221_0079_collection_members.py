"""Move curated collections to ordered publication memberships."""

from alembic import op
from sqlalchemy import text

revision = "20261221_0079"
down_revision = "20261218_0078"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"""ALTER TABLE {schema}.catalog_collections
        ADD COLUMN kind text CONSTRAINT ck_catalog_collection_kind CHECK
        (kind IN ('periodical','multivolume','book_series','educational','literary_cycle','proceedings'))""")
    # There is no reliable mapping from an old metadata template to an editorial kind.
    kinds = ctx.config.attributes.get("collection_kinds", {})
    if kinds:
        op.get_bind().execute(text(f"""UPDATE {schema}.catalog_collections
            SET kind=:kind WHERE collection_id=:key"""),
            [{"key": key, "kind": kind} for key, kind in kinds.items()])
    op.execute(f"""DO $$ BEGIN
        IF EXISTS (SELECT FROM {schema}.catalog_collections WHERE kind IS NULL) THEN
            RAISE EXCEPTION 'Supply reviewed collection_kinds by legacy ID through Alembic Config.attributes';
        END IF;
    END $$""")
    op.execute(f"""CREATE TABLE {schema}.catalog_collection_members (
        collection_id bigint NOT NULL REFERENCES {schema}.catalog_collections ON DELETE CASCADE,
        publication_id bigint NOT NULL REFERENCES {schema}.catalog_publications ON DELETE CASCADE,
        position text, position_status text,
        CONSTRAINT ck_member_position_status CHECK (
            (position IS NULL AND position_status IS NULL) OR
            (position IS NOT NULL AND position_status IS NOT NULL AND
             position_status IN ('confirmed','reported','provisional'))),
        sort_order integer NOT NULL CHECK (sort_order > 0),
        section text, role text,
        PRIMARY KEY (collection_id, publication_id)
    )""")
    op.execute(f"""CREATE INDEX idx_collection_members_publication
        ON {schema}.catalog_collection_members (publication_id)""")
    op.execute(f"""INSERT INTO {schema}.catalog_collection_members
        (collection_id, publication_id, sort_order)
        SELECT collection_id, publication_id,
               row_number() OVER (PARTITION BY collection_id ORDER BY publication_id)
        FROM {schema}.catalog_publications WHERE collection_id IS NOT NULL""")
    for view in ("library_collection_items", "library_collections"):
        op.execute(f"DROP VIEW {schema}.{view} RESTRICT")
    for function in ("catalog_task_membership_command", "catalog_task_collection_command"):
        op.execute(f"DROP FUNCTION {schema}.{function}() RESTRICT")
    op.execute(f"""ALTER TABLE {schema}.catalog_collections
        ALTER COLUMN kind SET NOT NULL,
        DROP COLUMN metadata_template_json, DROP COLUMN applied_at""")
    # Rebind the existing public adapters without dropping their triggers or grants.
    op.execute(f"""DO $$
    DECLARE
        doc text := pg_get_viewdef('public.document'::regclass);
        meta text := pg_get_viewdef('public.metadata'::regclass);
    BEGIN
        ALTER VIEW {schema}.catalog_publication_metadata RENAME TO publication_metadata_0078;
        CREATE VIEW {schema}.catalog_publication_metadata AS
        SELECT p.publication_id,p.name,p.work_type,p.description,p.edition,p.date_published,p.page_count,
               ARRAY(SELECT l.language FROM {schema}.catalog_publication_languages l
                     WHERE l.publication_id=p.publication_id ORDER BY l.position) AS languages,
               p.audience_array,
               CASE WHEN EXISTS(SELECT FROM {schema}.catalog_documents d
                               WHERE d.publication_id=p.publication_id AND d.inclusion='included') THEN 'included'
                    WHEN EXISTS(SELECT FROM {schema}.catalog_documents d
                               WHERE d.publication_id=p.publication_id AND d.inclusion='pending') THEN 'pending'
                    ELSE 'excluded' END AS inclusion,
               (SELECT d.evaluation_method FROM {schema}.catalog_documents d
                WHERE d.publication_id=p.publication_id AND d.evaluation_method IS NOT NULL
                ORDER BY (d.inclusion='included') DESC,d.md5 LIMIT 1) AS evaluation_method,
               p.classification_id,p.merged_into_id,p.revision,p.updated_at,p.has_metadata,p.metadata_present
        FROM {schema}.catalog_publications p;
        EXECUTE 'CREATE OR REPLACE VIEW public.document AS ' || doc;
        EXECUTE 'CREATE OR REPLACE VIEW public.metadata AS ' || meta;
        DROP VIEW {schema}.publication_metadata_0078 RESTRICT;
    END $$""")
    op.execute(f"""ALTER TABLE {schema}.catalog_publications
        DROP COLUMN collection_id, DROP COLUMN collection_item_title,
        DROP COLUMN collection_created_at, DROP COLUMN collection_updated_at""")


def downgrade():
    raise RuntimeError("Multiple memberships cannot be represented by one publication column")
