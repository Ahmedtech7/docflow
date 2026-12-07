-- Task 4.1: changing and removing rows (UPDATE, transactions, DELETE, foreign keys).
-- Only throwaway rows (DOC-TEST, DOC-TEST-2) are changed; the sample corpus stays untouched.
-- Run all at once:   make practice
-- Or step by step:   make psql   then paste one block at a time.

-- 1. INSERT a throwaway document, then UPDATE one column of that row only.
INSERT INTO documents (id, filename, department) VALUES ('DOC-TEST', 'test_policy.txt', 'Testing');
SELECT id, filename, department FROM documents WHERE id = 'DOC-TEST';  -- before

UPDATE documents SET department = 'QA' WHERE id = 'DOC-TEST';  -- WHERE: only this row
SELECT id, filename, department FROM documents WHERE id = 'DOC-TEST';  -- after

-- 2. UPDATE without WHERE, inside a transaction so it can be undone.
BEGIN;
UPDATE documents SET department = 'OOPS';      -- no WHERE: changes EVERY row
SELECT id, department FROM documents ORDER BY id;  -- every department is now OOPS
ROLLBACK;                                      -- undo everything since BEGIN
SELECT id, department FROM documents ORDER BY id;  -- the original departments are back

-- 3a. DELETE the throwaway document (it has no chunks, so this works).
DELETE FROM documents WHERE id = 'DOC-TEST';
SELECT COUNT(*) AS doc_test_rows FROM documents WHERE id = 'DOC-TEST';  -- 0

-- 3b. A throwaway document that HAS a chunk: deleting it breaks the foreign key.
INSERT INTO documents (id, filename, department) VALUES ('DOC-TEST-2', 'test_fk.txt', 'Testing');
INSERT INTO chunks (id, document_id, chunk_index, content)
VALUES ('DOC-TEST-2-000', 'DOC-TEST-2', 0, 'Synthetic chunk for the foreign-key demo.');

DELETE FROM documents WHERE id = 'DOC-TEST-2';
-- Expected: ERROR: update or delete on table "documents" violates foreign key constraint
-- "chunks_document_id_fkey" on table "chunks". The chunk still points at this document,
-- so PostgreSQL refuses to leave an orphan chunk behind.

-- 3c. Clean up in the right order: first the child (chunks), then the parent (documents).
DELETE FROM chunks WHERE document_id = 'DOC-TEST-2';
DELETE FROM documents WHERE id = 'DOC-TEST-2';
SELECT COUNT(*) AS test_rows_left FROM documents WHERE id LIKE 'DOC-TEST%';  -- 0
