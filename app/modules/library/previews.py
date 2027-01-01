"""Library PDF preview domain contracts and read-side helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from app.catalog.contracts import integer
from app.runtime_config import config_integer

PREVIEW_ROLE_ORDER = ("first", "second", "last")
_FRONT_ROLE_STEMS = {"first": "1", "second": "2"}
PREVIEW_SUFFIXES = {"small": "s", "medium": "m", "large": "l"}


@dataclass(frozen=True)
class PreviewPage:
    """One semantic PDF page selected for preview generation."""

    role: str
    page_number: int


def select_preview_pages(
    page_count: int,
    *,
    is_useful: Callable[[int], bool],
) -> list[PreviewPage]:
    """Keep the cover and select distinct supplemental pages from the edges."""
    if page_count < 1:
        raise ValueError("PDF must contain at least one page")
    if page_count <= 2:
        pages = [PreviewPage("first", 1)]
        if page_count == 2 and is_useful(2):
            pages.append(PreviewPage("second", 2))
        return pages

    edge_limit = config_integer("previews", "edge_search_limit")
    selected = {"first": 1}
    for page_number in range(2, min(page_count, edge_limit) + 1):
        if is_useful(page_number):
            selected["second"] = page_number
            break

    last_front_page = selected.get("second", 1)
    back = range(page_count, max(last_front_page, page_count - edge_limit), -1)
    for page_number in back:
        if is_useful(page_number):
            selected["last"] = page_number
            break

    return [
        PreviewPage(role, selected[role])
        for role in PREVIEW_ROLE_ORDER
        if role in selected
    ]


def preview_object_key(md5: str, role: str, variant: str, *, page_number: int) -> str:
    """Build one deterministic compact preview object key."""
    digest = str(md5 or "").strip().lower()
    if len(digest) != 32 or any(char not in "0123456789abcdef" for char in digest):
        raise ValueError("md5 must be a 32-character lowercase hexadecimal digest")
    if role not in PREVIEW_ROLE_ORDER:
        raise ValueError(f"Unsupported preview role: {role!r}")
    normalized_variant = str(variant or "").strip().lower()
    if normalized_variant not in PREVIEW_SUFFIXES:
        raise ValueError(f"Unsupported preview variant: {normalized_variant!r}")
    stem = str(integer(page_number, "last preview page", minimum=3)) if role == "last" else _FRONT_ROLE_STEMS[role]
    filename = f"{stem}{PREVIEW_SUFFIXES[normalized_variant]}.webp"
    return f"{digest}/{filename}"


def medium_preview_key(small_key: str, large_key: str) -> str:
    stem = small_key.removesuffix("s.webp")
    if not stem or stem == small_key or large_key != f"{stem}l.webp":
        raise ValueError("Preview keys must share the same filename stem")
    return f"{stem}m.webp"


__all__ = [
    "PREVIEW_ROLE_ORDER",
    "PreviewPage",
    "preview_object_key",
    "select_preview_pages",
]
