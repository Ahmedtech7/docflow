-- Task 3.4: inspect how chunks relate to their documents.
-- Run with: make inspect   (read-only: only SELECT statements)

-- 1. JOIN: each document alongside its chunks (documents without chunks are left out).
SELECT d.id AS document_id, d.department, c.id AS chunk_id, c.chunk_index
FROM documents AS d
JOIN chunks AS c ON c.document_id = d.id
ORDER BY d.id, c.chunk_index;

-- 2. LEFT JOIN + COUNT + GROUP BY: chunks per document, including documents with 0 chunks.
SELECT d.id, d.filename, d.department, COUNT(c.id) AS chunk_count
FROM documents AS d
LEFT JOIN chunks AS c ON c.document_id = d.id
GROUP BY d.id, d.filename, d.department
ORDER BY d.id;

-- 3. WHERE: one department only.
SELECT d.id, d.filename, COUNT(c.id) AS chunk_count
FROM documents AS d
LEFT JOIN chunks AS c ON c.document_id = d.id
WHERE d.department = 'HR'
GROUP BY d.id, d.filename
ORDER BY d.id;

-- 4. WHERE: one document and its chunks.
SELECT c.id, c.chunk_index, c.content
FROM chunks AS c
JOIN documents AS d ON d.id = c.document_id
WHERE d.id = 'DOC-001'
ORDER BY c.chunk_index;
