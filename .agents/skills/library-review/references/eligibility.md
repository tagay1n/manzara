# File eligibility

Require `catalog_documents.complete IS TRUE` on the current MD5 for every target, sample, peer and supporting file, including [private duplicate comparisons](../../collections/references/duplicates.md). Exclude false, null or unknown values before grouping, metadata inspection, evidence reuse or file access. Neither an earlier evaluation nor a complete sibling qualifies a file. Apply this regardless of source or folder. A gap discovered inside an eligible scan can still be recorded without changing the catalog flag.

Only the collections skill's private duplicate comparisons use separate sharing and review checks. That exception never relaxes completeness or qualifies a file for public recommendations or coverage.

For all library review skills, `sharing_restricted = false` means [`catalog_documents.restricted IS FALSE`](../../../../app/catalog/document_sync.py) on the current MD5. Exclude true, null and unknown values before grouping, reviewing metadata, reusing evidence or accessing files. Apply this to every target and supporting file, including siblings and cached copies. An inclusion flag, saved judgment or public URL cannot override the restriction.

Use the configured PostgreSQL schema at revision `20261218_0078` or later. Substitute the current predicate from [active_document_cleanup_sql()](../../../../app/catalog/cleanup_eligibility.py) for `{{active_cleanup}}`. Bind the target MD5s or publication IDs inside the query for targeted reads and precommit checks.

```sql
SELECT d.md5, d.publication_id, d.inclusion,
       r.outcome AS library_outcome, r.evidence_batch AS library_batch
FROM catalog_documents d
JOIN catalog_publications p USING (publication_id)
LEFT JOIN catalog_library_reviews r ON r.md5 = d.md5
WHERE d.complete IS TRUE AND d.restricted IS FALSE AND p.merged_into_id IS NULL
  AND p.metadata_present IS TRUE
  AND d.evaluation_method ~ '[^[:space:]]'
  AND d.inclusion IN ('included','excluded') AND NOT {{active_cleanup}}
```

For library discovery, select rows with `r.md5 IS NULL`. For categories, collections, publishers and personalities, append **both** `AND d.inclusion = 'included' AND r.md5 IS NOT NULL` instead. All three library outcomes count. Verify the referenced batch and file evidence before relying on a judgment. Defer conclusions that depend on disputed facts. Never qualify a sibling by publication ID alone.

Recheck eligibility on resume and before saving or applying changes. If a file loses eligibility, withdraw it from current work, coverage and recommendations. Preserve historical evidence without using it to support a current decision. Leave completeness, restriction and inclusion flags untouched.

Keep original targets and batch references on resume. Ignore obsolete metadata hashes, saved discovery SQL and hash versions in earlier manifests and evidence. Use the current query. Never reset completed work because metadata, aliases, policy or review timestamps changed. During an active batch only, compare the decisive facts read for that investigation with live values under lock before saving. On conflict, discard the affected draft and reconcile with committed decisions.
