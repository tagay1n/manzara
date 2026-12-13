-- No historical credits are reinterpreted as host publications.
CREATE TABLE "__CATALOG_SCHEMA__".catalog_publication_hosts (
    publication_id bigint PRIMARY KEY
        REFERENCES "__CATALOG_SCHEMA__".catalog_publications(publication_id) ON DELETE CASCADE,
    work_type text NOT NULL CONSTRAINT ck_catalog_host_type
        CHECK (work_type IN ('Newspaper','Periodical','Book','Collection','CreativeWork')),
    name text NOT NULL CONSTRAINT ck_catalog_host_title CHECK (name ~ '[^[:space:]]')
);

-- Keep the SQL projection used by admin validation and the metadata adapter
-- in sync with the normalized Python readers.
CREATE OR REPLACE FUNCTION "__CATALOG_SCHEMA__"."catalog_schema_org"("digest" "text") RETURNS "jsonb"
    LANGUAGE "plpgsql" STABLE
    SET "search_path" TO '__CATALOG_SCHEMA__', 'public', 'public'
    AS $$
#variable_conflict use_column
<<catalog_array>>
DECLARE d catalog_document_metadata; p catalog_publication_metadata; result JSONB; value JSONB; credit RECORD;
        taxonomy JSONB; node BIGINT;
BEGIN
 SELECT * INTO d FROM catalog_document_metadata WHERE md5=digest;
 SELECT * INTO p FROM catalog_publication_metadata WHERE publication_id=d.publication_id;
 IF p.publication_id IS NULL THEN RETURN NULL; END IF;
 result=jsonb_strip_nulls(jsonb_build_object('@context','https://schema.org','@type',p.work_type,
   'name',p.name,'description',p.description,'bookEdition',p.edition,'datePublished',p.date_published,
   'numberOfPages',p.page_count));
 IF cardinality(p.languages)>0 THEN result=result||jsonb_build_object('inLanguage',array_to_string(p.languages,',')); END IF;
 FOR credit IN
   SELECT c.role,c.position,c.role_name,jsonb_agg(jsonb_build_object('@type',initcap(n.kind),
      'name',coalesce(e.display_name,n.raw_name)) ORDER BY c.nested_position) AS people
   FROM catalog_contribution_metadata c JOIN catalog_names n USING(name_id) LEFT JOIN catalog_entities e USING(entity_id)
   WHERE c.publication_id=p.publication_id GROUP BY c.role,c.position,c.role_name ORDER BY c.role,c.position
 LOOP
   value=CASE WHEN jsonb_array_length(credit.people)=1 THEN credit.people->0 ELSE credit.people END;
   IF coalesce(credit.role_name,'')<>'' THEN value=jsonb_build_object('@type','Role','roleName',credit.role_name,'contributor',value); END IF;
   IF credit.role='publisher' THEN result=result||jsonb_build_object('publisher',value);
   ELSE result=jsonb_set(result,ARRAY[credit.role],coalesce(result->credit.role,'[]')||jsonb_build_array(value)); END IF;
 END LOOP;
 SELECT jsonb_agg(value ORDER BY position) INTO value FROM catalog_identifiers WHERE publication_id=p.publication_id;
 IF value IS NOT NULL THEN result=result||jsonb_build_object('isbn',value); END IF;
 SELECT jsonb_agg(value ORDER BY position) INTO value FROM catalog_genres WHERE publication_id=p.publication_id;
 IF value IS NOT NULL THEN result=result||jsonb_build_object('genre',value); END IF;
 SELECT jsonb_agg(jsonb_strip_nulls(jsonb_build_object('@type','DefinedTerm','name',name,'termCode',term_code,
   'inDefinedTermSet',CASE WHEN set_is_url THEN to_jsonb(set_url) ELSE
   jsonb_strip_nulls(jsonb_build_object('@type','DefinedTermSet','name',set_name,'url',set_url)) END)) ORDER BY position)
 INTO value FROM catalog_subjects WHERE publication_id=p.publication_id
   AND (p.classification_id IS NULL OR lower(coalesce(set_name,'')) NOT IN ('ddc','categorypath'));
 IF p.classification_id IS NOT NULL THEN
   SELECT node_id INTO node FROM catalog_classifications WHERE classification_id=p.classification_id;
   taxonomy=catalog_path(node);
   value=coalesce(value,'[]')||jsonb_build_array(
     jsonb_build_object('@type','DefinedTerm','termCode',taxonomy->>'ddc','inDefinedTermSet',jsonb_build_object('@type','DefinedTermSet','name','DDC')),
     jsonb_build_object('@type','DefinedTerm','termCode',(SELECT string_agg(x,' > ') FROM jsonb_array_elements_text(taxonomy->'path_en') x),
       'inDefinedTermSet',jsonb_build_object('@type','DefinedTermSet','name','CategoryPath')));
 END IF;
 IF value IS NOT NULL THEN result=result||jsonb_build_object('about',value); END IF;
 SELECT jsonb_agg(jsonb_strip_nulls(jsonb_build_object('@type',kind,'audienceType',audience_type,
   'suggestedMinAge',min_age,'suggestedMaxAge',max_age)) ORDER BY position) INTO value
 FROM catalog_audiences WHERE publication_id=p.publication_id;
 IF value IS NOT NULL THEN result=result||jsonb_build_object('audience',CASE WHEN p.audience_array THEN value ELSE value->0 END); END IF;
 IF cardinality(d.access_modes)>0 THEN result=result||jsonb_build_object('accessMode',to_jsonb(d.access_modes)); END IF;
 SELECT jsonb_agg(jsonb_build_object('@type','ItemList','itemListElement',modes) ORDER BY position) INTO value
 FROM catalog_sufficient_mode_metadata WHERE md5=digest;
 IF value IS NOT NULL THEN result=result||jsonb_build_object('accessModeSufficient',value); END IF;
 SELECT jsonb_strip_nulls(jsonb_build_object('@type',work_type,'name',name,'inLanguage',language,'url',urls)) INTO value
 FROM catalog_reference_metadata WHERE publication_id=p.publication_id;
 IF value IS NOT NULL THEN
   SELECT jsonb_agg(jsonb_build_object('@type',kind,'name',name) ORDER BY position) INTO taxonomy
   FROM catalog_reference_authors WHERE publication_id=p.publication_id;
   IF taxonomy IS NOT NULL THEN value=value||jsonb_build_object('author',taxonomy); END IF;
   result=result||jsonb_build_object('isBasedOn',value);
 END IF;
 SELECT jsonb_build_object('@type', h.work_type, 'name', h.name) INTO value
 FROM catalog_publication_hosts h WHERE h.publication_id=p.publication_id;
 IF value IS NOT NULL THEN result=result||jsonb_build_object('isPartOf',value); END IF;
 RETURN result;
END $$;

CREATE OR REPLACE FUNCTION "__CATALOG_SCHEMA__"."catalog_task_metadata"("digest" "text", "source" "jsonb") RETURNS "void"
    LANGUAGE "plpgsql"
    SET "search_path" TO '__CATALOG_SCHEMA__', 'public', 'public'
    AS $$
#variable_conflict use_column
<<catalog_task_metadata>>
DECLARE pub BIGINT; old JSONB; normalized JSONB; scalar JSONB='{}'; field TEXT; column_name TEXT;
        value JSONB; protected TEXT[]; doc_protected TEXT[]; blocked JSONB='{}';
        actor TEXT; role TEXT; item JSONB; person JSONB; pos INTEGER; nested INTEGER;
        raw TEXT; kind TEXT; name_key BIGINT; current_credit catalog_contribution_metadata; protected_credits BOOLEAN;
BEGIN
 IF source IS NULL THEN RETURN; END IF;
 IF jsonb_typeof(source)<>'object' OR source->>'@context' NOT IN ('https://schema.org') THEN
   RAISE EXCEPTION 'unsupported metadata envelope'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_object_keys(source) f WHERE f NOT IN
   ('@context','@type','name','description','datePublished','numberOfPages','bookEdition','inLanguage',
    'author','editor','translator','illustrator','publisher','contributor','isbn','genre','about','audience','accessMode','accessModeSufficient','isBasedOn','isPartOf')) THEN
   RAISE EXCEPTION 'unsupported metadata fields'; END IF;
 SELECT publication_id INTO pub FROM catalog_document_metadata WHERE md5=digest FOR UPDATE;
 PERFORM 1 FROM catalog_publication_metadata WHERE publication_id=pub FOR UPDATE;
 actor=coalesce(nullif(current_setting('manzara.catalog_actor',true),''),'task');
 old=catalog_schema_org(digest);
 SELECT coalesce(array_agg(field),'{}') INTO protected FROM catalog_protections WHERE record_kind='publication' AND record_key=pub::text AND catalog_task_metadata.actor='task';
 SELECT coalesce(array_agg(field),'{}') INTO doc_protected FROM catalog_protections WHERE record_kind='document' AND record_key=digest AND catalog_task_metadata.actor='task';
 FOR field,column_name IN SELECT * FROM (VALUES ('@type','work_type'),('name','name'),('description','description'),
   ('bookEdition','edition'),('datePublished','date_published'),('numberOfPages','page_count')) x LOOP
   IF source ? field THEN scalar=scalar||jsonb_build_object(column_name,source->field); END IF;
 END LOOP;
 scalar=scalar||jsonb_build_object('languages',to_jsonb(ARRAY(SELECT btrim(x) FROM unnest(string_to_array(coalesce(source->>'inLanguage',''),',')) x WHERE btrim(x)<>'')));
 IF source->'audience' IS DISTINCT FROM old->'audience' THEN
   IF 'audiences'=ANY(protected) THEN blocked=blocked||jsonb_build_object('audiences',catalog_array(source->'audience'),'audience_array',jsonb_typeof(source->'audience')='array');
   ELSE scalar=scalar||jsonb_build_object('audience_array',coalesce(jsonb_typeof(source->'audience')='array',false));
     DELETE FROM catalog_audiences WHERE publication_id=pub;
     INSERT INTO catalog_audiences(publication_id,position,kind,audience_type,min_age,max_age)
       SELECT pub,(ordinality-1)::integer,value->>'@type',value->>'audienceType',(value->>'suggestedMinAge')::integer,(value->>'suggestedMaxAge')::integer
       FROM jsonb_array_elements(catalog_array(source->'audience')) WITH ORDINALITY;
   END IF;
 END IF;
 PERFORM catalog_task_patch('publication',pub::text,scalar,digest);
 -- Retain reviewed mentions when a canonical projection is written back.
 protected_credits='credits'=ANY(protected);
 normalized='[]';
 FOREACH role IN ARRAY ARRAY['author','editor','translator','illustrator','publisher','contributor'] LOOP
   FOR item,pos IN SELECT value,(ordinality-1)::integer FROM jsonb_array_elements(catalog_array(source->role)) WITH ORDINALITY LOOP
     FOR person,nested IN SELECT value,(ordinality-1)::integer FROM jsonb_array_elements(catalog_array(CASE WHEN item->>'@type'='Role' THEN item->'contributor' ELSE item END)) WITH ORDINALITY LOOP
       raw=person->>'name'; kind=lower(person->>'@type');
       IF kind NOT IN ('person','organization') OR raw IS NULL OR EXISTS(SELECT 1 FROM jsonb_object_keys(person) f WHERE f NOT IN ('@type','name')) THEN RAISE EXCEPTION 'unsupported credited entity'; END IF;
       SELECT c.* INTO current_credit FROM catalog_contribution_metadata c JOIN catalog_names n USING(name_id) LEFT JOIN catalog_entities e USING(entity_id)
         WHERE c.publication_id=pub AND c.role=catalog_task_metadata.role AND c.position=pos AND c.nested_position=nested AND n.kind=catalog_task_metadata.kind
         AND c.role_name IS NOT DISTINCT FROM (CASE WHEN item->>'@type'='Role' THEN item->>'roleName' END)
         AND (n.raw_name=raw OR e.display_name=raw);
       IF current_credit.contribution_id IS NOT NULL THEN SELECT raw_name INTO raw FROM catalog_names WHERE name_id=current_credit.name_id; END IF;
       normalized=normalized||jsonb_build_array(jsonb_build_object('role',role,'role_name',CASE WHEN item->>'@type'='Role' THEN item->>'roleName' END,
         'position',pos,'nested_position',nested,'raw_name',raw,'kind',kind));
       IF NOT protected_credits AND current_credit.contribution_id IS NULL THEN
         INSERT INTO catalog_names(kind,raw_name) VALUES(kind,raw) ON CONFLICT(kind,raw_name) DO UPDATE SET raw_name=EXCLUDED.raw_name RETURNING name_id INTO name_key;
         INSERT INTO catalog_contribution_metadata(publication_id,name_id,role,role_name,position,nested_position)
           VALUES(pub,name_key,role,CASE WHEN item->>'@type'='Role' THEN item->>'roleName' END,pos,nested);
       END IF;
     END LOOP;
   END LOOP;
 END LOOP;
 SELECT coalesce(jsonb_agg(x ORDER BY x->>'role',(x->>'position')::integer,(x->>'nested_position')::integer),'[]') INTO normalized FROM jsonb_array_elements(normalized) x;
 IF protected_credits THEN
   IF normalized IS DISTINCT FROM (SELECT coalesce(jsonb_agg(jsonb_build_object('role',c.role,'role_name',c.role_name,'position',c.position,
      'nested_position',c.nested_position,'raw_name',n.raw_name,'kind',n.kind) ORDER BY c.role,c.position,c.nested_position),'[]')
      FROM catalog_contribution_metadata c JOIN catalog_names n USING(name_id) WHERE publication_id=pub) THEN blocked=blocked||jsonb_build_object('credits',normalized); END IF;
 ELSE
   DELETE FROM catalog_contribution_metadata c WHERE publication_id=pub AND NOT EXISTS(
     SELECT 1 FROM jsonb_array_elements(normalized) x JOIN catalog_names n ON n.kind=x->>'kind' AND n.raw_name=x->>'raw_name'
     WHERE c.name_id=n.name_id AND c.role=x->>'role' AND c.position=(x->>'position')::integer AND c.nested_position=(x->>'nested_position')::integer
       AND c.role_name IS NOT DISTINCT FROM x->>'role_name');
 END IF;
 FOR field,column_name IN SELECT * FROM (VALUES ('isbn','identifiers'),('genre','genres'),('about','subjects')) x LOOP
   value=catalog_array(source->field);
   IF value=catalog_array(old->field) THEN CONTINUE; END IF;
   IF column_name=ANY(protected) THEN blocked=blocked||jsonb_build_object(column_name,value);CONTINUE; END IF;
   IF field='isbn' THEN
     DELETE FROM catalog_identifiers WHERE publication_id=pub;
     INSERT INTO catalog_identifiers(publication_id,kind,value,normalized,position)
       SELECT pub,'isbn',v,regexp_replace(upper(v),'[^0-9X]','','g'),(ordinality-1)::integer FROM jsonb_array_elements_text(value) WITH ORDINALITY x(v,ordinality);
   ELSIF field='genre' THEN
     DELETE FROM catalog_genres WHERE publication_id=pub;
     INSERT INTO catalog_genres(publication_id,value,position) SELECT pub,v,(ordinality-1)::integer FROM jsonb_array_elements_text(value) WITH ORDINALITY x(v,ordinality);
   ELSE
     DELETE FROM catalog_subjects WHERE publication_id=pub;
     INSERT INTO catalog_subjects(publication_id,name,term_code,set_name,set_url,set_is_url,position)
       SELECT pub,v->>'name',v->>'termCode',v->'inDefinedTermSet'->>'name',
         CASE WHEN jsonb_typeof(v->'inDefinedTermSet')='string' THEN v->>'inDefinedTermSet' ELSE v->'inDefinedTermSet'->>'url' END,
         jsonb_typeof(v->'inDefinedTermSet')='string',(ordinality-1)::integer FROM jsonb_array_elements(value) WITH ORDINALITY x(v,ordinality)
       WHERE NOT EXISTS(SELECT 1 FROM catalog_publication_metadata WHERE publication_id=pub AND classification_id IS NOT NULL)
         OR lower(coalesce(v->'inDefinedTermSet'->>'name','')) NOT IN ('ddc','categorypath');
   END IF;
 END LOOP;
 IF catalog_array(source->'accessMode') IS DISTINCT FROM catalog_array(old->'accessMode') THEN
   IF 'access_modes'=ANY(doc_protected) THEN blocked=blocked||jsonb_build_object('access_modes',catalog_array(source->'accessMode'));
   ELSE PERFORM catalog_task_patch('document',digest,jsonb_build_object('access_modes',catalog_array(source->'accessMode')),digest); END IF;
 END IF;
 IF catalog_array(source->'accessModeSufficient') IS DISTINCT FROM catalog_array(old->'accessModeSufficient') THEN
   IF 'sufficient_modes'=ANY(doc_protected) THEN blocked=blocked||jsonb_build_object('sufficient_modes',(SELECT coalesce(jsonb_agg(v->'itemListElement'),'[]') FROM jsonb_array_elements(catalog_array(source->'accessModeSufficient')) v));
   ELSE DELETE FROM catalog_sufficient_mode_metadata WHERE md5=digest;
     INSERT INTO catalog_sufficient_mode_metadata(md5,position,modes) SELECT digest,(ordinality-1)::integer,
       ARRAY(SELECT jsonb_array_elements_text(v->'itemListElement')) FROM jsonb_array_elements(catalog_array(source->'accessModeSufficient')) WITH ORDINALITY x(v,ordinality);
   END IF;
 END IF;
 IF source->'isPartOf' IS DISTINCT FROM old->'isPartOf' THEN
   value=source->'isPartOf';
   IF value IS NOT NULL AND value<>'null'::jsonb AND (
       jsonb_typeof(value)<>'object' OR jsonb_typeof(value->'@type') IS DISTINCT FROM 'string'
       OR jsonb_typeof(value->'name') IS DISTINCT FROM 'string'
       OR value - ARRAY['@type','name'] <> '{}'::jsonb) THEN
     RAISE EXCEPTION 'unsupported host publication';
   END IF;
   IF 'part_of'=ANY(protected) OR EXISTS (
       SELECT 1 FROM catalog_publications WHERE publication_id=pub AND metadata_review_order=-1) THEN
     blocked=blocked||jsonb_build_object('part_of',value);
   ELSIF value IS NULL OR value='null'::jsonb THEN
     DELETE FROM catalog_publication_hosts WHERE publication_id=pub;
   ELSE
     INSERT INTO catalog_publication_hosts(publication_id,work_type,name)
       VALUES(pub,value->>'@type',value->>'name')
       ON CONFLICT (publication_id) DO UPDATE SET work_type=excluded.work_type,name=excluded.name;
   END IF;
 END IF;
 IF source->'isBasedOn' IS DISTINCT FROM old->'isBasedOn' THEN
   value=source->'isBasedOn';
   IF 'based_on'=ANY(protected) THEN blocked=blocked||jsonb_build_object('based_on',value);
   ELSE DELETE FROM catalog_reference_authors WHERE publication_id=pub; DELETE FROM catalog_reference_metadata WHERE publication_id=pub;
     IF value IS NOT NULL AND value<>'null' THEN
       IF EXISTS(SELECT 1 FROM jsonb_object_keys(value) f WHERE f NOT IN ('@type','name','inLanguage','url','author')) THEN RAISE EXCEPTION 'unsupported source-work reference'; END IF;
       INSERT INTO catalog_reference_metadata(publication_id,work_type,name,language,urls) VALUES(pub,value->>'@type',value->>'name',value->>'inLanguage',CASE WHEN value ? 'url' THEN ARRAY(SELECT jsonb_array_elements_text(catalog_array(value->'url'))) END);
       INSERT INTO catalog_reference_authors(publication_id,position,kind,name) SELECT pub,(ordinality-1)::integer,v->>'@type',v->>'name'
         FROM jsonb_array_elements(catalog_array(value->'author')) WITH ORDINALITY x(v,ordinality);
     END IF;
   END IF;
 END IF;
 IF blocked<>'{}' THEN INSERT INTO catalog_proposals(kind,publication_id,evidence,field_changes)
   VALUES('metadata',pub,jsonb_build_object('md5',digest,'actor',actor),blocked); END IF;
 INSERT INTO catalog_evidence(md5,record_kind,record_key,source,payload) VALUES(digest,'publication',pub::text,'task.metadata',source);
 -- Relations affect the same optimistic revision as columns.
 UPDATE catalog_publication_metadata SET revision=revision+1,updated_at=CURRENT_TIMESTAMP WHERE publication_id=pub;
END $$;
