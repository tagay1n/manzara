"""Separate composition and first publication from the edition year."""

from alembic import op
from sqlalchemy import text

revision = "20261227_0084"
down_revision = "20261227_0083"
branch_labels = None
depends_on = None


def _extend_adapter(schema, signature, replacements):
    # Preserve the deployed function's identity, settings and unrelated behavior.
    conn = op.get_bind()
    definition = conn.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
        {"signature": f"{schema}.{signature}"},
    ).scalar_one()
    for before, after in replacements:
        if not definition or definition.count(before) != 1:
            raise RuntimeError(f"Unexpected {signature} definition, review before upgrading")
        definition = definition.replace(before, after)
    conn.exec_driver_sql(definition, execution_options={"no_parameters": True})


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"""ALTER TABLE {schema}.catalog_publications
        ADD COLUMN date_created text,
        ADD COLUMN first_published_year text,
        ADD CONSTRAINT ck_catalog_creation_year CHECK (
            date_created ~ '^[0-9]{{4}}(-[0-9]{{4}})?$' AND left(date_created,4) <> '0000'
            AND (length(date_created) = 4 OR left(date_created,4) < right(date_created,4))),
        ADD CONSTRAINT ck_catalog_first_publication_year CHECK (
            first_published_year ~ '^[0-9]{{4}}$' AND first_published_year <> '0000'),
        ADD CONSTRAINT ck_catalog_work_chronology CHECK (
            first_published_year <= date_published AND
            left(date_created,4) <= coalesce(first_published_year,date_published))""")

    # Separate MD5 history, including after removal and reimport. No coverage backfill.
    op.execute(f"""CREATE TABLE {schema}.catalog_date_audits
        (LIKE {schema}.catalog_metadata_audits INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES)""")

    # Append only, keeping dependent views and the updatable scalar columns intact.
    op.execute(f"""CREATE OR REPLACE VIEW {schema}.catalog_publication_metadata AS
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
               p.classification_id,p.merged_into_id,p.revision,p.updated_at,p.has_metadata,p.metadata_present,
               p.date_created,p.first_published_year
        FROM {schema}.catalog_publications p""")
    _extend_adapter(schema, "catalog_schema_org(text)", [
        ("'datePublished',p.date_published",
         "'dateCreated',p.date_created,'firstPublishedYear',p.first_published_year,'datePublished',p.date_published"),
    ])
    _extend_adapter(schema, "catalog_task_metadata(text,jsonb)", [
        ("'datePublished','numberOfPages'", "'dateCreated','firstPublishedYear','datePublished','numberOfPages'"),
        ("('datePublished','date_published')",
         "('dateCreated','date_created'),('firstPublishedYear','first_published_year'),('datePublished','date_published')"),
    ])


def downgrade():
    raise RuntimeError("Removing work dates and date review history requires explicit recovery planning")
