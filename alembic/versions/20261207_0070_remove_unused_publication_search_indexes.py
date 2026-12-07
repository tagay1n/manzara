"""Remove search indexes for publication description and edition."""

from alembic import op
from sqlalchemy import DDL

revision = "20261207_0070"
down_revision = "20261106_0069"
branch_labels = None
depends_on = None

INDEXES = (
    ("idx_catalog_publications_description_trgm", "description public.gin_trgm_ops"),
    ("idx_catalog_publications_edition_trgm", "edition public.gin_trgm_ops"),
    ("idx_catalog_publications_edition_fts", "to_tsvector('simple'::regconfig, coalesce(edition, ''))"),
)


def _catalog_schema():
    context = op.get_context()
    return context.dialect.identifier_preparer.quote_identifier(context.opts["catalog_schema"])


def upgrade():
    schema = _catalog_schema()
    index_names = ", ".join(f'{schema}."{name}"' for name, _ in INDEXES)
    op.execute(DDL("SET LOCAL lock_timeout = '5s'"))
    op.execute(DDL(f"DROP INDEX IF EXISTS {index_names} RESTRICT"))


def downgrade():
    schema = _catalog_schema()
    op.execute(DDL("SET LOCAL lock_timeout = '5s'"))
    for name, expression in INDEXES:
        op.execute(DDL(
            f'CREATE INDEX "{name}" ON {schema}.catalog_publications USING gin ({expression})'
        ))
