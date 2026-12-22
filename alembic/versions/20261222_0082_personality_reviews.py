"""Track editorial person reviews independently of Gemini normalization."""

from alembic import op

revision = "20261222_0082"
down_revision = "20261222_0081"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"""CREATE TABLE {schema}.catalog_personality_reviews (
        review_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        entity_id bigint UNIQUE REFERENCES {schema}.catalog_entities(entity_id) ON DELETE CASCADE,
        name_id bigint UNIQUE REFERENCES {schema}.catalog_names(name_id) ON DELETE CASCADE,
        contribution_id bigint UNIQUE REFERENCES {schema}.catalog_contributions(contribution_id) ON DELETE CASCADE,
        outcome text NOT NULL,
        evidence_batch uuid NOT NULL,
        reviewed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT ck_catalog_personality_review_subject
            CHECK (num_nonnulls(entity_id, name_id, contribution_id) = 1),
        CONSTRAINT ck_catalog_personality_review_outcome
            CHECK (outcome IN ('confirmed', 'proposed_change', 'uncertain'))
    )""")


def downgrade():
    raise RuntimeError("Removing personality reviews requires explicit recovery planning")
