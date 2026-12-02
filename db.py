"""Task 3.3: read stored chunks from PostgreSQL with SQLAlchemy.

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
