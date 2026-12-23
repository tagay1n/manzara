# Finite category review

Use one worker, one open scope and private storage under `artifacts_root/durable/library/categories/`. PostgreSQL owns completed judgments. Stop on missing schema or missing referenced evidence. Never reconstruct reviews from assignments or substitute local SQLite.

## Choose a mode

- **Design taxonomy** freezes an inventory for [vocabulary design](taxonomy.md). It earns no publication coverage. Reuse an existing draft pending approval.
- **Start** freezes eligible unreviewed publications. Repeated starts resume or report completion. **Continue** resumes unfinished work only. When closed, report and stop.
- **New** takes one fresh inventory after closure. Queue missing publication keys only, respecting parked work. A new copy of a reviewed publication never reopens it. Without a baseline label this the first pass.
- **Status** reads dated manifests and committed references without discovery, downloads or writes. **Recommendations** and **uncertain** show saved findings read-only. Recheck selected cases, omit withdrawn cases and flag stale changes without automatically reopening them.
- **Reassess** freezes only named cases or concrete contradictory evidence with a reason and prior batch UUID. Record a new contradiction once for targeted follow-up. Never recursively grow the current scope.
- **Apply** follows [approved changes](taxonomy.md#apply-selected-changes). With no explicit mode and no open work, use design if needed, otherwise new.

## Report coverage

When asked about the initial pass, compare distinct publication IDs in the dated inventory with the saved review scopes and PostgreSQL judgments. Report publications outside those scopes separately from withdrawals, deferrals and blocked work inside them. Distinguish completed judgments from applied changes. A closed periodicals scope covers only its frozen targets. Keep the original inventory date visible and avoid estimating current eligibility from historical counts.

## Freeze and finish

In one short repeatable-read read-only transaction use [eligible files](eligibility.md). Group by publication ID. Prioritize inconsistent collections, missing assignments, broad branches and remaining titles. Group related targets together and break ties by stable ID. Deduplicate multiple memberships. Never contact providers during discovery.

Before investigation atomically save `scopes/<UUID>/manifest.json` with mode, time, predecessor, ordered unique targets, prior batch references and position. Keep later arrivals outside. Empty deltas require no new batches. On resume reconcile prepared batches, then read only unfinished targets. Stop at the requested limit.

- **confirmed** supports the current approved assignment. **proposed_change** identifies a specific replacement, missing assignment or new path. **uncertain** records a specific question after investigation. All three are terminal, including proposals awaiting approval.
- Park failed downloads or missing evidence in the manifest without a placeholder judgment. Carry blocks forward until evidence arrives or retry is requested. Withdraw lost eligibility. Defer concurrent changes for targeted reconciliation. No retry loop.
- Reconcile frozen total as the three committed outcomes plus blocked, deferred, withdrawn and untouched. Close at zero untouched and report coverage gaps separately. Never start the next pass automatically.

## Commit and recover

Write immutable `batches/<UUID>/evidence.jsonl` before each small commit. Include scope, publication, supporting MD5s and library batches, decisive evidence, observed revisions and paths, collection reasoning, proposed values or question, prior batch and reassessment reason. Atomically link the prepared batch in the manifest.

In a short transaction lock relied-on documents, publications, memberships, library and category judgments in stable key order. Recheck eligibility, decisive facts, category paths and prior decisions under lock. Insert only missing decisions with publication ID, outcome and evidence UUID. Replace only on reassessment matching review ID and prior UUID, updating reviewed_at. Roll back conflicting groups. Record unchanged reassessments in the manifest without rewriting equivalent rows. Never hold locks during research.

Verify exact publication and batch pairs before advancing. After interruption or uncertain commit, read the ledger first. Resume prepared uncommitted evidence only after fresh checks. A prior judgment cannot prove a reassessment committed. Ignore unreferenced drafts. Preserve prior evidence and the full baseline through targeted work. Never use metadata hashes, edits, new collection links, policy changes or vocabulary updates as rediscovery triggers.
