"""Keep a periodical's cumulative numbering and printed dates on its membership."""

from alembic import op

revision = "20261222_0081"
down_revision = "20261221_0080"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    table = f"{schema}.catalog_collection_members"
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"""ALTER TABLE {table}
        ADD COLUMN cumulative_number text,
        ADD COLUMN issue_date text,
        ADD COLUMN issue_date_end text,
        ADD CONSTRAINT ck_member_issue_role CHECK (
            role IS NOT DISTINCT FROM 'issue' OR
            (cumulative_number IS NULL AND issue_date IS NULL AND issue_date_end IS NULL)),
        ADD CONSTRAINT ck_member_cumulative_number CHECK (
            cumulative_number ~ '^[0-9]+([–-][0-9]+)?$'),
        ADD CONSTRAINT ck_member_issue_span CHECK (
            issue_date_end IS NULL OR (issue_date IS NOT NULL AND
            length(issue_date_end) = length(issue_date) AND issue_date_end > issue_date))""")
    # A month is valid on its own. Never store an invented first day.
    for column in ("issue_date", "issue_date_end"):
        op.execute(f"""ALTER TABLE {table} ADD CONSTRAINT ck_member_{column} CHECK (
            {column} ~ '^[0-9]{{4}}-[0-9]{{2}}(-[0-9]{{2}})?$' AND
            pg_input_is_valid(CASE WHEN length({column}) = 7 THEN {column} || '-01'
                                   ELSE {column} END, 'date'))""")


def downgrade():
    raise RuntimeError("Preserve issue dates and cumulative numbering before reverting title normalization")
