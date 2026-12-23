"""Plan or stage one reviewed replacement and queue its originals for Sync."""

import json
from contextlib import ExitStack, closing
from pathlib import PurePosixPath

from sqlalchemy import text
from yadisk.exceptions import PathExistsError
from yadisk_client import YaDisk

from app.catalog.contracts import CatalogConflict
from app.catalog.document_locks import lock_document_rows
from app.document_cleanup_contracts import ARCHIVE_CLEANUP
from app.document_cleanup_paths import source_path
from app.document_operation_lock import check_document_operation, document_operation
from app.document_resources import resource_meta, resource_value
from app.document_storage import download_cached_primary_document, load_document_storage_settings
from app.modules.maintenance.document_archive import (
    catalog_file, check_yandex, preserve_original, primary, private_archive, verify_bytes, verify_review,
)
from app.modules.maintenance.monocorpus_sync_repository import MonocorpusSyncRepository
from app.runtime_config import load_runtime_config
from app.s3_transfer import create_s3_client
from app.settings import load_settings
from app.task_runtime.session import SessionLock


def _source_path(storage, path):
    path = source_path(path)
    if not path.startswith(source_path(storage.source_path) + "/") or any(
        path.startswith(source_path(folder) + "/") for folder in (storage.restricted_path, storage.filtered_out_path)
    ):
        raise CatalogConflict("Source must be inside the unrestricted Yandex document tree")
    return path


def _keeper_source(storage, s3, yadisk, row, reason, *, apply):
    key = primary(storage, s3, row)
    if reason == "reconstructed":
        if row["mime_type"] != "application/pdf" or not row["previews_ready"]:
            raise CatalogConflict("Reconstruction requires a registered PDF with ready previews")
        path = _source_path(storage, f"{source_path(storage.source_path)}/reconstructed/{row['md5']}.pdf")
        if row["ya_path"] and source_path(row["ya_path"]) != path:
            raise CatalogConflict("Retained PDF already has a different Yandex source")
    else:
        path = _source_path(storage, row["ya_path"])
    if apply:
        verify_bytes(s3, storage.public_bucket, key, row["md5"], row["primary_storage_size"])
    missing = resource_meta(yadisk, path) is None
    if missing:
        if row["ya_path"] or reason != "reconstructed":
            raise CatalogConflict("Expected retained Yandex source is missing")
        if not apply:
            return None, "upload"
        local = download_cached_primary_document(
            settings=storage, s3=s3, document_url=row["document_url"], expected_md5=row["md5"],
            expected_size=row["primary_storage_size"], extension=".pdf")
        try:
            yadisk.mkdir(str(PurePosixPath(path).parent))
        except PathExistsError:
            pass
        yadisk.upload(str(local), path, overwrite=False)
    meta = check_yandex(yadisk, path, row)
    if row["ya_path"]:
        return None, "verified"
    return dict(md5=row["md5"], ya_path=path, mime_type=row["mime_type"], full=True,
                sharing_restricted=False, source_size=row["primary_storage_size"],
                ya_resource_id=resource_value(meta, "resource_id"),
                ya_public_url=resource_value(meta, "public_url"),
                ya_public_key=resource_value(meta, "public_key")), "uploaded" if missing else "attach"


def _plan(row, keep, reason, bucket, key):
    evidence = {k: row[k] for k in ("publication_id", "publication_revision", "document_revision",
                                    "source_revision", "primary_storage_revision", "preview_requests")}
    evidence.update(archive_reason=reason, archive_bucket=bucket, archive_key=key,
                    original_key=key.split("/")[-1], retained_md5=keep["md5"],
                    retained_publication_id=keep["publication_id"])
    return dict(md5=row["md5"], scope="document", action="delete", reason=ARCHIVE_CLEANUP,
                source_path=source_path(row["ya_path"]) if row["ya_path"] else "",
                source_resource_id=row["ya_resource_id"],
                target_path=None, evidence=evidence)


def _carry_fields(keeper, originals, reason):
    """Only inherit missing file facts from the same publication and format."""
    if reason != "reconstructed":
        return {}
    donors = [r for r in originals.values() if r["publication_id"] == keeper["publication_id"]
              and r["mime_type"] == keeper["mime_type"]]
    fields = {}
    for field in ("upstream", "access_modes", "sufficient_modes"):
        candidates = [r["md5"] for r in donors if r[field]]
        if keeper[field] or not candidates:
            continue
        if len(candidates) != 1:
            raise CatalogConflict(f"Resolve competing {field} metadata before archiving")
        fields[field] = candidates[0]
    return fields


def _carry_metadata(conn, keep, fields):
    # Copy complete ordered groups, including empty sufficient-mode groups.
    if not fields:
        return
    if conn.execute(text("""SELECT 1 FROM catalog_protections WHERE record_kind='document'
            AND record_key=:keep AND field=ANY(:fields)"""), {"keep": keep, "fields": list(fields)}).first():
        raise CatalogConflict("Resolve protected metadata on the retained file before archiving")
    relations = {
        "upstream": [("library_upstream_metadata", "payload_json")],
        "access_modes": [("catalog_document_access_modes", "position, mode")],
        "sufficient_modes": [("catalog_sufficient_modes", "position"),
                             ("catalog_sufficient_mode_items", "group_position, position, mode")],
    }
    for field, donor in fields.items():
        for table, columns in relations[field]:
            conn.execute(text(f"""INSERT INTO {table}(md5, {columns})
                SELECT :keep, {columns} FROM {table} WHERE md5=:donor"""), {"keep": keep, "donor": donor})
    conn.execute(text("""UPDATE catalog_documents SET revision=revision+1, updated_at=clock_timestamp()
        WHERE md5=:keep"""), {"keep": keep})


def _queue(repository, keeper, originals, source, plans, fields):
    cleanup_ids = []
    with repository.write_transaction() as conn:
        for digest in sorted([keeper["md5"], *originals]):
            lock_document_rows(conn, digest)
        ids = sorted({row["publication_id"] for row in [keeper, *originals.values()]})
        conn.execute(text("""SELECT publication_id FROM catalog_publications
            WHERE publication_id=ANY(:ids) ORDER BY publication_id FOR UPDATE"""), {"ids": ids}).all()
        for row in [keeper, *originals.values()]:
            if catalog_file(conn, row["md5"], retained=row["md5"] == keeper["md5"]) != row:
                raise CatalogConflict("Catalog changed during archive preparation")
        if source:
            result = repository.catalog.sync_documents(conn, [{"payload": source, "expected": keeper}])
            if result["conflicts"] or keeper["md5"] not in result["results"]:
                raise CatalogConflict("Could not register retained Yandex source")
        _carry_metadata(conn, keeper["md5"], fields)
        attached = catalog_file(conn, keeper["md5"], retained=True)
        if not attached["ya_resource_id"] or not all(attached[k] for k in fields):
            raise CatalogConflict("Retained source or metadata is incomplete")
        for plan in plans:
            plan["evidence"]["retained_resource_id"] = attached["ya_resource_id"]
            cleanup_id, created = repository.enqueue_cleanup(plan, conn=conn)
            if not created:
                raise CatalogConflict("Original acquired another cleanup plan")
            cleanup_ids.append(cleanup_id)
    return cleanup_ids


def prepare_archive(args, repository, storage, s3, yadisk, operation, *, reviewed_pair=None):
    bucket = private_archive(storage, s3)
    with repository.engine.connect() as conn:
        keeper = catalog_file(conn, args.keep, retained=True)
        originals = {m: catalog_file(conn, m, retained=False) for m in args.retire}
    if reviewed_pair is not None:
        verify_review(keeper, reviewed_pair["keep"])
        original, = originals.values()
        verify_review(original, reviewed_pair["retire"])
        if original["mime_type"] != keeper["mime_type"] or args.reason != "duplicates":
            raise CatalogConflict("Batch retirement requires a same-format duplicate")
    fields = _carry_fields(keeper, originals, args.reason)
    for row in originals.values():
        # A missing path and resource ID together indicate an S3-only original.
        path = ""
        if row["ya_path"] is not None or row["ya_resource_id"] is not None:
            if not row["ya_path"] or not row["ya_resource_id"]:
                raise CatalogConflict("Original has incomplete Yandex source identity")
            path = _source_path(storage, row["ya_path"])
            check_yandex(yadisk, path, row)
        if repository.is_cleanup_suppressed(dict(scope="document", reason=ARCHIVE_CLEANUP,
                                                 md5=row["md5"], source_path=path)):
            raise CatalogConflict("A canceled cleanup plan suppresses this retirement")
    if operation is not None:
        check_document_operation(operation)
    source, action = _keeper_source(storage, s3, yadisk, keeper, args.reason, apply=args.apply)
    plans, files = [], []
    for row in originals.values():
        if operation is not None:
            check_document_operation(operation)
        key, exists = preserve_original(s3, storage, bucket, row, args.reason, args.keep, apply=args.apply)
        plans.append(_plan(row, keeper, args.reason, bucket, key))
        if reviewed_pair is not None:
            plans[-1]["evidence"]["reviewed_keep"] = reviewed_pair["keep"]
        files.append(dict(publication=row["publication_id"], archive_key=key,
                          size=row["primary_storage_size"], existing_archive=exists))
    result = dict(keep=args.keep, publication=keeper["publication_id"], yandex=action,
                  archive_bucket=bucket, originals=files, inherit=fields, applied=args.apply)
    if args.apply:
        check_document_operation(operation)
        result["cleanup_ids"] = _queue(repository, keeper, originals, source, plans, fields)
    return result


def execute_archive(args):
    if args.keep in args.retire or len(set(args.retire)) != len(args.retire):
        raise ValueError("Provide distinct retained and retired MD5s")
    settings = load_settings()
    storage = load_document_storage_settings(load_runtime_config())
    with ExitStack() as stack:
        if args.apply:
            session = SessionLock(settings.local_state_path)
            session.acquire()
            stack.callback(session.close)
        repository = MonocorpusSyncRepository(settings.database_url, schema=settings.database_schema)
        stack.callback(repository.dispose)
        operation = None
        if args.apply:
            repository.catalog.preflight()
            stack.enter_context(repository.sync_lock())
            operation = stack.enter_context(document_operation(repository.engine, args.keep))
        s3 = stack.enter_context(closing(create_s3_client(storage.primary, profile="sync")))
        result = prepare_archive(args, repository, storage, s3, YaDisk(storage.yadisk_token), operation)
    print(json.dumps(result, indent=2))
