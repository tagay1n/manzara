# Shared Gemini runtime

Read when changing `app/gemini_*.py` or consumers. All calls use the shared runtime/configured model pool; never hardcode task models. Configuration uses account-to-key-list mappings, with strings or `{api_key, quota_domain}` entries; retired aliases/account lists fail.

## Scheduling and leases

Keys belong to owner accounts; quotas belong to configured Google project/domain + model. Plain keys default to independent quota domains; explicitly group keys sharing a project. Atomic SQLite claims and round-robin cursor select ready models across processes, skipping pauses/exhaustion/item exclusions. Prefer idle accounts, then least-recently-used eligible projects; independent projects under busy accounts remain usable.

One renewable owner-token lease per project spans all models; heartbeat/release are guarded and expired leases recover crashes. Configured project/model spacing advances at actual generation start after preparation/uploads under the lease. Each task sends one request at a time; lease support threads are allowed.

`gemini.runtime` configures spacing, leases, capacity waits, transient budgets and provider feedback. The rotation budget applies to one item. Hitting it defers that item. Only the shared scheduler can declare global exhaustion. Cooldowns and model pauses allow interruptible waits.

| Outcome | Shared action |
| --- | --- |
| 429 with explicit per-day evidence | Exhaust domain/model until manual `/reset` |
| Generic/RPM/TPM/rolling-spend/shared-capacity 429 | Persist cooldown; honor retry metadata or bounded exponential policy |
| Distinct-domain generic 429 threshold/window | Pause model for configured circuit duration |
| Success | Clear model generic-429 history and successful-domain cooldown history |
| Unsupported user location | Stop the task gracefully; preserve catalog facts, item checkpoints and provider health |
| Other 400 | Reject only the item |
| 5xx | Configured model pause; share bounded transient budget with transport failures |
| Authentication/configuration error | Fail task |

Exhaustion survives Pacific quota-day rollover and current-schema restarts. Rollover resets only daily attempt/success counters; requests have no midnight blackout. Temporary cooldowns and model pauses retain their normal expiry. Uploaded files receive best-effort cleanup. Shared redacted stdout logging and local provider-wait snapshots follow root/task-runtime rules.

On `User location is not supported`, discard pending content failures and stop before updating pacing, key health or the item's previous checkpoint. Finalization records the reason, releases leases and cleans up uploads. Earlier commits stand. Resume from a supported location.

### Local quota controls

- `/gemini` reports configured accounts, keys and exhausted-key counts per model from SQLite. Missing records count as no recorded exhaustion. It neither initializes state nor contacts Google.
- `/reset` clears only exhaustion flags and timestamps for configured keys and models. Cooldowns, pauses, leases, spacing, counters and history remain. Both commands work during a run. Use `/run` to resume a finished or deferred task.

## Personality queue and pacing

Personality normalization uses `run_ordered_model_pool(..., yield_on_transient=True)`: 429/5xx/transport/deadlines yield immediately after provider state is recorded, without content exclusions. Its queue owns one later turn; item-only exclusions yield while other names run, and total daily exhaustion leaves untouched work. Other consumers retain bounded same-item retry policies.

Only personality uses run-scoped `GeminiPacingPolicy` from `gemini.personality_pacing`. Increasing interval/cooldown sequences and quota/success thresholds govern slowdown, exclusive probes, escalation, and recovery. Response time counts toward spacing: the next request waits only until the configured interval has elapsed since the previous generation started, with no pacing delay if that time has already elapsed. Provider cooldowns and capacity waits can delay it further. Service failures preserve recovery progress plus shared pauses; quota/transport/timeout/neutral outcomes reset progress. Failed service probes escalate cooldowns. Content-validation failures count as provider availability without changing item semantics.

Renewable SQLite leases own admission/probes; preparation reserves admission and transport advances generation spacing. Epochs prevent pre-cooldown responses from reopening the queue. Logs/wait snapshots report transitions. Pacing persists within a run; new runs start at the configured initial interval while shared provider cooldowns remain. Stop gracefully before coordination changes; incompatible lease implementations must not overlap.

## Response deadlines

`/settings` accepts 1–900 seconds for each generation deadline.

| Task | YAML setting |
| --- | --- |
| Metadata extraction | `metadata.response_timeout_seconds` |
| Metadata evaluation | `metadata.evaluation_response_timeout_seconds` |
| Personality normalization | `gemini.request.personality_timeout_seconds` |

These settings bound generation I/O and the full response stream. Async transport cancels generation at the deadline. Timeouts are retryable and consume no content attempts. Uploads, file activation, admission, spacing and cleanup are outside the deadline. An I/O timeout alone does not bound total streaming time.
