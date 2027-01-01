"""Store verified pixel dimensions for preview images."""

from alembic import op

revision = "20270101_0090"
down_revision = "20261229_0089"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"ALTER TABLE {schema}.catalog_preview_pages ADD COLUMN dimensions jsonb")


def downgrade():
    raise RuntimeError("Preserve verified preview dimensions before reverting")
