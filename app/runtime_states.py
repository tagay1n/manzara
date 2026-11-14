"""Shared persisted run states and task-summary outcome precedence."""

from __future__ import annotations

from typing import Literal

TaskOutcome = Literal["failed", "stopped", "deferred", "completed"]


def resolve_task_outcome(*, failed: bool = False, stopped: bool = False, deferred: bool = False) -> TaskOutcome:
    """Keep failures visible when a safe stop or deferred work also occurs."""
    if failed:
        return "failed"
    if stopped:
        return "stopped"
    if deferred:
        return "deferred"
    return "completed"


TASK_RUN_STATUS_STARTING = "starting"
TASK_RUN_STATUS_RUNNING = "running"
TASK_RUN_STATUS_STOPPING_GRACEFUL = "stopping_graceful"
TASK_RUN_STATUS_STOPPED = "stopped"
TASK_RUN_STATUS_COMPLETED = "completed"
TASK_RUN_STATUS_FAILED = "failed"

TASK_RUN_ACTIVE_STATUSES = (
    TASK_RUN_STATUS_STARTING,
    TASK_RUN_STATUS_RUNNING,
    TASK_RUN_STATUS_STOPPING_GRACEFUL,
)
