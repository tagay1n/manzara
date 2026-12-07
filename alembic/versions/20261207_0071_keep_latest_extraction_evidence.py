"""Keep the latest extraction evidence per publication."""

from alembic import op
from sqlalchemy import DDL

revision = "20261207_0071"
down_revision = "20261207_0070"
branch_labels = None
depends_on = None


def upgrade():
    context = op.get_context()
    schema = context.dialect.identifier_preparer.quote_identifier(context.opts["catalog_schema"])
    evidence = f"{schema}.catalog_evidence"
    op.execute(DDL("SET LOCAL lock_timeout = '5s'"))
    op.execute(DDL(f"LOCK TABLE {evidence} IN SHARE ROW EXCLUSIVE MODE"))
    op.execute(DDL(f"""
        WITH ranked AS (
            SELECT evidence_id, row_number() OVER (
                PARTITION BY record_key
                ORDER BY (source='library.metadata_extract') DESC, evidence_id DESC
            ) AS position
            FROM {evidence}
            WHERE record_kind='publication'
              AND source IN ('library.metadata_extract', 'library.metadata_extract.reassessment')
        )
        DELETE FROM {evidence} AS evidence
        USING ranked
        WHERE evidence.evidence_id=ranked.evidence_id AND ranked.position>1
    """))
    op.execute(DDL(f"""
        CREATE UNIQUE INDEX uq_catalog_evidence_latest_extraction
        ON {evidence} (record_key)
        WHERE record_kind='publication'
          AND source IN ('library.metadata_extract', 'library.metadata_extract.reassessment')
    """))


def downgrade():
    raise RuntimeError("Removed extraction evidence can only be recovered from a backup")
