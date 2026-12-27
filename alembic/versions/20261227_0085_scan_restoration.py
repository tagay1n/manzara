"""Finite page audits and reversible scan changes."""

from alembic import op

revision = "20261227_0085"
down_revision = "20261227_0084"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    s = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    # Audit coverage deliberately survives removal of an unmodified source.
    op.execute(f"""CREATE TABLE {s}.scan_scopes (
        id uuid PRIMARY KEY, started_at timestamptz NOT NULL DEFAULT now(),
        closed_at timestamptz, unattended boolean NOT NULL, inventory text[] NOT NULL DEFAULT '{{}}'
    )""")
    op.execute(f"CREATE UNIQUE INDEX scan_open_scope ON {s}.scan_scopes ((true)) WHERE closed_at IS NULL")
    op.execute(f"""CREATE TABLE {s}.scan_books (
        md5 text PRIMARY KEY CHECK (md5 ~ '^[0-9a-f]{{32}}$'),
        scope_id uuid NOT NULL REFERENCES {s}.scan_scopes, publication_id bigint NOT NULL,
        page_count integer CHECK (page_count > 0),
        state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','blocked','unchanged','ready')),
        draft jsonb, redo integer CHECK (redo > 0), reason text,
        report_id uuid, result_md5 text CHECK (result_md5 ~ '^[0-9a-f]{{32}}$'),
        result_sha256 text, report_sha256 text, updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute(f"CREATE INDEX scan_work ON {s}.scan_books(scope_id,state,publication_id,md5)")
    op.execute(f"""CREATE TABLE {s}.scan_pages (
        id uuid PRIMARY KEY, md5 text NOT NULL REFERENCES {s}.scan_books,
        source_page integer NOT NULL CHECK (source_page > 0),
        outcome text NOT NULL CHECK (outcome IN ('clean','corrected','preserved','unrepairable','question')),
        evidence jsonb NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
        superseded boolean NOT NULL DEFAULT false
    )""")
    op.execute(f"""CREATE UNIQUE INDEX scan_current_page ON {s}.scan_pages(md5,source_page)
        WHERE NOT superseded""")
    # Keep both document identities. The old cleanup executor must never cascade these rows.
    op.execute(f"""CREATE TABLE {s}.scan_changes (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        source_md5 text NOT NULL REFERENCES {s}.catalog_documents(md5) ON DELETE RESTRICT,
        target_md5 text NOT NULL REFERENCES {s}.catalog_documents(md5) ON DELETE RESTRICT,
        CHECK (source_md5 <> target_md5), publication_id bigint NOT NULL,
        phase text NOT NULL CHECK (phase IN ('staged','switched','queued','archived')),
        archive_key text NOT NULL, archive_bucket text NOT NULL, original_size bigint NOT NULL,
        reviewed jsonb NOT NULL, cleanup_id bigint UNIQUE REFERENCES {s}.document_cleanup_queue,
        started_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute(f"CREATE INDEX scan_sources ON {s}.scan_changes(source_md5,id DESC)")
    op.execute(f"CREATE INDEX scan_targets ON {s}.scan_changes(target_md5,id DESC)")
    op.execute(f"""CREATE VIEW {s}.scan_inactive AS
        SELECT md5, phase FROM (
            SELECT DISTINCT ON (md5) md5,phase,inactive FROM (
                SELECT id,source_md5 AS md5,phase,phase<>'staged' AS inactive FROM {s}.scan_changes
                UNION ALL SELECT id,target_md5,phase,phase='staged' FROM {s}.scan_changes
            ) events ORDER BY md5,id DESC
        ) latest WHERE inactive""")


def downgrade():
    raise RuntimeError("Removing scan history and archive references requires explicit recovery planning")
