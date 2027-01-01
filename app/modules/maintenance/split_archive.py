"""Preserve a reviewed compilation without scheduling destructive duplicate cleanup."""

import json
from contextlib import ExitStack, closing
from hashlib import sha256

from sqlalchemy import text

from app.artifacts import durable_path
from app.catalog.contracts import CatalogConflict, document_md5, integer
from app.catalog.document_locks import lock_document_rows
from app.catalog.preview_policy import THREE_SIZE_PREVIEW_SQL
from app.catalog.scan_changes import protect
from app.catalog.scan_review import SCAN_LOCK, transaction
from app.document_operation_lock import check_document_operation, document_operation
from app.document_storage import download_cached_primary_document, load_document_storage_settings
from app.modules.maintenance.document_archive import (
    REVIEW_FIELDS, catalog_file, preserve_copy, primary, private_archive, verify_bytes,
)
from app.modules.maintenance.monocorpus_sync_repository import MonocorpusSyncRepository
from app.runtime_config import load_runtime_config
from app.s3_transfer import create_s3_client
from app.settings import load_settings
from app.task_runtime.session import SessionLock


def _digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _load(args):
    folder = durable_path("library", "issue-splits", str(args.report))
    report = json.loads((folder / "report.json").read_text())
    if report["report"] != str(args.report) or report["source"]["md5"] != args.source:
        raise ValueError("Wrong source or split report")
    for field in ("publication_id", "revision", "pub_revision", "size", "storage_revision"):
        integer(report["source"][field], field)
    files = [args.source] + [document_md5(z["md5"]) for z in report["issues"]]
    if len(files) < 3 or len(set(files)) != len(files):
        raise ValueError("Expected distinct source and issue files")
    return folder, report, files


def _members(conn, files, lock):
    rows = conn.execute(text(f"""
        SELECT d.md5,d.publication_id,d.selected,d.inclusion,p.work_type,p.page_count,
               l.evidence_batch::text AS review,c.collection_id,c.revision AS collection_revision,
               m.role,m.position,m.position_status,m.issue_date,m.cumulative_number,
               (SELECT r.request_id FROM catalog_preview_requests r
                WHERE r.md5=d.md5 AND r.status='ready' AND NOT r.private
                  AND r.source_page_count=p.page_count AND {THREE_SIZE_PREVIEW_SQL}
                  AND EXISTS (SELECT FROM catalog_preview_pages v
                              WHERE v.request_id=r.request_id AND v.role='first')
                ORDER BY r.request_id DESC LIMIT 1) AS preview
        FROM catalog_documents d JOIN catalog_publications p USING(publication_id)
        JOIN catalog_collection_members m USING(publication_id)
        JOIN catalog_collections c USING(collection_id)
        JOIN catalog_library_reviews l ON l.md5=d.md5
        JOIN catalog_collection_reviews cr ON cr.md5=d.md5
        WHERE d.md5=ANY(:files) AND c.include_in_library AND c.kind='periodical'
          AND l.outcome='confirmed' AND cr.outcome='member'
          AND NOT EXISTS (SELECT FROM catalog_protections WHERE record_kind='publication'
                          AND record_key=p.publication_id::text)
          AND NOT EXISTS (SELECT FROM scan_changes WHERE source_md5=d.md5 OR target_md5=d.md5)
          AND NOT EXISTS (SELECT FROM scan_books WHERE md5=d.md5 OR result_md5=d.md5)
        ORDER BY d.publication_id
        {"FOR UPDATE OF p,m,c,l,cr" if lock else ""}
    """), {"files": files}).mappings().all()
    if (len(rows) != len(files) or {r["md5"] for r in rows} != set(files)
            or len({r["publication_id"] for r in rows}) != len(files)
            or len({r["collection_id"] for r in rows}) != 1):
        raise CatalogConflict("Check distinct publications, common periodical, reviews, scans and protections")
    return {r["md5"]: dict(r) for r in rows}


def _snapshot(conn, report, files, *, lock=False):
    if lock:
        conn.exec_driver_sql("SET LOCAL lock_timeout='5s'")
        if not conn.scalar(text(f"SELECT pg_try_advisory_xact_lock({SCAN_LOCK})")):
            raise CatalogConflict("A scan operation is running")
        for digest in sorted(files):
            lock_document_rows(conn, digest)
    protect(conn, files)
    members = _members(conn, files, lock)
    source = report["source"]
    old = members[files[0]]
    done = old["inclusion"] == "excluded" and old["selected"]
    rows = [catalog_file(conn, d, retained=(d != files[0] or not done)) for d in files]
    for row in rows:
        if not row["reviewed"] or row["mime_type"] != "application/pdf":
            raise CatalogConflict("Check reviews, PDF type and pending proposals")
        members[row["md5"]].update({k: row[k] for k in REVIEW_FIELDS})
    if (old["role"] != "bound_volume" or old["publication_id"] != source["publication_id"]
            or old["document_revision"] != source["revision"] + int(done)
            or old["publication_revision"] != source["pub_revision"] or old["review"] != source["review"]
            or old["primary_storage_revision"] != source["storage_revision"]
            or rows[0]["primary_storage_size"] != source["size"]):
        raise CatalogConflict("Original changed since the split")
    for part, row in zip(report["issues"], rows[1:], strict=True):
        item = members[row["md5"]]
        if (item["role"] != "issue" or item["work_type"] != "PublicationIssue"
                or not item["preview"] or not row["previews_ready"]
                or item["page_count"] != part["last"] - part["first"] + 1
                or row["primary_storage_size"] != part["size"]):
            raise CatalogConflict("Check issue membership, length and public previews")
    return done, members, rows


def _switch(repo, report, files, snapshot):
    with repo.engine.connect() as conn, transaction(conn, write=True):
        if _snapshot(conn, report, files, lock=True) != snapshot:
            raise CatalogConflict("Catalog changed during verification. Review a new plan.")
        conn.execute(text("""
            UPDATE catalog_documents SET inclusion='excluded',
                revision=revision+1,updated_at=clock_timestamp()
            WHERE md5=:source AND revision=:revision AND inclusion='included' AND selected
            RETURNING md5
        """), {"source": files[0], "revision": report["source"]["revision"]}).one()


def archive_split(args, verify_split):
    folder, report, files = _load(args)
    settings = load_settings()
    storage = load_document_storage_settings(load_runtime_config())
    with ExitStack() as stack:
        repo = MonocorpusSyncRepository(settings.database_url, schema=settings.database_schema)
        stack.callback(repo.dispose)
        repo.catalog.preflight()
        if args.apply:
            session = SessionLock(settings.local_state_path)
            session.acquire()
            stack.callback(session.close)
            check_sync = stack.enter_context(repo.sync_lock())
            operation = stack.enter_context(document_operation(repo.engine, args.source))
        with repo.engine.connect() as conn, transaction(conn):
            snapshot = _snapshot(conn, report, files)
        done, members, rows = snapshot
        s3 = stack.enter_context(closing(create_s3_client(storage.primary, profile="sync")))
        bucket = private_archive(storage, s3)
        approval = _digest([report, members, bucket, "exclude-preserving-selection"])
        if args.apply and not done and args.approval != approval:
            raise ValueError("Run without --apply and review the current approval digest")
        for row in rows:
            key = primary(storage, s3, row)
            verify_bytes(s3, storage.public_bucket, key, row["md5"], row["primary_storage_size"])
        original = download_cached_primary_document(
            settings=storage, s3=s3, document_url=rows[0]["document_url"],
            expected_md5=args.source, expected_size=report["source"]["size"], extension=".pdf",
        )
        verify_split(original, folder, report)
        filename = args.source + ".pdf"
        metadata = {"archive-reason": "issue-split", "original-md5": args.source,
                    "split-report": str(args.report), "report-sha256": _digest(report)}
        if args.apply:
            check_sync()
            check_document_operation(operation)
        _, exists = preserve_copy(
            s3, storage, bucket, rows[0], filename, f"issue-splits/{args.report}/{filename}",
            metadata, apply=args.apply and not done,
        )
        if done and not exists:
            raise CatalogConflict("Excluded original has no matching private archive")
        if args.apply and not done:
            check_sync()
            check_document_operation(operation)
            _switch(repo, report, files, snapshot)
        return dict(status="archived" if done or args.apply else "plan", source=args.source,
                    private_copy_verified=exists or args.apply, approval=approval,
                    issues=[members[d] for d in files[1:]], public_cleanup_queued=False)
