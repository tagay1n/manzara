# Publisher eligibility

Use the [shared file query](../../library-review/references/eligibility.md) with **both downstream conditions** as `{{included_reviewed_files}}`. Apply it to discovery, historical evidence, resume, individual cases, reassessment, saving and applying. A status report can quote dated saved totals. Stop if the contract or referenced evidence is unavailable.

```sql
WITH eligible AS MATERIALIZED (
  {{included_reviewed_files}}
), files AS (
  SELECT DISTINCT publication_id FROM eligible
), mentions AS (
  SELECT DISTINCT c.name_id, c.entity_id
  FROM files JOIN catalog_contributions c USING (publication_id)
  WHERE c.role = 'publisher'
), spellings AS (
  SELECT DISTINCT name_id FROM mentions
), links AS (
  SELECT entity_id FROM mentions WHERE entity_id IS NOT NULL
  UNION
  SELECT a.entity_id FROM spellings JOIN catalog_aliases a USING (name_id)
  JOIN catalog_entity_roles er ON er.entity_id=a.entity_id AND er.role='publisher'
  UNION
  SELECT ar.entity_id FROM spellings JOIN catalog_alias_reviews ar USING (name_id)
  WHERE ar.entity_type='publisher' AND ar.decision_status='linked' AND ar.entity_id IS NOT NULL
), subjects AS (
  SELECT 'entity' AS kind, entity_id AS id
  FROM links JOIN catalog_entities USING (entity_id) WHERE status='active'
  UNION ALL
  SELECT 'name', name_id FROM spellings
  UNION ALL
  SELECT 'publication', publication_id FROM files
)
SELECT s.kind,s.id,r.review_id,r.outcome,r.evidence_batch
FROM subjects s LEFT JOIN catalog_publisher_reviews r
  ON (s.kind='entity' AND r.entity_id=s.id)
  OR (s.kind='name' AND r.name_id=s.id)
  OR (s.kind='publication' AND r.publication_id=s.id)
ORDER BY s.kind,s.id
```

Only start and new need the whole inventory. Queue absent reviews subject to [parked cases and explicit follow-ups](progress.md). Include publications without publisher credits. For a publication read all its eligible files. For an identity or spelling include all potentially supporting publications through the links above, then apply the same file gate. Global comparison lookups do not add subjects. A new copy of an already reviewed publication does not reopen it.
