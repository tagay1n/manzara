"""One registry for deterministic command dispatch, completion, and help."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Command:
    name: str
    description: str
    handler: str
    arguments: tuple[str, ...] = ("",)


COMMANDS = (
    Command("task", "Select a task", "_select_task"),
    Command("run", "Start/resume the selected task", "_start"),
    Command("stop", "Stop safely and keep Manzara open", "_stop"),
    Command("settings", "Edit and save the selected task's defaults", "_settings"),
    Command("history", "Inspect the selected task's recent runs", "_history"),
    Command("summary", "Print the current run or latest saved summary", "_summary"),
    Command("gemini", "Show compact Gemini key exhaustion counts", "_gemini"),
    Command("reset", "Clear Gemini key exhaustion", "_reset"),
    Command("help", "Print commands and keyboard guidance", "_help"),
    Command("quit", "Stop safely, drain output, and exit", "_quit"),
)
COMMAND_BY_NAME = {command.name: command for command in COMMANDS}


def parse_command(text: str) -> tuple[Command | None, str]:
    parts = text.strip().split(maxsplit=1)
    if not parts:
        return None, ""
    command = COMMAND_BY_NAME.get(parts[0][1:]) if parts[0].startswith("/") else None
    argument = parts[1].strip() if len(parts) > 1 else ""
    if command is None or argument not in command.arguments:
        return None, argument
    return command, argument


def help_text() -> str:
    commands = "\n".join(f"  /{command.name:<10} {command.description}" for command in COMMANDS)
    return ("Manzara commands\n" + commands + "\n\n"
            "  / opens command completion; arrows select, Enter chooses, Tab completes.\n"
            "  Outside pickers: Up/Down recall commands; valid slash commands survive restarts (latest 1,000).\n"
            "  Down past the newest restores your draft. Launch remembers the selected task.\n"
            "  --task NAME automatically runs a task, then exits (0 for completed/empty work).\n"
            "  --list-tasks lists the short names also shown in /task.\n"
            "  Task/history pickers: type to search; Esc dismisses.\n"
            "  Settings: Tab changes focus; Up/Down adjusts; Enter advances; Ctrl-S saves; Esc cancels.\n"
            "  Save defaults updates the selected private YAML; task settings survive restarts.\n"
            "  Extract metadata: response timeout (up to 900s), first pages, and last pages.\n"
            "  Ctrl-C: stop work and stay; press again while stopping/exiting to force exit.\n"
            "  At idle: Ctrl-C clears input, or exits when input is empty.\n"
            "  Completed, stopped, and deferred tasks ring once; failures (including start failures) twice.\n"
            "  PROMPT_TOOLKIT_BELL=false disables task bells; sound depends on terminal settings.\n"
            "  New interactive logs live only in terminal scrollback; saved summaries use /history.")
