"""Directed whole-page or rectangular donor repair and adjacent repeated runs."""

from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
import pymupdf as pdf

from .pdf import _check_document, _protected, _scale, render


def _simple(book):
    _check_document(book)
    if (
        book.get_toc()
        or book.is_form_pdf
        or book.get_page_labels()
        or book.embfile_count()
        or book.is_repaired
    ):
        raise ValueError("Reconstruction requires a simple image-only PDF")
    for page in book:
        if _protected(page) or page.get_text("words") or not page.get_images() or page.rotation:
            raise ValueError(f"Check navigation, images, text or rotation on PDF page {page.number + 1}")


def _box(page, coords):
    if (
        not isinstance(coords, list)
        or len(coords) != 4
        or not all(type(v) in (float, int) and 0 <= v <= 1 for v in coords)
        or coords[0] >= coords[2]
        or coords[1] >= coords[3]
    ):
        raise ValueError("Expected normalized left, top, right, bottom")
    return pdf.Rect(coords) * (pdf.Rect(0, 0, 1, 1).torect(page.rect))


def _check_alignment(page, other):
    """Reject gross mismatches. Human verification of every changed side is still required."""
    detector = cv2.SIFT_create(nfeatures=3000)

    def features(p):
        image = render(p, 960 / max(p.rect.width, p.rect.height))
        return detector.detectAndCompute(cv2.cvtColor(image, cv2.COLOR_RGB2GRAY), None)

    left, a = features(page)
    right, b = features(other)
    if a is not None and b is not None and len(b) > 1:
        pairs = [
            (left[m.queryIdx].pt, right[m.trainIdx].pt)
            for m, n in cv2.BFMatcher().knnMatch(a, b, k=2)
            if m.distance < 0.75 * n.distance
        ]
        if len(pairs) >= 24:
            x, y = np.float32(pairs).transpose(1, 0, 2)
            _, mask = cv2.findHomography(x, y, cv2.RANSAC, 4)
            if mask is not None and mask.sum() >= 24:
                area = cv2.contourArea(cv2.convexHull(x[mask[:, 0] > 0]))
                if area > 0.15 * page.rect.get_area() * (960 / max(page.rect.width, page.rect.height)) ** 2:
                    return
    raise ValueError(f"Insufficient alignment on source page {page.number + 1}")


def _overlay(page, donor, patch):
    src, dst = _box(donor, patch["from"]), _box(page, patch["to"])
    if not patch.get("match_paper"):
        page.show_pdf_page(dst, donor.parent, donor.number, clip=src, keep_proportion=False)
        return

    # Match the median paper in a sparse heading. Preserve ink and never synthesize missing pixels.
    def sample(p, box):
        zoom = _scale(p)
        pix = p.get_pixmap(matrix=pdf.Matrix(zoom, zoom), clip=box)
        return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)

    ink = sample(donor, src)
    base = sample(page, dst)
    medians = [np.median(image, axis=(0, 1)) for image in (ink, base)]
    if min(np.min(m) for m in medians) < 128:
        raise ValueError("Paper matching requires a light background")
    pixels = np.clip(np.rint(ink * (medians[1] / medians[0])), 0, 255).astype(np.uint8)
    tile = pdf.Pixmap(pdf.csRGB, pixels.shape[1], pixels.shape[0], pixels.tobytes(), False)
    page.insert_image(dst, pixmap=tile, keep_proportion=False)


def _plan(count, donor, pages, patch, repeat):
    if donor is None:
        if pages or patch is not None or not repeat or len(repeat) != 2:
            raise ValueError("Expected only the first and last repeated pages")
        first, last = repeat
        if not 1 <= first <= last <= count or first <= last - first + 1:
            raise ValueError("Expected a complete preceding run of the same length")
        return set(range(first, last + 1))
    if (
        repeat
        or not pages
        or len(set(pages)) != len(pages)
        or any(n < 1 or n > min(count, len(donor)) for n in pages)
    ):
        raise ValueError("Specify distinct matching one-based source and donor pages")
    if patch is not None and (
        not isinstance(patch, dict)
        or set(patch) - {"match_paper"} != {"page", "from", "to"}
        or type(patch.get("match_paper", False)) is not bool
        or type(patch["page"]) is not int
        or patch["page"] not in pages
    ):
        raise ValueError("A patch needs a listed page and from and to rectangles")
    return set()


def reconstruct(source, output, *, donor, pages, patch, repeat, append=False, omit_shared_tail=None):
    """No discovery or interpolation. Verify the saved rendering of each mapped page."""
    with ExitStack() as stack:
        original = stack.enter_context(pdf.open(source))
        _simple(original)
        other = stack.enter_context(pdf.open(donor)) if donor else None
        if other is not None:
            _simple(other)
        if append and (other is None or pages or patch is not None or repeat):
            raise ValueError("--append requires a whole donor without other page operations")
        if omit_shared_tail is not None:
            if (other is None or append or pages or patch is not None or repeat
                    or type(omit_shared_tail) is not int or not 1 < omit_shared_tail <= len(original)
                    or len(other) != len(original)):
                raise ValueError("Shared tail requires a matching donor, a retained prefix and no other edits")
            omit = set(range(omit_shared_tail, len(original) + 1))
        else:
            omit = set() if append else _plan(len(original), other, pages, patch, repeat)
        tmp = stack.enter_context(TemporaryDirectory(dir=output.parent))
        result = Path(tmp) / "reader.pdf"
        book = stack.enter_context(pdf.open(source))
        region = patch["page"] if patch else None
        for n in pages:
            _check_alignment(original[n - 1], other[n - 1])
            if n == region:
                _overlay(book[n - 1], other[n - 1], patch)
            else:
                book.delete_page(n - 1)
                book.insert_pdf(other, from_page=n - 1, to_page=n - 1, start_at=n - 1)
        if omit:
            for n in sorted(omit):
                match = other[n - 1] if omit_shared_tail is not None else original[n - 1 - len(omit)]
                _check_alignment(original[n - 1], match)
            book.delete_pages([n - 1 for n in sorted(omit)])
        if append:
            book.insert_pdf(other)
        book.save(result, garbage=3, no_new_id=True)
        mapping = {}
        with pdf.open(result) as saved:
            if len(saved) != len(original) - len(omit) + (len(other) if append else 0):
                raise ValueError("Unexpected reconstructed page count")
            index = 0
            for n in range(1, len(original) + 1):
                if n in omit:
                    mapping[n] = []
                    continue
                actual = saved[index]
                expected = other[n - 1] if n in pages else original[n - 1]
                if n == region:
                    expected = book[index]
                if actual.rect != expected.rect or not np.array_equal(render(actual), render(expected)):
                    raise ValueError(f"Rendering mismatch for source page {n}")
                mapping[n] = [index + 1]
                index += 1
            if append:
                for n, expected in enumerate(other, 1):
                    actual = saved[index]
                    if actual.rect != expected.rect or not np.array_equal(render(actual), render(expected)):
                        raise ValueError(f"Rendering mismatch for continuation page {n}")
                    index += 1
        output.hardlink_to(result)
        return mapping
