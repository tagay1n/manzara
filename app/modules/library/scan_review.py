"""One visual decision per command, with PostgreSQL as the only coverage record."""

import json
import shutil
import tarfile
from collections import Counter
from contextlib import ExitStack, closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

import cv2
import numpy as np
import pymupdf
from botocore.exceptions import ClientError
from PIL import Image

from app.artifacts import durable_path, workspace_dir
from app.catalog import scan_review as ledger
from app.catalog.contracts import nonblank
from app.document_storage import (
    download_cached_primary_document,
    load_document_storage_settings,
    object_url,
)
from app.modules.library import scan_restore as engine
from app.modules.library.runtime.run_site_export import _storage
from app.modules.library.site_export import _exclusion_reason
from app.modules.library.site_export_bundle import (
    EXPORT_BUNDLE_NAME,
    verify_export_bundle,
)
from app.modules.library.site_export_repository import LibrarySiteExportRepository
from app.runtime_config import config_text, load_runtime_config
from app.s3_transfer import create_s3_client
from app.task_runtime.logging import redact


def export_proof(s3, old, keep):
    """Verify local records and match the actual uploaded bundle before queueing cleanup."""
    bundle = durable_path("library", "site-exports", EXPORT_BUNDLE_NAME)
    if not bundle.is_file():
        raise ValueError("Run export_library after switching this PDF")
    digest = engine.checksum(bundle)
    verify_export_bundle(bundle)
    bucket = config_text("documents", "primary_storage", "bucket", "site_export")
    head = s3.head_object(Bucket=bucket, Key=EXPORT_BUNDLE_NAME)
    if head["ContentLength"] != bundle.stat().st_size or head["Metadata"].get("sha256") != digest:
        raise ValueError("Local and uploaded site exports disagree")
    found = False
    with tarfile.open(bundle, "r:gz") as archive, archive.extractfile("documents.jsonl") as stream:
        for line in stream:
            item = json.loads(line)
            if item["md5"] == old["md5"]:
                raise ValueError("Original still appears in the site export")
            if item["md5"] == keep["md5"]:
                found = (
                    item["file"]["download_url"] == keep["document_url"]
                    and item["file"]["size"] == keep["primary_storage_size"]
                )
    if not found or engine.checksum(bundle) != digest:
        raise ValueError("Export must contain the verified target. Run export_library again.")
    return digest


def _write(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, default=str, indent=2), encoding="utf-8")
    temporary.replace(path)


def _folder(key):
    return durable_path("library", "scan-restoration", str(UUID(str(key))))


def _working(key):
    return workspace_dir("library", "scan-restoration") / str(UUID(str(key)))


def _snapshot(args, settings):
    storage = _storage(load_runtime_config())
    repository = LibrarySiteExportRepository(settings.database_url, schema=settings.database_schema)
    try:
        rows, _ = repository.load_snapshot()
        selected = {digest: i for i, digest in enumerate(dict.fromkeys(args.md5 or ()))}
        eligible = [
            {"md5": r["md5"], "publication_id": r["publication_id"]}
            for r in rows
            if (not selected or r["md5"] in selected) and _exclusion_reason(r, storage) is None
        ]
        return sorted(
            eligible, key=lambda item: (selected.get(item["md5"], 0), item["publication_id"], item["md5"])
        )
    finally:
        repository.dispose()


def _download(row):
    storage = load_document_storage_settings(load_runtime_config())
    if row["locator"] != object_url(storage.primary.endpoint_url, storage.public_bucket, row["md5"] + ".pdf"):
        raise RuntimeError("Expected a verified public PDF location")
    with closing(create_s3_client(storage.primary, profile="previews")) as client:
        return download_cached_primary_document(
            settings=storage,
            s3=client,
            document_url=row["locator"],
            expected_md5=row["md5"],
            expected_size=row["size"],
            extension=".pdf",
        )


def _reference(draft, label, note, outcome):
    if draft.get("donor") or (draft.get("recipe") and outcome != "corrected"):
        raise ValueError("Retain a clean control or an accepted local repair")
    root = _working(draft["id"])
    path = durable_path("library", "scan-restoration", "reference-cases", draft["id"])
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    for image in root.glob("*.png"):
        shutil.copyfile(image, path / image.name)
    _write(path / "case.json", {"label": nonblank(label, "reference"), "note": note, "draft": draft})
    return draft["id"]


def _replay(key):
    path = durable_path("library", "scan-restoration", "reference-cases", str(key))
    case = json.loads((path / "case.json").read_text(encoding="utf-8"))
    target = workspace_dir("library", "scan-restoration") / str(uuid4())
    target.mkdir(mode=0o700)
    with Image.open(path / "before.png") as original:
        rgb = np.asarray(original.convert("RGB"))
    recipe = case["draft"]["recipe"]
    before = engine.analyze(rgb)
    after = []
    differences = []
    expected = case["draft"].get("after") or [case["draft"]["before"]]
    for i, image in enumerate(engine.correct(rgb, recipe), 1):
        measures = engine.analyze(image)
        after.append(measures)
        if i <= len(expected):
            baseline = expected[i - 1]
            differences.append(
                {
                    k: round(measures[k] - baseline[k], 5)
                    for k in (
                        "angle",
                        "confidence",
                        "contrast",
                        "ink_fraction",
                        "edge_fraction",
                        "boundary_ink",
                    )
                    if measures.get(k) is not None and baseline.get(k) is not None
                }
            )
        Image.fromarray(image).save(target / f"after-{i}.png")
    report = dict(
        reference=str(path),
        current=str(target),
        version=engine.VERSION,
        before=before,
        after=after,
        measurement_changes=differences,
        expected_pages=len(expected),
        original_version=case["draft"]["version"],
        warnings=engine.assess(before, after, recipe),
    )
    _write(target / "comparison.json", report)
    return report


def _inspect(conn, book, args=None):
    proposal = args is not None
    prior = book["draft"]
    attempts = prior["attempts"] if prior else 0
    if proposal and attempts >= 4:
        raise ValueError("Initial candidate plus three revisions exhausted. Decide or park the page.")
    with ledger.transaction(conn):
        row = ledger.source(conn, book["md5"], book["publication_id"])
    path = _download(row)
    with ExitStack() as stack:
        doc = stack.enter_context(pymupdf.open(path))
        with ledger.transaction(conn):
            number = ledger.page_number(conn, book, len(doc))
        if number is None:
            return _finish(conn, book, path, row)
        sources = [ledger.identity(row)]
        donor, donor_info, recipe = None, None, None
        if proposal:
            if prior["page"] != number or prior["sources"][0] != sources[0]:
                raise ValueError("Source changed since inspection")
            if args.donor:
                if not args.donor_page or args.donor == book["md5"]:
                    raise ValueError("Specify a distinct donor and a positive donor page")
                evidence = nonblank(args.printing_evidence, "matching printing and page evidence")
                recipe = getattr(args, "recipe", None)
                sheet = isinstance(recipe, dict) and set(recipe) == {"center_sheet"}
                donor_pages = range(args.donor_page, args.donor_page + (3 if sheet else 1))
                with ledger.transaction(conn):
                    if any(ledger.audited(conn, args.donor, n) for n in donor_pages):
                        raise ValueError("Donor already audited. Do not reopen it.")
                    other = ledger.source(conn, args.donor)
                donor_doc = stack.enter_context(pymupdf.open(_download(other)))
                donor = donor_doc[args.donor_page - 1]
                sources.append(ledger.identity(other))
                donor_info = dict(md5=args.donor, page=args.donor_page, evidence=evidence)
                if sheet:
                    donor_info["pages"] = list(donor_pages)
                elif hasattr(args, "recipe"):
                    if not isinstance(recipe, dict) or set(recipe) != {"faded"}:
                        raise ValueError("Only isolated faded text can be adjusted on a donor")
                    if prior.get("donor") != donor_info or prior["sources"] != sources:
                        raise ValueError("Inspect the same unadjusted donor and printing evidence first")
            else:
                recipe = getattr(args, "recipe", None)
                if not recipe or not isinstance(recipe, dict) or args.donor_page or args.printing_evidence:
                    raise ValueError("Expected a nonempty recipe or a complete donor request")
        if proposal:
            with ledger.transaction(conn, write=True):
                ledger.reserve_attempt(conn, book)
        key = str(uuid4())
        folder = _working(key)
        info = engine.prepare(doc[number - 1], folder, recipe, unattended=book["unattended"], donor=donor)
        images = {p.name: engine.checksum(p) for p in folder.glob("*.png")}
        with ledger.transaction(conn):
            context = ledger.context(conn, book["md5"], number, images["before.png"])
        if context["matches_scan"] is not None:
            info["warnings"].append(f"Same rendering as scan {context['matches_scan']}. Check sequence.")
        draft = dict(
            info,
            id=key,
            images=images,
            sources=sources,
            donor=donor_info,
            attempts=attempts + int(proposal),
            book_context=context,
            source_pages=len(doc),
        )
        _write(folder / "review.json", draft)
        with ledger.transaction(conn, write=True):
            ledger.save_draft(conn, book, len(doc), draft)
    return _preview(draft, book["scope_id"])


def _verified_directory(draft):
    directory = _working(draft["id"])
    if not draft.get("images") or any(
        not (directory / name).is_file() or engine.checksum(directory / name) != checksum
        for name, checksum in draft["images"].items()
    ):
        raise RuntimeError(
            "Missing or modified visual evidence. Recover the private draft before continuing."
        )
    return directory


def _survey_dir(scope):
    return _working(scope) / ("survey-" + engine.ANALYSIS_VERSION)


def _preview(draft, scope):
    result = {"draft": draft, "directory": str(_verified_directory(draft))}
    source = draft["sources"][0]["md5"]
    path = _survey_dir(scope) / (source + ".json")
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["source"] == source and data["version"] == engine.ANALYSIS_VERSION:
                result["survey_hints"] = data["measurements"][draft["page"] - 1]["findings"]
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            # A missing or incomplete advisory cache cannot block visual review.
            pass
    return result


def _decide(conn, book, outcome, note, label=None):
    draft = book["draft"]
    working = _verified_directory(draft)
    candidate = working / "candidate.pdf"
    if outcome == "corrected":
        if not draft.get("sha256") or engine.checksum(candidate) != draft["sha256"]:
            raise ValueError("No matching candidate PDF")
        # A committed correction must survive removal of temporary renderings.
        saved = _folder(draft["id"])
        saved.mkdir(parents=True, mode=0o700, exist_ok=True)
        for file in ("candidate.pdf", "review.json", *draft["images"]):
            if (working / file).is_file():
                shutil.copyfile(working / file, saved / file)
        if engine.checksum(saved / "candidate.pdf") != draft["sha256"]:
            raise RuntimeError("Failed to persist accepted candidate")
    reference = _reference(draft, label, note, outcome) if label else None
    with ledger.transaction(conn, write=True):
        return ledger.commit_page(conn, book, outcome, note, reference)


def _finish(conn, book, path, row):
    with ledger.transaction(conn):
        pages = ledger.evidence(conn, book)
    replacements = {}
    snapshots = {row["md5"]: ledger.identity(row)}
    for entry in pages:
        evidence = entry["evidence"]
        if entry["outcome"] == "corrected":
            replacements[entry["source_page"]] = (
                _folder(evidence["id"]) / "candidate.pdf",
                evidence["sha256"],
            )
            for source in evidence["sources"][1:]:
                snapshots[source["md5"]] = source
    key = str(uuid4())
    directory = _folder(key)
    directory.mkdir(parents=True, mode=0o700)
    report = dict(
        id=key,
        source=book["md5"],
        publication_id=book["publication_id"],
        state="unchanged",
        md5=None,
        sha256=None,
        source_pages=len(pages),
        mapping={n: [n] for n in range(1, len(pages) + 1)},
        sources=list(snapshots.values()),
    )
    if replacements:
        output = directory / "reader.pdf"
        centers = {
            entry["source_page"]
            for entry in pages
            if entry["outcome"] == "corrected" and "center_sheet" in entry["evidence"]["recipe"]
        }
        mapping = engine.assemble(path, output, replacements, center_sheets=centers)
        report.update(
            mapping=mapping, md5=engine.checksum(output, "md5"), sha256=engine.checksum(output), state="ready"
        )
    report["output_pages"] = sum(len(nums) for nums in report["mapping"].values())
    report["flagged"] = [p["source_page"] for p in pages if p["outcome"] in ("question", "unrepairable")]
    report["directory"] = str(directory)
    _write(directory / "report.json", dict(report, pages=pages))
    report["report_sha256"] = engine.checksum(directory / "report.json")
    with ledger.transaction(conn, write=True):
        ledger.finish(conn, book, report, snapshots.values())
    return {"finished": {k: v for k, v in report.items() if k not in ("mapping", "sources")}}


def _survey_book(path, output, digest):
    """Write low-resolution measurements only. No draft or page judgment is created."""
    data = {"source": digest, "version": engine.ANALYSIS_VERSION, "measurements": []}
    partial = output.with_suffix(".partial")
    if partial.is_file():
        data = json.loads(partial.read_text(encoding="utf-8"))
        if data["source"] != digest or data["version"] != engine.ANALYSIS_VERSION:
            raise ValueError("Survey identity changed")
    try:
        with pymupdf.open(path) as doc:
            if not doc.is_pdf or doc.needs_pass or not len(doc):
                raise ValueError("Unreadable PDF")
            data["count"] = len(doc)
            for index in range(len(data["measurements"]), len(doc)):
                page = doc[index]
                if page.rect.is_empty or page.rect.is_infinite:
                    raise ValueError("Invalid page rectangle")
                scale = 1024 / max(page.rect.width, page.rect.height)
                result = engine.analyze(engine.render(page, scale))
                data["measurements"].append(result)
                if (index + 1) % 16 == 0:
                    _write(partial, data)
    except (ValueError, RuntimeError, IndexError, cv2.error, pymupdf.FileDataError) as exc:
        data["error"] = {"page": len(data["measurements"]) + 1, "type": type(exc).__name__}
    data["complete"] = "error" not in data
    _write(partial, data)
    partial.replace(output)
    return data


def _measure_source(conn, book, output):
    digest = book["md5"]
    with ledger.transaction(conn):
        try:
            row = ledger.source(conn, digest, book["publication_id"])
        except RuntimeError as exc:
            if not str(exc).startswith("Eligibility or publication changed"):
                raise
            return {"measurements": [], "complete": False, "error": {"type": "EligibilityChanged"}}
    try:
        path = _download(row)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") not in {"404", "NoSuchKey", "NotFound"}:
            raise
        return {"measurements": [], "complete": False, "error": {"type": "MissingSource"}}
    return _survey_book(path, output, digest)


def _survey(conn, args):
    cv2.setNumThreads(1)
    with ledger.transaction(conn):
        books = ledger.untouched(conn, args.scope)
    root = _survey_dir(args.scope)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    summary = root / "summary.json"
    records = json.loads(summary.read_text(encoding="utf-8"))["books"] if summary.is_file() else {}
    measured = []
    for book in books:
        digest = book["md5"]
        output = root / (digest + ".json")
        if digest in records and (output.is_file() or records[digest]["error"]):
            continue
        data = (
            json.loads(output.read_text(encoding="utf-8"))
            if output.is_file()
            else _measure_source(conn, book, output)
        )
        pages = data["measurements"]
        counts = Counter(key for page in pages for key in page["findings"])
        records[digest] = {
            "publication_id": book["publication_id"],
            "pages": len(pages),
            "complete": data["complete"],
            "error": data.get("error"),
            "counts": dict(counts),
        }
        measured.append({"source": digest, **records[digest]})
        _write(
            summary,
            {
                "scope": args.scope,
                "version": engine.ANALYSIS_VERSION,
                "updated_at": datetime.now(UTC),
                "completed": sum(v["complete"] for v in records.values()),
                "pages": sum(v["pages"] for v in records.values()),
                "errors": sum(bool(v["error"]) for v in records.values()),
                "books": records,
            },
        )
        break
    return {"scope": str(args.scope), "survey": measured, "directory": str(root)}


def _advance(conn, pages):
    records = []
    for _ in range(pages):
        with ledger.transaction(conn):
            book = ledger.current(conn)
        if not book:
            return {"closed": True, "processed": records}
        if not book["unattended"] and pages != 1:
            raise ValueError("Supervised mode advances one page at a time")
        try:
            if book["draft"]:
                with ledger.transaction(conn):
                    for snap in book["draft"]["sources"]:
                        if ledger.identity(ledger.source(conn, snap["md5"])) != snap:
                            raise RuntimeError("Draft source changed. Retry this unfinished page explicitly.")
                result = _preview(book["draft"], book["scope_id"])
            else:
                result = _inspect(conn, book)
        except (ValueError, RuntimeError, OSError, IndexError, cv2.error, pymupdf.FileDataError) as exc:
            reason = redact(f"{type(exc).__name__} during source inspection or assembly: {exc}")[:500]
            with ledger.transaction(conn, write=True):
                ledger.block(conn, book, reason)
            return {"blocked": book["md5"], "reason": reason, "processed": records}
        if not book["unattended"] or "finished" in result:
            return {**result, "processed": records}
        draft = result["draft"]
        book["draft"] = draft
        outcome = "corrected" if draft.get("sha256") and not draft["warnings"] else "preserved"
        records.append(_decide(conn, book, outcome, "Unattended measurement only"))
    return {"processed": records}


def execute_review(args, conn, settings):
    if args.action == "split-issues":
        from app.modules.library.issue_split import prepare

        with ledger.transaction(conn):
            row = ledger.source(conn, args.source)
        return prepare(conn, row, _download(row), args.start)
    if args.action == "survey":
        return _survey(conn, args)
    if args.action == "status":
        with ledger.transaction(conn):
            return ledger.status(conn, args.md5)
    if args.action == "reference":
        return _replay(args.case)
    if args.action == "start":
        if args.unattended and "automatic" not in engine.MATURITY.values():
            raise ValueError("No method promoted yet. Use a supervised pass.")
        if settings.database_pool_size < 2:
            raise ValueError("Inventory snapshot needs database_pool_size >= 2")
        with ledger.transaction(conn):
            if ledger.current(conn):
                raise ValueError("Use scan next for the existing pass")
        targets = _snapshot(args, settings)
        with ledger.transaction(conn, write=True):
            return ledger.freeze(conn, targets, args.unattended)
    if args.action in ("retry", "reaudit"):
        with ledger.transaction(conn, write=True):
            return ledger.reopen(conn, args)
    if args.action == "next":
        return _advance(conn, args.pages)
    with ledger.transaction(conn):
        book = ledger.current(conn)
    if not book or book["unattended"] or (book["draft"] or {}).get("id") != str(args.draft):
        raise ValueError("Expected current supervised draft. Use scan next.")
    if args.action == "propose":
        return _inspect(conn, book, args)
    decision = _decide(conn, book, args.outcome, args.note, args.reference)
    if args.next:
        return {"decision": decision, **_advance(conn, 1)}
    return decision


def reconstruct(args, inputs):
    """Bind the plan to the exact reader, source revisions and approved page instructions."""
    from .scan_restore.reconstruction import reconstruct as build

    if args.donor == args.source or bool(args.target) != bool(args.report):
        raise ValueError("Use a distinct donor and provide target and report together")
    if args.apply:
        if not args.report:
            raise ValueError("Inspect the plan first, then supply its report UUID and target MD5")
        nonblank(args.review, "library and accessibility review")
    evidence = nonblank(args.printing_evidence, "matching printing or repeated folios")
    key = args.report or uuid4()
    directory = _folder(key)
    report = directory / "report.json"
    files = [_download(row) for row in inputs]
    work = workspace_dir("library", "scan-restoration")
    with TemporaryDirectory(dir=work) as temp:
        reader = directory / "reader.pdf"
        candidate = reader if not args.report else Path(temp) / "reader.pdf"
        if not args.report:
            directory.mkdir(parents=True, mode=0o700)
        mapping = build(
            files[0],
            candidate,
            donor=files[1] if args.donor else None,
            pages=args.page,
            patch=args.patch,
            repeat=args.repeat,
            append=args.append,
            omit_shared_tail=args.omit_shared_tail,
        )
        digest = engine.checksum(candidate, "md5")
        data = dict(
            id=str(key),
            source=args.source,
            md5=digest,
            sha256=engine.checksum(candidate),
            sources=[ledger.identity(row) for row in inputs],
            flagged=[],
            kind="directed-reconstruction",
            evidence=evidence,
            donor=args.donor,
            pages=args.page,
            patch=args.patch,
            repeat=args.repeat,
            mapping={str(n): outputs for n, outputs in mapping.items()},
            source_pages=len(mapping),
            output_pages=sum(map(len, mapping.values())),
        )
        if args.omit_shared_tail is not None:
            data["omit_shared_tail"] = args.omit_shared_tail
        if args.append:
            with pymupdf.open(files[1]) as continuation:
                data["append"] = True
                data["donor_mapping"] = {
                    str(n): [len(mapping) + n] for n in range(1, len(continuation) + 1)
                }
                data["output_pages"] += len(continuation)
        if args.donor_scope is not None:
            data["donor_scope"] = str(args.donor_scope)
        if args.report:
            if (
                args.target != digest
                or engine.checksum(reader) != data["sha256"]
                or json.loads(report.read_text(encoding="utf-8")) != data
            ):
                raise ValueError("Reconstruction or sources changed. Inspect a fresh plan.")
        else:
            _write(report, data)
            args.target = digest
        return dict(report_id=key, result_sha256=data["sha256"], report_sha256=engine.checksum(report))
