"""Catalog publisher analysis composition and session locking."""

from __future__ import annotations

import sys
from contextlib import contextmanager

from sqlalchemy import text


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
        with self._engine.connect() as conn:
            try:
                acquired = conn.execute(text("SELECT pg_try_advisory_lock(726193450)")).scalar_one()
                # Session ownership survives COMMIT; remote analysis needs no open transaction.
                conn.commit()
            except BaseException:
                # An unknown acquisition acknowledgement can leave a session lock behind.
                conn.invalidate()
                raise
            if not acquired:
                raise ValueError("A publisher analysis is already active.")
            try:
                yield
            finally:
                body_failed = sys.exc_info()[0] is not None
                try:
                    if conn.closed or conn.invalidated:
                        raise RuntimeError("Publisher analysis lost its database session")
                    conn.rollback()
                    unlocked = conn.execute(text("SELECT pg_advisory_unlock(726193450)")).scalar_one()
                    conn.commit()
                    if not unlocked:
                        raise RuntimeError("Publisher analysis lock ownership was lost")
                except BaseException:
                    conn.invalidate()
                    if not body_failed:
                        raise
