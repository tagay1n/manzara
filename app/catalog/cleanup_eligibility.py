"""SQL predicates for active document cleanup."""

from app.document_cleanup_contracts import ACTIVE_CLEANUP_STATUSES

# Only the code-owned status values above are rendered as SQL literals.
ACTIVE_CLEANUP_STATUSES_SQL = ', '.join(f"'{status}'" for status in ACTIVE_CLEANUP_STATUSES)


def active_document_cleanup_sql(*, table_sql: str = 'document_cleanup_queue') -> str:
    """Check cleanup against document alias d. The table expression is code-owned."""
    return f"""EXISTS (
        SELECT 1 FROM {table_sql} q
        WHERE q.md5=d.md5 AND q.scope='document' AND q.status IN ({ACTIVE_CLEANUP_STATUSES_SQL}))"""
