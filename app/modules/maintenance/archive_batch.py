"""Plan or execute one frozen set of reviewed duplicate pairs, one original at a time."""

import json
import re
from contextlib import ExitStack, closing, nullcontext
from dataclasses import replace
from functools import partial
from time import monotonic
from types import SimpleNamespace

from sqlalchemy import text

from app.artifacts import durable_path
from app.catalog.contracts import CatalogConflict, boolean, document_md5, integer
from app.document_cleanup_contracts import ACTIVE_CLEANUP_STATUSES
from app.document_operation_lock import document_operation
from app.document_storage import load_document_storage_settings
from app.modules.maintenance.archive_cli import prepare_archive
from app.modules.maintenance.document_archive import REVIEW_FIELDS, verify_batch_plan
from app.modules.maintenance.monocorpus_sync_repository import MonocorpusSyncRepository
from app.modules.maintenance.runtime.sync_monocorpus import apply_cleanup, sync_yadisk
from app.runtime_config import load_runtime_config
from app.runtime_states import resolve_task_outcome
from app.s3_transfer import create_s3_client
from app.settings import load_settings
from app.task_runtime.batch import run_batch
from app.task_runtime.logging import log_message, redact


def _unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON field in archive batch")
        result[key] = value
    return result


def _load_pairs(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", name):
        raise ValueError("Use a lowercase batch name without a path or extension")
    path = durable_path("library", "collections", "duplicate-exclusions", "batches", name + ".json")
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a private batch file at {path}")
    if path.stat().st_mode & 0o022:
        raise ValueError("The reviewed batch must not be writable by other users")
    pairs = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    if not isinstance(pairs, list) or not pairs:
        raise ValueError("Expected a nonempty array of reviewed duplicate pairs")
    originals, keepers = set(), {}
    for index, pair in enumerate(pairs, 1):
        if not isinstance(pair, dict) or set(pair) != {"retire", "keep"}:
            raise ValueError(f"Invalid pair at entry {index}")
        for role, row in pair.items():
            if not isinstance(row, dict) or set(row) != set(REVIEW_FIELDS):
                raise ValueError(f"Missing or unexpected review fields at entry {index}")
            document_md5(row["md5"])
            for field in REVIEW_FIELDS[1:]:
                if field == "source_revision" and role == "retire" and row[field] is None:
                    continue
                integer(row[field], field)
        old, keep = pair["retire"]["md5"], pair["keep"]["md5"]
        if old in originals or keepers.setdefault(keep, pair["keep"]) != pair["keep"]:
            raise ValueError(f"Repeated original or inconsistent keeper at entry {index}")
        originals.add(old)
    if originals.intersection(keepers):
        raise ValueError("A retained file cannot also be retired. Resolve replacement chains first.")
    return pairs


def _history(repository, originals):
    """Use PostgreSQL, never a local receipt, to resume or skip an original."""
    with repository.engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT DISTINCT ON (q.md5) q.md5, q.cleanup_id, q.scope, q.action, q.reason,
                   q.status, q.phase, q.evidence_json, d.md5 IS NOT NULL AS present
            FROM document_cleanup_queue q
            LEFT JOIN catalog_documents d ON d.md5=q.md5
            WHERE q.scope='document' AND q.md5=ANY(:originals)
            ORDER BY q.md5, q.cleanup_id DESC
        """), {"originals": originals}).mappings()
        return {row["md5"]: dict(row) for row in rows}


def _pending(repository, pairs, receipts):
    history = _history(repository, [pair["retire"]["md5"] for pair in pairs])
    pending = []
    for pair in pairs:
        old = pair["retire"]["md5"]
        item = history.get(old)
        if item is None:
            pending.append((pair, None))
            continue
        verify_batch_plan(item, pair)
        if item["status"] in ACTIVE_CLEANUP_STATUSES:
            pending.append((pair, item["cleanup_id"]))
        elif item["status"] == "completed" and not item["present"]:
            receipts.append(dict(md5=old, keep=pair["keep"]["md5"], cleanup_id=item["cleanup_id"],
                                 status="previously_completed"))
        else:
            raise CatalogConflict(f"Inspect cleanup {item['cleanup_id']} for {old} before resuming")
    return pending


def _process(context, pair, record, *, repository, storage, s3, yadisk, apply, check_lock):
    old, keep = record["md5"], record["keep"]
    if record["cleanup_id"] is None:
        context.log(f"Checking original {old} and keeper {keep}")
        request = SimpleNamespace(keep=keep, retire=[old], reason="duplicates", apply=apply)
        lock = document_operation(repository.engine, keep) if apply else nullcontext()
        with lock as operation:
            plan = prepare_archive(request, repository, storage, s3, yadisk, operation, reviewed_pair=pair)
        record.update(plan["originals"][0])
        if not apply:
            record["status"] = "planned_only"
            return
        record["cleanup_id"], = plan["cleanup_ids"]
        context.log(f"Private copy verified and queued cleanup_id={record['cleanup_id']}")
        check_lock()
    else:
        context.log(f"Existing checkpoint cleanup_id={record['cleanup_id']} original={old}")
        if not apply:
            record["status"] = "awaiting_resume"
            return

    removed, outcome = apply_cleanup(record, repository=repository, yadisk=yadisk, primary_s3=s3,
                                     settings=storage, context=context, reviewed_pair=pair)
    record["objects_removed"] = removed
    if outcome != "completed":
        raise CatalogConflict(f"Cleanup {record['cleanup_id']} {outcome}. Inspect the queue before resuming.")
    saved = _history(repository, [old])[old]
    verify_batch_plan(saved, pair)
    if saved["cleanup_id"] != record["cleanup_id"] or saved["status"] != "completed" or saved["present"]:
        raise CatalogConflict(f"Could not verify completed cleanup for {old}")
    record["status"] = "completed"


def _progress(context, current, total, started, processed):
    filled = 24 * current // total
    bar = "#" * filled + "-" * (24 - filled)
    elapsed = monotonic() - started
    eta = f" ETA {elapsed * (total - current) / processed / 60:.1f} min" if processed else ""
    context.progress(dict(current=current, total=total, processed=processed), force=True)
    context.log(f"[{bar}] {current}/{total} ({current / total:.1%}) elapsed {elapsed / 60:.1f} min{eta}")


def _process_pending(context, stack, repository, storage, selected, summary, records, *, apply, check_lock):
    done = summary["previously_completed"]
    total = done + len(selected)
    started = monotonic()
    _progress(context, done, total, started, 0)
    if not selected or context.should_stop():
        return
    yadisk = sync_yadisk(stack, storage)
    s3 = stack.enter_context(closing(create_s3_client(storage.primary, profile="sync")))
    for pair, cleanup_id in selected:
        if context.should_stop():
            break
        check_lock()
        record = dict(md5=pair["retire"]["md5"], keep=pair["keep"]["md5"],
                      cleanup_id=cleanup_id, status="started")
        records.append(record)
        _process(context, pair, record, repository=repository, storage=storage,
                 s3=s3, yadisk=yadisk, apply=apply, check_lock=check_lock)
        summary["processed"] += 1
        _progress(context, done + summary["processed"], total, started, summary["processed"])


def execute(context, *, name, pairs, apply, limit):
    mode = "apply" if apply else "plan"
    records = []
    summary = dict(kind="maintenance.archive_batch", batch=name, mode=mode, total=len(pairs),
                   previously_completed=0, processed=0, failed=0)
    context.log(f"Duplicate batch {name} mode={mode} originals={len(pairs)}. Ctrl+C stops after this file.")
    try:
        storage = load_document_storage_settings(load_runtime_config())
        if not all((storage.preview_bucket, storage.content_bucket, storage.content_images_bucket)):
            raise ValueError("Configure all derivative buckets before duplicate retirement")
        with ExitStack() as stack:
            repo = MonocorpusSyncRepository(context.db.database_url, schema=context.db.schema)
            stack.callback(repo.dispose)
            repo.catalog.preflight()
            check_lock = stack.enter_context(repo.sync_lock())
            pending = _pending(repo, pairs, records)
            done = len(records)
            summary["previously_completed"] = done
            selected = pending[:limit]
            context.log(f"PostgreSQL checkpoints verified. Already completed={done} selected={len(selected)}")
            _process_pending(context, stack, repo, storage, selected, summary, records,
                             apply=apply, check_lock=check_lock)
    except Exception as exc:
        error = redact(f"{type(exc).__name__}: {exc}")[:1000]
        if records and records[-1]["status"] == "started":
            records[-1].update(status="failed", error=error)
        summary.update(failed=1, error=error)
        context.log(f"Stopped at first failure. {error}", level="ERROR")
    summary["outcome"] = resolve_task_outcome(failed=bool(summary["failed"]), stopped=context.should_stop())
    summary["remaining"] = len(pairs) - summary["previously_completed"] - (summary["processed"] if apply else 0)
    context.artifact({**summary, "kind": "maintenance.archive_batch.files", "files": records})
    return summary


def _report(run):
    for artifact in run["summary"].get("artifacts", []):
        if artifact["kind"] == "maintenance.archive_batch.files":
            log_message(f"Duplicate batch report {artifact['artifact_path']}")


def _preflight(db):
    if db.get_pool_metrics()["max_size"] < 3:
        raise ValueError("Archive batches require database_pool_size >= 3 for sync and file locks")


def run_archive_batch(args, descriptor):
    boolean(args.apply, "apply")
    if args.limit is not None:
        integer(args.limit, "limit")
    pairs = _load_pairs(args.batch)
    handler = partial(descriptor.execute, name=args.batch, pairs=pairs, apply=args.apply, limit=args.limit)
    return run_batch(load_settings(), [replace(descriptor, execute=handler)], on_result=_report,
                     budget_seconds=None, preflight=_preflight)
