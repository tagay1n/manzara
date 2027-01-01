# Finite publisher reviews

Use [PostgreSQL revision 0086](../../../../docs/database-reference.md#primary-tables-and-fields) in the configured schema and [private storage](../../../../docs/operations.md#local-storage) under `artifacts_root/durable/library/publishers/`. Read the [eligibility and subject query](eligibility.md) first. Use one worker and one open scope. Stop on a missing schema or missing referenced batch. Never reset coverage, substitute SQLite or reconstruct a judgment from absence.

## Select the request

| Request | Action |
| --- | --- |
| Start | Establish the first eligible inventory. Reconcile [previous decisions](methodology.md#carry-forward-work) before investigating gaps. Repeated starts resume or report completion. |
| Continue | Resume the open manifest. If closed, report its result and stop. Never start discovery on continue. |
| New | With no open pass, take one current catalog snapshot. Compare keys to the ledger and last closed manifest. Queue only unreviewed work and targeted follow-ups. Respect parked subjects even without review rows. If there is no baseline, use start and label it as such. |
| Status | Read saved scope counts, ledger commitments and batch references. Report the date. No discovery, source reads or writes. |
| Uncertain / recommendations | Show saved questions or proposed changes read-only. Recheck eligibility and proposed values for selected cases. Omit withdrawn cases and flag conflicting facts without reopening the decision. |
| Reassess | Freeze only selected cases or specific new evidence. Include the prior batch UUID and reason for each selected subject. |
| Apply | Follow the [correction rules](methodology.md#apply-requested-changes) for current recommendations covered by standing or explicit approval. |

With no mode, resume an open scope, otherwise check for new work. Finish or report an open pass before taking another snapshot. A queue-specific request leaves other queues untouched. Keep their outstanding targets separately, never advance their baseline from a partial scope.

## Freeze a bounded workload

1. Use one short read-only repeatable-read inventory transaction. Discover through subject keys and review references only. Never fetch documents, run OCR, contact providers or search the web during discovery. Compare each **(kind, ID)** independently. A missing row is unreviewed. Any committed outcome is complete.
2. Keep the last closed inventory per queue as a compact key list with exceptions for blocked, deferred and unfinished keys. Drop withdrawn subjects from current coverage. If a subject returns with a matching decision, reuse it. Carry unmatched gaps forward, including earlier unfinished work. Preserve the last full baseline through reassessments.
3. Save `scopes/<UUID>/manifest.json` atomically before research. Include mode, time, predecessor, frozen ordered unique targets with prior evidence UUID or null, and batch references. Link supporting MD5s through publication keys. On an empty delta report zero and stop without creating review rows or empty evidence batches.
4. Work through targets once in deterministic order, grouping work for a publication together. At a requested limit save the position and stop. On resume read only unfinished targets and verify commits since the last saved position. Do not rediscover the inventory. Keep later arrivals outside this scope.
5. Use older matches as lookup context. Only an explicit contradiction or new decisive evidence can reopen a matching older decision. Save the affected key and trigger (origin key and evidence reference) once for targeted follow-up. Deduplicate against prior triggers and the current target list. Never recursively grow the current scope or bounce a decision between queues.

## Finish each investigation once

- `confirmed` means the current fact or intentional absence is supported. `proposed_change` requires a concrete correction. `uncertain` requires an actual investigation with a specific unresolved question. **All three are terminal for the reviewed key.** A proposal awaiting approval stays on the recommendations list. An uncertainty stays on the discussion list.
- A missing source, failed download or withheld shared inspection is unfinished work. Record its key and reason once in the private manifest. Do not write a placeholder review. Park it across passes until the needed evidence arrives or the owner requests a retry. Carry blocks forward even when the next delta is empty.
- If eligibility disappears, withdraw the subject. If inputs or a previous judgment change concurrently, defer the affected draft. Compare the current decision before queuing any later work. No retry loop.
- Reconcile the frozen total per queue as confirmed, proposed, uncertain, blocked, deferred, withdrawn and untouched. Count each key once. Close when untouched reaches zero. Report blocked and deferred coverage separately from finished investigations. Distinguish a closed pass from full coverage. Never automatically launch another pass.

## Save and recover

Write compact immutable `batches/<UUID>/evidence.jsonl` before committing a small group. Include scope, key, outcome, decisive evidence locator, concise reason, proposed values or question, and prior batch reference where relevant. Reuse shared page notes by reference. Link the prepared batch in the manifest atomically. Keep private evidence and manifests out of Git.

In a short transaction lock affected subjects, library decisions and supporting publication/document rows in stable order. Recheck the file gate, decisive facts used in this batch and previous review under lock. Insert a missing decision only if still absent. For replacement require the expected review ID and prior batch UUID. A conflict rolls back the affected group. Release locks before research. Save only the subject key, outcome and batch UUID. PostgreSQL generates the review ID and timestamp. Set `reviewed_at = CURRENT_TIMESTAMP` on a real update. Skip equivalent writes. Never put inventory, diagnostics, attempts, prose, source payloads, counters or history in PostgreSQL.

After commit, reconcile exact key and batch UUID pairs before advancing the manifest. On interruption or uncertain commit, read the ledger first. Resume a prepared but uncommitted decision from its evidence after fresh checks. Ignore unreferenced drafts. An earlier decision alone cannot prove that a forced reassessment completed. Record an explicit unchanged reassessment in the scope manifest without rewriting its row. Only committed outcomes count as reviewed. A read-only request advances nothing.
