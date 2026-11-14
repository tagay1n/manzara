"""Shared durable PostgreSQL and disposable local-state primitives."""

from __future__ import annotations

import json
import re
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable

from sqlalchemy import text

from app.artifacts import local_state_path as configured_local_state_path
from app.local_state import LocalStateStore
from app.postgres_engine import (
    MAX_POSTGRES_POOL_SIZE,
    acquire_postgres_engine,
    configured_postgres_pool_size,
    configured_timeout_sql,
    get_postgres_engine_metrics,
    release_postgres_engine,
)
from app.settings import configured_schema


def utc_now() -> str:
    """Return current UTC timestamp in ISO format."""
    return datetime.now(timezone.utc).isoformat()


class CoreRepository:
    """Connection lifecycle and shared conversion helpers."""

    def __init__(
        self,
        database_url: str,
        schema: str | None = None,
        *,
        pool_size: int | None = None,
        local_state_path: Path | str | None = None,
    ):
        self.database_url = str(database_url).strip()
        if not self.database_url:
            raise ValueError("database_url must be non-empty")
        if self.database_url.startswith("postgresql+psycopg2://"):
            self.database_url = "postgresql://" + self.database_url.split("://", 1)[1]
        if self.database_url.startswith("postgresql+psycopg://"):
            self.database_url = "postgresql://" + self.database_url.split("://", 1)[1]
        self.schema = configured_schema("database_schema") if schema is None else schema.strip()
        requested_pool_size = (
            configured_postgres_pool_size()
            if pool_size is None
            else pool_size
        )
        if type(requested_pool_size) is not int or not 1 <= requested_pool_size <= MAX_POSTGRES_POOL_SIZE:
            raise ValueError(f"pool_size must be between 1 and {MAX_POSTGRES_POOL_SIZE}")
        self.pool_size = requested_pool_size
        self._engine = acquire_postgres_engine(
            self.database_url,
            schema=self.schema,
            pool_size=self.pool_size,
        )
        self._lock = threading.Lock()
        self._progress_last_published: dict[int, float] = {}
        self._local_state = LocalStateStore(
            local_state_path
            if local_state_path is not None
            else configured_local_state_path()
        )


    @contextmanager
    def _runtime_connect(self, *, immediate: bool = False) -> Iterable[Any]:
        """Open one short transaction against mandatory machine-local state."""
        with self._local_state.connect(immediate=immediate) as conn:
            yield conn


    def close(self) -> None:
        """Close all persistent PostgreSQL connections."""
        if self._engine is not None:
            release_postgres_engine(self._engine)
            self._engine = None


    def get_pool_metrics(self) -> Dict[str, int]:
        """Return connection/query counters for diagnostics and benchmarks."""
        return get_postgres_engine_metrics(self._engine)


    @property
    def local_state_path(self) -> Path:
        return self._local_state.path


    def init_local_state(self) -> None:
        """Initialize disposable runtime state without migrating PostgreSQL."""
        self._local_state.initialize()

    def check_personality_catalog(self) -> None:
        """Read-only preflight for the supported normalized catalog contract."""
        required = {
            "catalog_publications": {"publication_id", "has_metadata", "metadata_present"},
            "catalog_publication_languages": {"publication_id", "position", "language"},
            "catalog_documents": {"md5", "publication_id", "inclusion"},
            "catalog_names": {"name_id", "kind", "raw_name"},
            "catalog_entities": {"entity_id", "kind", "approval", "identity_key", "revision"},
            "catalog_aliases": {"alias_id", "name_id", "entity_id", "approval", "revision"},
            "catalog_alias_reviews": {"alias_id", "name_id", "entity_id", "successful_model", "source_roles"},
            "catalog_entity_roles": {"entity_id", "role"},
            "catalog_contributions": {"contribution_id", "publication_id", "name_id", "role", "position", "nested_position"},
            "catalog_credit_groups": {"publication_id", "role", "position"},
            "catalog_protections": {"record_kind", "record_key", "field"},
            "personality_normalization_checkpoints": {"raw_name", "canonical_id", "source_fingerprint", "state", "decision_reason", "decision_evidence"},
        }
        if self._engine is None:
            raise RuntimeError("Personality preflight requires the shared PostgreSQL engine")
        with self._engine.begin() as conn:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            conn.execute(text(configured_timeout_sql("statement_timeout", "preflight_timeout_seconds")))
            rows = conn.execute(
                text("SELECT table_name,column_name FROM information_schema.columns "
                     "WHERE table_schema=:schema AND table_name=ANY(:relations)"),
                {"schema": self.schema, "relations": list(required)},
            ).mappings().all()
            present: dict[str, set[str]] = {}
            for row in rows:
                present.setdefault(row["table_name"], set()).add(row["column_name"])
            missing = [f"{table}.{column}" for table, columns in required.items()
                       for column in sorted(columns - present.get(table, set()))]
            if missing:
                raise RuntimeError("Catalog is incompatible with personality normalization; missing: " + ", ".join(missing))
            version_schema = str(configured_schema("migration_version_schema"))
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", version_schema):
                raise ValueError("Invalid migration version schema")
            revision = conn.execute(text(f'SELECT version_num FROM "{version_schema}".alembic_version_manzara')).scalar_one()
            if not re.fullmatch(r"\d{8}_\d{4}", str(revision)) or int(str(revision).split("_")[1]) < 67:
                raise RuntimeError("Catalog revision 20261012_0067 or later is required; apply migrations separately.")


    def _decode_summary(self, raw_summary: Any) -> Dict[str, Any]:
        text = str(raw_summary or "").strip()
        if not text:
            return {}
        try:
            parsed = json.loads(text)
        except Exception:
            return {}
        return parsed if isinstance(parsed, dict) else {}


    def _row_to_run(self, row: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(row)
        payload["summary"] = self._decode_summary(payload.pop("summary_json", "{}"))
        payload["progress"] = self._decode_summary(payload.pop("progress_json", "{}"))
        payload["provider_wait"] = self._decode_summary(payload.pop("provider_wait_json"))
        return payload
