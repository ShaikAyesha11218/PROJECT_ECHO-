import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, TypedDict


DEFAULT_DB_PATH = Path(__file__).with_name("echo.db")


class ChunkWithDocument(TypedDict):
    chunk_id: int
    document_id: int
    document_title: str
    content: str


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    filename TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (
        source_type IN ('resume', 'portfolio', 'certificate', 'skills',
                        'project', 'goals', 'other')
    ),
    raw_text TEXT NOT NULL,
    created_at TEXT NOT NULL,
    content_hash TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    content TEXT NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    UNIQUE (document_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    citations_json TEXT NOT NULL DEFAULT '[]',
    FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id
    ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_messages_conversation_created
    ON messages(conversation_id, created_at);
"""


@contextmanager
def open_database(
    db_path: str | Path = DEFAULT_DB_PATH,
) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(db_path)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
        connection.commit()
    finally:
        connection.close()


def initialize_database(db_path: str | Path = DEFAULT_DB_PATH) -> None:
    with open_database(db_path) as connection:
        connection.executescript(SCHEMA_SQL)


def _inserted_id(cursor: sqlite3.Cursor) -> int:
    if cursor.lastrowid is None:
        raise sqlite3.DatabaseError("SQLite did not return an inserted row ID.")
    return cursor.lastrowid


def _row_as_dict(row: sqlite3.Row | None) -> dict[str, object] | None:
    if row is None:
        return None
    return dict(row)


def _insert_document(
    connection: sqlite3.Connection,
    title: str,
    filename: str,
    source_type: str,
    raw_text: str,
    created_at: str,
    content_hash: str,
) -> int:
    cursor = connection.execute(
        """
        INSERT INTO documents (
            title, filename, source_type, raw_text, created_at, content_hash
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (title, filename, source_type, raw_text, created_at, content_hash),
    )
    return _inserted_id(cursor)


def insert_document(
    db_path: str | Path,
    title: str,
    filename: str,
    source_type: str,
    raw_text: str,
    created_at: str,
    content_hash: str,
) -> int:
    with open_database(db_path) as connection:
        return _insert_document(
            connection,
            title,
            filename,
            source_type,
            raw_text,
            created_at,
            content_hash,
        )


def insert_document_with_chunks(
    db_path: str | Path,
    title: str,
    filename: str,
    source_type: str,
    raw_text: str,
    created_at: str,
    content_hash: str,
    chunks: list[str],
) -> int:
    if not chunks or any(not chunk.strip() for chunk in chunks):
        raise ValueError("At least one non-empty chunk is required.")

    with open_database(db_path) as connection:
        document_id = _insert_document(
            connection,
            title,
            filename,
            source_type,
            raw_text,
            created_at,
            content_hash,
        )
        connection.executemany(
            """
            INSERT INTO chunks (document_id, chunk_index, content)
            VALUES (?, ?, ?)
            """,
            [
                (document_id, chunk_index, content)
                for chunk_index, content in enumerate(chunks)
            ],
        )
        return document_id


def get_document(
    db_path: str | Path, document_id: int
) -> dict[str, object] | None:
    with open_database(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM documents WHERE id = ?", (document_id,)
        ).fetchone()
        return _row_as_dict(row)


def get_document_by_hash(
    db_path: str | Path,
    content_hash: str,
) -> dict[str, object] | None:
    with open_database(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM documents WHERE content_hash = ?",
            (content_hash,),
        ).fetchone()
        return _row_as_dict(row)


def get_documents(db_path: str | Path) -> list[dict[str, object]]:
    with open_database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT
                documents.id,
                documents.title,
                documents.filename,
                documents.source_type,
                COUNT(chunks.id) AS chunk_count
            FROM documents
            LEFT JOIN chunks ON chunks.document_id = documents.id
            GROUP BY
                documents.id,
                documents.title,
                documents.filename,
                documents.source_type
            ORDER BY documents.id DESC
            """,
        ).fetchall()
        return [dict(row) for row in rows]


def delete_document(db_path: str | Path, document_id: int) -> bool:
    with open_database(db_path) as connection:
        cursor = connection.execute(
            "DELETE FROM documents WHERE id = ?", (document_id,)
        )
        return cursor.rowcount > 0


def insert_chunk(
    db_path: str | Path,
    document_id: int,
    chunk_index: int,
    content: str,
) -> int:
    with open_database(db_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO chunks (document_id, chunk_index, content)
            VALUES (?, ?, ?)
            """,
            (document_id, chunk_index, content),
        )
        return _inserted_id(cursor)


def get_chunk(db_path: str | Path, chunk_id: int) -> dict[str, object] | None:
    with open_database(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM chunks WHERE id = ?", (chunk_id,)
        ).fetchone()
        return _row_as_dict(row)


def insert_conversation(
    db_path: str | Path,
    title: str,
    created_at: str,
    updated_at: str,
) -> int:
    with open_database(db_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO conversations (title, created_at, updated_at)
            VALUES (?, ?, ?)
            """,
            (title, created_at, updated_at),
        )
        return _inserted_id(cursor)


def get_conversation(
    db_path: str | Path, conversation_id: int
) -> dict[str, object] | None:
    with open_database(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
        ).fetchone()
        return _row_as_dict(row)


def delete_conversation(db_path: str | Path, conversation_id: int) -> bool:
    with open_database(db_path) as connection:
        cursor = connection.execute(
            "DELETE FROM conversations WHERE id = ?",
            (conversation_id,),
        )
        return cursor.rowcount > 0


def insert_message(
    db_path: str | Path,
    conversation_id: int,
    role: str,
    content: str,
    created_at: str,
    citations_json: str = "[]",
) -> int:
    with open_database(db_path) as connection:
        cursor = connection.execute(
            """
            INSERT INTO messages (
                conversation_id, role, content, created_at, citations_json
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (conversation_id, role, content, created_at, citations_json),
        )
        connection.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (created_at, conversation_id),
        )
        return _inserted_id(cursor)


def get_message(
    db_path: str | Path, message_id: int
) -> dict[str, object] | None:
    with open_database(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM messages WHERE id = ?", (message_id,)
        ).fetchone()
        return _row_as_dict(row)


def get_messages_for_conversation(
    db_path: str | Path, conversation_id: int
) -> list[dict[str, object]]:
    with open_database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT * FROM messages
            WHERE conversation_id = ?
            ORDER BY created_at ASC, id ASC
            """,
            (conversation_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_chunks_with_documents(
    db_path: str | Path = DEFAULT_DB_PATH,
) -> list[ChunkWithDocument]:
    with open_database(db_path) as connection:
        rows = connection.execute(
            """
            SELECT
                chunks.id AS chunk_id,
                chunks.document_id,
                documents.title AS document_title,
                chunks.content
            FROM chunks
            JOIN documents ON documents.id = chunks.document_id
            ORDER BY chunks.document_id, chunks.chunk_index
            """
        ).fetchall()
        return [
            {
                "chunk_id": row["chunk_id"],
                "document_id": row["document_id"],
                "document_title": row["document_title"],
                "content": row["content"],
            }
            for row in rows
        ]
