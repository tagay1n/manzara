"""Keep a printed special issue designation independent of numbering."""

from alembic import op

revision = "20261229_0089"
down_revision = "20261229_0088"
branch_labels = None
depends_on = None


def upgrade():
    ctx = op.get_context()
    schema = ctx.dialect.identifier_preparer.quote_identifier(ctx.opts["catalog_schema"])
    op.execute("SET LOCAL lock_timeout = '5s'")
    op.execute(f"""ALTER TABLE {schema}.catalog_collection_members
        ADD COLUMN issue_designation text,
        ADD CONSTRAINT ck_member_issue_designation CHECK (
            issue_designation IS NULL OR
            (role IS NOT DISTINCT FROM 'issue' AND issue_designation ~ '[^[:space:]]'))""")


def downgrade():
    raise RuntimeError("Preserve printed issue designations before reverting")
