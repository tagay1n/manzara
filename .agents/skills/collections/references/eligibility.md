# File eligibility

Use the [library review contract](../../library-review/references/progress.md#eligibility) and its [fingerprint SQL](../../library-review/references/fingerprint.md) directly. Check the configured PostgreSQL schema, including `catalog_library_reviews` from revision `20261218_0075`. Stop if the contract, required schema, supported digest version or referenced editorial evidence is unavailable. Never fall back to inclusion alone.

## Select eligible files

Replace `{{library_projection}}` below with the library fingerprint SQL block. Substitute the current [active cleanup predicate](../../../../app/catalog/cleanup_eligibility.py) from `active_document_cleanup_sql()` for `{{active_cleanup}}`. Preserve all filters, field order and digest semantics. For discovery, materialize the inner evidence CTE and narrow it to included MD5s with a library review before hashing. For targeted reads, resume and precommit checks, bind the required MD5s inside that CTE.

```sql
WITH library_inputs AS MATERIALIZED (
  {{library_projection}}
)
SELECT i.md5, (i.facts->>'publication_id')::bigint AS publication_id,
       i.digest AS library_digest, r.outcome AS library_outcome,
       r.evidence_batch AS library_batch
FROM library_inputs i
JOIN catalog_library_reviews r
  ON r.md5 = i.md5 AND r.input_sha256 = i.digest
WHERE i.facts->>'inclusion' = 'included'
```

This requires extracted publication metadata (`metadata_present`), a nonblank file `evaluation_method`, inclusion, completeness, unrestricted access, an unmerged publication and no active cleanup. A pending, excluded, unevaluated, unreviewed or stale file cannot qualify through a sibling. A timestamp, a matching publication ID or a collection checkpoint cannot replace the digest comparison.

## Use the result

- Restrict the collection fingerprint query, inventory, historical imports, active index and evidence to the returned MD5s. Preserve the existing collection fingerprint fields. Saved manifests and candidate keys can identify files to check but cannot confer eligibility.
- Check every file used for membership, duplicate comparison, historical continuity or gap calculations. Verify the referenced library batch and matching file evidence before relying on a judgment. Public references may establish publication history but cannot qualify a holding.
- All three library outcomes (`confirmed`, `proposed_change`, `uncertain`) represent completed judgments. Surface unresolved issues and defer conclusions that depend on disputed inclusion, edition or identity. Missing or stale judgments stay outside current coverage until library review catches up.
- Save the supporting library batch references in private evidence. Recheck the exact set of relied-on MD5s and their judgments [before committing](progress.md#bound-each-run-and-resume-safely). If a file becomes ineligible, preserve historical findings and reconsider only the affected links, copy choices and gaps.
