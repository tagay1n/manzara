"""Store the containing publication independently of publisher credits."""

from pathlib import Path

from alembic import op
from sqlalchemy import DDL

revision = "20261213_0072"
down_revision = "20261207_0071"
branch_labels = None
depends_on = None


def upgrade():
    schema = op.get_context().opts["catalog_schema"]
    path = Path(__file__).resolve().parents[1] / "sql" / "publication_hosts_0072.sql"
    sql = path.read_text(encoding="utf-8").replace("__CATALOG_SCHEMA__", schema)
    op.execute(DDL("SET LOCAL lock_timeout = '5s'"))
    op.execute(DDL(sql.replace("%", "%%")))


def downgrade():
    raise RuntimeError("Removing recorded host publications requires explicit recovery planning")
