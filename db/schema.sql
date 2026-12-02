-- Task 3.3: tables for searchable chunks.
-- Run with: make psql < db/schema.sql   (safe to run again)

-- The documents table from Task 3.2 (created by hand then). IF NOT EXISTS
-- keeps an existing table and creates it on a fresh database.
CREATE TABLE IF NOT EXISTS documents (
    id VARCHAR(50) PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    department VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- One row per chunk. document_id must match an existing documents.id:
-- the foreign key stops chunks that point at a document that does not exist.
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents (id),
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL
);
