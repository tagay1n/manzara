"""Private, content-addressed preservation before retiring a reviewed catalog file."""

from contextlib import closing
from hashlib import md5

from botocore.exceptions import ClientError
from sqlalchemy import text

from app.catalog.cleanup_eligibility import ACTIVE_CLEANUP_STATUSES_SQL
from app.catalog.contracts import CatalogConflict, document_md5
from app.document_cleanup_contracts import ARCHIVE_CLEANUP, ARCHIVE_REASONS, CLEANUP_PHASE_DATABASE
from app.document_cleanup_paths import source_path
from app.document_resources import resource_meta, resource_value, verify_resource
from app.document_storage import document_object_key, verify_primary_document_object
from app.runtime_config import config_integer, config_text

REVIEW_FIELDS = ("md5", "publication_id", "publication_revision", "document_revision",
                 "source_revision", "primary_storage_revision")


def verify_review(row, expected):
    if any(row[key] != expected[key] for key in REVIEW_FIELDS):
        raise CatalogConflict(f"Reviewed file {row['md5']} changed. Recheck the duplicate pair.")
    if not row["reviewed"]:
        raise CatalogConflict(f"Check completeness, library review and pending proposals for {row['md5']}")


def verify_batch_plan(item, pair):
    evidence = item["evidence_json"]
    original = {key: evidence.get(key) for key in REVIEW_FIELDS}
    original["md5"] = item["md5"]
    if ((item["scope"], item["action"], item["reason"]) != ("document", "delete", ARCHIVE_CLEANUP)
            or evidence.get("archive_reason") != "duplicates"
            or evidence.get("retained_md5") != pair["keep"]["md5"]
            or evidence.get("reviewed_keep") != pair["keep"] or original != pair["retire"]):
        raise CatalogConflict(f"Cleanup {item['cleanup_id']} differs from the reviewed duplicate pair")


def private_archive(storage, s3):
    bucket = config_text("documents", "primary_storage", "bucket", "archive")
    if bucket in {storage.public_bucket, storage.private_bucket, storage.content_bucket,
                  storage.content_images_bucket, storage.preview_bucket}:
        raise ValueError("Configure a dedicated document archive bucket")
    acl = s3.get_bucket_acl(Bucket=bucket)
    owner = acl.get("Owner", {}).get("ID")
    grants = acl.get("Grants", [])
    if not owner or not grants or any(g["Grantee"].get("ID") != owner for g in grants):
        raise ValueError("Document archive must be private to the bucket owner")
    return bucket


def archive_key(reason, keep, original, filename):
    if reason not in ARCHIVE_REASONS or document_md5(keep) == document_md5(original):
        raise ValueError("Invalid archive reason or identical file identities")
    if filename != document_object_key(original, filename, None):
        raise ValueError("Expected a flat content-addressed original key")
    return f"{reason}/{keep}/{filename}"


def catalog_file(conn, digest, *, retained, cleanup_id=None, staged=False):
    """Require independent history, an eligible keeper and explicit prior exclusion."""
    row = conn.execute(text(f"""
        SELECT d.md5, d.publication_id, d.revision AS document_revision,
               p.revision AS publication_revision, d.mime_type, d.inclusion,
               d.complete AND d.selected<>:staged AND p.metadata_present AS usable,
               d.complete AND p.metadata_present AND d.evaluation_method ~ '[^[:space:]]'
                 AND EXISTS (SELECT FROM catalog_library_reviews r WHERE r.md5=d.md5)
                 AND NOT EXISTS (SELECT FROM catalog_proposals t WHERE t.publication_id=p.publication_id
                                 AND t.status IN ('pending','deferred')) AS reviewed,
               y.source_path AS ya_path, y.resource_id AS ya_resource_id,
               y.revision AS source_revision, s.locator AS document_url,
               s.size AS primary_storage_size, s.revision AS primary_storage_revision,
               EXISTS (SELECT FROM library_upstream_metadata u WHERE u.md5=d.md5) AS upstream,
               EXISTS (SELECT FROM catalog_document_access_modes a WHERE a.md5=d.md5) AS access_modes,
               EXISTS (SELECT FROM catalog_sufficient_modes a WHERE a.md5=d.md5) AS sufficient_modes,
               ARRAY(SELECT request_id FROM catalog_preview_requests r
                     WHERE r.md5=d.md5 ORDER BY request_id) AS preview_requests,
               EXISTS (SELECT FROM catalog_selected_previews v WHERE v.md5=d.md5
                       AND v.status='ready' AND NOT v.private) AS previews_ready
        FROM catalog_documents d JOIN catalog_publications p USING(publication_id)
        JOIN catalog_locations s ON s.md5=d.md5 AND s.provider='s3' AND s.purpose='primary'
        LEFT JOIN catalog_locations y ON y.md5=d.md5 AND y.provider='yandex' AND y.purpose='source'
        WHERE d.md5=:md5 AND NOT d.restricted AND p.merged_into_id IS NULL
          AND s.verified_at IS NOT NULL AND s.size>0 AND s.etag<>''
          AND NOT EXISTS (SELECT FROM catalog_publications child
                          WHERE child.merged_into_id=p.publication_id AND NOT :retained)
          AND EXISTS (SELECT FROM downloaded_documents WHERE md5=decode(d.md5,'hex'))
          AND NOT EXISTS (SELECT FROM document_cleanup_queue q
              WHERE q.status IN ({ACTIVE_CLEANUP_STATUSES_SQL})
              AND q.cleanup_id IS DISTINCT FROM :cleanup_id
              AND (q.md5=d.md5 OR q.source_path=y.source_path))
    """), {"md5": document_md5(digest), "cleanup_id": cleanup_id, "retained": retained,
           "staged": staged}).mappings().one_or_none()
    if not row or row["inclusion"] != ("included" if retained else "excluded"):
        raise CatalogConflict(f"Check file, inclusion, storage, MD5 registry and cleanup plans for {digest}")
    if retained and not row["usable"]:
        raise CatalogConflict("Retained document must be complete, selected and cataloged")
    return dict(row)


def primary(storage, s3, row):
    bucket, key = verify_primary_document_object(
        settings=storage, s3=s3, document_url=row["document_url"], expected_size=row["primary_storage_size"])
    if bucket != storage.public_bucket or key != document_object_key(row["md5"], key, row["mime_type"]):
        raise CatalogConflict("Expected a public, flat MD5 primary object")
    return key


def verify_bytes(s3, bucket, key, digest, size, metadata=None):
    response = s3.get_object(Bucket=bucket, Key=key)
    with closing(response["Body"]) as body:
        if response["ContentLength"] != size or any(
                response["Metadata"].get(k) != v for k, v in (metadata or {}).items()):
            raise CatalogConflict("Unexpected object size or archive metadata")
        checksum = md5()
        for block in body.iter_chunks(chunk_size=config_integer("documents", "md5_chunk_bytes")):
            checksum.update(block)
    if checksum.hexdigest() != digest:
        raise CatalogConflict(f"Object failed byte verification for {digest}")


def archive_metadata(reason, keep, original):
    return {"archive-reason": reason, "retained-md5": keep, "original-md5": original}


def preserve_original(s3, storage, bucket, old, reason, keep, *, apply):
    filename = primary(storage, s3, old)
    key = archive_key(reason, keep, old["md5"], filename)
    metadata = archive_metadata(reason, keep, old["md5"])
    return preserve_copy(s3, storage, bucket, old, filename, key, metadata, apply=apply)


def preserve_copy(s3, storage, bucket, old, filename, key, metadata, *, apply):
    """Reuse only a byte- and metadata-verified private copy."""
    exists = True
    try:
        s3.head_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        if exc.response["Error"]["Code"] not in {"404", "NoSuchKey"}:
            raise
        exists = False
    if not exists and apply:
        source = s3.head_object(Bucket=storage.public_bucket, Key=filename)
        s3.copy_object(Bucket=bucket, Key=key, Metadata=metadata, MetadataDirective="REPLACE",
                       ContentType=old["mime_type"] or "application/octet-stream",
                       CopySource={"Bucket": storage.public_bucket, "Key": filename},
                       CopySourceIfMatch=source["ETag"])
    if exists or apply:
        verify_bytes(s3, bucket, key, old["md5"], old["primary_storage_size"], metadata)
    return key, exists


def check_yandex(yadisk, path, row):
    meta = resource_meta(yadisk, path)
    verify_resource(meta, md5=row["md5"], resource_id=row["ya_resource_id"])
    if not resource_value(meta, "resource_id") or resource_value(meta, "size") != row["primary_storage_size"]:
        raise CatalogConflict("Yandex resource identity or size mismatch")
    return meta


def verify_retirement(repository, item, storage, s3, yadisk):
    """Repeat the safety checks on every Sync attempt, including storage recovery."""
    evidence = item["evidence_json"]
    keep = evidence["retained_md5"]
    bucket = private_archive(storage, s3)
    key = archive_key(evidence["archive_reason"], keep, item["md5"], evidence["original_key"])
    if (item["scope"], item["action"], bucket, key) != (
            "document", "delete", evidence["archive_bucket"], evidence["archive_key"]):
        raise CatalogConflict("Archive plan or destination changed")
    with repository.engine.connect() as conn:
        retained = catalog_file(conn, keep, retained=True)
        if "reviewed_keep" in evidence:
            verify_review(retained, evidence["reviewed_keep"])
        if item["phase"] != CLEANUP_PHASE_DATABASE or repository.catalog._snapshot(conn, item["md5"]):
            old = catalog_file(conn, item["md5"], retained=False, cleanup_id=item["cleanup_id"])
            if "reviewed_keep" in evidence:
                verify_review(old, {**evidence, "md5": item["md5"]})
            if any(old[k] != evidence[k] for k in ("publication_revision", "primary_storage_revision", "preview_requests")):
                raise CatalogConflict("Retiring publication or storage changed since approval")
    if (retained["publication_id"] != evidence["retained_publication_id"]
            or retained["ya_resource_id"] != evidence["retained_resource_id"]
            or (evidence["archive_reason"] == "reconstructed" and not retained["previews_ready"])):
        raise CatalogConflict("Retained publication changed")
    check_yandex(yadisk, source_path(retained["ya_path"]), retained)
    retained_key = primary(storage, s3, retained)
    verify_bytes(s3, storage.public_bucket, retained_key, keep, retained["primary_storage_size"])
    verify_bytes(s3, bucket, key, item["md5"], evidence["execution_document"]["primary_storage_size"],
                 archive_metadata(evidence["archive_reason"], keep, item["md5"]))
