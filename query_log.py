"""Task 4.3: write one row to query_log for each question (run as a background task).

The only database write in DocFlow. It stores the question and the outcome, never the
API key, the prompt or the answer text. A failed write is logged and swallowed: the
user already has the response, so logging must never break /ask.
"""

import logging

from sqlalchemy import text

import db

logger = logging.getLogger("docflow.query_log")

INSERT_QUERY_LOG = text(
    """
    INSERT INTO query_log (question, answered, refusal_reason, top_score, source_count)
    VALUES (:question, :answered, :refusal_reason, :top_score, :source_count)
    """
)


def log_question(question, answered, refusal_reason, top_score, source_count):
    """Insert one row; created_at comes from the column default now()."""
    row = {
        "question": question,
        "answered": answered,
        "refusal_reason": refusal_reason,
        "top_score": top_score,
        "source_count": source_count,
    }
    try:
        with db.get_engine().begin() as connection:
            connection.execute(INSERT_QUERY_LOG, row)
    except Exception as error:
        # .orig is the driver's own message, without the row values SQLAlchemy would add.
        reason = getattr(error, "orig", error)
        logger.error("query_log write failed: %s: %s", type(error).__name__, reason)
