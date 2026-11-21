"""Shared review guard for metadata discovery and atomic saves."""

METADATA_TASK_ACTORS = ('library.metadata_extract', 'maintenance.monocorpus_meta_evaluate')


def pending_task_metadata_review(publication_key_sql: str, actors_sql: str) -> str:
    """Compose the guard with code-owned SQL expressions for the key and actor array."""
    return f"""EXISTS (
       SELECT 1 FROM catalog_proposals q WHERE q.publication_id={publication_key_sql}
       AND q.kind='metadata' AND q.status IN ('pending','deferred')
       AND q.evidence->>'actor'=ANY({actors_sql}))"""
