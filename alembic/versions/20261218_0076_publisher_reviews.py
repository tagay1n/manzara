"""Keep the latest publisher judgment per identity, spelling or publication."""

from alembic import op
from sqlalchemy import DDL

revision = "20261218_0076"
down_revision = "20261218_0075"
branch_labels = None
depends_on = None


def upgrade():
    context = op.get_context()
    schema = context.dialect.identifier_preparer.quote_identifier(context.opts["catalog_schema"])
    op.execute(DDL("SET LOCAL lock_timeout = '5s'"))
    op.execute(DDL(f"""
        CREATE TABLE {schema}.catalog_publisher_reviews (
            review_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            entity_id bigint UNIQUE REFERENCES {schema}.catalog_entities(entity_id) ON DELETE CASCADE,
            name_id bigint UNIQUE REFERENCES {schema}.catalog_names(name_id) ON DELETE CASCADE,
            publication_id bigint UNIQUE REFERENCES {schema}.catalog_publications(publication_id) ON DELETE CASCADE,
            input_sha256 bytea NOT NULL,
            outcome text NOT NULL,
            evidence_batch uuid NOT NULL,
            reviewed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT ck_catalog_publisher_review_subject
                CHECK (num_nonnulls(entity_id, name_id, publication_id) = 1),
            CONSTRAINT ck_catalog_publisher_review_digest CHECK (octet_length(input_sha256) = 32),
            CONSTRAINT ck_catalog_publisher_review_outcome
                CHECK (outcome IN ('confirmed', 'proposed_change', 'uncertain'))
        )
    """))


def downgrade():
    raise RuntimeError("Removing publisher reviews requires explicit recovery planning")
