"""SQLite connection helpers.

SQLite rather than PostgreSQL because the deliverable has to run on a marker's
laptop with one command and no server. The SQL in database/setup_and_queries.sql
is written in portable form, so moving to PostgreSQL means changing the
connection string and the AUTOINCREMENT keyword, not the queries.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from ..config import DB_PATH, SCHEMA_SQL


def connect(path: Path | str = DB_PATH) -> sqlite3.Connection:
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def session(path: Path | str = DB_PATH):
    connection = connect(path)
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def execute_script(path: Path | str = SCHEMA_SQL, connection: sqlite3.Connection | None = None) -> None:
    sql = Path(path).read_text(encoding="utf-8")
    owned = connection is None
    connection = connection or connect()
    try:
        connection.executescript(sql)
        connection.commit()
    finally:
        if owned:
            connection.close()


def fetch_all(query: str, params: tuple = (), path: Path | str = DB_PATH) -> list[dict]:
    with session(path) as connection:
        return [dict(row) for row in connection.execute(query, params).fetchall()]


def fetch_one(query: str, params: tuple = (), path: Path | str = DB_PATH) -> dict | None:
    rows = fetch_all(query, params, path)
    return rows[0] if rows else None
