"""Preserve edition imprints and record confirmed periods of publisher names."""

from alembic import op
from sqlalchemy import text

revision = "20261227_0086"
down_revision = "20261227_0085"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    # An alias alone supplies neither a rename nor its dates. No inferred history.
    op.execute(f"""CREATE TABLE {schema}.catalog_publisher_name_history (
        history_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        entity_id bigint NOT NULL,
        name_id bigint NOT NULL,
        start_year integer CHECK (start_year BETWEEN 1 AND 9999),
        end_year integer CHECK (end_year BETWEEN 1 AND 9999),
        approval text NOT NULL DEFAULT 'unconfirmed' CHECK (approval IN ('unconfirmed','confirmed')),
        evidence_batch uuid NOT NULL,
        revision bigint NOT NULL DEFAULT 1,
        updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CHECK (start_year <= end_year),
        FOREIGN KEY (name_id, entity_id) REFERENCES {schema}.catalog_aliases(name_id, entity_id)
            ON DELETE RESTRICT ON UPDATE RESTRICT,
        UNIQUE NULLS NOT DISTINCT (entity_id, name_id, start_year, end_year)
    )""")

    # Preserve the adapter identity and unrelated credit handling from revision 0084.
    conn = op.get_bind()
    definition = conn.execute(
        text("SELECT pg_get_functiondef(to_regprocedure(:signature))"),
        {"signature": f"{schema}.catalog_schema_org(text)"},
    ).scalar_one()
    before = "coalesce(e.display_name,n.raw_name)"
    if not definition or definition.count(before) != 1:
        raise RuntimeError("Unexpected catalog_schema_org definition, review before upgrading")
    after = "CASE WHEN c.role='publisher' THEN n.raw_name ELSE coalesce(e.display_name,n.raw_name) END"
    conn.exec_driver_sql(definition.replace(before, after), execution_options={"no_parameters": True})


def downgrade():
    raise RuntimeError("Removing publisher name history requires explicit recovery planning")
