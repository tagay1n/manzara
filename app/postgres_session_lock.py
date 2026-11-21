"""Manage advisory locks that reserve a pooled PostgreSQL session."""

from contextlib import contextmanager

from sqlalchemy import text


@contextmanager
def postgres_session_lock(
    engine, key_sql, *, busy_error, lost_session_error, lost_lock_error,
    parameters=None, commit=False,
):
    """Yield the owning connection with its transaction closed. SQL keys are code-owned."""
    with engine.connect() as conn:
        finish = conn.commit if commit else conn.rollback
        try:
            acquired = conn.execute(text(f"SELECT pg_try_advisory_lock({key_sql})"), parameters).scalar_one()
            finish()
        except BaseException:
            # The lock may have been acquired even if the response was lost.
            conn.invalidate()
            raise
        if not acquired:
            raise busy_error

        body_failed = False
        try:
            yield conn
        except BaseException:
            body_failed = True
            raise
        finally:
            try:
                if conn.closed or conn.invalidated:
                    raise lost_session_error
                conn.rollback()
                unlocked = conn.execute(text(f"SELECT pg_advisory_unlock({key_sql})"), parameters).scalar_one()
                finish()
                if not unlocked:
                    raise lost_lock_error
            except BaseException:
                if not conn.closed:
                    conn.invalidate()
                if not body_failed:
                    raise
