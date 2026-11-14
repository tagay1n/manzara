"""Shared read-only catalog column and migration-revision checks."""

import re
from collections import defaultdict

from sqlalchemy import text

from app.settings import configured_schema

VERSION_TABLE = "alembic_version_manzara"
_REVISION = re.compile(r"\d{8}_\d{4}")


def check_catalog_schema(conn, *, schema, required, minimum_revision, operation):
    """Inspect on the caller's read-only transaction; never install schema."""
    rows = conn.execute(text("""
        SELECT c.table_name,c.column_name FROM information_schema.columns c
        JOIN information_schema.tables t USING(table_catalog,table_schema,table_name)
        WHERE c.table_schema=:schema AND c.table_name=ANY(:relations)
          AND t.table_type='BASE TABLE'
    """), {"schema": schema, "relations": list(required)}).mappings()
    present = defaultdict(set)
    for row in rows:
        present[row["table_name"]].add(row["column_name"])
    missing = sorted(f"{table}.{column}" for table, columns in required.items()
                     for column in columns - present[table])
    if missing:
        raise RuntimeError(f"{operation} requires migrated catalog columns: " + ", ".join(missing))
    if not _REVISION.fullmatch(minimum_revision):
        raise ValueError("Invalid minimum catalog revision")
    version_schema = configured_schema("migration_version_schema")
    revision = str(conn.execute(text(
        f'SELECT version_num FROM "{version_schema}".{VERSION_TABLE}'
    )).scalar_one())
    if not _REVISION.fullmatch(revision) or int(revision.split("_")[1]) < int(minimum_revision.split("_")[1]):
        raise RuntimeError(f"{operation} requires catalog revision {minimum_revision} or later; apply migrations separately")
