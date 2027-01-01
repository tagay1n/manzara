"""Operations shell for the Library review loop and guarded Maintenance handoff."""

import argparse
import json
import time
from contextlib import ExitStack
from uuid import UUID

from app.catalog.contracts import CatalogConflict
from app.catalog.preflight import check_catalog_schema
from app.catalog.scan_review import SCAN_LOCK
from app.postgres_engine import acquire_postgres_engine, release_postgres_engine
from app.postgres_session_lock import postgres_session_lock
from app.settings import load_settings
from app.task_runtime.session import SessionLock


def _recipe(value):
    def unique(entries):
        if len(entries) != len(dict(entries)):
            raise ValueError("Duplicate recipe field")
        return dict(entries)

    return json.loads(value, object_pairs_hook=unique)


def register(commands, md5, positive):
    scan = commands.add_parser("scan", allow_abbrev=False, help="Review and restore library scans")
    actions = scan.add_subparsers(dest="action", required=True)

    def action(name, help_text):
        return actions.add_parser(name, allow_abbrev=False, help=help_text)

    start = action("start", "Freeze new public PDFs")
    start.add_argument("--md5", type=md5, action="append")
    start.add_argument("--unattended", action="store_true")
    status = action("status", "Read progress and book reports")
    status.add_argument("--md5", type=md5)
    survey = action("survey", "Measure untouched scans without proposing or deciding pages")
    survey.add_argument("scope", type=UUID)
    survey.add_argument("--books", type=positive, default=1)
    nxt = action("next", "Resume at the next unfinished page")
    nxt.add_argument("--pages", type=positive, default=1, help="Unattended page budget")
    proposal = action("propose", "Render a new candidate from the original")
    proposal.add_argument("draft", type=UUID)
    proposal.add_argument("--recipe", type=_recipe, default=argparse.SUPPRESS)
    proposal.add_argument("--donor", type=md5)
    proposal.add_argument("--donor-page", type=positive)
    proposal.add_argument("--printing-evidence")
    decide = action("decide", "Commit one inspected page")
    decide.add_argument("draft", type=UUID)
    decide.add_argument("outcome", choices=("clean", "corrected", "preserved", "unrepairable", "question"))
    decide.add_argument("--note", required=True)
    decide.add_argument("--reference", help="Retain a named private regression case")
    decide.add_argument(
        "--next", action="store_true", help="Open the next draft or finish this book after committing"
    )
    retry = action("retry", "Retry one operational block")
    retry.add_argument("md5", type=md5)
    redo = action("reaudit", "Reopen one previously completed page explicitly")
    redo.add_argument("md5", type=md5)
    redo.add_argument("page", type=positive)
    redo.add_argument("--reason", required=True)
    replay = action("reference", "Replay one retained image case outside catalog coverage")
    replay.add_argument("case", type=UUID)
    archive = action("archive-split", "Preserve a compilation privately and exclude it from future exports")
    archive.add_argument("source", type=md5)
    archive.add_argument("--report", type=UUID, required=True)
    archive.add_argument("--approval", help="Snapshot digest from the reviewed plan")
    archive.add_argument("--apply", action="store_true")
    split = action("split-issues", "Prepare separate issue PDFs and a private page map for review")
    split.add_argument("source", type=md5)
    split.add_argument("--start", type=positive, action="append", required=True,
                       help="First PDF page of each subsequent issue, in order (one-based)")
    repair = action("reconstruct", "Plan or stage a reviewed structural repair outside scan coverage")
    repair.add_argument("source", type=md5)
    mode = repair.add_mutually_exclusive_group(required=True)
    mode.add_argument("--donor", type=md5)
    structure = repair.add_mutually_exclusive_group()
    structure.add_argument("--append", action="store_true", help="Append the entire donor as a continuation")
    structure.add_argument("--omit-shared-tail", type=positive, metavar="FIRST",
                           help="Omit trailing pages duplicated at the same positions in the donor")
    repair.add_argument(
        "--donor-scope", type=UUID, help="Borrow an untouched donor from this open supervised scan scope"
    )
    mode.add_argument("--repeat", type=positive, nargs=2, metavar=("FIRST", "LAST"))
    repair.add_argument("--page", type=positive, action="append", default=[])
    repair.add_argument(
        "--patch", type=_recipe, help="One donor page with normalized donor and destination boxes"
    )
    repair.add_argument("--printing-evidence", required=True)
    repair.add_argument("--report", type=UUID)
    repair.add_argument("--target", type=md5)
    repair.add_argument("--review")
    repair.add_argument("--apply", action="store_true")
    for name in ("replace", "restore", "switch", "retire"):
        command = action(name, f"Plan or apply one {name} operation for the exact PDF pair")
        command.add_argument("source", type=md5)
        command.add_argument("target", type=md5)
        command.add_argument("--apply", action="store_true")
        if name == "switch":
            command.add_argument("--content-sha256", help="Digest of reviewed target-specific Markdown ZIP")
        if name == "replace":
            command.add_argument("--review", help="Fresh library and accessibility review rationale")
            command.add_argument("--report", type=UUID, help="Reviewed report UUID")


def _review(args):
    if args.action != "survey":
        return _one_review(args)
    # Release both CLI and advisory locks at each document boundary.
    results = []
    for _ in range(args.books):
        result = _survey_step(args)
        if not result["survey"]:
            break
        results.extend(result["survey"])
    return {**result, "survey": results}


def _survey_step(args):
    deadline = time.monotonic() + 60
    while True:
        try:
            return _one_review(args)
        except RuntimeError as exc:
            if not str(exc).startswith(("Another Manzara CLI owns", "A scan operation is running")):
                raise
            if time.monotonic() >= deadline:
                raise
            time.sleep(3)


def _one_review(args):
    from app.modules.library.scan_review import execute_review

    settings = load_settings()
    with ExitStack() as stack:
        if args.action != "status":
            lock = SessionLock(settings.local_state_path)
            lock.acquire()
            stack.callback(lock.close)
        engine = acquire_postgres_engine(settings.database_url, schema=settings.database_schema)
        stack.callback(release_postgres_engine, engine)
        if args.action == "status":
            conn = stack.enter_context(engine.connect())
        else:
            conn = stack.enter_context(
                postgres_session_lock(
                    engine,
                    SCAN_LOCK,
                    busy_error=RuntimeError("A scan operation is running"),
                    lost_session_error=RuntimeError("Scan session lost"),
                    lost_lock_error=RuntimeError("Scan lock lost"),
                )
            )
        with conn.begin():
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            check_catalog_schema(
                conn,
                schema=settings.database_schema,
                required={"scan_books": {"md5", "state"}, "scan_pages": {"id", "source_page"}},
                minimum_revision="20261227_0085",
                operation="Scan restoration",
            )
        return execute_review(args, conn, settings)


def execute(args):
    from app.task_runtime.logging import redact

    try:
        if args.action == "archive-split":
            from app.modules.library.issue_split import verify_split
            from app.modules.maintenance.split_archive import archive_split

            result = archive_split(args, verify_split)
        elif args.action in {"replace", "restore", "switch", "retire", "reconstruct"}:
            from app.modules.library.scan_review import export_proof, reconstruct
            from app.modules.maintenance.scan_changes import execute_change

            result = execute_change(args, export_proof, reconstruct)
        else:
            result = _review(args)
        print(json.dumps(result, default=str, ensure_ascii=False))
        if result.get("blocked"):
            raise SystemExit(1)
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except Exception as exc:
        # Database exceptions include parameters and provider URLs.
        detail = (
            redact(exc)
            if isinstance(exc, (ValueError, RuntimeError, CatalogConflict))
            else type(exc).__name__
        )
        print(json.dumps({"error": detail}))
        raise SystemExit(2) from None
