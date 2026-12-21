"""Separate private Gemini suggestions from publication category judgments."""

from alembic import op

revision = "20261221_0080"
down_revision = "20261221_0079"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"""CREATE TABLE {schema}.catalog_category_reviews (
        review_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        publication_id bigint NOT NULL UNIQUE REFERENCES {schema}.catalog_publications ON DELETE CASCADE,
        outcome text NOT NULL CONSTRAINT ck_catalog_category_review_outcome
            CHECK (outcome IN ('confirmed','proposed_change','uncertain')),
        evidence_batch uuid NOT NULL,
        reviewed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    op.execute(f"""CREATE TABLE {schema}.catalog_category_suggestions (
        publication_id bigint PRIMARY KEY REFERENCES {schema}.catalog_publications ON DELETE CASCADE,
        md5 text NOT NULL REFERENCES {schema}.catalog_documents ON DELETE CASCADE,
        classification_id bigint REFERENCES {schema}.catalog_classifications ON DELETE RESTRICT,
        reason text NOT NULL CONSTRAINT ck_category_reason CHECK (length(btrim(reason)) BETWEEN 1 AND 300),
        method text NOT NULL,
        suggested_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")


def downgrade():
    raise RuntimeError("Removing category judgments and suggestions requires explicit recovery planning")
