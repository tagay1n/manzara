"""Persist page judgments independently of file lifetimes and transient workspaces."""

import json
from contextlib import contextmanager
from uuid import uuid4

from sqlalchemy import text

from app.catalog.cleanup_eligibility import active_document_cleanup_sql
from app.catalog.contracts import nonblank
from app.catalog.document_locks import lock_document_rows

SCAN_LOCK = "hashtext(current_schema()),hashtext('scan-restoration')"
_UNTOUCHED = """s.id=:scope AND s.closed_at IS NULL AND NOT s.unattended
    AND b.state='pending' AND b.draft IS NULL AND b.redo IS NULL
    AND NOT EXISTS (SELECT FROM scan_pages p WHERE p.md5=b.md5)"""


@contextmanager
def transaction(conn, *, write=False):
    if conn.invalidated:
        raise RuntimeError("Lost scan session. Reconcile status before resuming.")
    with conn.begin():
        conn.exec_driver_sql("SET TRANSACTION READ WRITE" if write else "SET TRANSACTION READ ONLY")
        yield conn


def _one(conn, sql, **params):
    row = conn.execute(text(sql), params).mappings().one_or_none()
    return dict(row) if row else None


def current(conn):
    return _one(
        conn,
        """SELECT b.*,s.unattended FROM scan_scopes s
        CROSS JOIN LATERAL unnest(s.inventory) WITH ORDINALITY AS f(md5,pos)
        JOIN scan_books b ON b.scope_id=s.id AND b.md5=f.md5
        WHERE s.closed_at IS NULL AND b.state='pending'
        ORDER BY f.pos LIMIT 1""",
    )


def untouched(conn, scope):
    """Only unstarted books of the requested open pass, in its frozen order."""
    rows = conn.execute(
        text(f"""SELECT b.md5,b.publication_id
        FROM scan_scopes s
        CROSS JOIN LATERAL unnest(s.inventory) WITH ORDINALITY AS f(md5,pos)
        JOIN scan_books b ON b.scope_id=s.id AND b.md5=f.md5
        WHERE {_UNTOUCHED}
        ORDER BY f.pos"""),
        {"scope": scope},
    ).mappings()
    return [dict(row) for row in rows]


def status(conn, digest):
    if digest:
        book = _one(conn, "SELECT * FROM scan_books WHERE md5=:m", m=digest)
        changes = conn.execute(
            text("""SELECT id,source_md5,target_md5,phase,cleanup_id
            FROM scan_changes WHERE source_md5=:m OR target_md5=:m ORDER BY id"""),
            {"m": digest},
        )
        return {"book": book, "changes": [dict(row) for row in changes.mappings()]}
    scope = _one(
        conn,
        """SELECT id,started_at,closed_at,unattended,cardinality(inventory) AS frozen
        FROM scan_scopes ORDER BY started_at DESC LIMIT 1""",
    )
    if not scope:
        return {"scope": None}
    counts = dict(
        conn.execute(
            text("""SELECT state,count(*) FROM scan_books
        WHERE scope_id=:s GROUP BY state"""),
            {"s": scope["id"]},
        ).all()
    )
    pages = dict(
        conn.execute(
            text("""SELECT outcome,count(*) FROM scan_pages JOIN scan_books USING(md5)
        WHERE scope_id=:s AND NOT superseded GROUP BY outcome"""),
            {"s": scope["id"]},
        ).all()
    )
    exceptions = conn.execute(
        text("""SELECT md5,reason FROM scan_books
        WHERE state='blocked' ORDER BY updated_at DESC LIMIT 20""")
    ).mappings()
    return {
        "scope": scope,
        "books": counts,
        "pages": pages,
        "next": current(conn),
        "recent_blocks": [dict(row) for row in exceptions],
    }


def _scope(conn, unattended=False):
    if conn.execute(text("SELECT 1 FROM scan_scopes WHERE closed_at IS NULL")).first():
        raise ValueError("Finish the open pass first")
    key = uuid4()
    conn.execute(text("INSERT INTO scan_scopes(id,unattended) VALUES(:s,:a)"), {"s": key, "a": unattended})
    return key


def freeze(conn, targets, unattended):
    scope = _scope(conn, unattended)
    rows = conn.execute(
        text("""INSERT INTO scan_books(md5,publication_id,scope_id)
        SELECT f.md5,f.publication_id,:s FROM jsonb_to_recordset(CAST(:files AS jsonb))
        AS f(md5 text,publication_id bigint)
        WHERE NOT EXISTS (SELECT FROM scan_changes c WHERE c.target_md5=f.md5)
        AND NOT EXISTS (SELECT FROM scan_books b WHERE b.result_md5=f.md5)
        ON CONFLICT DO NOTHING RETURNING md5"""),
        {"s": scope, "files": json.dumps(targets)},
    ).all()
    conn.execute(
        text("""UPDATE scan_scopes SET inventory=ARRAY(
        SELECT b.md5 FROM scan_books b
        JOIN unnest(CAST(:ordered AS text[])) WITH ORDINALITY AS f(md5,pos) USING(md5)
        WHERE b.scope_id=:s ORDER BY f.pos) WHERE id=:s"""),
        {"s": scope, "ordered": list(dict.fromkeys(item["md5"] for item in targets))},
    )
    _close(conn)
    return {"scope": scope, "frozen": len(rows), "unattended": unattended}


def _close(conn):
    conn.execute(
        text("""UPDATE scan_scopes s SET closed_at=now() WHERE closed_at IS NULL
        AND NOT EXISTS (SELECT FROM scan_books b WHERE b.scope_id=s.id AND state='pending')""")
    )


def reopen(conn, args):
    book = _one(conn, "SELECT * FROM scan_books WHERE md5=:m FOR UPDATE", m=args.md5)
    if not book:
        raise ValueError("Unknown source")
    if args.action == "retry":
        if book["state"] != "blocked":
            raise ValueError("Only blocked books can be retried")
        mode = conn.execute(
            text("SELECT unattended FROM scan_scopes WHERE id=:s"), {"s": book["scope_id"]}
        ).scalar_one()
        page, reason = book["redo"], book["reason"]
    else:
        if book["state"] not in ("ready", "unchanged") or not _one(
            conn,
            """
                SELECT id FROM scan_pages WHERE md5=:m AND source_page=:p AND NOT superseded""",
            m=args.md5,
            p=args.page,
        ):
            raise ValueError("Choose a completed book and audited page")
        mode, page, reason = False, args.page, nonblank(args.reason, "reason")
    source(conn, args.md5, book["publication_id"])
    key = _scope(conn, mode)
    conn.execute(text("UPDATE scan_scopes SET inventory=ARRAY[:m] WHERE id=:s"), {"m": args.md5, "s": key})
    conn.execute(
        text("""UPDATE scan_books SET state='pending',scope_id=:s,redo=:p,reason=:r,
        draft=NULL,report_id=NULL,result_md5=NULL,result_sha256=NULL,report_sha256=NULL,
        updated_at=now() WHERE md5=:m"""),
        {"s": key, "m": args.md5, "p": page, "r": reason},
    )
    return {"scope": key, "md5": args.md5, "page": page}


def source(conn, digest, publication=None, *, lock=False):
    if lock:
        lock_document_rows(conn, digest)
    row = _one(
        conn,
        f"""SELECT d.md5,d.publication_id,d.revision,p.revision AS pub_revision,
        s.locator,s.size,s.revision AS storage_revision,r.evidence_batch::text AS review
        FROM catalog_documents d JOIN catalog_publications p USING(publication_id)
        JOIN catalog_locations s ON s.md5=d.md5 AND s.provider='s3' AND s.purpose='primary'
        JOIN catalog_library_reviews r ON r.md5=d.md5
        WHERE d.md5=:m AND p.merged_into_id IS NULL AND p.metadata_present
          AND d.inclusion='included' AND d.selected AND d.complete AND NOT d.restricted
          AND d.mime_type='application/pdf' AND d.evaluation_method ~ '[^[:space:]]'
          AND s.verified_at IS NOT NULL AND s.size>0 AND s.locator IS NOT NULL
          AND NOT {active_document_cleanup_sql()}
          {"FOR UPDATE OF p,r" if lock else ""}""",
        m=digest,
    )
    if not row or publication is not None and row["publication_id"] != publication:
        raise RuntimeError(f"Eligibility or publication changed for {digest}")
    return row


def identity(row):
    return {k: v for k, v in row.items() if k != "locator"}


def reconstruction_sources(conn, digests, *, donor_scope=None):
    """Only an explicitly scoped, untouched donor may overlap a supervised pass."""
    if donor_scope is not None:
        if len(digests) != 2 or digests[0] == digests[1]:
            raise ValueError("--donor-scope requires a distinct --donor")
        # Serialize the final eligibility check through registration with scan next/start.
        if not conn.execute(text(f"SELECT pg_try_advisory_xact_lock({SCAN_LOCK})")).scalar_one():
            raise RuntimeError("A scan operation is running")
    if conn.execute(
        text("""SELECT 1 FROM scan_books WHERE md5=ANY(:excluded) OR result_md5=ANY(:files)
                UNION ALL SELECT 1 FROM scan_changes
                WHERE source_md5=ANY(:files) OR target_md5=ANY(:files) LIMIT 1"""),
        {"files": list(digests), "excluded": list(digests if donor_scope is None else digests[:1])},
    ).first():
        raise ValueError("Use the existing scan review or version history for this file")
    inputs = [source(conn, digest) for digest in digests]
    if donor_scope is not None:
        donor = inputs[1]
        if not _one(
            conn,
            f"""SELECT b.md5 FROM scan_books b JOIN scan_scopes s ON s.id=b.scope_id
            WHERE {_UNTOUCHED} AND b.md5=:m AND b.publication_id=:publication
              AND b.md5=ANY(s.inventory) AND b.page_count IS NULL AND b.reason IS NULL
              AND b.report_id IS NULL AND b.report_sha256 IS NULL
              AND b.result_md5 IS NULL AND b.result_sha256 IS NULL""",
            scope=donor_scope, m=donor["md5"], publication=donor["publication_id"],
        ):
            raise ValueError("Donor must be untouched in the specified open supervised scan scope")
    return inputs


def guard(conn, snapshots):
    for snap in sorted(snapshots, key=lambda x: x["md5"]):
        if identity(source(conn, snap["md5"], lock=True)) != snap:
            raise RuntimeError("File facts changed. Reconcile the unfinished review.")


def page_number(conn, book, count):
    if book["page_count"] is not None and count != book["page_count"]:
        raise RuntimeError("Source page count changed")
    if not count:
        raise RuntimeError("Empty PDF")
    if book["redo"]:
        return book["redo"]
    return conn.execute(
        text("""SELECT min(n) FROM generate_series(1,:count) n
        WHERE NOT EXISTS (SELECT FROM scan_pages p WHERE p.md5=:m
        AND p.source_page=n AND NOT superseded)"""),
        {"count": count, "m": book["md5"]},
    ).scalar_one()


def context(conn, digest, number, before_sha256):
    """Use measurements from previous decisions, without reading those pages again."""
    return _one(
        conn,
        """
        WITH samples AS (
            SELECT source_page,evidence->'before' AS image,evidence->>'note' AS note
            FROM scan_pages WHERE md5=:m AND source_page<:n AND NOT superseded
            ORDER BY source_page DESC LIMIT 20
        )
        SELECT count(*) AS measured,
            percentile_disc(0.5) WITHIN GROUP (ORDER BY (image->>'width')::int) AS width,
            percentile_disc(0.5) WITHIN GROUP (ORDER BY (image->>'height')::int) AS height,
            percentile_disc(0.5) WITHIN GROUP (ORDER BY (image->>'angle')::float) AS tilt,
            (SELECT note FROM samples ORDER BY source_page DESC LIMIT 1) AS previous_note,
            (SELECT min(source_page) FROM scan_pages
             WHERE md5=:m AND source_page<:n AND NOT superseded
             AND evidence->'images'->>'before.png'=:sha) AS matches_scan
        FROM samples""",
        m=digest,
        n=number,
        sha=before_sha256,
    )


def save_draft(conn, book, count, draft):
    guard(conn, draft["sources"])
    conn.execute(
        text("""UPDATE scan_books SET page_count=:n,draft=CAST(:data AS jsonb),updated_at=now()
        WHERE md5=:m"""),
        {"n": count, "data": json.dumps(draft), "m": book["md5"]},
    )


def reserve_attempt(conn, book):
    """Interrupted and rejected proposals consume budget too."""
    conn.execute(
        text("""UPDATE scan_books
        SET draft=jsonb_set(draft,'{attempts}',to_jsonb((draft->>'attempts')::int+1)), updated_at=now()
        WHERE md5=:m AND draft->>'id'=:id AND (draft->>'attempts')::int<4 RETURNING md5"""),
        {"m": book["md5"], "id": book["draft"]["id"]},
    ).one()


def commit_page(conn, book, outcome, note, reference):
    draft = book["draft"]
    guard(conn, draft["sources"])
    page = draft["page"]
    if book["redo"]:
        conn.execute(
            text("""UPDATE scan_pages SET superseded=true
            WHERE md5=:m AND source_page=:p AND NOT superseded"""),
            {"p": page, "m": book["md5"]},
        )
    evidence = {**draft, "note": nonblank(note, "note"), "reference": reference}
    if book["redo"]:
        evidence["reaudit"] = book["reason"]
    conn.execute(
        text("""INSERT INTO scan_pages(id,md5,source_page,outcome,evidence)
        VALUES(:id,:m,:p,:o,CAST(:e AS jsonb))"""),
        {"id": draft["id"], "m": book["md5"], "p": page, "o": outcome, "e": json.dumps(evidence)},
    )
    conn.execute(
        text("""UPDATE scan_books SET draft=NULL,redo=NULL,reason=NULL,updated_at=now()
        WHERE md5=:m"""),
        {"m": book["md5"]},
    )
    return {"md5": book["md5"], "page": page, "outcome": outcome, "id": draft["id"]}


def audited(conn, digest, page):
    return bool(
        _one(
            conn,
            """SELECT id FROM scan_pages WHERE md5=:m AND source_page=:p AND NOT superseded""",
            m=digest,
            p=page,
        )
    )


def evidence(conn, book):
    rows = conn.execute(
        text("""SELECT source_page,outcome,evidence FROM scan_pages
        WHERE md5=:m AND NOT superseded ORDER BY source_page"""),
        {"m": book["md5"]},
    ).mappings()
    pages = [dict(r) for r in rows]
    if [r["source_page"] for r in pages] != list(range(1, book["page_count"] + 1)):
        raise RuntimeError("Incomplete source page coverage")
    return pages


def finish(conn, book, report, snapshots):
    guard(conn, snapshots)
    conn.execute(
        text("""UPDATE scan_books SET state=:state,report_id=:id,result_md5=:md5,
        result_sha256=:sha256,report_sha256=:report_sha256,updated_at=now() WHERE md5=:source"""),
        report,
    )
    _close(conn)


def block(conn, book, reason):
    conn.execute(
        text("""UPDATE scan_books SET state='blocked',reason=:r,updated_at=now()
        WHERE md5=:m"""),
        {"r": reason, "m": book["md5"]},
    )
    _close(conn)
