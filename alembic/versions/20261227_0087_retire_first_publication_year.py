"""Remove the original publication year while retaining composition and edition dates."""

import re

from alembic import op
from sqlalchemy import text

revision = "20261227_0087"
down_revision = "20261227_0086"
branch_labels = None
depends_on = None


def _update_adapter(conn, schema, signature, replacements):
    definition = conn.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
        {"signature": f"{schema}.{signature}"},
    ).scalar_one()
    for before, after in replacements:
        if not definition or definition.count(before) != 1:
            raise RuntimeError(f"Unexpected {signature} definition, review before upgrading")
        definition = definition.replace(before, after, 1)
    conn.exec_driver_sql(definition, execution_options={"no_parameters": True})


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    view = f"{schema}.catalog_publication_metadata"
    conn = op.get_bind()
    op.execute("SET LOCAL lock_timeout = '5s'")

    # PostgreSQL cannot remove an output column via CREATE OR REPLACE VIEW.
    # Rebind the public adapters in place so their triggers and grants survive.
    definitions = {}
    for name in (view, "public.document", "public.metadata"):
        definitions[name] = conn.execute(
            text("SELECT pg_get_viewdef(to_regclass(:name))"), {"name": name}
        ).scalar_one()
        if not definitions[name]:
            raise RuntimeError(f"Missing view {name}, review before upgrading")
    shortened, count = re.subn(r",\s*(?:p\.)?first_published_year(?=\s+FROM\b)", "", definitions[view])
    if count != 1:
        raise RuntimeError("Unexpected catalog_publication_metadata definition, review before upgrading")

    op.execute(f"ALTER VIEW {view} RENAME TO publication_metadata_0086")
    conn.exec_driver_sql(f"CREATE VIEW {view} AS {shortened}", execution_options={"no_parameters": True})
    for name in ("public.document", "public.metadata"):
        conn.exec_driver_sql(f"CREATE OR REPLACE VIEW {name} AS {definitions[name]}",
                             execution_options={"no_parameters": True})
    op.execute(f"DROP VIEW {schema}.publication_metadata_0086 RESTRICT")

    _update_adapter(conn, schema, "catalog_schema_org(text)", (
        ("'firstPublishedYear',p.first_published_year,", ""),
    ))
    _update_adapter(conn, schema, "catalog_task_metadata(text,jsonb)", (
        ("'dateCreated','firstPublishedYear','datePublished'", "'dateCreated','datePublished'"),
        ("('firstPublishedYear','first_published_year'),", ""),
    ))
    op.execute(f"""ALTER TABLE {schema}.catalog_publications
        DROP CONSTRAINT ck_catalog_work_chronology,
        DROP CONSTRAINT ck_catalog_first_publication_year,
        DROP COLUMN first_published_year,
        ADD CONSTRAINT ck_catalog_work_chronology CHECK (left(date_created,4) <= date_published)""")


def downgrade():
    raise RuntimeError("Restoring original publication years requires the recovery copy")
