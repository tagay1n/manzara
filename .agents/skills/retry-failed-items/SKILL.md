---
name: retry-failed-items
description: Find and reset terminal local failures for Manzara extract_metadata, evaluate_metadata and normalize_personalities so eligible items return to processing queues. Use for explicit retry or failure inventory requests for these tasks.
---

# Retry failed items

Follow the [repository rules](../../../AGENTS.md). Use the selected private YAML through `app.runtime_config.config_text("local_state_path")` to locate the existing SQLite database. Work from the repository root with its Python environment. Check the database exists and its schema matches `LOCAL_STATE_SCHEMA_VERSION` in `app/local_state.py` before writing. Never initialize or recreate it during recovery.

## Identify terminal failures

Use the current retry contracts in [metadata](../../../app/modules/library/guidance/metadata.md#retry-state-and-output) and [personality normalization](../../../docs/personality-normalization.md#checkpoints-and-review). Verify predicates against the current runners before mutation.

| CLI task | SQLite table | Selection |
| --- | --- | --- |
| `extract_metadata` | `ai_item_checkpoints` | `flow_id = 'library.metadata_extract.catalog.v1' AND status = 'terminal'` |
| `evaluate_metadata` | `ai_item_checkpoints` | `flow_id = 'library.metadata_evaluate.catalog.v1' AND status = 'terminal'` |
| `normalize_personalities` | `operational_items` | `scope = 'library.personality_normalization' AND json_extract(payload_json, '$.state') = 'failed' AND json_extract(payload_json, '$.retryable') = 0` |

Metadata uses source-specific checkpoint IDs. Count checkpoint rows and distinguish them from unique publications or files. Personality IDs are raw names. Inspect failure reasons and model attempts. Durable PostgreSQL personality conflicts require explicit review and are outside the local retry reset. Normal discovery still enforces domain eligibility.

## Reset

1. Default to all three tasks unless the owner specifies a subset. For an inventory request, only read and report. An explicit reset request authorizes the scoped local mutation.
2. Ensure affected tasks are idle, including other workers using the same local database. If running, wait for a safe stop before editing checkpoints.
3. Use an immediate SQLite transaction (`LocalStateStore.connect(immediate=True)`) and select matching rows again within it. Save original selected rows to a private, timestamped JSON artifact under configured `artifacts_root` before deleting them. Retain the snapshot as failure and recovery evidence, including `recovered_response` and `previous_failure`.
4. Delete only selected keys with the same terminal predicates. Removing metadata checkpoints clears model exclusions and terminal status together. Removing local personality checkpoints clears the failed state and its model exclusions together. Leave other rows and durable catalog decisions intact. Verify affected row counts and remaining matching counts within the transaction; roll back on mismatch.
5. Report per-task counts found, reset and remaining, alongside the private snapshot path. Explain that normal discovery will reconsider reset items if still eligible. Stop after reset and verification. Start processing tasks only if requested.
