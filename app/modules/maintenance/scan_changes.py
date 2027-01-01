"""Stage, select, or queue exactly one owner-reviewed restoration. No background approval."""

import json
import re
from contextlib import ExitStack, closing
from hashlib import file_digest
from uuid import uuid4

from botocore.exceptions import ClientError
from sqlalchemy import text
from yadisk_client import YaDisk

from app.artifacts import durable_path
from app.catalog.contracts import CatalogConflict, nonblank
from app.catalog.scan_changes import latest, lock_pair, protect
from app.catalog.scan_review import identity, reconstruction_sources, source
from app.document_cleanup_contracts import ARCHIVE_CLEANUP
from app.document_cleanup_paths import source_path
from app.document_operation_lock import check_document_operation, document_operation
from app.document_storage import load_document_storage_settings, object_url
from app.modules.maintenance.archive_cli import (
    _carry_fields,
    _carry_metadata,
    _keeper_source,
    _plan,
    _source_path,
)
from app.modules.maintenance.document_archive import (
    REVIEW_FIELDS,
    archive_metadata,
    catalog_file,
    check_yandex,
    preserve_original,
    primary,
    private_archive,
    verify_bytes,
)
from app.modules.maintenance.monocorpus_sync_repository import MonocorpusSyncRepository
from app.runtime_config import load_runtime_config
from app.s3_transfer import create_s3_client, sequential_transfer_config
from app.settings import load_settings
from app.task_runtime.session import SessionLock


def _review(row):
    if not row["reviewed"] or row["mime_type"] != "application/pdf":
        raise CatalogConflict("Check PDF completeness, reviews, evaluation and outstanding proposals")
    return {k: row[k] for k in REVIEW_FIELDS}


def _active(conn, args, phase):
    change = latest(conn, args.source)
    if (
        not change
        or change["phase"] != phase
        or change["source_md5"] != args.source
        or change["target_md5"] != args.target
        or latest(conn, args.target) != change
    ):
        raise CatalogConflict(f"Expected the current {phase} change for this exact pair")
    protect(conn, (args.source, args.target))
    return change


def _facts(conn, args):
    protect(conn, (args.source, args.target))
    old = catalog_file(conn, args.source, retained=True)
    prior = latest(conn, args.source)
    if prior and (prior["phase"] != "archived" or prior["target_md5"] != args.source):
        raise CatalogConflict("A version change already owns this document. Check scan status.")
    if args.action == "restore":
        if (
            not prior
            or prior["source_md5"] != args.target
            or latest(conn, args.target) != prior
            or prior["publication_id"] != old["publication_id"]
        ):
            raise CatalogConflict("Restore only the immediately preceding archived PDF")
        original = conn.execute(
            text("""SELECT d.revision FROM catalog_documents d
            JOIN catalog_library_reviews r USING(md5)
            WHERE d.md5=:m AND d.publication_id=:p AND NOT d.selected AND d.inclusion='excluded'
              AND d.complete AND NOT d.restricted AND d.mime_type='application/pdf'
              AND d.evaluation_method ~ '[^[:space:]]'
              AND NOT EXISTS(SELECT FROM catalog_locations WHERE md5=d.md5)
              AND NOT EXISTS(SELECT FROM document_cleanup_queue WHERE md5=d.md5
                  AND status IN ('planned','running','failed'))"""),
            {"p": old["publication_id"], "m": args.target},
        ).scalar_one_or_none()
        if original is None:
            raise CatalogConflict("Original no longer safely restorable")
        return old, prior, {"source": _review(old), "target_revision": original}
    if conn.execute(text("SELECT 1 FROM catalog_documents WHERE md5=:m"), {"m": args.target}).first():
        raise CatalogConflict("Target already registered. Inspect its version history.")
    if args.action == "reconstruct":
        protect(conn, args.inputs)
        reconstruction_sources(conn, args.inputs, donor_scope=args.donor_scope)
        book = args.reconstruction
    else:
        book = _ready_book(conn, args, old)
    if not book or args.apply and args.report != book["report_id"]:
        raise CatalogConflict("Specify the current approved report and its exact result MD5")
    return _reported(conn, args, old, book)


def _ready_book(conn, args, old):
    return (
        conn.execute(
            text("""SELECT report_id,result_sha256,report_sha256 FROM scan_books
        WHERE md5=:m AND publication_id=:p AND state='ready' AND result_md5=:t"""),
            {"m": args.source, "t": args.target, "p": old["publication_id"]},
        )
        .mappings()
        .one_or_none()
    )


def _reported(conn, args, old, book):
    report = durable_path("library", "scan-restoration", book["report_id"], "report.json")
    with report.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != book["report_sha256"]:
            raise CatalogConflict("Stored report changed since assembly")
        stream.seek(0)
        data = json.load(stream)
    if (
        data["id"] != str(book["report_id"])
        or data["md5"] != args.target
        or data["source"] != args.source
        or data["sha256"] != book["result_sha256"]
    ):
        raise CatalogConflict("Report identity mismatch")
    for snap in data["sources"]:
        if snap != identity(source(conn, snap["md5"])):
            raise CatalogConflict("Source or donor changed after review")
    return (
        old,
        None,
        {
            "source": _review(old),
            "report": data["id"],
            "sha256": book["result_sha256"],
            "flagged": data["flagged"],
            "reason": args.review,
            **({"reconstruction_sha256": book["report_sha256"]} if args.action == "reconstruct" else {}),
        },
    )


def _publish(args, s3, storage, bucket, prior, reviewed, operation):
    key = args.target + ".pdf"
    if prior:
        if prior["archive_bucket"] != bucket:
            raise CatalogConflict("Archive bucket changed")
        size = prior["original_size"]
        verify_bytes(
            s3,
            bucket,
            prior["archive_key"],
            args.target,
            size,
            archive_metadata("reconstructed", args.source, args.target),
        )
    else:
        path = durable_path("library", "scan-restoration", reviewed["report"], "reader.pdf")
        size = path.stat().st_size
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != reviewed["sha256"]:
                raise CatalogConflict("Reader PDF differs from the accepted result")
        with path.open("rb") as stream:
            if file_digest(stream, "md5").hexdigest() != args.target:
                raise CatalogConflict("Reader PDF MD5 mismatch")
    try:
        s3.head_object(Bucket=storage.public_bucket, Key=key)
    except ClientError as exc:
        if exc.response["Error"]["Code"] not in {"404", "NoSuchKey"}:
            raise
        if not args.apply:
            return None
        check_document_operation(operation)
        if prior:
            s3.copy_object(
                Bucket=storage.public_bucket,
                Key=key,
                CopySource={"Bucket": bucket, "Key": prior["archive_key"]},
                MetadataDirective="REPLACE",
                Metadata={"source-md5": args.target},
                ContentType="application/pdf",
            )
        else:
            s3.upload_file(
                str(path),
                storage.public_bucket,
                key,
                Config=sequential_transfer_config(),
                ExtraArgs={"Metadata": {"source-md5": args.target}, "ContentType": "application/pdf"},
            )
    verify_bytes(s3, storage.public_bucket, key, args.target, size)
    head = s3.head_object(Bucket=storage.public_bucket, Key=key)
    return dict(
        locator=object_url(storage.primary.endpoint_url, storage.public_bucket, key),
        size=size,
        etag=nonblank(head["ETag"], "ETag").strip('"'),
    )


def _register(conn, args, old, target, reviewed, bucket, key):
    params = dict(
        m=args.target,
        p=old["publication_id"],
        old=args.source,
        bucket=bucket,
        key=key,
        size_old=old["primary_storage_size"],
        **target,
    )
    if args.action == "restore":
        conn.execute(
            text("""UPDATE catalog_documents SET inclusion='included',revision=revision+1,
            updated_at=now() WHERE md5=:m AND NOT selected RETURNING md5"""),
            params,
        ).one()
    else:
        conn.execute(
            text("""INSERT INTO catalog_documents
            (md5,publication_id,mime_type,complete,restricted,selected,inclusion,evaluation_method)
            VALUES (:m,:p,'application/pdf',true,false,false,'included','codex/scan-restoration')"""),
            params,
        )
        # Preserve only applicable same-publication PDF facts. Never overwrite upstream evidence.
        upstream = conn.execute(text("SELECT 1 FROM library_upstream_metadata WHERE md5=:m"), params).first()
        fields = _carry_fields(
            dict(
                md5=args.target,
                publication_id=old["publication_id"],
                mime_type="application/pdf",
                upstream=bool(upstream),
                access_modes=False,
                sufficient_modes=False,
            ),
            {args.source: old},
            "reconstructed",
        )
        _carry_metadata(conn, args.target, fields)
        batch = uuid4()
        evidence = durable_path("library", "applicability-review", "batches", batch, "evidence.jsonl")
        evidence.parent.mkdir(parents=True, mode=0o700)
        with evidence.open("x", encoding="utf-8") as file:
            file.write(
                json.dumps(
                    dict(
                        md5=args.target,
                        publication_id=old["publication_id"],
                        outcome="confirmed",
                        batch=str(batch),
                        review=reviewed,
                    ),
                    ensure_ascii=False,
                )
                + "\n"
            )
        conn.execute(
            text("""INSERT INTO catalog_library_reviews(md5,outcome,evidence_batch)
            VALUES(:m,'confirmed',:batch)"""),
            dict(params, batch=batch),
        )
    conn.execute(
        text("""INSERT INTO catalog_locations(md5,provider,purpose,locator,size,etag,verified_at)
        VALUES(:m,'s3','primary',:locator,:size,:etag,now())"""),
        params,
    )
    staged = catalog_file(conn, args.target, retained=True, staged=True)
    reviewed["target"] = _review(staged)
    return conn.execute(
        text("""INSERT INTO scan_changes(source_md5,target_md5,publication_id,phase,
        archive_key,archive_bucket,original_size,reviewed)
        VALUES(:old,:m,:p,'staged',:key,:bucket,:size_old,CAST(:review AS jsonb)) RETURNING id"""),
        dict(params, review=json.dumps(reviewed)),
    ).scalar_one()


def _stage(args, repo, storage, s3, operation):
    with repo.engine.connect() as conn:
        old, prior, reviewed = _facts(conn, args)
    if args.apply and not prior:
        nonblank(args.review, "library and accessibility review")
    bucket = private_archive(storage, s3)
    key, exists = preserve_original(s3, storage, bucket, old, "reconstructed", args.target, apply=args.apply)
    target = _publish(args, s3, storage, bucket, prior, reviewed, operation)
    result = dict(
        archive_verified=exists or args.apply,
        reviewed=reviewed,
        stage=args.action,
        target=args.target,
        applied=args.apply,
    )
    if args.apply:
        check_document_operation(operation)
        with repo.write_transaction() as conn:
            lock_pair(conn, args.source, args.target, old["publication_id"])
            if args.action == "reconstruct" and args.donor:
                source(conn, args.donor, lock=True)
            if _facts(conn, args) != (old, prior, reviewed):
                raise CatalogConflict("Reviewed pair changed during staging")
            result["change"] = _register(conn, args, old, target, reviewed, bucket, key)
    return result


def _pair(conn, args, phase):
    change = _active(conn, args, phase)
    staged = phase == "staged"
    old = catalog_file(conn, args.source, retained=staged)
    keep = catalog_file(conn, args.target, retained=True, staged=staged)
    for role, row in (("source", old), ("target", keep)):
        if _review(row) != change["reviewed"][role] or row["publication_id"] != change["publication_id"]:
            raise CatalogConflict("Publication, selection, storage or review changed since staging")
    if not keep["previews_ready"]:
        raise CatalogConflict("Generate ready public previews for the target first")
    return change, old, keep


def _reviewed_content(args, change, storage, s3):
    digest = getattr(args, "content_sha256", None)
    if digest is None:
        return None
    if not re.fullmatch("[0-9a-f]{64}", digest) or not change["reviewed"].get("reconstruction_sha256"):
        raise ValueError("Supply the lowercase SHA-256 of reviewed content for a directed reconstruction")
    key = args.target + ".zip"
    response = s3.get_object(Bucket=storage.content_bucket, Key=key)
    with closing(response["Body"]) as body:
        if not response["ContentLength"] or file_digest(body, "sha256").hexdigest() != digest:
            raise CatalogConflict("Reconstructed content differs from the reviewed archive")
    return dict(
        target=args.target, size=response["ContentLength"], etag=nonblank(response["ETag"], "ETag").strip('"'),
        url=object_url(storage.primary.endpoint_url, storage.content_bucket, key),
    )


def _switch(conn, repo, args, change, source_row, content):
    if source_row:
        result = repo.catalog.sync_documents(
            conn, [{"payload": source_row, "expected": change["reviewed"]["target"]}], staged_scan=args.target
        )
        if result["conflicts"] or args.target not in result["results"]:
            raise CatalogConflict("Cannot register target Yandex identity")
    if content:
        conn.execute(
            text("""INSERT INTO catalog_locations(md5,provider,purpose,locator,size,etag,verified_at)
            VALUES(:target,'s3','content',:url,:size,:etag,now())"""), content,
        )
        conn.execute(
            text("""UPDATE catalog_documents SET content_extraction_method='manzara/assembled-markdown-v1'
            WHERE md5=:target AND content_extraction_method IS NULL RETURNING md5"""), content,
        ).one()
    conn.execute(
        text("""UPDATE catalog_documents SET selected=(md5=:target),
        inclusion=CASE WHEN md5=:target THEN 'included' ELSE 'excluded' END,
        revision=revision+1,updated_at=now() WHERE md5 IN (:source,:target)"""),
        {"source": args.source, "target": args.target},
    )
    after = {
        "source": _review(catalog_file(conn, args.source, retained=False)),
        "target": _review(catalog_file(conn, args.target, retained=True)),
    }
    if content:
        after["content_sha256"] = args.content_sha256
    conn.execute(
        text("""UPDATE scan_changes SET phase='switched',updated_at=now(),
        reviewed=reviewed || CAST(:snapshot AS jsonb) WHERE id=:id AND phase='staged' RETURNING id"""),
        {"id": change["id"], "snapshot": json.dumps(after)},
    ).one()


def _retire(conn, repo, change, old, keep, proof):
    plan = _plan(old, keep, "reconstructed", change["archive_bucket"], change["archive_key"])
    plan["evidence"].update(
        scan_change_id=change["id"],
        reviewed_keep=_review(keep),
        retained_resource_id=keep["ya_resource_id"],
        export_sha256=proof,
    )
    key, created = repo.enqueue_cleanup(plan, conn=conn)
    if not created:
        raise CatalogConflict("Existing cleanup owns the source")
    conn.execute(
        text("""UPDATE scan_changes SET phase='queued',cleanup_id=:key,updated_at=now()
        WHERE id=:id AND phase='switched' RETURNING id"""),
        {"key": key, "id": change["id"]},
    ).one()
    return key


def _transition(args, repo, storage, s3, operation, export_proof):
    switching = args.action == "switch"
    phase = "staged" if switching else "switched"
    with repo.engine.connect() as conn:
        change, old, keep = _pair(conn, args, phase)
        if getattr(args, "content_sha256", None) is not None and conn.execute(
            text("""SELECT 1 FROM catalog_documents WHERE md5=:m AND content_extraction_method IS NOT NULL
            UNION ALL SELECT 1 FROM catalog_locations WHERE md5=:m AND purpose='content'"""),
            {"m": args.target},
        ).first():
            raise CatalogConflict("Target already has extracted content")
    content = _reviewed_content(args, change, storage, s3)
    bucket = private_archive(storage, s3)
    if bucket != change["archive_bucket"]:
        raise CatalogConflict("Archive bucket changed")
    verify_bytes(
        s3,
        bucket,
        change["archive_key"],
        args.source,
        change["original_size"],
        archive_metadata("reconstructed", args.target, args.source),
    )
    yadisk = YaDisk(storage.yadisk_token)
    if bool(old["ya_path"]) != bool(old["ya_resource_id"]):
        raise CatalogConflict("Partial original source identity")
    if old["ya_path"]:
        check_yandex(yadisk, _source_path(storage, old["ya_path"]), old)
    verify_bytes(
        s3, storage.public_bucket, primary(storage, s3, old), args.source, old["primary_storage_size"]
    )
    result = dict(
        change=change["id"], action=args.action, source=args.source, target=args.target, applied=args.apply
    )
    if content:
        result["content_sha256"] = args.content_sha256
    if not switching:
        if not keep["ya_resource_id"]:
            raise CatalogConflict("Missing target Yandex identity")
        if repo.is_cleanup_suppressed(
            dict(
                scope="document",
                reason=ARCHIVE_CLEANUP,
                md5=args.source,
                source_path=source_path(old["ya_path"]) if old["ya_path"] else "",
            )
        ):
            raise CatalogConflict("Canceled plan suppresses retirement")
        result["export_sha256"] = export_proof(s3, old, keep)
    source_row, result["yandex"] = _keeper_source(
        storage, s3, yadisk, keep, "reconstructed", apply=args.apply
    )
    if args.apply:
        check_document_operation(operation)
        with repo.write_transaction() as conn:
            lock_pair(conn, args.source, args.target, change["publication_id"])
            if _pair(conn, args, phase) != (change, old, keep):
                raise CatalogConflict("Pair changed during verification")
            if switching:
                _switch(conn, repo, args, change, source_row, content)
            else:
                result["cleanup_id"] = _retire(conn, repo, change, old, keep, result["export_sha256"])
    return result


def execute_change(args, export_proof, reconstruct):
    directed = args.action == "reconstruct"
    if args.source == args.target:
        raise ValueError("Choose distinct source and target PDFs")
    settings = load_settings()
    storage = load_document_storage_settings(load_runtime_config())
    with ExitStack() as stack:
        repo = MonocorpusSyncRepository(settings.database_url, schema=settings.database_schema)
        stack.callback(repo.dispose)
        repo.catalog.preflight()
        operation = None
        if args.apply or directed:
            session = SessionLock(settings.local_state_path)
            session.acquire()
            stack.callback(session.close)
        if directed:
            args.inputs = [args.source] + ([args.donor] if args.donor else [])
            with repo.engine.connect() as conn:
                inputs = reconstruction_sources(conn, args.inputs, donor_scope=args.donor_scope)
                protect(conn, args.inputs)
            args.reconstruction = reconstruct(args, inputs)
            if args.source == args.target:
                raise ValueError("Reconstruction did not change the PDF")
        if args.apply:
            stack.enter_context(repo.sync_lock())
            operation = stack.enter_context(document_operation(repo.engine, args.target))
        s3 = stack.enter_context(closing(create_s3_client(storage.primary, profile="sync")))
        if args.action in {"replace", "restore", "reconstruct"}:
            return _stage(args, repo, storage, s3, operation)
        return _transition(args, repo, storage, s3, operation, export_proof)
