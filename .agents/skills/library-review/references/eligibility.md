# File eligibility

Use the configured PostgreSQL schema at revision `20261218_0078` or later. Substitute the current predicate from [active_document_cleanup_sql()](../../../../app/catalog/cleanup_eligibility.py) for `{{active_cleanup}}`. Bind the target MD5s or publication IDs inside the query for targeted reads and precommit checks.

```sql
SELECT d.md5, d.publication_id, d.inclusion,
       r.outcome AS library_outcome, r.evidence_batch AS library_batch
FROM catalog_documents d
JOIN catalog_publications p USING (publication_id)
LEFT JOIN catalog_library_reviews r ON r.md5 = d.md5
WHERE d.complete AND NOT d.restricted AND p.merged_into_id IS NULL
  AND p.metadata_present IS TRUE
  AND d.evaluation_method ~ '[^[:space:]]'
  AND d.inclusion IN ('included','excluded') AND NOT {{active_cleanup}}
```

For library discovery, select rows with `r.md5 IS NULL`. For collections and publishers, append **both** `AND d.inclusion = 'included' AND r.md5 IS NOT NULL` instead. All three library outcomes count. Verify the referenced batch and file evidence before relying on a judgment. Defer conclusions that depend on disputed facts. Never qualify a sibling by publication ID alone.

Keep original targets and batch references on resume. Ignore obsolete metadata hashes, saved discovery SQL and hash versions in earlier manifests and evidence. Use the current query. Never reset completed work because metadata, aliases, policy or review timestamps changed. During an active batch only, compare the decisive facts read for that investigation with live values under lock before saving. On conflict, discard the affected draft and reconcile with committed decisions.
