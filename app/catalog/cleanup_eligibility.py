"""SQL predicates for active document cleanup."""

from app.document_cleanup_contracts import ACTIVE_CLEANUP_STATUSES

# Only the code-owned status values above are rendered as SQL literals.
ACTIVE_CLEANUP_STATUSES_SQL = ', '.join(f"'{status}'" for status in ACTIVE_CLEANUP_STATUSES)


def active_document_cleanup_sql(*, table_sql: str = 'document_cleanup_queue', previews=False) -> str:
    """Exclude active cleanup and inactive scans. Only previews may work on staged PDFs."""
    inactive = table_sql.removesuffix('document_cleanup_queue') + 'scan_inactive'
    phase = "AND i.phase<>'staged'" if previews else ""
    return f"""(EXISTS (
        SELECT 1 FROM {table_sql} q
        WHERE q.md5=d.md5 AND q.scope='document' AND q.status IN ({ACTIVE_CLEANUP_STATUSES_SQL}))
        OR EXISTS (SELECT FROM {inactive} i WHERE i.md5=d.md5 {phase}))"""
