"""Shared preview recipes and catalog predicates for generation and export."""

STANDARD_PREVIEW_RECIPE = "webp-v2"
PERIODICAL_PREVIEW_RECIPE = "webp-periodical-v1"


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


def matching_periodical_preview_sql(*, catalog=""):
    """Match the periodical page contract against ready request alias r."""
    pages = f"{catalog}catalog_preview_pages"
    return f"""(
        r.recipe IN ('{STANDARD_PREVIEW_RECIPE}', '{PERIODICAL_PREVIEW_RECIPE}')
        AND r.source_page_count >= 1
        AND EXISTS (SELECT 1 FROM {pages} page WHERE page.request_id=r.request_id AND page.role='first')
        AND (r.source_page_count=1 OR EXISTS (
            SELECT 1 FROM {pages} page WHERE page.request_id=r.request_id AND page.role='second'))
        AND NOT EXISTS (
            SELECT 1 FROM {pages} page WHERE page.request_id=r.request_id AND (
                NULLIF(BTRIM(page.small_key),'') IS NULL OR NULLIF(BTRIM(page.large_key),'') IS NULL
                OR page.page_number > r.source_page_count
                OR NOT ((page.role='first' AND page.page_number=1)
                     OR (page.role='second' AND page.page_number=2)
                     OR (page.role='last' AND page.page_number>=3))
            )
        )
    )"""
