"""Shared database guards for reversible, reviewed PDF changes."""

from sqlalchemy import text

from app.catalog.contracts import CatalogConflict
from app.catalog.document_locks import lock_document_rows
from app.document_cleanup_contracts import ARCHIVE_CLEANUP


def latest(conn, digest):
    row = (
        conn.execute(
            text("""SELECT * FROM scan_changes
        WHERE source_md5=:m OR target_md5=:m ORDER BY id DESC LIMIT 1"""),
            {"m": digest},
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row else None


def protect(conn, digests):
    if conn.execute(
        text("""SELECT 1 FROM catalog_protections WHERE
            (record_kind='document' AND record_key=ANY(:files)) OR
            (record_kind='location' AND record_key IN
                (SELECT location_id::text FROM catalog_locations WHERE md5=ANY(:files))) LIMIT 1"""),
        {"files": list(digests)},
    ).first():
        raise CatalogConflict("Resolve protected document or location fields before switching")


def lock_pair(conn, source, target, publication):
    for digest in sorted((source, target)):
        lock_document_rows(conn, digest)
    conn.execute(
        text("SELECT publication_id FROM catalog_publications WHERE publication_id=:p FOR UPDATE"),
        {"p": publication},
    ).one()
    protect(conn, (source, target))


def guard_cleanup(conn, item, *, claimed=False):
    """Neither ordinary deletion nor a stale retirement can consume a version."""
    change = latest(conn, item["md5"])
    evidence = item.get("evidence_json", item.get("evidence", {}))
    key = evidence.get("scan_change_id")
    if change is None and key is None:
        return
    if (
        not change
        or item["scope"] != "document"
        or item["action"] != "delete"
        or item["reason"] != ARCHIVE_CLEANUP
        or evidence.get("archive_reason") != "reconstructed"
        or not evidence.get("export_sha256")
        or key != change["id"]
        or change["source_md5"] != item["md5"]
        or change["target_md5"] != evidence.get("retained_md5")
        or change["archive_key"] != evidence.get("archive_key")
        or change["archive_bucket"] != evidence.get("archive_bucket")
        or change["phase"] != ("queued" if claimed else "switched")
        or claimed
        and change["cleanup_id"] != item["cleanup_id"]
    ):
        raise CatalogConflict("Scan history requires a matching, approved scan retirement")
    protect(conn, (change["source_md5"], change["target_md5"]))


def complete_archive(conn, item, catalog):
    """Remove obsolete delivery facts only. Finish the queue and version atomically."""
    digest = item["md5"]
    evidence = item["evidence_json"]
    lock_document_rows(conn, digest)
    guard_cleanup(conn, item, claimed=True)
    actual = catalog._snapshot(conn, digest)
    if not actual or any(actual[k] != v for k, v in evidence["execution_document"].items()):
        raise CatalogConflict("Original changed during storage cleanup")
    if not conn.execute(
        text("""SELECT 1 FROM catalog_documents
            WHERE md5=:m AND inclusion='excluded' AND NOT selected"""),
        {"m": digest},
    ).first():
        raise CatalogConflict("Original must remain inactive")
    current = list(
        conn.execute(
            text("""SELECT request_id FROM catalog_preview_requests
        WHERE md5=:m ORDER BY request_id FOR UPDATE"""),
            {"m": digest},
        ).scalars()
    )
    if current != evidence["preview_requests"]:
        raise CatalogConflict("Preview requests changed during retirement")
    conn.execute(text("DELETE FROM catalog_preview_requests WHERE md5=:m"), {"m": digest})
    conn.execute(text("DELETE FROM catalog_locations WHERE md5=:m"), {"m": digest})
    conn.execute(
        text("""UPDATE scan_changes SET phase='archived',updated_at=now()
        WHERE cleanup_id=:id AND phase='queued' RETURNING id"""),
        {"id": item["cleanup_id"]},
    ).one()
    conn.execute(
        text("""UPDATE document_cleanup_queue SET status='completed',phase='completed',
        completed_at=now(),updated_at=now() WHERE cleanup_id=:id AND status='running'
        RETURNING cleanup_id"""),
        {"id": item["cleanup_id"]},
    ).one()
