"""Document cleanup planning service with no remote mutation capability."""

from __future__ import annotations

import json
from typing import Any, Callable, Mapping

from app.document_cleanup_contracts import PRESERVED_DOCUMENT_REASONS
from app.document_cleanup_paths import document_cleanup_target
from app.document_operation_lock import DocumentOperationBusy
from app.modules.library.document_cleanup import cleanup_reasons


def _cleanup_reasons(document: Mapping[str, Any]) -> list[str]:
    return cleanup_reasons(
        language=document.get("language"),
        mime_type=document.get("mime_type"),
        source_path=str(document.get("ya_path") or "").strip(),
    )


def prepare_document_cleanup(
    *,
    repository: Any,
    filtered_out_path: str,
    source_root_path: str,
    should_stop: Callable[[], bool] = lambda: False,
    log: Callable[[str], None] = print,
    on_progress: Callable[[int, int, Mapping[str, int]], None] | None = None,
) -> dict[str, Any]:
    """Plan non-document and non-Tatar cleanup without touching storage or documents."""
    counters = {
        "scanned": 0,
        "skipped_invalid_md5": 0,
        "plans_created": 0,
        "plans_reused": 0,
        "plans_suppressed": 0,
        "plans_deferred": 0,
        "planned_non_document": 0,
        "planned_non_tatar": 0,
    }
    planned_by_reason = {
        "non_document": 0,
        "non_tatar": 0,
    }
    documents = repository.list_documents_for_planning()
    total = len(documents)
    for document in documents:
        if should_stop():
            break
        counters["scanned"] += 1
        md5 = str(document.get("md5") or "").strip().lower()
        source_path = str(document.get("ya_path") or "").strip()
        if not md5:
            counters["skipped_invalid_md5"] += 1
            log(f"cleanup skipped md5={md5} reason=invalid_md5")
            continue
        reasons = _cleanup_reasons(document)
        if reasons:
            reason = reasons[0]
            payload = {
                "scope": "document",
                "action": "move" if source_path or reason in PRESERVED_DOCUMENT_REASONS else "delete",
                "reason": reason,
                "md5": md5,
                "source_resource_id": document.get("ya_resource_id") or None,
                "source_path": source_path,
                "target_path": document_cleanup_target(
                    filtered_out_path,
                    reason=reason,
                    source_root_path=source_root_path,
                    source=source_path, md5=md5, mime_type=document.get("mime_type"),
                ),
                "evidence": {"reasons": reasons, **{key: document.get(key) for key in
                    ("publication_id", "document_revision", "publication_revision", "source_revision")}},
            }
            if repository.is_cleanup_suppressed(payload):
                counters["plans_suppressed"] += 1
            else:
                try:
                    cleanup_id, created = repository.enqueue_cleanup(payload)
                except DocumentOperationBusy as exc:
                    counters['plans_deferred'] += 1
                    log(f'cleanup plan deferred md5={md5} error={exc}')
                    continue
                log(f"cleanup plan md5={md5} cleanup_id={cleanup_id} reason={reason} created={created}")
                counters["plans_created" if created else "plans_reused"] += 1
                planned_by_reason[reason] += 1
                counters[f"planned_{reason}"] += 1
        if on_progress and (
            counters["scanned"] == total or counters["scanned"] % 1000 == 0
        ):
            on_progress(counters["scanned"], total, counters)

    summary = {
        "kind": "library.document_cleanup_preparation_summary",
        **counters,
        "planned_by_reason": planned_by_reason,
        "planned_moves": {
            "total": sum(planned_by_reason.values()),
            "by_language": planned_by_reason["non_tatar"],
            "by_non_document_format": planned_by_reason["non_document"],
        },
        "stopped": bool(should_stop()),
    }
    if on_progress:
        on_progress(counters["scanned"], total, counters)
    log(f"document cleanup preparation: final {json.dumps(summary, sort_keys=True)}")
    return summary
