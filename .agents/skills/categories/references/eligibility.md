# Category eligibility

Require [revision 0080](../../../../docs/database-reference.md#primary-tables-and-fields) or later. Use the configured schema and shared engine. In the [shared file query](../../library-review/references/eligibility.md) apply both downstream conditions and these additional predicates inside the file query, before grouping:

```sql
AND d.inclusion='included' AND r.md5 IS NOT NULL
AND p.has_metadata IS TRUE
AND d.meta_extraction_method ~ '[^[:space:]]'
```

This requires a present publication payload, nonblank metadata extraction and evaluation methods, completeness, unrestricted access, no active cleanup, an unmerged publication and a library judgment on this file. Content extraction, a sibling's method, a category or a Gemini suggestion cannot substitute. Verify referenced library evidence before relying on the file. Park disputed facts that affect the decision.

Use the resulting SQL as `{{eligible}}` below. Bind target IDs inside the file query for focused reads. Preserve missing categories and missing suggestions.

```sql
WITH eligible AS MATERIALIZED ({{eligible}}),
targets AS (SELECT DISTINCT publication_id FROM eligible)
SELECT t.publication_id,p.name,p.classification_id,c.status,catalog_path(c.node_id) AS path,
       r.review_id,r.outcome,r.evidence_batch
FROM targets t JOIN catalog_publications p USING (publication_id)
LEFT JOIN catalog_classifications c USING (classification_id)
LEFT JOIN catalog_category_reviews r USING (publication_id)
ORDER BY t.publication_id
```

Read all memberships through `catalog_collection_members` for eligible publication IDs. Restrict members and historical comparisons to the same eligible set. A series never qualifies a file. Join private suggestions to eligible files by **both** publication ID and MD5. Ignore stale or unapproved choices and disregard suggestions once a judgment exists. A null suggested ID means unsure.

Use the full inventory only for design, start and new. Status reads saved coverage only. Check out-of-scope dependencies solely as aggregate safety checks. Withdraw ineligible targets without erasing earlier judgments. Never edit a shared fact if it would change an ineligible holding.
