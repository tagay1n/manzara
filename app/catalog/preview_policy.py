"""Shared preview recipes and catalog predicates for generation and export."""

PREVIEW_RECIPE = "webp-v7"
COMPATIBLE_IMAGE_RECIPES = frozenset({PREVIEW_RECIPE, "webp-v6", "webp-v5", "webp-periodical-v3"})
THREE_SIZE_PREVIEW_SQL = (
    f"r.recipe IN ('{PREVIEW_RECIPE}', 'webp-v6', 'webp-v5', 'webp-periodical-v3', "
    "'webp-v4', 'webp-periodical-v2')"
)


def periodical_preview_sql():
    """Classify publication alias p for the existing failure retry policy."""
    return """(
        COALESCE(p.work_type IN ('PublicationIssue', 'Newspaper'), false)
        OR EXISTS (
            SELECT 1 FROM catalog_collection_members m
            JOIN catalog_collections c USING(collection_id)
            WHERE m.publication_id=p.publication_id AND m.role='issue' AND c.kind='periodical'
        )
    )"""
