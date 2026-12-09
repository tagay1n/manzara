"""Terminal-only emphasis; queued logs and saved results remain plain text."""

import re

from prompt_toolkit.styles import Style


CLI_STYLE = Style.from_dict({
    "selected": "bold reverse",
    "disabled": "ansibrightblack",
    "heading": "bold ansicyan",
    "info": "ansicyan",
    "activity": "ansicyan",
    "success": "bold ansigreen",
    "warning": "ansiyellow",
    "error": "bold ansired",
    "artifact": "underline ansicyan",
    "setting": "reverse",
    "text-area.prompt": "bold ansicyan",
})

_OUTCOME_STYLES = {
    "completed": "success",
    "failed": "error",
    "stopped": "warning",
    "deferred": "warning",
    "stopping_graceful": "warning",
    "starting": "activity",
    "running": "activity",
    "finalizing": "activity",
}
_LEVEL_STYLES = {
    "DEBUG": "disabled", "INFO": "info", "WARNING": "warning",
    "WARN": "warning", "ERROR": "error", "CRITICAL": "error",
}
_LOG_LINE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00 \| )"
    r"(DEBUG|INFO|WARNING|WARN|ERROR|CRITICAL)( \| )"
    r"((?:run_id=\d+ task_id=[\w.]+|startup) \| )?(.*)$"
)
_SUMMARY_HEADING = re.compile(
    r"^(Summary · )?(Completed|Failed|Stopped|Deferred|Starting|Running|Finalizing)( · .*)$"
)
_COUNTER = re.compile(r"(?:^| · )([a-z][a-z ]*: )([0-9][0-9,]*)(?= · |\n?$)")
_COUNTER_STYLES = {
    **dict.fromkeys(("failed", "terminal", "corrupted"), "class:error"),
    **dict.fromkeys(("deferred", "source deferred", "quota deferred", "service deferred",
                     "review required", "unresolved count", "conflicting groups"), "class:warning"),
    **dict.fromkeys(("succeeded", "ready", "already complete"), "class:success"),
}
_ERROR_PREFIXES = (
    "Error:", "Startup failed:", "Start/stop failed:", "Safe stop recording failed:",
    "Runtime read failed:", "Failed to read final result", "Terminal output failed:",
    "Could not save CLI ",
)
_WARNING_PREFIXES = ("Safe stop requested;", "Recovered interrupted runs:", "Work remains deferred;")
_ARTIFACT_PREFIXES = ("Workspace:", "Items:", "Proposals:", "Artifact:")


def outcome_style(outcome: str) -> str:
    return "class:" + _OUTCOME_STYLES.get(outcome, "info")


def _line_fragments(line: str) -> list[tuple[str, str]]:
    # Recognize the shared formatter only to decorate it, never to derive results.
    log = _LOG_LINE.fullmatch(line.rstrip("\n"))
    if log:
        timestamp, level, separator, context, message = log.groups()
        style = "class:" + _LEVEL_STYLES[level]
        return [("class:disabled", timestamp), (style, level),
                ("class:disabled", separator + (context or "")),
                (style if level != "INFO" else "", message + ("\n" if line.endswith("\n") else ""))]
    heading = _SUMMARY_HEADING.fullmatch(line.rstrip("\n"))
    if heading:
        prefix, outcome, details = heading.groups()
        return [(outcome_style(outcome.lower()), (prefix or "") + outcome),
                ("bold", details + ("\n" if line.endswith("\n") else ""))]
    if line.startswith(_ARTIFACT_PREFIXES):
        label, separator, path = line.partition(": ")
        return [("bold", label + separator), ("class:artifact", path)]
    if line.startswith(_ERROR_PREFIXES) or re.match(r"^/[a-z]+ failed:", line):
        return [("class:error", line)]
    if line.startswith(_WARNING_PREFIXES):
        return [("class:warning", line)]
    if line.startswith("Defaults saved · "):
        return [("class:success", line)]
    fragments = []
    offset = 0
    for counter in _COUNTER.finditer(line):
        label, value = counter.groups()
        name = label.removesuffix(": ")
        style = _COUNTER_STYLES.get(name, "bold") if value.strip("0,") else "bold"
        fragments.extend([("", line[offset:counter.start(1)]), (style, label + value)])
        offset = counter.end()
    fragments.append(("", line[offset:]))
    return fragments


def transcript_fragments(text: str) -> list[tuple[str, str]]:
    """Decorate already-redacted text without interpreting markup or ANSI input."""
    return [fragment for line in text.splitlines(keepends=True) for fragment in _line_fragments(line)]
