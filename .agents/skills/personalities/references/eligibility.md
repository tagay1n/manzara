# Eligible people and credits

Use the [configured PostgreSQL engine](../../../../docs/database-reference.md#how-to-connect) at revision `20261222_0082` or later. Stop on missing schema or required evidence. Read in read-only transactions. Use the same gate for discovery, evidence, targeted reads, resume, reconsideration and checks before saving or applying.

Substitute the [shared file query](../../library-review/references/eligibility.md) with its active cleanup predicate and **both downstream conditions** (`d.inclusion = 'included' AND r.md5 IS NOT NULL`) for `{{included_reviewed_files}}`. Require extracted metadata as recorded by that contract. Verify the matching library batch and MD5 before relying on its judgment. Defer conclusions that depend on disputed facts.

Replace `{{compact_name}}` with the SQL returned by [compact_text("n.raw_name")](../../../../app/catalog/personality_candidates.py). This preserves the normalizer's whitespace and NFC rules. Keep the actual credit's name ID even when several spellings compact to one key.

```sql
WITH files AS MATERIALIZED (
  {{included_reviewed_files}}
), publications AS (
  SELECT DISTINCT publication_id FROM files
), normalized AS (
  SELECT n.name_id, cp.canonical_id
  FROM catalog_names n
  LEFT JOIN personality_normalization_checkpoints cp ON cp.raw_name = {{compact_name}} AND cp.state = 'succeeded'
  WHERE n.kind = 'person'
)
SELECT c.contribution_id, c.publication_id, c.name_id, n.canonical_id,
       c.entity_id, r.review_id, r.outcome, r.evidence_batch
FROM publications p JOIN catalog_contributions c USING (publication_id)
JOIN normalized n USING (name_id)
LEFT JOIN catalog_personality_reviews r USING (contribution_id)
WHERE c.role IN ('author','translator','illustrator','editor','contributor')
ORDER BY n.canonical_id, c.name_id, c.contribution_id
```

- A successful [normalization checkpoint](../../../../docs/personality-normalization.md#checkpoints-and-review) provides a candidate even if counts, languages or roles changed. Verify current context. For missing, negative, failed or retry-requested states follow [direct normalization](normalization.md). Keep the credit in scope even without a target. Never use global checkpoint totals as library evidence.
- For a focused lookup bind publication IDs or MD5s inside the file query and selected credit, spelling or identity keys in the outer query. Retrieve supporting MD5s and library batches from `files` for the relevant publications. Never qualify siblings through shared metadata. Count each credit once across copies.
- For [reader-relevant credits](relevance.md) derive distinct spelling keys from `name_id` and identity keys from any normalization target, contextual credit target and personal aliases for the spelling (also check the compact spelling). Include linked personality alias reviews. Follow merged targets to the active person, retaining provenance. Flag missing, archived or conflicting targets for investigation. Do not count organizations or publisher-only matches. Compare each key separately to `catalog_personality_reviews.name_id` or `.entity_id`.
- Use the same gate for related holdings, including every collection member and historical finding. Search public references for evidence about an eligible person. They cannot introduce new catalog subjects. Limit out-of-scope catalog checks to aggregate impact before edits.
