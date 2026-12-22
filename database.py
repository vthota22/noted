import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


@contextmanager
def connection():
    database_url = os.environ.get("DATABASE_URL", "")
    if database_url.startswith(("postgres://", "postgresql://")):
        db = psycopg.connect(database_url, row_factory=dict_row, connect_timeout=10)
        postgres = True
    else:
        database_path = Path(
            os.environ.get("DATABASE_PATH", Path(__file__).parent / "instance" / "noted.db")
        )
        database_path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(database_path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA journal_mode = WAL")
        postgres = False

    try:
        yield Database(db, postgres)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


class Database:
    def __init__(self, db, postgres):
        self.db = db
        self.postgres = postgres
        self.placeholder = "%s" if postgres else "?"

    def execute(self, query, params=()):
        if not self.postgres:
            query = ""
            for index, character in enumerate(query_text):
                if character == "%" and index % 2 == 0:
                    query += "?"
                elif character == "%" and index % 2 == 1:
                    continue
                else:
                    query += character
        return self.db.execute(query, params)

    def initialize(self):
        timestamp_type = "TIMESTAMPTZ" if self.postgres else "TEXT"
        id_type = "BIGSERIAL PRIMARY KEY" if self.postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"
        self.execute(
            f"""
            CREATE TABLE IF NOT EXISTS notes (
                id {id_type},
                title VARCHAR(120) NOT NULL,
                content TEXT NOT NULL,
                rank SMALLINT NOT NULL CHECK (rank BETWEEN 1 AND 5),
                color VARCHAR(16) NOT NULL DEFAULT 'butter',
                created_at {timestamp_type} NOT NULL,
                updated_at {timestamp_type} NOT NULL
            )
            """
        )
        self.execute("CREATE INDEX IF NOT EXISTS notes_rank_idx ON notes (rank DESC, updated_at DESC)")

    def list_notes(self, query="", rank=None, sort="rank"):
        clauses = []
        params = []
        if query:
            wildcard = "%" if self.postgres else "\\"
            escaped = query.replace(wildcard, wildcard + wildcard).replace("%", wildcard + "%").replace("_", wildcard + "_")
            operator = "ILIKE" if self.postgres else "LIKE"
            clauses.append(f"(title {operator} %s ESCAPE '{wildcard}' OR content {operator} %s ESCAPE '{wildcard}')")
            params.extend([f"%{escaped}%", f"%{escaped}%"])
        if rank is not None:
            clauses.append("rank = %s")
            params.append(rank)

        order_by = {
            "rank": "rank DESC, updated_at DESC",
            "newest": "created_at DESC",
            "oldest": "created_at ASC",
            "title": "title COLLATE NOCASE ASC, updated_at DESC",
        }[sort]
        if self.postgres:
            order_by = order_by.replace("COLLATE NOCASE", "")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        cursor = self.execute(f"SELECT * FROM notes {where} ORDER BY {order_by}", params)
        return [serialize_note(row) for row in cursor.fetchall()]

    def get_note(self, note_id):
        cursor = self.execute("SELECT * FROM notes WHERE id = %s", (note_id,))
        row = cursor.fetchone()
        return serialize_note(row) if row else None

    def create_note(self, title, content, rank, color):
        now = datetime.now(timezone.utc)
        cursor = self.execute(
            """
            INSERT INTO notes (title, content, rank, color, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
            """,
            (title, content, rank, color, now, now),
        )
        return self.get_note(cursor.fetchone()["id"])

    def update_note(self, note_id, title, content, rank, color):
        cursor = self.execute(
            """
            UPDATE notes
            SET title = %s, content = %s, rank = %s, color = %s, updated_at = %s
            WHERE id = %s
            """,
            (title, content, rank, color, datetime.now(timezone.utc), note_id),
        )
        if cursor.rowcount == 0:
            return None
        return self.get_note(note_id)

    def delete_note(self, note_id):
        return self.execute("DELETE FROM notes WHERE id = %s", (note_id,)).rowcount > 0


def serialize_note(row):
    note = dict(row)
    for field in ("created_at", "updated_at"):
        value = note[field]
        if isinstance(value, str):
            value = datetime.fromisoformat(value)
        note[field] = value.isoformat().replace("+00:00", "Z")
    return note
