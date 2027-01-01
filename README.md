# Manzara

Tatar-language content operations through an inline terminal CLI and GitHub Actions. Durable catalog data lives in PostgreSQL; local orchestration uses SQLite. Web pages and HTTP APIs are retired.

## Setup and launch

Use Python 3.12+ and an initialized PostgreSQL catalog. Copy the masked structure of [config.example.yaml](config.example.yaml) to gitignored `config.yaml` and fill the required settings. `MANZARA_CONFIG_PATH` selects another explicit YAML file; environment variables do not override its values. [Operations](docs/operations.md#runtime-configuration) covers configuration and separate database bootstrap.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m app
```

Interactive execution requires a terminal. `--help` and `--list-tasks` need no configuration. Launch without `--task` restores the last selected task, including tasks selected without running them, and waits for `/run`. YAML `terminal.initial_task` supplies the default when there's no saved registered task. `--task NAME` overrides and updates the selection, automatically starts that task after initialization, then exits after worker finalization and output drain. Completed runs, including an empty queue, exit 0; failed/deferred runs or startup failures exit 1; safely stopped runs exit 130. Interactive runs started with `/run` stay open after completion. [Saved task defaults](docs/operations.md#saved-task-defaults) explains how launch flags and saved settings interact.

```bash
python -m app --list-tasks
python -m app --task extract_metadata
python -m app --task extract_metadata --limit 100
```

To publish the full Library while another CLI owns the local runtime, run `.venv/bin/python -m app export-library`. This [standalone export](app/modules/library/guidance/site-export.md#standalone-export) also works without a terminal.

| Task name | Contract / controls |
| --- | --- |
| `normalize_personalities` | [Personality normalization](docs/personality-normalization.md) |
| `extract_non_pdf` | [Documents](app/modules/library/guidance/documents.md#extraction-and-publication); `--per-mime-limit`, repeated `--only-md5`, `--retry-known-failures` |
| `book_previews` | [Previews](app/modules/library/guidance/documents.md#sources-and-previews); repeated `--only-md5`, `--retry-known-failures` |
| `export_library` | [Static export](app/modules/library/guidance/site-export.md); complete inventory |
| `extract_metadata` | [Metadata](app/modules/library/guidance/metadata.md); extracts publications without metadata and finishes when no runnable work remains; admin-validated metadata is protected; limit counts publications |
| `evaluate_metadata` | [Library selection](app/modules/library/guidance/metadata.md#evaluation-evidence-and-validation) uses extracted and upstream metadata for pending inclusion decisions and private [category suggestions](.agents/skills/categories/SKILL.md). The limit counts files. |

Task names are also shown in `/task`. Remaining internal task IDs stay stable for saved YAML settings, history, checkpoints, and scheduled runners; `--task` also accepts those IDs.

For [finite scan restoration](docs/scan-restoration.md), use `python -m app scan status` or the [scan-restoration skill](.agents/skills/scan-restoration/SKILL.md). The noninteractive scan commands cover page review, PDF assembly, per-book replacement and archive recovery.

Use [`scan split-issues`](docs/scan-restoration.md#separate-newspaper-issues) to prepare individual PDFs from a reviewed compilation.

For Bash (4.2+) or Zsh, enable [argcomplete](https://kislyuk.github.io/argcomplete/) in the current shell after installing requirements:

```bash
source .venv/bin/activate
eval "$(activate-global-python-argcomplete --dest=-)"
# Bash: override any previously loaded Python completion rule.
complete -o default -o bashdefault -F _python_argcomplete_global python python3
```

For Zsh, initialize its completion system first with `autoload -Uz compinit && compinit` and omit the Bash-only `complete` command. Then type `python -m app --task extract_` and press Tab to complete task names. Shell completion and task listing read only code registrations; they do not load private YAML, initialize runtime stores, apply migrations, or start tasks. Repeat the activation in each new shell where completion is wanted. If adding the hook to `.bashrc`, place the explicit `complete` registration after it and after other completion setup; activate the project virtual environment before completing CLI arguments.

Complete-inventory tasks reject candidate limits.

Unlimited Extract metadata checks again from the start after a pass with a successful save or review proposal. A pass without either ends the task; it does not wait for new documents or deferred retries to become eligible. The CLI returns to idle for interactive runs or exits for `--task` runs. Temporary rate limits during processing retain shared cooldowns and resume automatically; a per-item retry budget defers that publication while others continue. A positive candidate limit and evaluation retain a single pass.

Daily cleanup preparation and Yandex Sync use `python scripts/run_daily_maintenance.py`. Backblaze transfer uses its separate GitHub workflow. Neither is an interactive task. See [scheduled operations](docs/operations.md#scheduled-sync-and-cleanup) and [cleanup review commands](docs/document-cleanup.md).

For reviewed duplicate files, run `python -m app cleanup archive-batch NAME` to preview a [resumable duplicate batch](docs/document-cleanup.md#run-a-duplicate-batch). Permanent retirement requires `--apply`.

## Controls and lifecycle

| Command | Behavior |
| --- | --- |
| `/task` | Search/select a task without starting it; up to ten rows visible |
| `/settings` | Edit the selected task's defaults while idle, including its candidate limit, response deadline, or evidence pages where supported |
| `/run` | Start/resume selected task |
| `/stop` | Stop safely and remain open |
| `/history` | Inspect selected task's latest 20 runs |
| `/summary` | Show foreground run or latest saved summary |
| `/gemini` | Show configured key/account counts and exhaustion counts per model |
| `/reset` | Clear exhaustion for configured Gemini keys/models, including during a run |
| `/help` | Show commands and keyboard guidance |
| `/quit` | Stop safely, drain output, exit |

Type `/` for completion; arrows navigate, Enter chooses, Tab completes, Esc dismisses. Task/history pickers support search and scrolling; long labels wrap. Settings use Tab/Shift-Tab to move, Up/Down to adjust numbers, Enter to advance or activate a button, Ctrl-S to save, and Esc to cancel. The focused field shows units/ranges/help; invalid input keeps the form open and focuses the field. Outside pickers, Up/Down recall commands and restore unfinished input after the newest entry. Valid slash commands survive restarts, retaining the latest 1,000 entries and skipping consecutive duplicates. Unrecognized input stays in current-session recall only. Ordinary text, including `q`, is never executed as a shell command.

Terminal colors emphasize failures in red, warnings/stops/deferred work and provider waits in yellow, successful outcomes in green, and task headings/artifact paths in cyan. Timestamps and run context are subdued; nonzero failure/review counters stand out in summaries and history shows outcome colors. Text labels remain visible without color. Set `NO_COLOR=1` to disable colors; `PROMPT_TOOLKIT_COLOR_DEPTH` controls terminal color depth. Coloring happens only during interactive rendering; queued logs, saved data, JSON commands, and workflow output stay plain text.

Gemini exhaustion persists across quota-day rollover and restarts until `/reset`; requests have no midnight blackout. Reset preserves temporary cooldowns, model pauses, request spacing, leases, counters, and error history. It does not restart a finished/deferred task; use `/run` to resume. Provider errors after a reset can exhaust keys again. Both commands use local SQLite state without calling Gemini.

One foreground run owns the CLI through worker finalization and output drain. Further starts and task/settings changes are rejected; history browsing preserves foreground identity. Activity animates through discovery, provider waits, stopping, and finalization. All tasks share progress formatting: current/total with a bar when the total is known, current/? while the total is unknown, and a phase label when no item count is available. Discovery shows checked/eligible counts when available; narrow terminals omit the bar and extra detail. Runtime-read failure marks progress unavailable. Summaries distinguish completed, stopped, deferred, and failed outcomes using the same outcome rules as batch results. Every finalized task rings the terminal bell (`\a`): once for completed, stopped, or deferred work; twice, spaced apart, for failure. Cancelled starts ring once; failed starts and unavailable final results ring twice. `PROMPT_TOOLKIT_BELL=false` disables task bells in both CLI and batch execution; audibility depends on terminal settings, and broken output can prevent delivery. Batch stages use the same patterns when stdout is a terminal and emit no bells into redirected or workflow output. Batch startup/preflight/read failures ring after worker shutdown. Deferred/stopped batch stages still return nonzero and halt subsequent stages.

Ctrl-C during work requests safe stop. At idle it clears input, or exits when input is empty. A second Ctrl-C while stopping/exiting forces exit 130 and restores input mode without waiting for output; unfinished checkpoints and final summaries may be skipped. The next launch recovers interrupted runs. Slow output applies bounded backpressure while controls remain responsive; output failure requests safe shutdown and exits 1. Normal shutdown drains output.

One CLI session owns each local runtime store. Interactive startup applies pending PostgreSQL migrations and waits for completion before enabling tasks, then initializes SQLite. Migration failures keep tasks unavailable. [Database tools](docs/operations.md#database-tools) describes migration ownership and recovery; [local reset policy](docs/operations.md#local-runtime-state) governs older SQLite schemas. Tasks run sequentially, log to redacted stdout, and save JSON results under the configured artifact root for summaries/history. Provider I/O timeouts do not bound total streaming duration.

## Documentation

- [Repository rules](AGENTS.md), [implementation map](docs/architecture.md), [catalog contract](docs/catalog-model.md), [database reference for the administration service](docs/database-reference.md).
- [Operations](docs/operations.md), [backup/recovery](docs/postgres-backup-recovery.md), [Gemini runtime](docs/gemini-runtime.md).
- [Verification policy and limits](docs/verification.md), [active work](TODO.md).
