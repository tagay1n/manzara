"""Keep only the latest collection review per document."""

from alembic import op
from sqlalchemy import DDL

revision = "20261217_0074"
down_revision = "20261213_0073"
branch_labels = None
depends_on = None


def upgrade():
    context = op.get_context()
    schema = context.dialect.identifier_preparer.quote_identifier(context.opts["catalog_schema"])
    op.execute(DDL("SET LOCAL lock_timeout = '5s'"))
    op.execute(DDL(f"""
        CREATE TABLE {schema}.catalog_collection_reviews (
            md5 text PRIMARY KEY REFERENCES {schema}.catalog_documents(md5) ON DELETE CASCADE,
            input_sha256 bytea NOT NULL,
            outcome text NOT NULL,
            evidence_batch uuid NOT NULL,
            reviewed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT ck_catalog_collection_review_digest CHECK (octet_length(input_sha256) = 32),
            CONSTRAINT ck_catalog_collection_review_outcome
                CHECK (outcome IN ('member', 'standalone', 'uncertain'))
        )
    """))


def downgrade():
    raise RuntimeError("Removing collection reviews requires explicit recovery planning")
