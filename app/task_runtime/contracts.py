"""Transport-independent task registration and execution contracts."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from threading import Event
import re
from typing import Any, Callable

from app.task_runtime.logging import RunLogSink
from app.task_settings import OPTION_BOUNDS, TASK_SETTINGS, validate_setting_options


@dataclass(frozen=True)
class RunOptions:
    limit: int | None = None
    per_mime_limit: int | None = None
    retry_known_failures: bool = False
    only_md5s: tuple[str, ...] = ()
    metadata_response_timeout_seconds: int | None = None
    metadata_first_pages: int | None = None
    metadata_last_pages: int | None = None
    personality_response_timeout_seconds: int | None = None

    def __post_init__(self) -> None:
        if self.limit is not None and (
            isinstance(self.limit, bool) or not isinstance(self.limit, int) or self.limit < 1
        ):
            raise ValueError("limit must be a positive integer or unset")
        if self.per_mime_limit is not None and (
            isinstance(self.per_mime_limit, bool) or not isinstance(self.per_mime_limit, int) or self.per_mime_limit < 1
        ):
            raise ValueError("per_mime_limit must be a positive integer or unset")
        if not isinstance(self.retry_known_failures, bool):
            raise ValueError("retry_known_failures must be a boolean")
        if not isinstance(self.only_md5s, tuple) or any(
            not isinstance(md5, str) or re.fullmatch(r"[0-9a-f]{32}", md5) is None for md5 in self.only_md5s
        ):
            raise ValueError("only_md5s must be a tuple of lowercase source MD5s")
        validate_setting_options(self)

    def as_dict(self) -> dict[str, Any]:
        values = {"limit": self.limit}
        if self.per_mime_limit is not None or self.retry_known_failures or self.only_md5s:
            values.update(per_mime_limit=self.per_mime_limit, retry_known_failures=self.retry_known_failures,
                          only_md5s=list(self.only_md5s))
        for name in OPTION_BOUNDS:
            if getattr(self, name) is not None:
                values[name] = getattr(self, name)
        return values


@dataclass
class RunContext:
    db: Any
    task_id: str
    panel_id: str
    run_id: int
    options: RunOptions
    stop_event: Event
    log: RunLogSink
    progress: Callable[..., None]
    artifact: Callable[[dict[str, Any]], None]

    def should_stop(self) -> bool:
        return self.stop_event.is_set()


@dataclass(frozen=True)
class TaskRegistration:
    """Code-owned metadata and a handler resolved by the composition boundary."""

    task_id: str
    name: str
    title: str
    group: str
    group_id: str
    handler_module: str
    supported_options: frozenset[str] = frozenset({"limit"})
    interactive: bool = True

    @property
    def requires_full_inventory(self) -> bool:
        return "limit" not in self.supported_options


@dataclass(frozen=True)
class TaskDescriptor:
    task_id: str
    name: str
    title: str
    group: str
    group_id: str
    execute: Callable[[RunContext], dict[str, Any]] = field(repr=False)
    supported_options: frozenset[str] = frozenset({"limit"})

    @property
    def requires_full_inventory(self) -> bool:
        return "limit" not in self.supported_options


def validate_task_options(task: TaskDescriptor, options: RunOptions) -> None:
    """Validate capabilities before creating a run; registrations own option policy."""
    allowed = task.supported_options | {setting.option for setting in TASK_SETTINGS.get(task.task_id, ())}
    invalid = [item.name for item in fields(options)
               if getattr(options, item.name) != item.default and item.name not in allowed]
    if "limit" in invalid:
        raise ValueError(f"{task.title} requires the complete inventory; clear the candidate limit")
    if invalid:
        raise ValueError(f"{task.title} does not support: " + ", ".join(name.replace("_", " ") for name in invalid))
