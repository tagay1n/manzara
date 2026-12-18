# Eligibility and publisher fingerprints v1

Use the configured PostgreSQL search path. The file gate is mandatory for discovery, historical recovery, resume, discussion of individual cases, reassessment, saving and applying. A status report can quote dated saved totals without opening cases.

## File gate

Embed the SQL block from the [library-review fingerprint](../../library-review/references/fingerprint.md) as `{{library_projection}}`, substituting its code-owned active cleanup predicate. Use that skill's exact projection and digest version. For full discovery, use `WITH evidence AS MATERIALIZED` inside that projection to compute each document's facts once. Add `d.inclusion = 'included' AND EXISTS (SELECT 1 FROM catalog_library_reviews lr WHERE lr.md5=d.md5) AND` immediately after the inner `WHERE` before `d.complete` to restrict the rows before hashing. Keep the existing filters. Use the default planner settings. Never replace digest equality with a timestamp, existence check or publication-level join.

```sql
WITH library_inputs AS MATERIALIZED (
  {{library_projection}}
), eligible AS (
  SELECT i.md5, (i.facts->>'publication_id')::bigint AS publication_id,
         i.facts->'upstream'->'publisher' AS upstream_publisher,
         r.outcome AS library_outcome, r.evidence_batch AS library_batch
  FROM library_inputs i
  JOIN catalog_library_reviews r ON r.md5 = i.md5 AND r.input_sha256 = i.digest
  WHERE i.facts->>'inclusion' = 'included'
)
SELECT * FROM eligible
```

This requires extracted publication metadata (`metadata_present`), a nonblank file evaluation method, inclusion, completeness, unrestricted access, an unmerged publication and no active cleanup. Every library outcome records a completed judgment. Keep proposed changes and uncertainties visible. If a pending decision calls inclusion or the edition into question, defer dependent changes. A stale or absent review is outside scope until $library-review catches up. Fail closed if its contract is unavailable. Never infer review from Gemini, a receipt or a sibling.

For one publication, bind its ID inside the library projection and include **all** its eligible MD5s. For a spelling or identity, narrow to the complete set of potentially supporting publications using publisher contributions and the links below, then apply the same gate. Never limit the digest to a sample of supporting publications.

## Queue projection

Replace the final `SELECT * FROM eligible` above with the following continuation. Fetch only keys, digests and prior review references for discovery. Use the same projection for targeted rechecks. Derive name and identity queues only from eligible publisher credits. A global lookup for comparison or dependency checks cannot add an unrelated review subject.

```sql
, files AS (
  SELECT publication_id,
         jsonb_agg(jsonb_build_array(md5, upstream_publisher) ORDER BY md5) AS sources
  FROM eligible GROUP BY publication_id
), mentions AS (
  SELECT DISTINCT c.name_id, c.entity_id, n.kind, n.raw_name
  FROM files f JOIN catalog_contributions c USING (publication_id)
  JOIN catalog_names n USING (name_id)
  WHERE c.role = 'publisher'
), spellings AS (
  SELECT DISTINCT name_id, kind, raw_name FROM mentions
), links AS (
  SELECT DISTINCT name_id, entity_id FROM mentions WHERE entity_id IS NOT NULL
  UNION
  SELECT s.name_id, a.entity_id FROM spellings s
  JOIN catalog_aliases a USING (name_id)
  JOIN catalog_entity_roles er ON er.entity_id=a.entity_id AND er.role='publisher'
  UNION
  SELECT s.name_id, ar.entity_id FROM spellings s
  JOIN catalog_alias_reviews ar USING (name_id)
  WHERE ar.entity_type='publisher' AND ar.decision_status='linked' AND ar.entity_id IS NOT NULL
), associations AS (
  SELECT l.name_id, l.entity_id, a.approval AS alias_approval,
         ar.decision_status AS decision, ar.entity_id AS assigned_to,
         e.status, e.merged_into_id
  FROM links l JOIN catalog_entities e USING (entity_id)
  LEFT JOIN catalog_aliases a ON a.name_id=l.name_id AND a.entity_id=l.entity_id
  LEFT JOIN catalog_alias_reviews ar ON ar.name_id=l.name_id AND ar.entity_type='publisher'
), subjects AS (
  SELECT 'entity' AS kind, e.entity_id AS id,
         jsonb_build_array(e.kind,e.display_name,e.approval,
           jsonb_agg(jsonb_build_array(s.name_id,s.kind,s.raw_name,a.alias_approval,
             a.decision,a.assigned_to) ORDER BY s.name_id)) AS facts
  FROM associations a JOIN spellings s USING (name_id)
  JOIN catalog_entities e USING (entity_id)
  WHERE e.status='active'
  GROUP BY e.entity_id
  UNION ALL
  SELECT 'name', s.name_id,
         jsonb_build_array(s.kind,s.raw_name,ar.decision_status,ar.entity_id,
           jsonb_agg(jsonb_build_array(a.entity_id,a.alias_approval,a.status,a.merged_into_id)
              ORDER BY a.entity_id) FILTER (WHERE a.entity_id IS NOT NULL))
  FROM spellings s LEFT JOIN associations a USING (name_id)
  LEFT JOIN catalog_alias_reviews ar
    ON ar.name_id=s.name_id AND ar.entity_type='publisher'
  GROUP BY s.name_id,s.kind,s.raw_name,ar.decision_status,ar.entity_id
  UNION ALL
  SELECT 'publication', f.publication_id,
         jsonb_build_array(f.sources,p.name,p.work_type,p.edition,p.date_published,h.work_type,h.name,
           (SELECT jsonb_agg(jsonb_build_array(n.kind,n.raw_name,c.name_id,c.entity_id,c.resolution)
              ORDER BY c.position,c.nested_position)
            FROM catalog_contributions c JOIN catalog_names n USING (name_id)
            WHERE c.publication_id=f.publication_id AND c.role='publisher'),
           (SELECT jsonb_agg(jsonb_build_array(i.kind,i.value) ORDER BY i.kind,i.position)
            FROM catalog_identifiers i WHERE i.publication_id=f.publication_id AND i.kind IN ('isbn','issn')))
  FROM files f JOIN catalog_publications p USING (publication_id)
  LEFT JOIN catalog_publication_hosts h USING (publication_id)
), boundaries AS (
  SELECT left_key AS subject, right_key AS other FROM catalog_separations
  UNION ALL SELECT right_key, left_key FROM catalog_separations
), current_inputs AS (
  SELECT s.kind,s.id,sha256(convert_to(jsonb_build_array('publishers.v1',s.kind,s.id,s.facts,
         b.exclusions)::text,'UTF8')) AS digest
  FROM subjects s LEFT JOIN (
    SELECT subject,jsonb_agg(other ORDER BY other) AS exclusions FROM boundaries GROUP BY subject
  ) b ON b.subject=s.kind || ':' || s.id::text
)
SELECT i.kind,i.id,i.digest,r.review_id,r.input_sha256,r.outcome,r.evidence_batch
FROM current_inputs i LEFT JOIN catalog_publisher_reviews r
  ON (i.kind='entity' AND r.entity_id=i.id)
  OR (i.kind='name' AND r.name_id=i.id)
  OR (i.kind='publication' AND r.publication_id=i.id)
ORDER BY i.kind,i.id
```

The indexed publication lookup keeps missing credits in scope and avoids repeatedly grouping the full credit inventory. Only start and new need the whole inventory. Continue uses the saved targets. Use raw SHA-256 bytes in PostgreSQL and hex in manifests. Keep ordering, nulls and versions stable. Revisions, usage counts, operational state, library batch UUIDs and publisher decisions stay outside these digests. A refreshed library judgment restores eligibility without forcing a repeat of identical publisher work. Compare changed subjects with their direct matches when new evidence challenges a prior decision. Record this trigger independently from the digest. A new copy with the same associations changes only publication evidence.
