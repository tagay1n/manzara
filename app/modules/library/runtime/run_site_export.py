"""Export the public static Library through the operations CLI."""

from __future__ import annotations

import json
import signal
from contextlib import ExitStack
from pathlib import Path
from time import perf_counter
from typing import Any, Callable, Mapping
from uuid import uuid4

from app.artifacts import durable_path, workspace_dir
from app.document_storage import S3ConnectionSettings
from app.modules.library.site_export import (
    CategoryTranslationError, ExportStopped, ExportStorage, build_library_export, measure_export_stage,
)
from app.modules.library.site_export_bundle import EXPORT_BUNDLE_NAME, EXPORT_FORMAT, EXPORT_VERSION, write_export_bundle
from app.modules.library.site_export_repository import LibrarySiteExportRepository
from app.runtime_config import load_runtime_config, required_text
from app.s3_transfer import create_s3_client, sequential_transfer_config
from app.settings import load_settings
from app.task_runtime.contracts import RunContext
from app.task_runtime.logging import log_message


def _storage(configuration: Mapping[str, Any]) -> ExportStorage:
    # Public URLs use the document storage buckets.
    documents = configuration.get("documents") or {}
    if not isinstance(documents, Mapping):
        raise ValueError("documents configuration must be a mapping")
    primary = documents.get("primary_storage") or {}
    if not isinstance(primary, Mapping):
        raise ValueError("documents.primary_storage configuration must be a mapping")
    buckets = primary.get("bucket") or {}
    if not isinstance(buckets, Mapping):
        raise ValueError("documents.primary_storage.bucket configuration must be a mapping")
    return ExportStorage(
        endpoint_url=str(primary.get("endpoint_url") or "").strip().rstrip("/"),
        public_document_bucket=str(buckets.get("public") or "").strip(),
        public_preview_bucket=str(buckets.get("book_previews") or "").strip(),
        public_content_bucket=str(buckets.get("content") or "").strip(),
    )


def run_export(
    *, load_snapshot: Callable, check_lock: Callable, storage: ExportStorage, destination: Path,
    s3: Any, export_bucket: str,
    should_stop: Callable[[], bool] = lambda: False,
    log: Callable[[str], None] = lambda _message: None,
    progress: Callable[..., None] = lambda *_args, **_kwargs: None,
) -> dict[str, Any]:
    """Read, validate, and publish a full snapshot at the final safe boundary."""
    started = perf_counter()
    timings: dict[str, float] = {}

    def poll_stop() -> bool:
        if should_stop():
            return True
        check_lock(force=False)
        return False

    progress({"phase": "discovering", "current": 0}, force=True)
    with measure_export_stage(timings, "snapshot_total"):
        candidates, entities = load_snapshot(should_stop=poll_stop, log=log, timings=timings)
    progress({"phase": "processing", "current": 0, "total": len(candidates)}, force=True)

    def document_progress(values):
        progress({**values, "total": len(candidates)})

    with measure_export_stage(timings, "record_projection"):
        export = build_library_export(
            candidates, entities=entities, storage=storage, should_stop=poll_stop,
            log=log, progress=document_progress,
        )
    if should_stop():
        raise ExportStopped("Static Library export stopped before publication")
    log(f"static library export: preparing bundle documents={len(export.documents)} excluded={sum(export.exclusions.values())}")
    progress({"phase": "publishing", "current": len(candidates), "total": len(candidates)}, force=True)
    with measure_export_stage(timings, "bundle_total"):
        bundle = write_export_bundle(
            export, destination=destination, check_lock=check_lock, should_stop=poll_stop, timings=timings,
        )
    progress({"phase": "uploading", "current": len(candidates), "total": len(candidates)}, force=True)
    log(f"static library export: uploading s3://{export_bucket}/{EXPORT_BUNDLE_NAME}")
    size = bundle.path.stat().st_size
    with measure_export_stage(timings, "upload_and_verification"):
        check_lock()
        s3.upload_file(
            str(bundle.path), export_bucket, EXPORT_BUNDLE_NAME,
            ExtraArgs={"ContentType": "application/gzip", "Metadata": {"sha256": bundle.sha256}},
            Config=sequential_transfer_config(),
            Callback=lambda _bytes: check_lock(force=False),
        )
        head = s3.head_object(Bucket=export_bucket, Key=EXPORT_BUNDLE_NAME)
        if head.get("ContentLength") != size or head.get("Metadata", {}).get("sha256") != bundle.sha256:
            raise RuntimeError(f"Static Library export upload verification failed: s3://{export_bucket}/{EXPORT_BUNDLE_NAME}")
    log(f"static library export: upload verified revision={bundle.manifest['revision']}")
    timings["total"] = perf_counter() - started
    summary = {
        "kind": "library.site_export_summary", "format": EXPORT_FORMAT, "version": EXPORT_VERSION,
        "revision": bundle.manifest["revision"], "bundle_path": str(bundle.path), "bundle_sha256": bundle.sha256,
        "bundle_s3_uri": f"s3://{export_bucket}/{EXPORT_BUNDLE_NAME}",
        "documents_published": len(export.documents), "documents_excluded": sum(export.exclusions.values()),
        "entities": len(export.entities), "collections": len(export.collections), "classifications": len(export.classifications),
        "documents_with_previews": sum("preview" in row for row in export.documents),
        "timings_seconds": {stage: round(seconds, 3) for stage, seconds in timings.items()},
        "exclusion_reasons": export.exclusions, "stopped": False, "outcome": "completed",
    }
    return summary


def _publish(database_url, schema, *, should_stop, log, artifact, progress=lambda *_args, **_kwargs: None) -> dict:
    stopped = {"kind": "library.site_export_summary", "format": EXPORT_FORMAT,
               "version": EXPORT_VERSION, "stopped": True, "outcome": "stopped"}
    if should_stop():
        return stopped
    configuration = load_runtime_config()
    storage = _storage(configuration)
    primary = ("documents", "primary_storage")
    export_bucket = required_text(configuration, *primary, "bucket", "site_export")
    connection = S3ConnectionSettings(
        endpoint_url=required_text(configuration, *primary, "endpoint_url").rstrip("/"),
        region_name=required_text(configuration, *primary, "region_name"),
        access_key_id=required_text(configuration, *primary, "access_key_id"),
        secret_access_key=required_text(configuration, *primary, "secret_access_key"),
    )
    try:
        with ExitStack() as resources:
            repository = LibrarySiteExportRepository(database_url, schema=schema)
            resources.callback(repository.dispose)
            load_snapshot, check_lock = resources.enter_context(repository.publication_session())
            s3 = create_s3_client(connection, profile="site_export")
            resources.callback(s3.close)
            summary = run_export(
                load_snapshot=load_snapshot, check_lock=check_lock, storage=storage,
                destination=durable_path("library", "site-exports"),
                s3=s3, export_bucket=export_bucket, should_stop=should_stop, log=log, progress=progress,
            )
    except CategoryTranslationError as exc:
        artifact({"kind": "library.category_translation_issues", "issues": exc.issues})
        raise
    except ExportStopped:
        log("static library export: stopped; previous bundle retained")
        return stopped

    log(f"static library export: published revision={summary['revision']} bundle={summary['bundle_path']}")
    log(f"static library export: completed documents={summary['documents_published']} excluded={summary['documents_excluded']} entities={summary['entities']}")
    return summary


def execute(context: RunContext) -> dict:
    return _publish(
        context.db.database_url, context.db.schema, should_stop=context.should_stop,
        log=context.log, progress=context.progress, artifact=context.artifact,
    )


def _save_result(payload: dict) -> None:
    target = workspace_dir("library", "site-exports") / f"{uuid4()}.json"
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
    log_message(f"static library export: {payload['kind']} saved to {target}")


def execute_standalone() -> int:
    """Publish without taking ownership of local CLI state."""
    stopping = False

    def request_stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    with ExitStack() as resources:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous = signal.signal(signum, request_stop)
            resources.callback(signal.signal, signum, previous)
        try:
            settings = load_settings()
            summary = _publish(
                settings.database_url, settings.database_schema,
                should_stop=lambda: stopping, log=log_message, artifact=_save_result,
            )
            _save_result(summary)
            return 130 if summary["stopped"] else 0
        except Exception as exc:
            log_message(f"Static Library export failed: {exc}", level="ERROR")
            return 1
