import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from twenty import settings
from twenty.paths import ROOT, data_dir

UNIQUE_ERRORS = (psycopg.errors.UniqueViolation, sqlite3.IntegrityError)


def now():
    return datetime.now(timezone.utc)


class Database:
    def __init__(self, connection, embedded):
        self.connection = connection
        self.embedded = embedded

    def execute(self, sql, parameters=(), *, lock=False):
        if self.embedded:
            sql = sql.replace("%s", "?").replace("state->>'status'", "json_extract(state, '$.status')")
            parameters = tuple(
                str(value) if isinstance(value, UUID)
                else value.isoformat() if isinstance(value, datetime)
                else json.dumps(value.obj) if isinstance(value, Jsonb)
                else value
                for value in parameters
            )
        elif lock:
            sql += " FOR UPDATE"
        return self.connection.execute(sql, parameters)


@contextmanager
def connect(*, write=False):
    engine = settings.setting("DB_ENGINE", "sqlite")
    if engine == "sqlite":
        folder = data_dir()
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        connection = sqlite3.connect(folder / "arena.sqlite3", timeout=30)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys=ON")
            with connection:
                if write:
                    connection.execute("BEGIN IMMEDIATE")
                yield Database(connection, True)
        finally:
            connection.close()
        return
    if engine != "postgres":
        raise RuntimeError("DB_ENGINE must be sqlite or postgres.")
    password = settings.setting("DB_PASSWORD")
    if not password:
        raise RuntimeError("Set DB_PASSWORD for your PostgreSQL account in .env.")
    with psycopg.connect(
        host=settings.setting("DB_HOST", "127.0.0.1"),
        port=settings.setting("DB_PORT", "5432"),
        dbname=settings.setting("DB_NAME", "twenty_questions"),
        user=settings.setting("DB_USER", "postgres"),
        password=password,
        connect_timeout=5,
        row_factory=dict_row,
    ) as connection:
        yield Database(connection, False)


def initialize():
    with connect() as db:
        if db.embedded:
            schema = (ROOT / "schema.sqlite.sql").read_text(encoding="utf-8")
            db.connection.executescript("BEGIN IMMEDIATE;\n" + schema + "\nCOMMIT;")
        else:
            schema = (ROOT / "schema.sql").read_text(encoding="utf-8")
            db.connection.execute(schema, prepare=False)
