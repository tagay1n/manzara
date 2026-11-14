"""Shared non-PDF extraction records, errors, and recipe version."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

EXTRACTOR_VERSION = "nonpdf.v9"
POWERPOINT_EXTRACTOR_VERSION = "nonpdf.ppt.v1"
SPREADSHEET_EXTRACTOR_VERSION = "nonpdf.sheet.v1"
ODT_EXTRACTOR_VERSION = "nonpdf.odt.v1"
MOBI_EXTRACTOR_VERSION = "nonpdf.mobi.v1"
HTML_EXTRACTOR_VERSION = "nonpdf.html.v1"


def extractor_version_for_format(detected_format: str | None) -> str:
    if detected_format == "html":
        return HTML_EXTRACTOR_VERSION
    if detected_format == "powerpoint":
        return POWERPOINT_EXTRACTOR_VERSION
    if detected_format == "spreadsheet":
        return SPREADSHEET_EXTRACTOR_VERSION
    if detected_format == "odt":
        return ODT_EXTRACTOR_VERSION
    if detected_format == "mobi":
        return MOBI_EXTRACTOR_VERSION
    return EXTRACTOR_VERSION


@dataclass(frozen=True)
class ExtractedAsset:
    source_ref: str
    path: Path
    ordinal: int


@dataclass(frozen=True)
class PreparedExtraction:
    detected_format: str
    workspace: Path
    ast: dict[str, Any] | None
    text: str | None
    assets: tuple[ExtractedAsset, ...]
    legacy_conversion: str | None = None


class UnsupportedDocumentFormat(ValueError):
    def __init__(self, detected_format: str) -> None:
        self.detected_format = str(detected_format or "unknown")
        super().__init__(f"Unsupported document format: {self.detected_format}")


class DeferredDocumentExtraction(ValueError):
    """An intact source needs an extraction capability intentionally deferred."""

    def __init__(self, detected_format: str, reason: str, *, detail: str | None = None) -> None:
        self.detected_format = detected_format
        self.reason = reason
        super().__init__(detail or f"{reason}: extraction deferred for {detected_format}")


class ConverterCommandError(RuntimeError):
    """A converter rejected one input document."""


class DeferredConversionError(ConverterCommandError):
    """A known converter capability failure, still eligible for conversion fallback."""

    def __init__(self, message: str, *, reason: str) -> None:
        self.reason = reason
        super().__init__(message)


class ConverterTimeoutError(RuntimeError):
    """A converter exceeded its operational time limit."""
