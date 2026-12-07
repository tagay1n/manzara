"""Document cleanup planning service with no remote mutation capability."""

from __future__ import annotations

import json
from typing import Any, Callable, Mapping

from app.document_cleanup_contracts import PRESERVED_DOCUMENT_REASONS
from app.document_cleanup_paths import cleanup_target_path, document_cleanup_target
from app.document_operation_lock import DocumentOperationBusy
from app.modules.library.document_cleanup import (
    build_isbn_cleanup_decisions,
    cleanup_reasons,
)


def _cleanup_reasons(document: Mapping[str, Any]) -> list[str]:
    return cleanup_reasons(
        language=document.get("language"),
        mime_type=document.get("mime_type"),
        source_path=str(document.get("ya_path") or "").strip(),
    )


def _prepare_isbn_reviews(repository, counters, should_stop, log):
    with repository.write_transaction() as conn:
        repository.lock_isbn_reviews_in_transaction(conn)
        reconciliation = repository.reconcile_pending_reviews_in_locked_transaction(conn)
        documents = repository.list_documents_for_planning(conn=conn)
        eligible = {}
        for document in documents:
            if should_stop():
                return documents, reconciliation
            if document["isbn"] and not _cleanup_reasons(document):
                md5 = str(document.get("md5") or "").strip().lower()
                eligible[md5] = document

        observed_review_ids = []
        for decision in build_isbn_cleanup_decisions(eligible.values()):
            if should_stop():
                break
            candidates = [
                {
                    "md5": md5,
                    "title": str(eligible[md5]["title"] or ""),
                    "source_path": eligible[md5]["ya_path"],
                    "mime_type": str(eligible[md5]["mime_type"] or ""),
                    "full": bool(eligible[md5]["full"]),
                    "page_count": eligible[md5]["page_count"],
                    "source_resource_id": eligible[md5]["ya_resource_id"],
                    **{
                        key: eligible[md5][key]
                        for key in ("publication_id", "document_revision", "publication_revision", "source_revision")
                    },
                }
                for md5 in decision.candidate_md5s
            ]
            review_id, created = repository.upsert_isbn_review(
                conn=conn,
                isbn=decision.isbn,
                candidates=candidates,
                evidence={
                    **decision.evidence,
                    "recommended_keep_md5s": list(decision.keep_md5s),
                    "automatic_cleanup": False,
                },
            )
            observed_review_ids.append(review_id)
            counters["isbn_groups"] += 1
            counters["isbn_review_groups"] += 1
            counters["isbn_review_candidates"] += len(candidates)
            counters["isbn_reviews_created" if created else "isbn_reviews_reused"] += 1
            log(f"cleanup ISBN review review_id={review_id} candidates={len(candidates)} created={created}")
        if not should_stop():
            reconciliation["superseded"] += repository.supersede_unobserved_isbn_reviews(conn, observed_review_ids)
        return documents, reconciliation


def prepare_document_cleanup(
    *,
    repository: Any,
    filtered_out_path: str,
    source_root_path: str,
    should_stop: Callable[[], bool] = lambda: False,
    log: Callable[[str], None] = print,
    on_progress: Callable[[int, int, Mapping[str, int]], None] | None = None,
) -> dict[str, Any]:
    """Create safe cleanup plans and reviews without touching storage or documents."""
    counters = {
        "scanned": 0,
        "skipped_invalid_md5": 0,
        "plans_created": 0,
        "plans_reused": 0,
        "plans_suppressed": 0,
        "plans_deferred": 0,
        "planned_duplicate_isbn": 0,
        "planned_non_document": 0,
        "planned_non_tatar": 0,
        "isbn_groups": 0,
        "isbn_auto_resolved_groups": 0,
        "isbn_review_groups": 0,
        "isbn_review_candidates": 0,
        "isbn_reviews_created": 0,
        "isbn_reviews_reused": 0,
    }
    planned_by_reason = {
        "duplicate_isbn": 0,
        "non_document": 0,
        "non_tatar": 0,
    }
    documents, reconciliation = _prepare_isbn_reviews(repository, counters, should_stop, log)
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
            "by_isbn": planned_by_reason["duplicate_isbn"],
            "by_language": planned_by_reason["non_tatar"],
            "by_non_document_format": planned_by_reason["non_document"],
        },
        "isbn_analysis": {
            "duplicate_groups": counters["isbn_groups"],
            "auto_resolved_groups": counters["isbn_auto_resolved_groups"],
            "books_planned_to_move": planned_by_reason["duplicate_isbn"],
            "review_groups": counters["isbn_review_groups"],
            "books_awaiting_review": counters["isbn_review_candidates"],
        },
        "review_reconciliation": dict(reconciliation),
        "stopped": bool(should_stop()),
    }
    if on_progress:
        on_progress(counters["scanned"], total, counters)
    log(f"document cleanup preparation: final {json.dumps(summary, sort_keys=True)}")
    return summary


def apply_isbn_review_decision(
    *,
    repository: Any,
    review_id: int,
    keep_md5s: list[str],
    expected_snapshot: str,
    filtered_out_path: str,
    source_root_path: str,
) -> dict[str, Any]:
    """Persist a review decision and queue every non-kept document."""
    with repository.write_transaction() as conn:
        return _queue_review_decision(repository, conn, review_id, keep_md5s, expected_snapshot, filtered_out_path, source_root_path)


def _queue_review_decision(repository, conn, review_id, keep_md5s, expected_snapshot, filtered_out_path, source_root_path):
    decision = repository.decide_review(review_id, keep_md5s=keep_md5s, expected_snapshot=expected_snapshot, conn=conn)
    queued = 0
    for candidate in decision["remove_candidates"]:
        md5 = str(candidate["md5"])
        source_path = str(candidate.get("source_path") or "")
        _, created = repository.enqueue_cleanup(
            {
                "scope": "document",
                "action": "move",
                "reason": "duplicate_isbn",
                "md5": md5,
                "source_resource_id": candidate.get("source_resource_id"),
                "source_path": source_path,
                "target_path": document_cleanup_target(
                    filtered_out_path,
                    reason="duplicate_isbn",
                    source_root_path=source_root_path,
                    source=source_path, md5=md5, mime_type=candidate.get("mime_type"),
                ),
                "evidence": {
                    "isbn": decision["isbn"],
                    "review_id": review_id,
                    "keep_md5s": decision["keep_md5s"],
                    **{key: candidate.get(key) for key in
                       ("publication_id", "document_revision", "publication_revision", "source_revision")},
                },
            }, conn=conn,
        )
        queued += int(created)
    return {**decision, "queued": queued}


__all__ = [
    "apply_isbn_review_decision",
    "cleanup_target_path",
    "prepare_document_cleanup",
]
