"""Catalog publisher analysis composition and session locking."""

from __future__ import annotations

from contextlib import contextmanager

from app.postgres_session_lock import postgres_session_lock


class PublisherMergeRepository:
    def publisher_catalog(self):
        """Compose catalog-native generation without the retired review workbench."""
        from app.catalog.publisher_analysis import PublisherCatalogStore
        from app.catalog.repository import CatalogRepository

        if self._engine is None:
            raise RuntimeError("Publisher clustering requires the shared PostgreSQL engine")
        return PublisherCatalogStore(CatalogRepository(self._engine, schema=self.schema))

    @contextmanager
    def publisher_analysis_lock(self):
        """Reserve one session, leaving another for short catalog transactions."""
        if self.pool_size < 2:
            raise ValueError(
                "Publisher analysis requires a database pool of at least two connections."
            )
        if self._engine is None:
            raise RuntimeError("Publisher clustering requires the shared PostgreSQL engine")
        with postgres_session_lock(
            self._engine, "726193450", commit=True,
            busy_error=ValueError("A publisher analysis is already active."),
            lost_session_error=RuntimeError("Publisher analysis lost its database session"),
            lost_lock_error=RuntimeError("Publisher analysis lock ownership was lost"),
        ):
            yield
