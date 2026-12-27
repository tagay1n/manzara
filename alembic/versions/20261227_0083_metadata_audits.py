"""Remember completed metadata audits even when a file leaves the catalog."""

from alembic import op

revision = "20261227_0083"
down_revision = "20261222_0082"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    # No document FK. Removing and later reimporting identical bytes must retain coverage.
    op.execute(f"""CREATE TABLE {schema}.catalog_metadata_audits (
        md5 text PRIMARY KEY CHECK (md5 ~ '^[0-9a-f]{{32}}$'),
        outcome text NOT NULL CHECK (
            outcome IN ('verified', 'corrected', 'proposed_change', 'uncertain')
        ),
        evidence_batch uuid NOT NULL,
        audited_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")


def downgrade():
    raise RuntimeError("Removing metadata audit history requires explicit recovery planning")
