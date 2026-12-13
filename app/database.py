"""Hardened local SQLite database connection management."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import DATABASE_DIR, DB_PATH


def ensure_database_dir(db_path: Path = DB_PATH) -> Path:
    """Ensure the local database directory exists and resolve the DB path safely."""
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    resolved = db_path.resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return resolved


def _apply_common_pragmas(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA temp_store = MEMORY;")


@contextmanager
def get_write_connection(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Open a read-write SQLite connection with WAL mode, FK enforcement, and safe rollback."""
    resolved = ensure_database_dir(db_path)
    conn = sqlite3.connect(str(resolved), timeout=10.0, isolation_level="DEFERRED")
    conn.row_factory = sqlite3.Row
    try:
        _apply_common_pragmas(conn)
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA secure_delete = ON;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def get_read_connection(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Open a least-privilege read-only SQLite connection for dashboard queries."""
    resolved = ensure_database_dir(db_path)
    uri = f"file:{resolved.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        _apply_common_pragmas(conn)
        conn.execute("PRAGMA query_only = ON;")
        yield conn
    finally:
        conn.close()
