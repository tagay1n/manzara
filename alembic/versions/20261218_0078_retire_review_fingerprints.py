"""Preserve skill decisions by subject and discard metadata fingerprints."""

from alembic import op
from sqlalchemy import DDL

revision = "20261218_0078"
down_revision = "20261218_0077"
branch_labels = None
depends_on = None


def upgrade():
    context = op.get_context()
    schema = context.dialect.identifier_preparer.quote_identifier(context.opts["catalog_schema"])
    op.execute(DDL("SET LOCAL lock_timeout = '5s'"))
    for subject in ("library", "collection", "publisher"):
        op.execute(DDL(f"ALTER TABLE {schema}.catalog_{subject}_reviews DROP COLUMN input_sha256 RESTRICT"))


def downgrade():
    raise RuntimeError("Historical review fingerprints cannot be reconstructed from current metadata")
