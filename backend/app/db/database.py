"""SQLite storage for scan history (local development).

The database path can be overridden with the ``PHISHMARK_DB_PATH`` environment
variable (used by the test suite to avoid touching the real database). The
default location is ``backend/data/phishmark.db``.

All statements are parameterized -- submitted URLs are stored as data only and
never executed or visited.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class DatabaseUnavailableError(RuntimeError):
    """Raised when the SQLite database cannot be opened or written to."""


def get_db_path() -> Path:
    """Resolve the SQLite database path (env override wins for tests)."""
    override = os.environ.get("PHISHMARK_DB_PATH")
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "data" / "phishmark.db"


_SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    url            TEXT    NOT NULL,
    prediction     TEXT    NOT NULL CHECK (prediction IN ('PHISH', 'SAFE')),
    probability    REAL    NOT NULL CHECK (probability >= 0.0 AND probability <= 1.0),
    risk_score     INTEGER NOT NULL CHECK (risk_score >= 0 AND risk_score <= 100),
    risk_level     TEXT    NOT NULL CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    model_name     TEXT,
    model_version  TEXT,
    explanation    TEXT    NOT NULL,
    features       TEXT    NOT NULL,
    created_at     TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_scans_created_at ON scans (created_at DESC);
"""


def init_db() -> None:
    """Create the scans table and index if they do not exist (idempotent)."""
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with sqlite3.connect(str(path)) as connection:
            connection.executescript(_SCHEMA)
    except sqlite3.Error as error:
        raise DatabaseUnavailableError(str(error)) from error


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """Context manager yielding a row-factory connection with a fresh schema.

    The commit/rollback lifecycle is handled here so callers only worry about
    the actual query. SQLite errors surface as ``sqlite3.Error``; the service
    layer converts them into ``DatabaseUnavailableError``.
    """
    init_db()
    connection: sqlite3.Connection | None = None
    try:
        connection = sqlite3.connect(str(get_db_path()))
        connection.row_factory = sqlite3.Row
    except sqlite3.Error as error:
        if connection is not None:
            connection.close()
        raise DatabaseUnavailableError(str(error)) from error

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
