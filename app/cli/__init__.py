"""CLI composition boundary: flow registrations stay outside shared runtime."""

from __future__ import annotations

import argparse
import re
import sys

from app.cli.settings import launch_options
from app.cli.task_registry import build_descriptors
from app.document_cleanup_contracts import ARCHIVE_REASONS
from app.task_runtime.contracts import validate_task_options


def _positive(value: str) -> int:
    if not value.isascii() or not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return int(value)


def _md5(value: str) -> str:
    if re.fullmatch(r"[0-9a-fA-F]{32}", value) is None:
        raise argparse.ArgumentTypeError("must be 32 hexadecimal digits")
    return value.lower()


def main(arguments: list[str] | None = None) -> None:
    import argcomplete

    descriptors = build_descriptors()
    task_names = sorted(item.name for item in descriptors)
    parser = argparse.ArgumentParser(prog="manzara", description="Manzara interactive task operations")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("export-library", help="Publish the full Library without opening the local runtime")
    from app.cli import scans
    scans.register(commands, _md5, _positive)
    cleanup = commands.add_parser("cleanup", help="Inspect cleanup plans and review duplicate ISBNs")
    cleanup_commands = cleanup.add_subparsers(dest="cleanup_command", required=True)
    archive = cleanup_commands.add_parser("archive", allow_abbrev=False, help="Plan retirement of excluded copies")
    archive.add_argument("--reason", choices=ARCHIVE_REASONS, required=True)
    archive.add_argument("--keep", type=_md5, required=True)
    archive.add_argument("--retire", type=_md5, nargs="+", required=True, metavar="MD5")
    archive.add_argument("--apply", action="store_true", help="Archive originals and queue cleanup by Sync")
    batch = cleanup_commands.add_parser(
        "archive-batch", allow_abbrev=False, help="Plan or resume a reviewed batch of duplicate retirements"
    )
    batch.add_argument("batch", help="Name of the private duplicate batch manifest, without .json")
    batch.add_argument("--limit", type=_positive, default=argparse.SUPPRESS,
                       help="Maximum unfinished originals to process this run")
    batch.add_argument("--apply", action="store_true", help="Archive and permanently retire each listed duplicate")
    discover = cleanup_commands.add_parser(
        "discover-isbn", allow_abbrev=False, help="Find complete files sharing an ISBN for collections review"
    )
    discover.add_argument("--apply", action="store_true", help="Refresh ISBN reviews without queuing cleanup")
    reviews = cleanup_commands.add_parser("reviews", help="Print reviewed candidates as JSON")
    reviews.add_argument("--status", choices=("pending", "decided", "superseded"), default="pending")
    reviews.add_argument("--limit", type=_positive)
    queue = cleanup_commands.add_parser("queue", help="Print persisted cleanup plans as JSON")
    queue.add_argument("--limit", type=_positive)
    keep_all = cleanup_commands.add_parser(
        "keep-all", allow_abbrev=False, help="Resolve an ISBN review without queuing cleanup"
    )
    keep_all.add_argument("review_id", type=_positive)
    keep_all.add_argument("--snapshot", required=True, help="review_snapshot from cleanup reviews")
    confirm = cleanup_commands.add_parser(
        "confirm-exclusion", allow_abbrev=False, help="Record an existing library keeper without queuing cleanup"
    )
    confirm.add_argument("review_id", type=_positive)
    confirm.add_argument("--snapshot", required=True, help="review_snapshot from cleanup reviews")
    confirm.add_argument("--keep", required=True, type=_md5, metavar="MD5")
    confirm.add_argument("--prior-review", type=_positive, help="Earlier completed pair that kept the excluded file")
    decide = cleanup_commands.add_parser("decide", help="Keep explicit MD5s and queue the other reviewed files")
    decide.add_argument("review_id", type=_positive)
    decide.add_argument("--snapshot", required=True, help="review_snapshot from cleanup reviews")
    decide.add_argument("--keep", nargs="+", required=True, metavar="MD5")
    undo = cleanup_commands.add_parser("undo", help="Undo a decision before cleanup starts")
    undo.add_argument("review_id", type=_positive)
    selection = parser.add_mutually_exclusive_group()
    task_argument = selection.add_argument(
        "--task", metavar="NAME", help="Task name to automatically run, then exit; see --list-tasks")
    task_argument.completer = argcomplete.ChoicesCompleter(task_names)
    selection.add_argument("--list-tasks", action="store_true", help="List available task names without starting the runtime")
    parser.add_argument("--limit", type=_positive, help="Optional candidate limit; metadata extraction counts publications, evaluation counts files")
    parser.add_argument("--per-mime-limit", type=_positive, help="Non-PDF extraction: deterministic cohort cap per MIME")
    parser.add_argument("--only-md5", action="append", type=_md5, default=[], metavar="MD5",
                        help="Extraction/previews: restrict to these sources; repeat for a cohort")
    parser.add_argument("--retry-known-failures", action="store_true",
                        help="Extraction/previews: explicitly retry known failures; extraction also retries deferred results")
    argcomplete.autocomplete(parser)
    args = parser.parse_args(arguments)
    if args.command == "export-library":
        if (args.task is not None or args.list_tasks or args.limit is not None or args.per_mime_limit is not None
                or args.only_md5 or args.retry_known_failures):
            parser.error("export-library takes no task or source options")
        from app.modules.library.runtime.run_site_export import execute_standalone
        raise SystemExit(execute_standalone())
    if args.list_tasks:
        for item in sorted(descriptors, key=lambda item: item.name):
            print(f"{item.name:<25} {item.title}")
        return
    source_controls = args.per_mime_limit is not None or args.only_md5 or args.retry_known_failures
    if source_controls and (args.command is not None or args.task is None):
        parser.error("Source cohort/retry options require an explicit --task")
    if args.command is None and args.task is not None:
        descriptor = next((item for item in descriptors if args.task in {item.name, item.task_id}), None)
        if descriptor is None:
            parser.error(f"Unknown task: {args.task}. Available names: {', '.join(task_names)}")
        args.task = descriptor.task_id
        try:
            validate_task_options(descriptor, launch_options(args))
        except ValueError as exc:
            parser.error(str(exc))
    if args.command == "scan":
        if args.task is not None or args.limit is not None:
            parser.error("Use scan next --pages for scan operations")
        scans.execute(args)
        return
    if args.command == "cleanup":
        try:
            if args.cleanup_command == "archive-batch":
                from app.modules.maintenance.archive_batch import run_archive_batch
                from app.modules.maintenance.tasks import ARCHIVE_BATCH_TASK_ID
                descriptor, = build_descriptors((ARCHIVE_BATCH_TASK_ID,))
                raise SystemExit(run_archive_batch(args, descriptor))
            if args.cleanup_command == "archive":
                from app.modules.maintenance.archive_cli import execute_archive
                execute_archive(args)
            else:
                from app.modules.library.cleanup_cli import execute
                execute(args)
        except Exception as exc:
            from app.task_runtime.logging import redact
            parser.exit(2, f"Cleanup failed: {redact(exc)}\n")
        return
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        parser.exit(2, "Manzara execution requires an interactive terminal. Use --help for options.\n")
    try:
        import asyncio

        from app.artifacts import cache_dir
        from app.cli.terminal import Terminal
        from app.modules.library.preview_detection import configure_detector_environment
        configure_detector_environment(cache_dir("downloaded-models", "huggingface"))
        exit_code = asyncio.run(Terminal(args, build_descriptors).run())
        if exit_code:
            parser.exit(exit_code)
    except ImportError as exc:
        parser.exit(2, f"CLI dependency unavailable ({exc.name}); install requirements.txt.\n")
    except KeyboardInterrupt:
        parser.exit(130)
