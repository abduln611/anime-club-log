"""SQLite connections and first-run setup."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent


def connect(path):
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    # SQLite enforces foreign keys per connection.
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize(path, sample_titles=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(path)) as connection, connection:
        # Serialize startup so two launches cannot migrate the same database.
        connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 2:
            return
        if version not in (0, 1):
            raise RuntimeError(f"Unsupported database version {version}.")

        schema = (ROOT / "schema.sql").read_text(encoding="utf-8")
        if version == 1:
            migrate_from_v1(connection, path, schema)
        else:
            run_sql(connection, schema)
            if sample_titles:
                run_sql(connection, (ROOT / "seed.sql").read_text(encoding="utf-8"))
        connection.execute("PRAGMA user_version = 2")


def run_sql(connection, script):
    # executescript() would commit the transaction before applying this SQL.
    statement = ""
    for line in script.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            connection.execute(statement)
            statement = ""
    if statement.strip():
        raise RuntimeError("The SQL script ends mid-statement.")


def migrate_from_v1(connection, path, schema):
    # Snapshot the old database before changing its schema. The write lock on
    # connection keeps other writers from changing it while the backup runs.
    with NamedTemporaryFile(
        dir=path.parent, prefix=f"{path.stem}.before-v2-", suffix=".db", delete=False
    ) as backup_file:
        backup_path = Path(backup_file.name)
    try:
        with closing(connect(path)) as source, closing(sqlite3.connect(backup_path)) as backup:
            source.backup(backup)
    except BaseException:
        backup_path.unlink(missing_ok=True)
        raise

    connection.execute("ALTER TABLE watch_entries RENAME TO legacy_watch_entries")
    connection.execute("DROP INDEX IF EXISTS idx_watch_entries_anime")
    run_sql(connection, schema)
    connection.execute(
        """INSERT INTO watchlist (member_id, anime_id)
           SELECT member_id, anime_id FROM legacy_watch_entries WHERE status = 'watchlist'"""
    )
    connection.execute(
        """INSERT INTO watch_entries (member_id, anime_id, watched_on, rating, review)
           SELECT member_id, anime_id, watched_on, rating, review
           FROM legacy_watch_entries WHERE status = 'watched'"""
    )
    connection.execute("DROP TABLE legacy_watch_entries")
    connection.execute("DROP TABLE poll_votes")
    connection.execute("DROP TABLE poll_options")
    connection.execute("DROP TABLE polls")
