"""Export the public static Library through the interactive operations CLI."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping

from app.document_storage import S3ConnectionSettings
from app.modules.library.site_export import (
    ExportStopped, ExportStorage, build_library_export,
)
from app.modules.library.site_export_bundle import EXPORT_BUNDLE_NAME, EXPORT_FORMAT, EXPORT_VERSION, write_export_bundle
from app.modules.library.site_export_repository import LibrarySiteExportRepository
from app.runtime_config import load_runtime_config, required_text
from app.s3_transfer import create_s3_client, sequential_transfer_config
from app.task_runtime.contracts import RunContext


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
    *, repository: LibrarySiteExportRepository, storage: ExportStorage, destination: Path,
    s3: Any, export_bucket: str,
    should_stop: Callable[[], bool] = lambda: False,
    log: Callable[[str], None] = lambda _message: None,
    progress: Callable[..., None] = lambda *_args, **_kwargs: None,
) -> dict[str, Any]:
    """Read, validate, and publish a full snapshot at the final safe boundary."""
    progress({"phase": "discovering", "current": 0}, force=True)
    candidates, entities = repository.load_snapshot(should_stop=should_stop, log=log)
    progress({"phase": "processing", "current": 0, "total": len(candidates)}, force=True)

    def document_progress(values):
        progress({**values, "total": len(candidates)})

    export = build_library_export(
        candidates, entities=entities, storage=storage, should_stop=should_stop,
        log=log, progress=document_progress,
    )
    if should_stop():
        raise ExportStopped("Static Library export stopped before publication")
    log(f"static library export: preparing bundle documents={len(export.documents)} excluded={sum(export.exclusions.values())}")
    progress({"phase": "publishing", "current": len(candidates), "total": len(candidates)}, force=True)
    bundle = write_export_bundle(export, destination=destination, should_stop=should_stop)
    progress({"phase": "uploading", "current": len(candidates), "total": len(candidates)}, force=True)
    log(f"static library export: uploading s3://{export_bucket}/{EXPORT_BUNDLE_NAME}")
    size = bundle.path.stat().st_size
    s3.upload_file(
        str(bundle.path), export_bucket, EXPORT_BUNDLE_NAME,
        ExtraArgs={"ContentType": "application/gzip", "Metadata": {"sha256": bundle.sha256}},
        Config=sequential_transfer_config(),
    )
    head = s3.head_object(Bucket=export_bucket, Key=EXPORT_BUNDLE_NAME)
    if head.get("ContentLength") != size or head.get("Metadata", {}).get("sha256") != bundle.sha256:
        raise RuntimeError(f"Static Library export upload verification failed: s3://{export_bucket}/{EXPORT_BUNDLE_NAME}")
    summary = {
        "kind": "library.site_export_summary", "format": EXPORT_FORMAT, "version": EXPORT_VERSION,
        "revision": bundle.manifest["revision"], "bundle_path": str(bundle.path), "bundle_sha256": bundle.sha256,
        "bundle_s3_uri": f"s3://{export_bucket}/{EXPORT_BUNDLE_NAME}",
        "documents_published": len(export.documents), "documents_excluded": sum(export.exclusions.values()),
        "entities": len(export.entities), "collections": len(export.collections), "classifications": len(export.classifications),
        "documents_with_previews": sum("preview" in row for row in export.documents),
        "exclusion_reasons": export.exclusions, "stopped": False, "outcome": "completed",
    }
    log(f"static library export: published revision={summary['revision']} bundle={bundle.path}")
    log(f"static library export: completed documents={summary['documents_published']} excluded={summary['documents_excluded']} entities={summary['entities']}")
    return summary


def execute(context: RunContext) -> dict:
    stopped = {"kind": "library.site_export_summary", "format": EXPORT_FORMAT,
               "version": EXPORT_VERSION, "stopped": True, "outcome": "stopped"}
    if context.should_stop():
        return stopped
    from app.artifacts import durable_path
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
    s3 = create_s3_client(connection, profile="site_export")
    try:
        repository = LibrarySiteExportRepository(context.db.database_url, schema=context.db.schema)
        try:
            return run_export(
                repository=repository, storage=storage, destination=durable_path("library", "site-exports"),
                s3=s3, export_bucket=export_bucket,
                should_stop=context.should_stop, log=context.log, progress=context.progress,
            )
        finally:
            repository.dispose()
    except ExportStopped:
        context.log("static library export: stopped; previous bundle retained")
        return stopped
    finally:
        s3.close()
