"""Read-only normalized catalog snapshot for the static Library bundle."""

import re
from collections import defaultdict
from contextlib import contextmanager, nullcontext
from functools import partial
from time import monotonic

from sqlalchemy import text

from app.catalog.cleanup_eligibility import active_document_cleanup_sql
from app.catalog.preflight import check_catalog_schema
from app.catalog.metadata import SCALARS
from app.catalog.personality_candidates import compact_text
from app.catalog.preview_policy import (
    PERIODICAL_PREVIEW_RECIPE,
    matching_periodical_preview_sql,
    periodical_preview_sql,
)
from app.catalog.metadata_projection import (
    compose_audience, compose_export_metadata, compose_reference,
    compose_reference_author, compose_subject, compose_sufficient_modes,
)
from app.modules.library.site_export import ExportStopped, measure_export_stage
from app.postgres_engine import acquire_postgres_engine, release_postgres_engine
from app.postgres_session_lock import postgres_session_lock
from app.runtime_config import config_integer

_PROBE_INTERVAL_SECONDS = 15
_EXPORT_KEY = "hashtext('manzara.library.site_export')"
# The single bigint advisory key is split across two OIDs, including the sign bits.
_OWNS_EXPORT_LOCK = text(f"""
    SELECT EXISTS (
        SELECT 1 FROM pg_locks
        WHERE locktype = 'advisory' AND pid = pg_backend_pid()
          AND granted AND mode = 'ExclusiveLock' AND objsubid = 1
          AND classid::int = (CAST({_EXPORT_KEY} AS bigint) >> 32)
          AND objid::int = {_EXPORT_KEY}
    )
""")

_SCHEMA_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_COHORT = """
    WITH export_publications AS (
        SELECT p.* FROM {catalog}catalog_publications p
        WHERE p.merged_into_id IS NULL AND EXISTS (
            SELECT 1 FROM {catalog}catalog_documents d
            WHERE d.publication_id=p.publication_id AND d.inclusion='included')
    ), export_documents AS (
        SELECT d.* FROM {catalog}catalog_documents d
        JOIN export_publications p USING(publication_id)
        WHERE d.inclusion='included'
    )
"""
_REQUIRED = {
    "catalog_documents": {"md5", "publication_id", "mime_type", "complete", "restricted", "selected", "inclusion", "evaluation_method"},
    "catalog_library_reviews": {"md5"},
    "catalog_publications": {"publication_id", "merged_into_id", "has_metadata", "metadata_present",
                             "classification_id", "audience_array", *SCALARS.values()},
    "catalog_locations": {"md5", "provider", "purpose", "locator", "source_path", "size", "verified_at"},
    "catalog_collection_members": {"publication_id", "collection_id", "role", "position", "position_status",
                                   "issue_date", "issue_date_end", "cumulative_number", "periodical_name_id",
                                   "issue_designation"},
    "catalog_periodical_names": {"collection_id", "name_id", "name", "start_year", "end_year", "sort_order"},
    "catalog_collections": {"collection_id", "title", "kind", "include_in_library"},
    "catalog_classifications": {"classification_id", "node_id"},
    "catalog_classification_nodes": {"node_id", "parent_id", "ddc", "label_en", "label_tt"},
    "catalog_entities": {"entity_id", "kind", "display_name", "approval", "status",
                         "surname_full", "surname_initials", "name_full", "name_initials",
                         "father_name_full", "father_name_initials", "sex", "title"},
    "catalog_personality_reviews": {"entity_id"},
    "personality_normalization_checkpoints": {"raw_name", "state", "canonical_id"},
    "catalog_aliases": {"name_id", "entity_id", "approval"},
    "catalog_publisher_name_history": {"entity_id", "name_id", "start_year", "end_year", "approval"},
    "catalog_names": {"name_id", "kind", "raw_name"},
    "catalog_credit_groups": {"publication_id", "role", "position", "role_name"},
    "catalog_contributions": {"publication_id", "role", "position", "nested_position", "name_id", "entity_id", "resolution"},
    "catalog_publication_languages": {"publication_id", "position", "language"},
    "catalog_identifiers": {"publication_id", "kind", "position", "value"},
    "catalog_genres": {"publication_id", "position", "value"},
    "catalog_subjects": {"publication_id", "position", "name", "term_code", "set_name", "set_url", "set_is_url"},
    "catalog_audiences": {"publication_id", "position", "kind", "audience_type", "min_age", "max_age"},
    "catalog_document_access_modes": {"md5", "position", "mode"},
    "catalog_sufficient_modes": {"md5", "position"},
    "catalog_sufficient_mode_items": {"md5", "group_position", "position", "mode"},
    "catalog_references": {"publication_id", "work_type", "name", "language", "urls_present"},
    "catalog_publication_hosts": {"publication_id", "work_type", "name"},
    "catalog_reference_urls": {"publication_id", "position", "url"},
    "catalog_reference_authors": {"publication_id", "position", "kind", "name"},
    "catalog_preview_requests": {"request_id", "md5", "status", "private", "source_page_count", "recipe"},
    "catalog_preview_pages": {"request_id", "role", "page_number", "small_key", "large_key"},
    "document_cleanup_queue": {"md5", "scope", "status"},
}
_CANDIDATES = """
    SELECT d.md5,d.publication_id,d.mime_type,d.complete,d.restricted,d.selected,d.inclusion,
           d.evaluation_method ~ '[^[:space:]]' AS evaluated,
           y.source_path AS ya_path,
           review.md5 IS NOT NULL AS library_reviewed,
           p.has_metadata,p.metadata_present,p.work_type,p.name,p.description,p.edition,
           p.date_created,p.date_published,p.page_count,
           p.audience_array,p.classification_id,collection.collection_id,
           host.work_type AS host_type,host.name AS host_name,
           s.locator AS document_url,s.size AS primary_storage_size,
           s.verified_at AS primary_storage_verified_at,
           content.locator AS content_url,content.verified_at AS content_verified_at,
           collection.title AS collection_title,collection.kind AS collection_kind,
           collection.include_in_library AS collection_include,
           collection.role AS collection_role,collection.position AS issue_number,
           collection.position_status AS issue_number_status,collection.issue_designation,collection.issue_date,
           collection.issue_date_end,collection.cumulative_number,collection.periodical_name_id,
           """ + active_document_cleanup_sql(table_sql="{catalog}document_cleanup_queue") + """ AS has_active_cleanup
    FROM export_documents d JOIN export_publications p USING(publication_id)
    LEFT JOIN {catalog}catalog_library_reviews review ON review.md5=d.md5
    LEFT JOIN {catalog}catalog_publication_hosts host USING(publication_id)
    LEFT JOIN {catalog}catalog_locations s ON s.md5=d.md5 AND s.provider='s3' AND s.purpose='primary'
    LEFT JOIN {catalog}catalog_locations y ON y.md5=d.md5 AND y.provider='yandex' AND y.purpose='source'
    LEFT JOIN {catalog}catalog_locations content ON content.md5=d.md5 AND content.provider='s3' AND content.purpose='content'
    LEFT JOIN LATERAL (
        -- The v1 bundle has a single collection slot. Keep its projection deterministic.
        SELECT c.collection_id,c.title,c.kind,c.include_in_library,m.role,m.position,m.position_status,
               m.issue_designation,m.issue_date,m.issue_date_end,m.cumulative_number,m.periodical_name_id
        FROM {catalog}catalog_collection_members m
        JOIN {catalog}catalog_collections c USING(collection_id)
        WHERE m.publication_id=p.publication_id AND c.include_in_library
        ORDER BY c.collection_id LIMIT 1
    ) collection ON true
    ORDER BY d.md5
"""
_CREDITS = """
    SELECT c.publication_id,c.role,c.position,c.nested_position,g.role_name,n.raw_name,
           e.entity_id, coalesce(e.display_name,n.raw_name) AS display_name,
           coalesce(e.kind,n.kind) AS kind
    FROM {catalog}catalog_contributions c JOIN export_publications p USING(publication_id)
    JOIN {catalog}catalog_credit_groups g USING(publication_id,role,position)
    JOIN {catalog}catalog_names n USING(name_id)
    LEFT JOIN {catalog}catalog_personality_reviews review ON review.entity_id=c.entity_id
    LEFT JOIN {catalog}personality_normalization_checkpoints cp
      ON c.role<>'publisher' AND n.kind='person' AND cp.raw_name={compact_name}
         AND cp.state='succeeded' AND cp.canonical_id IS NOT NULL
    LEFT JOIN {catalog}catalog_entities e
      ON e.entity_id=c.entity_id AND c.resolution='confirmed' AND e.approval='confirmed' AND e.status='active'
    WHERE c.role='publisher' OR coalesce(e.kind,n.kind)<>'person'
       OR (e.entity_id IS NOT NULL AND review.entity_id IS NOT NULL AND cp.canonical_id IS NOT NULL)
    ORDER BY c.publication_id,c.role,c.position,c.nested_position
""".replace("{compact_name}", compact_text("n.raw_name"))
_ENTITIES = """
    , entity_roles AS MATERIALIZED (
        SELECT DISTINCT c.entity_id,
               CASE c.role WHEN 'publisher' THEN 'publisher' ELSE 'personality' END AS entity_type
        FROM {catalog}catalog_contributions c JOIN export_publications p USING(publication_id)
        WHERE c.resolution='confirmed'
    )
    SELECT DISTINCT e.entity_id,e.kind,e.display_name,
           e.surname_full,e.surname_initials AS surname_initial,
           e.name_full,e.name_initials AS name_initial,
           e.father_name_full,e.father_name_initials AS father_name_initial,e.sex,e.title,
           c.entity_type,
           coalesce(n.raw_name,e.display_name) AS alias_name,
           h.name_id IS NOT NULL AS historical, h.start_year, h.end_year
    FROM entity_roles c
    JOIN {catalog}catalog_entities e USING(entity_id)
    LEFT JOIN {catalog}catalog_aliases a ON a.entity_id=e.entity_id AND a.approval='confirmed'
    LEFT JOIN {catalog}catalog_names n ON n.name_id=a.name_id
    LEFT JOIN {catalog}catalog_publisher_name_history h
      ON c.entity_type='publisher' AND h.entity_id=a.entity_id AND h.name_id=a.name_id AND h.approval='confirmed'
    WHERE e.approval='confirmed' AND e.status='active'
    ORDER BY entity_type,e.entity_id,alias_name,h.start_year,h.end_year
"""


class _SnapshotReader:
    def __init__(self, conn, schema, should_stop):
        self.conn, self.prefix, self.should_stop = conn, f'"{schema}".', should_stop

    def rows(self, query):
        if self.should_stop():
            raise ExportStopped("Static Library export stopped during snapshot")
        query = (_COHORT + query).replace("{catalog}", self.prefix)
        batch_size = config_integer("postgres", "read_batch_size")
        with self.conn.execute(text(query), execution_options={"yield_per": batch_size}) as result:
            for index, row in enumerate(result.mappings()):
                if index % batch_size == 0 and self.should_stop():
                    raise ExportStopped("Static Library export stopped during snapshot")
                yield dict(row)

    def grouped(self, query, key, value):
        result = defaultdict(list)
        for row in self.rows(query):
            result[row[key]].append(value(row))
        return result

    def publication_rows(self, table, *, order="position"):
        # Table/order names are code-owned; only the validated schema is interpolated.
        return f"""SELECT r.* FROM {{catalog}}catalog_{table} r
            JOIN export_publications p USING(publication_id) ORDER BY r.publication_id,r.{order}"""

    def publication_list(self, table, value, *, order="position"):
        return self.grouped(self.publication_rows(table, order=order), "publication_id", value)

    def references(self):
        urls = self.publication_list("reference_urls", lambda row: row["url"])
        authors = self.publication_list("reference_authors", compose_reference_author)
        references = {}
        for row in self.rows(self.publication_rows("references", order="publication_id")):
            key = row["publication_id"]
            references[key] = compose_reference(row, urls[key], authors[key])
        return references

    def sufficient_modes(self):
        return compose_sufficient_modes(self.rows("""
            SELECT m.md5,m.position FROM {catalog}catalog_sufficient_modes m
            JOIN export_documents d USING(md5) ORDER BY m.md5,m.position
        """), self.rows("""
            SELECT m.* FROM {catalog}catalog_sufficient_mode_items m
            JOIN export_documents d USING(md5) ORDER BY m.md5,m.group_position,m.position
        """))

    def previews(self):
        previews = {}
        for row in self.rows(f"""
            , preview_publications AS (
                SELECT p.publication_id, {periodical_preview_sql(catalog="{catalog}")} AS periodical
                FROM export_publications p
            ), latest_preview AS (
                SELECT DISTINCT ON(r.md5) r.md5,r.request_id,r.source_page_count,r.private
                FROM {{catalog}}catalog_preview_requests r JOIN export_documents d USING(md5)
                JOIN preview_publications p USING(publication_id)
                WHERE r.status='ready' AND r.private IS FALSE
                    AND (p.periodical OR r.recipe<>'{PERIODICAL_PREVIEW_RECIPE}')
                ORDER BY r.md5,
                    CASE WHEN p.periodical AND {matching_periodical_preview_sql(catalog="{catalog}")}
                         THEN 0 ELSE 1 END,
                    r.request_id DESC
            )
            SELECT r.*,page.role,page.page_number,page.small_key,page.large_key
            FROM latest_preview r LEFT JOIN {{catalog}}catalog_preview_pages page USING(request_id)
            ORDER BY r.md5,page.page_number
        """):
            preview = previews.setdefault(row["md5"], {
                "request_id": row["request_id"], "source_page_count": row["source_page_count"],
                "private": row["private"], "pages": [],
            })
            if row["role"] is not None:
                preview["pages"].append(row)
        return previews

    def bibliographic_lists(self):
        return {
            "periodical_history": self.grouped("""
                SELECT n.collection_id,n.name_id,n.name,n.start_year,n.end_year
                FROM {catalog}catalog_periodical_names n
                JOIN {catalog}catalog_collections c USING(collection_id)
                WHERE c.include_in_library AND c.kind='periodical'
                ORDER BY n.collection_id,n.sort_order
            """, "collection_id", dict),
            "languages": self.publication_list("publication_languages", lambda row: row["language"]),
            "credits": self.grouped(_CREDITS, "publication_id", dict),
            "identifiers": self.publication_list("identifiers", lambda row: row["value"], order="position,r.kind"),
            "genres": self.publication_list("genres", lambda row: row["value"]),
            "subjects": self.publication_list("subjects", compose_subject),
            "audiences": self.publication_list("audiences", compose_audience),
            "references": self.references(),
            "access_modes": self.grouped("""
                SELECT a.md5,a.mode FROM {catalog}catalog_document_access_modes a
                JOIN export_documents d USING(md5) ORDER BY a.md5,a.position
            """, "md5", lambda row: row["mode"]),
            "sufficient_modes": self.sufficient_modes(),
            "classifications": {row["classification_id"]: row["path"] for row in self.rows("""
                -- catalog_path collapses partially translated paths to null.
                SELECT c.classification_id, labels.path
                FROM {catalog}catalog_classifications c
                CROSS JOIN LATERAL (
                    WITH RECURSIVE branch AS (
                        SELECT parent_id, ddc, label_en, label_tt, 0 AS depth
                        FROM {catalog}catalog_classification_nodes WHERE node_id=c.node_id
                        UNION ALL
                        SELECT n.parent_id, n.ddc, n.label_en, n.label_tt, b.depth+1
                        FROM branch b JOIN {catalog}catalog_classification_nodes n ON n.node_id=b.parent_id
                    )
                    SELECT jsonb_build_object(
                        'ddc', max(ddc),
                        'path_en', jsonb_agg(label_en ORDER BY depth DESC),
                        'path_tt', jsonb_agg(label_tt ORDER BY depth DESC)
                    ) AS path FROM branch
                ) labels
                WHERE EXISTS(SELECT 1 FROM export_publications p WHERE p.classification_id=c.classification_id)
            """)},
        }


def _attach_metadata(document, lists, previews):
    key, md5 = document["publication_id"], document["md5"]
    document["periodical_history"] = lists["periodical_history"].get(document["collection_id"])
    path = lists["classifications"].get(document["classification_id"])
    if path:
        document.update(ddc=path["ddc"], path_en=path["path_en"], path_tt=path.get("path_tt"))
    contributions = lists["credits"][key]
    document["schema_org"] = compose_export_metadata(document, md5, lists, credits=contributions, path=path)
    document["contributions"] = contributions
    document["preview"] = previews.get(md5)


class LibrarySiteExportRepository:
    """Use one shared pool connection and one consistent, read-only transaction."""

    def __init__(self, database_url: str, *, schema: str) -> None:
        if not _SCHEMA_RE.fullmatch(schema):
            raise ValueError("Invalid catalog schema")
        self.schema = schema
        self._engine = acquire_postgres_engine(database_url, schema=schema)

    def dispose(self) -> None:
        release_postgres_engine(self._engine)

    def _preflight(self, conn):
        check_catalog_schema(conn, schema=self.schema, required=_REQUIRED,
                             minimum_revision="20261229_0089", operation="Static Library export")

    @contextmanager
    def publication_session(self):
        """Keep the snapshot session reserved until publication finishes."""
        with postgres_session_lock(
            self._engine, _EXPORT_KEY,
            busy_error=RuntimeError("Another Library export is publishing. Retry after it finishes."),
            lost_session_error=RuntimeError("Library export lost its PostgreSQL session."),
            lost_lock_error=RuntimeError("Library export lost its publication lock."),
        ) as conn:
            next_probe = monotonic() + _PROBE_INTERVAL_SECONDS

            def check_lock(*, force=True):
                nonlocal next_probe
                if conn.closed or conn.invalidated:
                    raise RuntimeError("Library export lost its PostgreSQL session.")
                # Snapshot queries already use the session, including streamed reads.
                if not force and (monotonic() < next_probe or conn.in_transaction()):
                    return
                with conn.begin():
                    if not conn.scalar(_OWNS_EXPORT_LOCK):
                        raise RuntimeError("Library export lost its publication lock.")
                next_probe = monotonic() + _PROBE_INTERVAL_SECONDS

            yield partial(self.load_snapshot, connection=conn), check_lock

    def load_snapshot(self, *, connection=None, should_stop=lambda: False, log=lambda _message: None, timings=None):
        """Read normalized facts and exact identities without any catalog mutation."""
        session = self._engine.connect() if connection is None else nullcontext(connection)
        with session as conn:
            conn.execution_options(isolation_level="REPEATABLE READ")
            with conn.begin():
                conn.execute(text("SET TRANSACTION READ ONLY"))
                conn.execute(text("SET LOCAL statement_timeout = '60s'"))
                conn.execute(text("SET LOCAL jit = off"))
                with measure_export_stage(timings, "catalog_preflight"):
                    self._preflight(conn)
                log("static library export: catalog preflight passed; reading consistent snapshot")
                reader = _SnapshotReader(conn, self.schema, should_stop)
                with measure_export_stage(timings, "catalog_candidates"):
                    candidates = list(reader.rows(_CANDIDATES))
                log(f"static library export: snapshot documents={len(candidates)}")
                with measure_export_stage(timings, "catalog_bibliography"):
                    lists = reader.bibliographic_lists()
                with measure_export_stage(timings, "catalog_entities"):
                    entities = list(reader.rows(_ENTITIES))
                with measure_export_stage(timings, "catalog_previews"):
                    previews = reader.previews()
                log(f"static library export: snapshot credits={sum(map(len, lists['credits'].values()))} public_previews={len(previews)}")
        with measure_export_stage(timings, "metadata_composition"):
            for document in candidates:
                if should_stop():
                    raise ExportStopped("Static Library export stopped during metadata composition")
                _attach_metadata(document, lists, previews)
        return candidates, entities


__all__ = ["LibrarySiteExportRepository"]
