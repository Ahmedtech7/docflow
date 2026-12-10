"""Task 4.3: a failed query_log write is logged and never raised."""

import logging

import query_log


def test_a_failed_write_is_logged_not_raised(monkeypatch, caplog):
    def broken_engine():
        raise RuntimeError("database is down")

    monkeypatch.setattr(query_log.db, "get_engine", broken_engine)
    with caplog.at_level(logging.ERROR, logger="docflow.query_log"):
        query_log.log_question("leave?", True, None, 3.0, 2)
    assert "query_log write failed: RuntimeError: database is down" in caplog.text
    assert "leave?" not in caplog.text
