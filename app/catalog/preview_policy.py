"""Shared preview recipes and catalog predicates for generation and export."""

LEGACY_PREVIEW_RECIPE = "webp-v2"
STANDARD_PREVIEW_RECIPE = "webp-v5"
PERIODICAL_PREVIEW_RECIPE = "webp-periodical-v3"
SHORT_KEY_PREVIEW_SQL = f"r.recipe IN ('{STANDARD_PREVIEW_RECIPE}', '{PERIODICAL_PREVIEW_RECIPE}')"
THREE_SIZE_PREVIEW_SQL = f"({SHORT_KEY_PREVIEW_SQL} OR r.recipe IN ('webp-v4', 'webp-periodical-v2'))"
_PERIODICAL_RECIPES_SQL = f"r.recipe IN ('webp-periodical-v1', 'webp-periodical-v2', '{PERIODICAL_PREVIEW_RECIPE}')"


def periodical_preview_sql(*, catalog=""):
    """Classify publication alias p independently of the export collection slot."""
    return f"""(
        COALESCE(p.work_type IN ('PublicationIssue', 'Newspaper'), false)
        OR EXISTS (
            SELECT 1 FROM {catalog}catalog_collection_members m
            JOIN {catalog}catalog_collections c USING(collection_id)
            WHERE m.publication_id=p.publication_id AND m.role='issue' AND c.kind='periodical'
        )
    )"""


def matching_preview_sql(*, periodical, catalog=""):
    """Match ready request alias r against the publication's current policy."""
    pages = f"{catalog}catalog_preview_pages"
    return f"""(
        ({THREE_SIZE_PREVIEW_SQL} OR r.recipe IN ('{LEGACY_PREVIEW_RECIPE}', 'webp-v3', 'webp-periodical-v1'))
        AND r.source_page_count >= 1
        AND EXISTS (SELECT 1 FROM {pages} page WHERE page.request_id=r.request_id
                    AND page.role='first' AND page.page_number=1)
        AND CASE WHEN r.source_page_count=1 THEN true
                 WHEN {periodical} THEN EXISTS (
                     SELECT 1 FROM {pages} page WHERE page.request_id=r.request_id AND page.role='second')
                 ELSE NOT ({_PERIODICAL_RECIPES_SQL}) END
        AND NOT EXISTS (
            SELECT 1 FROM {pages} page WHERE page.request_id=r.request_id AND (
                NULLIF(BTRIM(page.small_key),'') IS NULL OR NULLIF(BTRIM(page.large_key),'') IS NULL
                OR page.page_number > r.source_page_count
                OR NOT ((page.role='first' AND page.page_number=1)
                     OR (page.role='second' AND page.page_number>=2
                         AND (NOT ({periodical}) OR page.page_number=2))
                     OR (page.role='last' AND page.page_number>=2
                         AND (NOT ({periodical}) OR page.page_number>=3)))
            )
        )
    )"""
