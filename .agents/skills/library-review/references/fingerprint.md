# Input fingerprint v1

Use this PostgreSQL projection with the configured search path. Replace `{{active_cleanup}}` with the code-owned result of `app.catalog.cleanup_eligibility.active_document_cleanup_sql()`. For discovery select only MD5 and digest from the projection and compare with the ledger using a left join. For batch reads and precommit verification add a bound filter on d.md5 inside the CTE. Avoid re-running discovery during resume.

```sql
WITH evidence AS (
 SELECT d.md5,p.publication_id,d.inclusion,p.work_type,p.name,p.description,
 p.date_published AS year,p.page_count AS pages,p.edition,
 h.name AS host,h.work_type AS host_type,
 CASE WHEN r.publication_id IS NOT NULL THEN jsonb_build_object(
 'name',r.name,'type',r.work_type,'language',r.language) END AS source_work,
 (SELECT jsonb_agg(language ORDER BY position) FROM catalog_publication_languages WHERE publication_id=p.publication_id) AS languages,
 (SELECT jsonb_agg(value ORDER BY position) FROM catalog_identifiers WHERE publication_id=p.publication_id AND kind='isbn') AS isbn,
 (SELECT jsonb_agg(value ORDER BY position) FROM catalog_genres WHERE publication_id=p.publication_id) AS genres,
 (SELECT jsonb_agg(audience_type ORDER BY position) FROM catalog_audiences WHERE publication_id=p.publication_id) AS audience,
 (SELECT jsonb_agg(jsonb_build_array(set_name,name,term_code) ORDER BY position) FROM catalog_subjects WHERE publication_id=p.publication_id) AS subjects,
 (SELECT jsonb_agg(jsonb_build_array(a.role,n.kind,n.raw_name) ORDER BY a.role,a.position,a.nested_position)
  FROM catalog_contributions a JOIN catalog_names n USING(name_id) WHERE a.publication_id=p.publication_id) AS credits,
 (SELECT jsonb_object_agg(key,value) FROM jsonb_each(u.payload_json::jsonb)
  WHERE key IN ('title','integrated_description','summary','author','publisher','publish_year','publish_date','collection','tags','classification','isbn')) AS upstream,
 CASE WHEN d.inclusion='included' THEN catalog_path(cl.node_id)-'path_tt' END AS classification
 FROM catalog_documents d JOIN catalog_publications p USING(publication_id)
 LEFT JOIN catalog_publication_hosts h USING(publication_id)
 LEFT JOIN catalog_references r USING(publication_id)
 LEFT JOIN catalog_classifications cl USING(classification_id)
 LEFT JOIN library_upstream_metadata u USING(md5)
 WHERE d.complete AND NOT d.restricted AND p.merged_into_id IS NULL
 AND p.metadata_present IS TRUE
 AND d.evaluation_method ~ '[^[:space:]]'
 AND d.inclusion IN ('included','excluded') AND NOT {{active_cleanup}}
)
SELECT e.md5, sha256(convert_to(to_jsonb(e)::text,'UTF8')) AS digest, to_jsonb(e) AS facts
FROM evidence e
```

The digest uses PostgreSQL JSONB text encoded in UTF-8. Keep the keys, nulls and array order stable. Raw credits avoid churn when entity aliases change. Classification applies only to included files. Ignore timestamps, model versions, storage, preview and review state. Review the full current metadata when needed. If a changed projection is solely cosmetic, document the equivalence and carry the judgment forward with the new digest and prior evidence link. Never silently change fingerprint versions.
