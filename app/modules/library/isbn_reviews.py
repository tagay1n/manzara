"""On-demand ISBN discovery and explicit review decisions for the collections skill."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.catalog.isbn import canonicalize_isbn_values, isbn_comparison_values
from app.document_cleanup_paths import document_cleanup_target
from app.modules.library.document_cleanup import cleanup_reasons


_SNAPSHOT_FIELDS = (
    "md5", "title", "source_path", "mime_type", "full", "page_count", "source_resource_id",
    "publication_id", "document_revision", "publication_revision", "source_revision",
)


def _isbn_groups(documents):
    """Combine equivalent identifiers and identical candidate sets, never transitively."""
    by_key = defaultdict(set)
    observed = defaultdict(set)
    for doc in documents:
        if doc["full"] is not True or cleanup_reasons(
            language=doc["language"], mime_type=doc["mime_type"], source_path=doc["source_path"] or ""
        ):
            continue
        for value in canonicalize_isbn_values(doc["isbn"]) or []:
            for key in isbn_comparison_values([value]):
                by_key[key].add(doc["md5"])
                observed[key].add(value)

    groups = defaultdict(list)
    for key, md5s in sorted(by_key.items()):
        if len(md5s) > 1:
            groups[tuple(sorted(md5s))].append(key)
    for candidates, keys in groups.items():
        yield candidates, {
            "candidate_count": len(candidates),
            "matched_isbns": keys,
            "observed_isbns": sorted(set().union(*(observed[key] for key in keys))),
            "automatic_cleanup": False,
        }


def discover_isbn_reviews(repository, *, apply: bool) -> dict[str, Any]:
    """Refresh review candidates only. Never select keepers or create cleanup plans."""
    with repository.isbn_inventory(apply=apply) as conn:
        documents = {doc["md5"]: doc for doc in repository.list_isbn_documents(conn)}
        decided = repository.decided_isbn_groups(conn)
        observed_ids = []
        preview = []
        created = 0
        for md5s, evidence in _isbn_groups(documents.values()):
            if decided.get(md5s, set()).intersection(evidence["matched_isbns"]):
                continue
            isbn = evidence["matched_isbns"][0]
            if not apply:
                preview.append({"isbn": isbn, "md5s": md5s})
                continue
            candidates = [{key: documents[md5][key] for key in _SNAPSHOT_FIELDS} for md5 in md5s]
            review_id, added = repository.upsert_isbn_review(
                conn=conn, isbn=isbn, candidates=candidates, evidence=evidence,
            )
            observed_ids.append(review_id)
            created += int(added)
        if not apply:
            return {"applied": False, "groups": len(preview), "candidates": preview}
        superseded = repository.supersede_unobserved_isbn_reviews(conn, observed_ids)
        return {"applied": True, "groups": len(observed_ids), "created": created, "superseded": superseded}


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
