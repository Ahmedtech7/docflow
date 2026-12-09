-- Task 4.3: read the query_log table (created by Alembic migration 0002).
-- Run all at once:   make query-log
-- Or step by step:   make psql   then paste one query at a time.

-- 1. The 5 most recent questions: newest first, then keep only 5 rows.
SELECT id, question, answered, refusal_reason, top_score, source_count, created_at
FROM query_log
ORDER BY created_at DESC, id DESC
LIMIT 5;

-- 2. Answered versus refused: one row per value of answered, with its count.
SELECT answered, COUNT(*) AS questions
FROM query_log
GROUP BY answered
ORDER BY answered DESC;

-- 3. Refusals per reason: only refused rows, grouped by reason code.
SELECT refusal_reason, COUNT(*) AS refusals
FROM query_log
WHERE NOT answered
GROUP BY refusal_reason
ORDER BY refusals DESC, refusal_reason;
