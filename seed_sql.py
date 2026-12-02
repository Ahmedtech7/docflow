"""Task 3.3: print SQL that stores sample documents and their chunks.

One-time seed. It uses the existing loader and chunker, and only prints SQL;
psql runs it. Safe to run again: existing rows are kept (ON CONFLICT DO NOTHING).

    uv run python seed_sql.py | make psql
"""

from inventory import load_inventory
from loader import chunk_document, load_documents

INVENTORY = "data/loading_sample.json"
# Small chunks so each short sample document gives several chunks to search.
CHUNK_SIZE = 12
CHUNK_OVERLAP = 3


def sql_text(value):
    """Quote a value as an SQL string literal ('' escapes a single quote)."""
    if value is None:
        return "NULL"
    return "'" + str(value).replace("'", "''") + "'"


def main():
    loaded = load_documents(load_inventory(INVENTORY))["documents"]
    print("BEGIN;")
    for document in loaded:
        print(
            "INSERT INTO documents (id, filename, department) VALUES "
            f"({sql_text(document['document_id'])}, {sql_text(document['filename'])}, "
            f"{sql_text(document['department'])}) ON CONFLICT (id) DO NOTHING;"
        )
        for chunk in chunk_document(document, CHUNK_SIZE, CHUNK_OVERLAP):
            chunk_id = f"{chunk['document_id']}-{chunk['chunk_index']:03d}"
            print(
                "INSERT INTO chunks (id, document_id, chunk_index, content) VALUES "
                f"({sql_text(chunk_id)}, {sql_text(chunk['document_id'])}, "
                f"{chunk['chunk_index']}, {sql_text(chunk['content'])}) "
                "ON CONFLICT (id) DO NOTHING;"
            )
    print("COMMIT;")


if __name__ == "__main__":
    main()
