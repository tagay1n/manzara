"""Normalize the taxonomy of an included library work."""

import re

from app.catalog.schema_org import is_english_facet
from app.gemini_model_pool import GeminiModelResponseError


def normalize_library_classification(
    raw_ddc: str | None, raw_path: list[str] | None,
) -> tuple[str, list[str]]:
    ddc = (raw_ddc or "").strip()
    if len(ddc) > 32 or not re.fullmatch(r"[0-9]{3}(?:\.[0-9]+)?", ddc):
        raise GeminiModelResponseError("Inclusion requires a valid DDC")
    path = [" ".join(label.split()) for label in raw_path or []]
    if not 2 <= len(path) <= 8 or any(
        not label or len(label) > 180 or not is_english_facet(label) for label in path
    ):
        raise GeminiModelResponseError("Inclusion requires a path of 2 to 8 English labels")
    return ddc, path
