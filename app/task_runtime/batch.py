"""Sequential noninteractive execution using the retained task runtime."""

from __future__ import annotations

import json
import signal
import sys
import threading
import time
from contextlib import ExitStack
from typing import Any, Callable

from prompt_toolkit.utils import get_bell_environment_variable

from app.db import Database
from app.runtime_config import config_number
from app.runtime_states import TASK_RUN_STATUS_STOPPED
from app.task_runtime.contracts import RunOptions, TaskDescriptor
from app.task_runtime.logging import RunLog, log_message, write_stdout
from app.task_runtime.reporting import (
    COMPLETION_BELL_INTERVAL_SECONDS,
    completion_bell_count,
    run_outcome,
)
from app.task_runtime.session import SessionLock
from app.tasks import TaskRunner


class _ConsoleLogs:
    def __init__(self) -> None:
        self.last_output = time.monotonic()

    def __call__(self, line: str) -> None:
        write_stdout(line)
        self.last_output = time.monotonic()


def _print_status(db, run_id, started_at, last_log_output) -> None:
    run = db.get_run(run_id)
    if run is None:
        raise RuntimeError(f"Run {run_id} is missing during execution")
    now = time.monotonic()
    snapshot = {
        "kind": "task.status", "task_id": run["task_id"], "run_id": run_id,
        "status": run["status"], "elapsed_seconds": int(now - started_at),
        "seconds_since_log_output": int(now - last_log_output),
        "progress": run.get("progress") or {},
        "provider_wait": run["provider_wait"],
    }
    log_message(json.dumps(snapshot, ensure_ascii=True))


def _signal_completion(run, *, failure=None) -> None:
    if not sys.stdout.isatty() or not get_bell_environment_variable():
        return
    for index in range(completion_bell_count(run, failure=failure)):
        if index:
            time.sleep(COMPLETION_BELL_INTERVAL_SECONDS)
        write_stdout("\a")


def _run_stages(db, runner, descriptors, stop, deadline, on_result, console) -> int:
    for descriptor in descriptors:
        if stop.is_set() or time.monotonic() >= deadline:
            return 130
        started = runner.start_task(descriptor.task_id, options=RunOptions())
        run_id = started["run"]["run_id"]
        log_message(f"Starting {descriptor.task_id} run_id={run_id}")
        started_at = time.monotonic()
        console.last_output = started_at
        next_status = started_at + config_number("runtime", "status_interval_seconds", minimum=0.01)
        stopping = False
        while not runner.is_idle():
            now = time.monotonic()
            if now >= next_status:
                _print_status(db, run_id, started_at, console.last_output)
                next_status = now + config_number("runtime", "status_interval_seconds", minimum=0.01)
            if not stopping and (stop.is_set() or time.monotonic() >= deadline):
                stop.set()
                stopping = True
                log_message("Safe stop requested; finishing the current operation")
                runner.request_shutdown()
            time.sleep(config_number("runtime", "batch_poll_seconds", minimum=0.01))
        # Read after the worker exits, including artifact finalization.
        run = db.get_run(run_id)
        if run is None:
            raise RuntimeError(f"Run {run_id} is missing after execution")
        on_result(run)
        failure = runner.get_run_error(run_id)
        _signal_completion(run, failure=failure)
        if run_outcome(run, failure=failure) != "completed":
            return 130 if stop.is_set() or run["status"] == TASK_RUN_STATUS_STOPPED else 1
    return 130 if stop.is_set() else 0


def run_batch(
    settings: Any,
    descriptors: list[TaskDescriptor],
    *,
    on_result: Callable[[dict[str, Any]], None],
    preflight: Callable[[Database], None],
    budget_seconds: int | None,
) -> int:
    """Own local state and stop cooperatively between sequential task stages."""
    stop = threading.Event()
    deadline = float("inf") if budget_seconds is None else time.monotonic() + budget_seconds
    with ExitStack() as completion, ExitStack() as resources:
        # Register outside runtime resources so failures ring only after worker
        # shutdown and log draining, including start/preflight/read failures.
        completion.push(_signal_batch_failure)
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous = signal.signal(signum, lambda _signum, _frame: stop.set())
            resources.callback(signal.signal, signum, previous)
        session = SessionLock(settings.local_state_path)
        session.acquire()
        resources.callback(session.close)
        db = Database(settings.database_url, schema=settings.database_schema,
                      pool_size=settings.database_pool_size, local_state_path=settings.local_state_path)
        resources.callback(db.close)
        db.init_local_state()
        recovered = db.recover_active_runs()
        if recovered:
            log_message(f"Recovered interrupted runs: {recovered}")
        console = _ConsoleLogs()
        runner = TaskRunner(db, descriptors, log_factory=lambda task_id, _panel_id, run_id:
                            RunLog(task_id, run_id, console, sys.stdout.flush))
        resources.callback(runner.shutdown)
        if stop.is_set() or time.monotonic() >= deadline:
            return 130
        preflight(db)
        return _run_stages(db, runner, descriptors, stop, deadline, on_result, console)


def _signal_batch_failure(exc_type, exc, traceback) -> None:
    if exc_type is not None:
        try:
            _signal_completion(None, failure="Batch execution failed")
        except Exception:
            pass  # A broken terminal must preserve the original failure.
