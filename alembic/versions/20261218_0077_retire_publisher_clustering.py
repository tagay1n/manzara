"""Retire generated publisher proposals while preserving owner decisions."""

from alembic import op
from sqlalchemy import DDL

revision = "20261218_0077"
down_revision = "20261218_0076"
branch_labels = None
depends_on = None


def upgrade():
    context = op.get_context()
    schema = context.dialect.identifier_preparer.quote_identifier(context.opts["catalog_schema"])
    op.execute(DDL(f"""
        SET LOCAL lock_timeout = '5s';
        SELECT pg_advisory_xact_lock(726193450);
        SELECT pg_advisory_xact_lock(hashtext('catalog-identity-review'));
        LOCK TABLE {schema}.catalog_proposals, {schema}.catalog_proposal_members,
            {schema}.publisher_merge_analyses IN SHARE ROW EXCLUSIVE MODE;

        UPDATE {schema}.catalog_proposals
        SET evidence = jsonb_set(
                (evidence #- '{{publisher,contract_version}}') || jsonb_build_object('source','catalog.owner'),
                '{{publisher,proposal,kind}}', '"owner_approval"'::jsonb),
            revision = revision + 1, updated_at = CURRENT_TIMESTAMP
        WHERE kind = 'identity' AND status = 'applied'
          AND evidence->>'source' = 'catalog.publisher_analysis'
          AND evidence#>>'{{publisher,origin}}' = 'catalog.owner'
          AND evidence#>>'{{publisher,owner_request_key}}' <> ''
          AND evidence#>>'{{publisher,proposal,kind}}' = 'cluster'
          AND evidence#>>'{{publisher,analysis_id}}' IS NULL
          AND field_changes ? 'publisher_decision';

        -- Only generated proposals have a matching analysis checkpoint.
        DELETE FROM {schema}.catalog_proposals p USING {schema}.publisher_merge_analyses a
        WHERE p.kind = 'identity'
          AND p.evidence#>>'{{publisher,owner_request_key}}' IS NULL
          AND p.evidence#>>'{{publisher,origin}}' IS DISTINCT FROM 'catalog.owner'
          AND a.analysis_id::text = CASE p.evidence->>'source'
              WHEN 'legacy.publisher_merge_proposals' THEN p.evidence#>>'{{original,analysis_id}}'
              WHEN 'catalog.publisher_analysis' THEN p.evidence#>>'{{publisher,analysis_id}}'
          END;
        DO $guard$
        BEGIN
            IF EXISTS (SELECT FROM {schema}.catalog_proposals
                       WHERE evidence->>'source' IN ('catalog.publisher_analysis','legacy.publisher_merge_proposals'))
            THEN RAISE EXCEPTION 'Unclassified publisher receipts require inspection';
            END IF;
        END $guard$;

        DROP VIEW {schema}.catalog_publisher_proposals RESTRICT;
        DROP FUNCTION {schema}.catalog_publisher_proposal_command() RESTRICT;
        DROP TRIGGER catalog_separation_projection ON {schema}.catalog_separations;
        DROP TABLE {schema}.publisher_separations, {schema}.publisher_review_draft,
                   {schema}.publisher_merge_analyses RESTRICT;
        DROP FUNCTION {schema}.catalog_separation_command(),
                      {schema}.catalog_internal_review_key(text),
                      {schema}.catalog_external_review_key(text) RESTRICT;
    """))
    # Keep only the normalization_suggestions adapter.
    op.execute(DDL(f"""
        CREATE OR REPLACE FUNCTION {schema}.catalog_task_review_command() RETURNS trigger
            LANGUAGE "plpgsql"
            SET search_path TO {schema}, public
            AS $$
        #variable_conflict use_column
        <<catalog_task_review_command>>
        DECLARE source TEXT; legacy_id BIGINT; proposal BIGINT; data JSONB; display TEXT; members TEXT[];
                key TEXT; kind TEXT; status TEXT; existing_status TEXT;
        BEGIN
         IF current_setting('manzara.catalog_projection',true)='on' THEN RETURN coalesce(NEW,OLD); END IF;
         data=CASE WHEN TG_OP='DELETE' THEN to_jsonb(OLD) ELSE to_jsonb(NEW) END;
         source='legacy.'||TG_TABLE_NAME;
         legacy_id=(data->>'suggestion_id')::bigint;
         SELECT proposal_id,c.status INTO proposal,existing_status FROM catalog_proposals c WHERE evidence->>'source'=source AND (evidence->>'legacy_id')::bigint=legacy_id FOR UPDATE;
         IF TG_OP='DELETE' THEN
           UPDATE catalog_proposals SET status='rejected',revision=revision+1 WHERE proposal_id=proposal AND catalog_proposals.status IN ('pending','deferred');RETURN OLD;
         END IF;
         status=CASE data->>'status' WHEN 'open' THEN 'pending' WHEN 'pending' THEN 'pending' WHEN 'staged' THEN 'pending'
           WHEN 'skipped' THEN 'deferred' WHEN 'separate' THEN 'separate' WHEN 'applied' THEN 'applied' WHEN 'accepted' THEN 'applied' ELSE 'rejected' END;
         IF status NOT IN ('pending','deferred') THEN
           UPDATE catalog_proposals SET status=catalog_task_review_command.status,revision=revision+1 WHERE proposal_id=proposal AND catalog_proposals.status IN ('pending','deferred');RETURN NEW;
         END IF;
         IF existing_status IS NOT NULL AND existing_status NOT IN ('pending','deferred') THEN RETURN NEW; END IF;
           kind=CASE NEW.entity_type WHEN 'personality' THEN 'person' ELSE 'organization' END;
           display=NEW.normalized_name;members=ARRAY['raw:'||NEW.raw_name];
           IF NEW.target_canonical_id IS NOT NULL THEN members=array_append(members,'canonical:'||NEW.target_canonical_id); END IF;
         IF proposal IS NULL THEN
           INSERT INTO catalog_proposals(kind,status,display_name,evidence) VALUES('identity',status,display,jsonb_build_object('source',source,'legacy_id',legacy_id,'legacy_status',data->>'status','original',data)) RETURNING proposal_id INTO proposal;
         ELSE
           UPDATE catalog_proposals SET display_name=display,status=catalog_task_review_command.status,evidence=jsonb_build_object('source',source,'legacy_id',legacy_id,'legacy_status',data->>'status','original',data),revision=revision+1 WHERE proposal_id=proposal;
           DELETE FROM catalog_proposal_members WHERE proposal_id=proposal;
         END IF;
         FOREACH key IN ARRAY members LOOP PERFORM catalog_review_member(proposal,key,kind); END LOOP;
         RETURN NEW;
        END $$;
    """))


def downgrade():
    raise RuntimeError("Deleted proposals require recovery from backup")
