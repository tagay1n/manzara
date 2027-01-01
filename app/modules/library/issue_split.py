"""Separate complete issues at reviewed PDF page boundaries for private review."""

import json
from hashlib import file_digest
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pymupdf
from sqlalchemy import text

from app.artifacts import durable_path
from app.catalog.contracts import document_md5, integer
from app.catalog import scan_review as ledger
from app.document_storage import calculate_md5


def _check_source(doc):
    if not doc.is_pdf or doc.needs_pass or doc.is_repaired or doc.get_sigflags() > 0 or doc.metadata.get("encryption"):
        raise ValueError("Expected an intact, unencrypted, unsigned PDF")
    if doc.is_form_pdf or doc.embfile_count() or doc.get_toc() or doc.get_page_labels() or doc.get_ocgs():
        raise ValueError("Review document-level structures before separating issues")
    for page in doc:
        if page.annot_xrefs():
            raise ValueError(f"Review annotations, links or widgets on page {page.number + 1}")


def _page_identity(page):
    scale = min(1, 4096 / max(page.rect.width, page.rect.height, 1))
    raster = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale))
    return page.rect, page.rotation, page.get_text(), raster.digest


def verify_split(path, folder, report):
    """Compare the registered issue files with every page of the verified original."""
    cursor = 1
    with pymupdf.open(path) as original:
        _check_source(original)
        for issue in report["issues"]:
            first = integer(issue["first"], "first")
            last = integer(issue["last"], "last", minimum=first)
            if first != cursor or last > len(original):
                raise ValueError("Issue ranges must cover the original exactly once")
            pdf = folder / f"pages-{first}-{last}.pdf"
            with pdf.open("rb") as stream:
                if (pdf.stat().st_size != integer(issue["size"], "size")
                        or file_digest(stream, "sha256").hexdigest() != issue["sha256"]
                        or calculate_md5(pdf) != document_md5(issue["md5"])):
                    raise ValueError("Issue file differs from the split report")
            with pymupdf.open(pdf) as part:
                _check_source(part)
                if len(part) != last - first + 1:
                    raise ValueError("Issue length changed")
                for page in part:
                    if _page_identity(page) != _page_identity(original[cursor - 1]):
                        raise ValueError(f"Issue differs from source page {cursor}")
                    cursor += 1
        if cursor != len(original) + 1:
            raise ValueError("Unaccounted source pages")


def _extract(doc, folder, first, stop):
    path = folder / f"pages-{first}-{stop - 1}.pdf"
    with pymupdf.open() as part:
        part.insert_pdf(doc, from_page=first - 1, to_page=stop - 2)
        part.save(path, garbage=1, no_new_id=True)
    with pymupdf.open(path) as result:
        if result.is_repaired or len(result) != stop - first:
            raise ValueError("Unexpected issue PDF structure")
        for index, page in enumerate(result, start=first):
            if _page_identity(page) != _page_identity(doc[index - 1]):
                raise ValueError(f"Rendering or searchable text changed on source page {index}")
    with path.open("rb") as stream:
        return dict(first=first, last=stop - 1, file=path.name, size=path.stat().st_size,
                    md5=calculate_md5(path), sha256=file_digest(stream, "sha256").hexdigest())


def prepare(conn, row, path, starts):
    """Cover every source page once and publish the completed report atomically."""
    root = durable_path("library", "issue-splits")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    report = str(uuid4())
    with TemporaryDirectory(dir=root) as work:
        folder = Path(work)
        with pymupdf.open(path) as doc:
            _check_source(doc)
            bounds = [1, *starts, len(doc) + 1]
            if not starts or any(a >= b for a, b in pairwise(bounds)):
                raise ValueError("Issue starts must increase from page 2 through the final page")
            parts = [_extract(doc, folder, a, b) for a, b in pairwise(bounds)]
        with ledger.transaction(conn):
            if ledger.source(conn, row["md5"]) != row:
                raise RuntimeError("Source changed during issue preparation")
            for part in parts:
                part["existing_publication"] = conn.execute(
                    text("SELECT publication_id FROM catalog_documents WHERE md5=:md5"), part
                ).scalar_one_or_none()
        result = dict(report=report, source=ledger.identity(row), issues=parts)
        (folder / "report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        folder.rename(root / report)
    return result
