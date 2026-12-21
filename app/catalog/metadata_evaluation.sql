WITH batch AS MATERIALIZED (
    {{envelope}}
), eligible AS MATERIALIZED (
    SELECT p.publication_id, p.classification_id FROM catalog_publications p
    WHERE p.merged_into_id IS NULL AND p.has_metadata AND p.metadata_present AND p.classification_id IS NOT NULL
      AND EXISTS (
          SELECT FROM catalog_documents d JOIN catalog_library_reviews r USING (md5)
          WHERE d.publication_id=p.publication_id AND d.complete AND NOT d.restricted
            AND d.meta_extraction_method ~ E'\\S'
            AND d.inclusion='included' AND d.evaluation_method ~ E'\\S'
            AND NOT {{active_cleanup}})
), peers AS (
    SELECT DISTINCT target.publication_id, p.classification_id
    FROM (SELECT DISTINCT publication_id FROM batch) target
    JOIN catalog_collection_members own USING (publication_id)
    JOIN catalog_collection_members sibling ON sibling.collection_id=own.collection_id
        AND sibling.publication_id<>target.publication_id
    JOIN eligible p ON p.publication_id=sibling.publication_id
), known AS (
    SELECT c.classification_id AS id, catalog_path(c.node_id) AS labels,
           ARRAY(SELECT publication_id FROM peers WHERE classification_id=c.classification_id) AS targets,
           count(p.publication_id) AS usage_count
    FROM catalog_classifications c LEFT JOIN eligible p USING (classification_id)
    WHERE c.status='approved' AND EXISTS (SELECT FROM batch)
    GROUP BY c.classification_id, c.node_id
), ranked AS (
    SELECT *, row_number() OVER (ORDER BY usage_count DESC, id) <= :known_classification_limit AS common
    FROM known
)
SELECT COALESCE((SELECT jsonb_agg(to_jsonb(batch) ORDER BY evidence_md5) FROM batch), '[]'::jsonb)
           AS publications,
       COALESCE((SELECT jsonb_agg(jsonb_build_object('id', id, 'ddc', labels->>'ddc',
           'path', labels->'path_en', 'targets', targets, 'common', common) ORDER BY usage_count DESC, id)
           FROM ranked WHERE common OR cardinality(targets)>0),
           '[]'::jsonb) AS known_classifications
