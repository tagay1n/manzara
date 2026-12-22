# Private duplicate review

Use the same [identity, comparison and retention rules](copies.md) for every lead. Only the ISBN queue has an automatic keep-all decision. A suspected duplicate found by title, content or other evidence needs no ISBN review row.

## Separate private comparisons from public discovery

- Require `catalog_documents.complete IS TRUE` on both sides of every comparison. Apply it in PostgreSQL before loading metadata, grouping candidates, reusing historical evidence or opening files. Ignore incomplete files even when indexed, previously reviewed or paired with a complete copy. Withdraw any recommendation that relies on them.
- Within that set inspect pending ISBN candidates and direct matches to a duplicate lead. Restricted, excluded or unreviewed peers may qualify privately. Keep [public eligibility](eligibility.md) unchanged for membership, edition selection for readers, coverage, gap resolution, the public review index and collection checkpoints.
- Before using evidence, retrieving a file or saving, recheck completeness, MD5, publication, revisions, `inclusion` and `catalog_documents.restricted` in PostgreSQL. Only explicit false means unrestricted. Defer missing files, merged identities, unknown restrictions and [active cleanup](../../../../app/catalog/cleanup_eligibility.py). The review snapshot alone cannot establish current eligibility.
- Start with catalog, Gemini and upstream evidence. When necessary, use the [verified cache and private storage procedure](../../../../docs/document-normalization.md#retrieve-the-original) with the private checks above. Keep files, renderings and evidence private. Never send restricted content or locations to external services. An inaccessible original leaves dependent comparisons unresolved.
- Save private comparisons separately under the collections artifact root. Reference existing pair evidence by sorted MD5s. Do not copy restricted facts into public findings or change restrictions, inclusion, selection, metadata or storage. A private keeper recommendation confers no public eligibility.

## Discover ISBN groups

The [discovery command](../../../../docs/document-cleanup.md#review-commands) reads the live catalog independently of GitHub. Never run scheduled cleanup preparation or Sync for ISBN review.

- For a new full, incremental or dedicated investigation with saves authorized, run `python -m app cleanup discover-isbn --apply` once before freezing the scope. It refreshes candidate groups only. It cannot queue removals. Check for pending work even when no new groups were created.
- For explicitly read-only investigations use `python -m app cleanup discover-isbn` without `--apply`. Review the returned ISBN and MD5 sets without saving. A status request only reads saved progress. On resume use the frozen inventory and reconcile live decisions without appending new work.
- For a saved investigation, read the pending groups in `library_isbn_duplicate_reviews` with the query below. Apply the remaining private checks to every candidate before inspection.

```sql
SELECT r.review_id,
       array_agg(DISTINCT d.md5 ORDER BY d.md5) FILTER (WHERE d.complete IS TRUE) AS candidates,
       bool_and(d.complete IS TRUE AND (item->'full' = 'true'::jsonb) IS TRUE) AS whole_review
FROM library_isbn_duplicate_reviews r
CROSS JOIN LATERAL jsonb_array_elements(r.candidates_json) AS entry(item)
LEFT JOIN catalog_documents d ON d.md5 = item->>'md5'
WHERE r.status = 'pending'
GROUP BY r.review_id
HAVING count(DISTINCT d.md5) FILTER (WHERE d.complete IS TRUE) >= 2
ORDER BY r.review_id
```

Skip groups with fewer than two complete files. If a stale or mixed group remains, leave it pending until a fresh discovery and recheck. Never pass a subset to a decision command. Only for a whole, eligible review compute [review_snapshot](../../../../app/repositories/document_cleanup.py) on the original stored `candidates_json` before enrichment. Never print raw candidate records or source paths in reports.

- Freeze in-scope review IDs, eligible MD5s and available snapshot tokens. A full or dedicated ISBN investigation covers all pending groups in scope. For new-only runs take newly eligible groups or members since the last completed inventory plus direct matches to arrivals. With no ISBN baseline, include direct matches, record the remaining backlog separately and establish a baseline. Never treat the whole backlog as new.
- On resume reconcile frozen IDs with live status. Skip decided and superseded reviews. Recheck changed snapshots and reuse unaffected comparisons. Preserve pending owner decisions without repeating investigation. Capture new arrivals in a later scope. PostgreSQL owns decision status. The manifest only bounds work and links evidence.
- Use [catalog grouping](../../../../app/modules/library/isbn_reviews.py) and [ISBN comparison keys](../../../../app/catalog/isbn.py) for lookups, including equivalent ISBN-10 and ISBN-13 values. Preserve observed identifiers. Disregard legacy keeper hints. A complete PDF can share an ISBN with a different work or format.

## Decide the whole group

1. Establish work, role, volume, issue, edition, printing and format independently. Preserve unrelated works, textbooks and companions, separate parts, different editions and alternate formats. Check [schoolbook collisions](../knowledge/educational-series.md) and [shared volume identifiers](../knowledge/disambiguation.md). Shared printed numbers alone warrant no metadata correction.
2. Compare plausible duplicates within each unit. A textbook, its workbook and another scan of the textbook require a direct comparison of the two textbook scans. Keep the workbook independently. Never infer equivalence through overlapping ISBNs. Check every proposed redundant file directly against its keeper.
3. Check other pending and decided groups sharing these MD5s before saving. A keep-all decision can block a future conflicting removal. Hold affected groups if a shared file might be retired elsewhere, a decision conflicts or evidence is incomplete. Never undo prior decisions automatically.
4. Record the review ID, available snapshot, eligible candidate MD5s, decisive evidence, comparison coverage, sharing status, proposed keepers and alternatives in private batch evidence. Promptly [record discrepancies for discussion](../../../../docs/document-normalization.md#metadata-discrepancies-for-owner-review), including ISBNs copied from another edition or conflicts between the imprint and catalog. Carry unresolved proposals forward and distinguish them from verified corrections. Defer any decision dependent on a disputed field.
5. **Only when the entire snapshot still qualifies and every candidate is proven worth retaining** and the investigation permits saves, run `python -m app cleanup keep-all REVIEW_ID --snapshot REVIEW_SNAPSHOT`. Verify the exact kept set, zero queued removals and decided status. On stale facts, conflict or an uncertain result, read back the review and defer unresolved work. Never substitute `cleanup decide`, issue direct updates or silently retry against a fresh snapshot.
6. Leave groups containing proposed removals, unresolved comparisons or material quality losses pending. Present them by reason with review IDs, proposed keeper and affected MD5s, supporting evidence and the decision needed. Any exclusion, archive or removal requires separate approval. Report total groups, keep-all decisions, pending recommendations and blockers separately from public file coverage. Read-only and status requests never save decisions.
7. After explicit owner approval, close an already excluded duplicate pair with [confirm-exclusion](../../../../docs/document-cleanup.md#review-commands) using the reviewed included keeper. If the owner explicitly resolved a conflict with a completed historical pair, supply that earlier review ID. Verify the retained MD5, unchanged inclusion and history, and zero queued removals. Keep any archive work separate.
