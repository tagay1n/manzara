"""Preserve original document objects. Only accepted replacement pages change."""

from collections import Counter
from hashlib import file_digest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pymupdf as pdf
from PIL import Image

from .imaging import (
    VERSION,
    _crop_bounds,
    _paper,
    _real,
    analyze,
    assess,
    automatic,
    backdrop_mask,
    correct,
    faded_layer,
    faded_mask,
    finger_patch,
)


def checksum(path, algorithm="sha256"):
    with open(path, "rb") as stream:
        return file_digest(stream, algorithm).hexdigest()


def _scale(page):
    images = page.get_image_info()
    values = [3.0]
    for info in images:
        box = pdf.Rect(info["bbox"])
        if box.get_area() >= page.rect.get_area() * 0.3:
            values.extend((info["width"] / box.width, info["height"] / box.height))
    scale = max(values)
    w, h = page.rect.width * scale, page.rect.height * scale
    if w * h > 50_000_000 or max(w, h) > 25000 or min(w, h) < 32:
        raise ValueError("Page outside safe rendering bounds. Inspect the PDF separately.")
    return scale


def render(page, scale=None):
    scale = scale or _scale(page)
    pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csRGB, alpha=False)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)


def _protected(page):
    return bool(page.annot_xrefs() or page.get_links() or page.first_widget)


def _words(page):
    return Counter(word[4] for word in page.get_text("words"))


def _cover_backdrop(page, pixels, sides):
    """Keep the original compressed artwork and overlay only the approved exterior mask."""
    mask = backdrop_mask(pixels, sides)
    h, w = mask.shape
    for x0, y0, x1, y1, *_ in page.get_text("words"):
        if mask[
            max(0, int(y0 * h / page.rect.height)) : int(y1 * h / page.rect.height) + 1,
            max(0, int(x0 * w / page.rect.width)) : int(x1 * w / page.rect.width) + 1,
        ].any():
            raise ValueError("Scanner bed overlaps text")
    _overlay(page, mask * 255, 255)


def _overlay(page, alpha, color):
    overlay = Image.new("LA", alpha.shape[::-1], (color, 0))
    overlay.putalpha(Image.fromarray(alpha))
    _insert_layer(page, overlay)


def _insert_layer(page, overlay):
    png = BytesIO()
    overlay.save(png, format="PNG")
    page.insert_image(page.rect, stream=png.getvalue(), keep_proportion=False)


def _insert_paper(page, size, origin, patch, changed):
    """Keep local paper RGB under the transparent rim during PDF interpolation."""
    # A single RGBA PNG loses color at zero alpha. When a viewer rotates
    # the overlay, those black samples can outline the original obstruction.
    rgb = Image.new("RGB", size, tuple(int(v) for v in np.median(patch, axis=(0, 1))))
    rgb.paste(Image.fromarray(patch), origin)
    alpha = Image.new("L", size)
    alpha.paste(Image.fromarray(changed).convert("L"), origin)
    color, mask = BytesIO(), BytesIO()
    rgb.save(color, format="PNG")
    alpha.save(mask, format="PNG")
    page.insert_image(page.rect, stream=color.getvalue(), mask=mask.getvalue(), keep_proportion=False)


def _check_document(doc):
    if not doc.is_pdf or doc.is_encrypted or doc.needs_pass or doc.get_sigflags() > 0:
        raise ValueError("Encrypted, signed or non-PDF source requires separate review")


def _geometry_only(page, output, recipe):
    """Transform original PDF objects together, keeping embedded text in registration."""
    if page.rotation or set(recipe) - {"rotate", "deskew", "split"}:
        raise ValueError("Unsupported text/vector transform. Preserve this page.")
    # Validate controls on a small image before reading their values.
    correct(np.zeros((64, 64, 3), "uint8"), recipe)
    sections = [(page.rect, recipe)]
    if "split" in recipe:
        if recipe.get("rotate") or recipe["split"].get("tilt"):
            raise ValueError("Cannot rotate before splitting a searchable scan")
        split = recipe["split"]
        mid = page.rect.width * split["at"]
        if any(w[0] < mid < w[2] for w in page.get_text("words")):
            raise ValueError("Gutter crosses searchable text")
        sections = [
            (pdf.Rect(0, 0, mid, page.rect.height), split.get("left", {})),
            (pdf.Rect(mid, 0, page.rect.width, page.rect.height), split.get("right", {})),
        ]
        if split.get("order") == "rtl":
            sections.reverse()
    for box, spec in sections:
        if set(spec) - {"rotate", "deskew"}:
            raise ValueError("Searchable spreads allow only rotation and deskew per side")
        angle = spec.get("deskew", 0) - spec.get("rotate", 0)
        bounds = box * pdf.Matrix(angle)
        target = output.new_page(width=bounds.width, height=bounds.height)
        target.show_pdf_page(target.rect, page.parent, page.number, rotate=angle, clip=box)
    if sum((_words(part) for part in output), Counter()) != _words(page):
        raise ValueError("PDF text changed during transformation. Preserve the source.")


def _rigid_scan(recipe):
    layers = {"faded", "backdrop", "finger"}
    if "crop" in recipe and set(recipe) <= {"crop", "deskew"}:
        return True
    if "split" not in recipe:
        return bool(layers & recipe.keys()) and set(recipe) <= layers | {"deskew"}
    split = recipe.get("split")
    allowed = {"deskew"}
    if isinstance(split, dict) and not split.get("tilt"):
        allowed.add("crop")
    return (
        isinstance(split, dict)
        and set(recipe) <= layers | {"split"}
        and set(split) <= {"at", "tilt", "order", "left", "right"}
        and all(
            isinstance(split.get(side, {}), dict) and set(split.get(side, {})) <= allowed
            for side in ("left", "right")
        )
    )


def _scan_objects(page, pixels, recipe, out):
    """Keep the original scan under overlays, then apply geometry to all layers together."""
    with pdf.open() as source:
        source.insert_pdf(page.parent, from_page=page.number, to_page=page.number)
        if "finger" in recipe:
            (x, y, r, b), patch, changed = finger_patch(pixels, recipe["finger"])
            _insert_paper(source[0], pixels.shape[1::-1], (x, y), patch, changed)
            verified = render(source[0], _scale(page))
            retained = np.ones(pixels.shape[:2], dtype=bool)
            retained[y:b, x:r] = ~changed
            if not np.array_equal(verified[retained], pixels[retained]):
                raise ValueError("Finger repair affected pixels outside its mask")
            if not np.array_equal(verified[y:b, x:r], patch):
                raise ValueError("Finger repair differs from the intended paper patch")
            # Sample deskew corner tones from the repaired margin.
            pixels = verified
        if "faded" in recipe:
            _overlay(source[0], *faded_layer(pixels, recipe["faded"]))
        if "backdrop" in recipe:
            _cover_backdrop(source[0], pixels, recipe["backdrop"])
        if "crop" in recipe:
            if page.get_drawings():
                raise ValueError("Clipping requires an image-only scan")
            box, leaf = _clip_leaf(source[0].rect, pixels, recipe["crop"])
            _place_leaf(out, source, box, leaf, _real(recipe.get("deskew", 0), -8, 8))
        elif "split" in recipe:
            _spread(source, recipe["split"], out, pixels)
        elif "deskew" in recipe:
            _geometry_only(source[0], out, {"deskew": recipe["deskew"]})
        else:
            out.insert_pdf(source)


def _clip_leaf(box, leaf, crop):
    """Clip the original PDF objects using the same rounding as the array engine."""
    h, w = leaf.shape[:2]
    x, y, r, b = _crop_bounds(crop, w, h)
    clip = pdf.Rect(
        box.x0 + x * box.width / w,
        box.y0 + y * box.height / h,
        box.x0 + r * box.width / w,
        box.y0 + b * box.height / h,
    )
    return clip, leaf[y:b, x:r]


def _place_leaf(out, source, box, leaf, angle):
    """Keep the original scan under both the clipping path and the rotation."""
    size = box * pdf.Matrix(angle)
    part = out.new_page(width=size.width, height=size.height)
    part.show_pdf_page(part.rect, source, 0, clip=box, rotate=angle)
    if angle:
        _paper_corners(part, box, angle, leaf)


def _spread(source, split, out, pixels):
    """Align the fold and partition the entire rotated canvas."""
    page = source[0]
    at = _real(split.get("at"), 0.25, 0.75)
    tilt = _real(split.get("tilt", 0), -4, 4)
    order = split.get("order", "ltr")
    if order not in ("ltr", "rtl"):
        raise ValueError("Invalid spread order")
    with pdf.open() as aligned:
        bounds = page.rect * pdf.Matrix(tilt)
        target = aligned.new_page(width=bounds.width, height=bounds.height)
        target.show_pdf_page(target.rect, source, 0, rotate=tilt)
        if tilt:
            _paper_corners(target, page.rect, tilt, pixels)
        mid = bounds.width / 2 + (at - 0.5) * page.rect.width * np.cos(np.deg2rad(tilt))
        column = round(at * pixels.shape[1])
        boxes = [
            ("left", pdf.Rect(0, 0, mid, bounds.height)),
            ("right", pdf.Rect(mid, 0, bounds.width, bounds.height)),
        ]
        for side, box in boxes if order == "ltr" else reversed(boxes):
            spec = split.get(side, {})
            angle = _real(spec.get("deskew", 0), -8, 8)
            leaf = pixels[:, :column] if side == "left" else pixels[:, column:]
            if "crop" in spec:
                if page.get_drawings():
                    raise ValueError("Leaf clipping requires an image-only scan")
                box, leaf = _clip_leaf(box, leaf, spec["crop"])
            _place_leaf(out, aligned, box, leaf, angle)


def _paper_corners(target, source, angle, pixels):
    """Paint only the new area outside the rotated page, even for masked scans."""
    paper = np.array(_paper(pixels[::4, ::4]))
    center = (source.tl + source.br) / 2
    offset = (target.rect.tl + target.rect.br) / 2
    shape = target.new_shape()
    outer = [target.rect.tl, target.rect.tr, target.rect.br, target.rect.bl]
    points = [source.tl, source.tr, source.br, source.bl]
    inner = [(p - center) * pdf.Matrix(-angle) + offset for p in points]
    for i, start in enumerate(inner):
        end = inner[(i + 1) % 4]
        corner = outer[(i + (angle < 0)) % 4]
        # A solid base prevents seams between adjacent shading polygons.
        shape.draw_polyline([start, end, corner])
        shape.finish(color=None, fill=tuple(paper / 255))
        edge = np.rot90(pixels, i)
        depth = max(1, round(edge.shape[0] * 0.015))
        strip = edge[:depth:2, ::2]
        colors = _edge_paper(strip, paper)
        along = end - start
        width = (corner - start) if angle > 0 else (corner - end)
        # Overlap adjacent fills within the triangle to avoid antialiasing stripes.
        overlap = min(0.5 / len(colors), 1 / max(abs(along), 1))
        for j, color in enumerate(colors):
            a, b = max(0, j / len(colors) - overlap), (j + 1) / len(colors)
            left, right = start + along * a, start + along * b
            shape.draw_polyline(
                [
                    left,
                    right,
                    right + width * (1 - b if angle > 0 else b),
                    left + width * (1 - a if angle > 0 else a),
                ]
            )
            shape.finish(color=None, fill=tuple(color / 255))
    shape.commit(overlay=False)


def _edge_paper(strip, paper):
    """Estimate margin tone only. Never copy marks or continue illustrations."""
    samples = []
    for patch in np.array_split(strip, min(24, strip.shape[1]), axis=1):
        low, middle, high = np.percentile(patch, (15, 50, 85), axis=(0, 1))
        if middle.min() < 130 or np.ptp(middle) > 48 or (high - low).max() > 40:
            samples.append(None)
        else:
            # Bound the brightness difference without turning warm shadows gray.
            shift = float((middle - paper).mean())
            samples.append((middle + (np.clip(shift, -64, 12) - shift)).clip(0, 255))
    valid = [i for i, sample in enumerate(samples) if sample is not None]
    if len(valid) < len(samples) * 0.6:
        return [paper]
    # Interpolate across small rejected patches (e.g. at the spine).
    levels = np.array([samples[i] for i in valid])
    x = np.linspace(0, len(samples) - 1, len(samples) * 3)
    return np.column_stack([np.interp(x, valid, channel) for channel in levels.T])


def _fragment(page, pixels, scale, recipe, path):
    _check_document(page.parent)
    if _protected(page):
        raise ValueError("Page has links, widgets or annotations. Preserve the source.")
    if "split" in recipe and (page.parent.get_page_labels() or page.parent.is_form_pdf):
        raise ValueError("A split may invalidate PDF page labels or forms")
    images = page.get_image_info()
    if not images:
        raise ValueError("No scanned content")
    if "finger" in recipe and (page.get_drawings() or page.get_texttrace()):
        raise ValueError("Finger repair requires an image-only scan")
    with pdf.open() as out:
        if (
            _rigid_scan(recipe)
            and not page.rotation
            and (not page.get_texttrace() or set(recipe) == {"backdrop"})
        ):
            _scan_objects(page, pixels, recipe, out)
        elif (
            page.get_texttrace()
            or page.get_drawings()
            or len(images) != 1
            or set(recipe) <= {"rotate", "deskew"}
            and not page.rotation
        ):
            _geometry_only(page, out, recipe)
            if (
                set(recipe) == {"deskew"}
                and recipe["deskew"]
                and not page.get_texttrace()
                and not page.get_drawings()
            ):
                _paper_corners(out[0], page.rect, recipe["deskew"], pixels)
        else:
            for image in correct(pixels, recipe):
                h, w = image.shape[:2]
                dest = out.new_page(width=w / scale, height=h / scale)
                pixmap = pdf.Pixmap(pdf.csRGB, w, h, image.tobytes(), False)
                dest.insert_image(dest.rect, pixmap=pixmap)
        out.save(path, deflate=True, garbage=3)


def _center_sheet(page, donor, seams, candidate):
    """Keep the original outer sides and recover one verified missing folded sheet."""
    if not isinstance(seams, dict) or set(seams) != {"source", "first", "last"}:
        raise ValueError("Measure all three center seams")
    original, first, last = (_real(seams[key], 0.4, 0.6) for key in ("source", "first", "last"))
    book, other = page.parent, donor.parent
    if (
        book is other
        or book.get_page_labels()
        or book.is_form_pdf
        or len(book) != 2 * page.number + 1
        or len(other) != len(book) + 2
        or donor.number != page.number
    ):
        raise ValueError("Expected a center spread and three corresponding spreads in a second copy")
    middle, end = other[donor.number + 1], other[donor.number + 2]
    for spread in (page, donor, middle, end):
        if (
            spread.rotation
            or _protected(spread)
            or not spread.get_image_info()
            or spread.get_texttrace()
            or spread.get_drawings()
            or spread.rect.width <= spread.rect.height
        ):
            raise ValueError("Center recovery requires unannotated, unrotated image-only spreads")

    # Preserve the continuous center illustration and the source geometry.
    with pdf.open() as out:
        for spread, left, right in (
            (page, 0, original),
            (donor, first, 1),
            (middle, 0, 1),
            (end, 0, last),
            (page, original, 1),
        ):
            w, h = spread.rect.width, spread.rect.height
            clip = pdf.Rect(w * left, 0, w * right, h)
            scale = page.rect.height / h
            part = out.new_page(width=clip.width * scale, height=page.rect.height)
            part.show_pdf_page(part.rect, spread.parent, spread.number, clip=clip)
        out.save(candidate, deflate=True, garbage=3)


def prepare(page, directory, recipe=None, *, unattended=False, donor=None):
    """Write visual evidence and an immutable candidate in a fresh caller-owned directory."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    scale = _scale(page)
    pixels = render(page, scale)
    Image.fromarray(pixels).save(directory / "before.png", compress_level=1)
    before = analyze(pixels)
    result = dict(
        version=VERSION,
        before=before,
        page=page.number + 1,
        words=sum(_words(page).values()),
        annotations=_protected(page),
        rotation=page.rotation,
        recipe={},
        warnings=[],
    )
    if unattended:
        if recipe is not None or donor is not None:
            raise ValueError("Unattended processing does not take overrides")
        recipe = (
            automatic(before)
            if not result["annotations"] and not page.rotation and page.get_image_info()
            else {}
        )
        if not recipe:
            result["warnings"].append("No eligible automatic correction")
    if not recipe and donor is None:
        return result
    candidate = directory / "candidate.pdf"
    sheet = isinstance(recipe, dict) and set(recipe) == {"center_sheet"}
    if sheet and donor is None:
        raise ValueError("Center recovery requires a verified donor")
    if donor is not None:
        _check_document(page.parent)
        _check_document(donor.parent)
        if (
            _protected(page)
            or _protected(donor)
            or page.get_texttrace()
            or not page.get_image_info()
            or page.get_drawings()
            or donor.rotation
        ):
            raise ValueError("Donor requires an unannotated image-only original and unrotated donor")
        if sheet:
            _center_sheet(page, donor, recipe["center_sheet"], candidate)
        elif recipe is None:
            with pdf.open() as out:
                out.insert_pdf(donor.parent, from_page=donor.number, to_page=donor.number)
                out.save(candidate, deflate=True)
        else:
            if (
                not isinstance(recipe, dict)
                or set(recipe) != {"faded"}
                or donor.get_texttrace()
                or donor.get_drawings()
            ):
                raise ValueError("Only faded text on an image-only donor can be adjusted")
            # Mask coordinates and outside-mask verification refer to the donor.
            # The audit retains the original before image and page identity.
            page = donor
            scale = _scale(page)
            pixels = render(page, scale)
            result["donor_before"] = analyze(pixels)
    if donor is None or (recipe and not sheet):
        try:
            _fragment(page, pixels, scale, recipe, candidate)
        except ValueError as exc:
            if not unattended:
                raise
            result["warnings"].append(str(exc))
            return result
    after = []
    with pdf.open(candidate) as out:
        for i, part in enumerate(out, 1):
            image = render(part, scale if recipe else None)
            if recipe and set(recipe) <= {"backdrop", "faded", "finger"} and not page.rotation:
                mask = np.zeros(pixels.shape[:2], dtype="uint8")
                if "finger" in recipe:
                    (x, y, r, b), patch, changed = finger_patch(pixels, recipe["finger"])
                    mask[y:b, x:r] |= changed
                    if set(recipe) == {"finger"} and not np.array_equal(image[y:b, x:r], patch):
                        raise ValueError("Finger repair differs from the intended paper patch")
                if "backdrop" in recipe:
                    mask |= backdrop_mask(pixels, recipe["backdrop"])
                if "faded" in recipe:
                    mask |= faded_mask(pixels, recipe["faded"])
                if not np.array_equal(image[mask == 0], pixels[mask == 0]):
                    raise ValueError("Overlay changed pixels outside the reviewed mask")
            Image.fromarray(image).save(directory / f"after-{i}.png", compress_level=1)
            after.append(analyze(image))
    result.update(
        recipe=recipe or {},
        after=after,
        warnings=assess(before, after, recipe or {}),
        sha256=checksum(candidate),
    )
    return result


def _copy_content(book, index, fragment, number):
    """Keep the original page identity without adding a clipping Form XObject."""
    # A wrapper clip can partially cover the last row of a fractional-sized page.
    # Import the streams into this document, then attach them to the existing
    # page object so inbound references and its position in the page tree survive.
    book.insert_pdf(fragment, from_page=number, to_page=number, links=False, annots=False, widgets=False)
    imported = book.page_xref(len(book) - 1)
    target = book.page_xref(index)
    for key in (
        "MediaBox",
        "CropBox",
        "BleedBox",
        "TrimBox",
        "ArtBox",
        "Rotate",
        "Resources",
        "Contents",
        "Group",
    ):
        kind, value = book.xref_get_key(imported, key)
        if kind == "null" and key == "Rotate":
            value = "0"
        book.xref_set_key(target, key, value)
    book.delete_page(len(book) - 1)


def assemble(source, destination, replacements, *, center_sheets=frozenset()):
    """Map one-based source pages to (fragment path, SHA256). Never overwrite originals."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    # Never leave a failed assembly in the report directory as a reader PDF.
    with TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / "candidate.pdf"
        mapping = _assemble_verified(source, staged, replacements, center_sheets)
        destination.hardlink_to(staged)
    return mapping


def _assemble_verified(source, destination, replacements, center_sheets):
    mapping = {}
    with pdf.open(source) as book:
        _check_document(book)
        total = len(book)
        if (
            type(center_sheets) not in (set, frozenset)
            or len(center_sheets) > 1
            or any(type(n) is not int or n * 2 - 1 != total or n not in replacements for n in center_sheets)
        ):
            raise ValueError("Expected one reviewed center spread")
        if any(type(n) is not int or n < 1 or n > total for n in replacements):
            raise ValueError("Invalid replacement page")
        offset = 0
        for n in range(1, total + 1):
            index = n - 1 + offset
            mapping[n] = [index + 1]
            if n not in replacements:
                continue
            path, digest = replacements[n]
            if checksum(path) != digest:
                raise ValueError(f"Candidate changed for page {n}")
            with pdf.open(path) as fragment:
                allowed = (5,) if n in center_sheets else (1, 2)
                if len(fragment) not in allowed or _protected(book[index]):
                    raise ValueError(f"Unsafe replacement for page {n}")
                if len(fragment) > 1:
                    if book.get_page_labels() or book.is_form_pdf:
                        raise ValueError("Cannot split a labeled or form PDF")
                    for j in range(1, len(fragment)):
                        book.new_page(pno=index + j)
                        offset += 1
                        mapping[n].append(index + j + 1)
                for j, part in enumerate(fragment):
                    _copy_content(book, index + j, fragment, j)
                    if _words(book[index + j]) != _words(part):
                        raise ValueError(f"Text layer changed on page {n}")
        book.save(destination, garbage=3, deflate=True)
    with pdf.open(destination) as result, pdf.open(source) as original:
        if len(result) != total + offset or result.get_toc() != [
            [level, title, mapping[number][0] if number in mapping else number]
            for level, title, number in original.get_toc()
        ]:
            raise ValueError("Page count or bookmark mapping changed")
        for n, (path, _) in replacements.items():
            with pdf.open(path) as fragment:
                for part, number in zip(fragment, mapping[n], strict=True):
                    final = result[number - 1]
                    if (
                        _words(part) != _words(final)
                        or part.rect != final.rect
                        or not np.array_equal(render(part, 1), render(final, 1))
                        or not np.array_equal(render(part), render(final))
                    ):
                        raise ValueError(f"Output differs from reviewed candidate on source page {n}")
    return mapping


def restore_pdf(source, destination, workspace):
    """Portable unattended entry point. Returns diagnostics even when no repair is promoted."""
    replacements, pages = {}, []
    with pdf.open(source) as doc:
        _check_document(doc)
        for page in doc:
            folder = Path(workspace) / str(page.number + 1)
            item = prepare(page, folder, unattended=True)
            pages.append(item)
            if item.get("sha256") and not item["warnings"]:
                replacements[page.number + 1] = (folder / "candidate.pdf", item["sha256"])
    mapping = assemble(source, destination, replacements) if replacements else None
    return {"pages": pages, "mapping": mapping, "changed": sorted(replacements)}
