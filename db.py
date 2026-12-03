"""Tasks 3.3 and 3.4: read documents and chunks from PostgreSQL with SQLAlchemy.

Only database access lives here: no HTTP and no scoring.
Settings come from the same environment variables as the postgres service
(.env), plus POSTGRES_HOST (compose sets it to "postgres").
"""

import os
from functools import lru_cache

from sqlalchemy import URL, create_engine, text

CHUNKS_WITH_DOCUMENTS = text(
    """
    SELECT c.id AS chunk_id, c.document_id, d.filename, d.department, c.content
    FROM chunks AS c
    JOIN documents AS d ON d.id = c.document_id
    ORDER BY c.id
    """
)

# Task 3.4: LEFT JOIN keeps a document that has no chunks yet (chunk_count = 0).
# COUNT(c.id) counts only real chunks, because c.id is NULL for that document.
DOCUMENT_WITH_CHUNK_COUNT = text(
    """
    SELECT d.id, d.filename, d.department, COUNT(c.id) AS chunk_count
    FROM documents AS d
    LEFT JOIN chunks AS c ON c.document_id = d.id
    WHERE d.id = :document_id
    GROUP BY d.id, d.filename, d.department
    """
)

CHUNKS_OF_DOCUMENT = text(
    """
    SELECT id, chunk_index
    FROM chunks
    WHERE document_id = :document_id
    ORDER BY chunk_index
    """
)


@lru_cache
def get_engine():
    """Create the engine once, on first use, so importing this file needs no database."""
    url = URL.create(
        "postgresql+psycopg",
        username=os.environ.get("POSTGRES_USER"),
        password=os.environ.get("POSTGRES_PASSWORD"),
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        database=os.environ.get("POSTGRES_DB"),
    )
    return create_engine(url, pool_pre_ping=True)


def fetch_chunks():
    """Return every stored chunk with its document's filename and department."""
    with get_engine().connect() as connection:
        return [dict(row) for row in connection.execute(CHUNKS_WITH_DOCUMENTS).mappings()]


def fetch_document(document_id, include_chunks=False):
    """Return one document with its chunk count (and chunk IDs if asked), or None if missing."""
    params = {"document_id": document_id}
    with get_engine().connect() as connection:
        row = connection.execute(DOCUMENT_WITH_CHUNK_COUNT, params).mappings().first()
        if row is None:
            return None
        document = dict(row)
        if include_chunks:
            rows = connection.execute(CHUNKS_OF_DOCUMENT, params).mappings()
            document["chunks"] = [dict(chunk) for chunk in rows]
        return document
