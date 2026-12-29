"""Store reviewed periodical name periods and explicit issue links."""

from alembic import op

revision = "20261229_0088"
down_revision = "20261227_0087"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"""ALTER TABLE {schema}.catalog_collections
        ADD CONSTRAINT uq_collection_id_kind UNIQUE (collection_id, kind)""")
    # Issue titles can describe themes or supplements. Never backfill from them.
    op.execute(f"""CREATE TABLE {schema}.catalog_periodical_names (
        name_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        collection_id bigint NOT NULL,
        kind text GENERATED ALWAYS AS ('periodical'::text) STORED,
        name text NOT NULL CHECK (name ~ '[^[:space:]]'),
        start_year integer CHECK (start_year BETWEEN 1 AND 9999),
        end_year integer CHECK (end_year BETWEEN 1 AND 9999),
        sort_order integer NOT NULL CHECK (sort_order > 0),
        evidence_batch uuid NOT NULL,
        CHECK (start_year <= end_year),
        FOREIGN KEY (collection_id, kind)
            REFERENCES {schema}.catalog_collections(collection_id, kind) ON DELETE CASCADE,
        UNIQUE (collection_id, sort_order),
        UNIQUE (collection_id, name_id)
    )""")
    op.execute(f"""ALTER TABLE {schema}.catalog_collection_members
        ADD COLUMN periodical_name_id bigint,
        ADD CONSTRAINT ck_periodical_name_issue CHECK (
            periodical_name_id IS NULL OR role IS NOT DISTINCT FROM 'issue'),
        ADD CONSTRAINT fk_issue_periodical_name FOREIGN KEY (collection_id, periodical_name_id)
            REFERENCES {schema}.catalog_periodical_names(collection_id, name_id)""")


def downgrade():
    raise RuntimeError("Preserve periodical name periods and issue links before reverting")
