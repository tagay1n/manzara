"""Render selected DjVu pages into a visual-only PDF."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf

from app.modules.library.corrupt_document import CorruptDocumentError
from app.runtime_config import config_integer, config_text_list


class DjvuToolError(RuntimeError):
    """DjVu rendering could not run reliably on this host."""


def select_edge_pages(page_count: int, *, first_pages: int, last_pages: int) -> list[int]:
    for name, value in (("page_count", page_count), ("first_pages", first_pages), ("last_pages", last_pages)):
        if type(value) is not int or value < 0:
            raise ValueError(f"{name} must be a nonnegative integer")
    if first_pages + last_pages == 0:
        raise ValueError("Select at least one first or last page")
    return sorted(set(range(min(first_pages, page_count)))
                  | set(range(max(0, page_count - last_pages), page_count)))


def _run_djvu_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=config_integer("djvu", "command_timeout_seconds"),
        )
    except FileNotFoundError as exc:
        raise DjvuToolError(f"Missing DjVuLibre command: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise DjvuToolError(
            f"DjVuLibre command timed out after {config_integer("djvu", "command_timeout_seconds")}s: "
            f"{command[0]}"
        ) from exc


def create_djvu_slice(
    source: Path, destination: Path, *, select_pages: Callable[[int], list[int]]
) -> tuple[int, list[int]]:
    """Render chosen DjVu pages and return the source count and selected indexes."""
    result = _run_djvu_command(["djvused", str(source), "-e", "n"])
    if result.returncode != 0:
        raise CorruptDocumentError("djvu_page_tree", result.stderr.strip()[-1000:])
    try:
        page_count = int(result.stdout.strip())
    except ValueError as exc:
        raise CorruptDocumentError("djvu_page_tree", "Invalid DjVu page count") from exc
    pages = select_pages(page_count)
    if not pages:
        raise CorruptDocumentError("djvu_page_tree", "DjVu has no usable pages")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temporary:
        rendered_path = Path(temporary) / "slice.pdf"
        for render_size in config_text_list("djvu", "render_sizes"):
            _render_pages(source, rendered_path, pages, render_size)
            if rendered_path.stat().st_size <= config_integer("djvu", "max_pdf_bytes"):
                rendered_path.replace(destination)
                return page_count, pages
            rendered_path.unlink()
    raise DjvuToolError(
        f"DjVu PDF slice exceeds {config_integer("djvu", "max_pdf_bytes")} bytes "
        f"at the smallest render size: {source}"
    )


def _render_pages(
    source: Path, destination: Path, pages: list[int], render_size: str
) -> None:
    with TemporaryDirectory(dir=destination.parent) as temporary, pymupdf.open() as sliced:
        for page_index in pages:
            image_path = Path(temporary) / f"page-{page_index + 1}.tiff"
            rendered = _run_djvu_command(
                [
                    "ddjvu",
                    "-format=tiff",
                    f"-size={render_size}",
                    f"-page={page_index + 1}",
                    str(source),
                    str(image_path),
                ]
            )
            if rendered.returncode != 0:
                raise CorruptDocumentError(
                    "djvu_page_read", rendered.stderr.strip()[-1000:]
                )
            try:
                with pymupdf.open(image_path) as image:
                    pdf_bytes = image.convert_to_pdf()
                with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf_page:
                    sliced.insert_pdf(pdf_page)
            except (pymupdf.FileDataError, RuntimeError) as exc:
                raise CorruptDocumentError("djvu_page_read", str(exc)) from exc
        sliced.save(destination, deflate=True)
