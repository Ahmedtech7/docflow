"""Task 3.4: Hit Rate@3 (evaluate.py) and GET /documents/{document_id}.

الهدف: نتأكد إن حساب Hit Rate صح، وإن الأسئلة ثابتة ومنطقية، وإن الـ endpoint يرجع 404 و chunks صح.
وش نسوي: بيانات وهمية، و db.fetch_document نبدله بدالة ثابتة، فما نحتاج قاعدة بيانات.
"""

import json

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError

import api
from evaluate import INVENTORY, QUESTIONS, build_chunks, evaluate

CHUNKS = [
    {"chunk_id": "A-000", "document_id": "A", "content": "annual leave days"},
    {"chunk_id": "B-000", "document_id": "B", "content": "expense receipts"},
]


def test_hit_rate_counts_queries_with_a_relevant_document_in_top_k():
    questions = [
        {"query": "annual leave", "relevant_document_ids": ["A"]},  # hit
        {"query": "receipts", "relevant_document_ids": ["A", "B"]},  # hit: any relevant ID counts
        {"query": "receipts", "relevant_document_ids": ["A"]},  # miss: only B is found
        {"query": "vacation", "relevant_document_ids": ["A"]},  # miss: no results
    ]
    result = evaluate(questions, CHUNKS, top_k=3)
    assert [record["hit"] for record in result["records"]] == [True, True, False, False]
    assert (result["hits"], result["total"], result["hit_rate"]) == (2, 4, 0.5)


def test_no_questions_is_an_error():
    with pytest.raises(ValueError):
        evaluate([], CHUNKS)


def test_build_chunks_gives_stable_ids():
    documents = [{"document_id": "DOC-001", "content": " ".join(["word"] * 7)}]
    chunks = build_chunks(documents, chunk_size=4, chunk_overlap=1)
    assert [chunk["chunk_id"] for chunk in chunks] == ["DOC-001-000", "DOC-001-001"]


def test_evaluation_dataset_is_valid():
    with open(QUESTIONS, encoding="utf-8") as file:
        questions = json.load(file)
    with open(INVENTORY, encoding="utf-8") as file:
        departments = {doc["id"]: doc["department"] for doc in json.load(file)}
    assert len(questions) >= 6
    expected = {doc_id for q in questions for doc_id in q["relevant_document_ids"]}
    assert expected <= departments.keys()
    assert len({departments[doc_id] for doc_id in expected}) >= 2


STORED = {"id": "DOC-001", "filename": "a.txt", "department": None, "chunk_count": 0}


def test_get_document_without_chunks(monkeypatch):
    calls = []
    monkeypatch.setattr(
        api.db, "fetch_document", lambda document_id, include: calls.append(include) or STORED
    )
    assert api.get_document("DOC-001") == STORED
    assert calls == [False]  # include_chunks defaults to false


def test_unknown_document_gives_404(monkeypatch):
    monkeypatch.setattr(api.db, "fetch_document", lambda document_id, include: None)
    with pytest.raises(HTTPException) as error:
        api.get_document("DOC-999")
    assert error.value.status_code == 404


def test_database_down_gives_503(monkeypatch):
    def broken(document_id, include):
        raise OperationalError("SELECT", {}, Exception("down"))

    monkeypatch.setattr(api.db, "fetch_document", broken)
    with pytest.raises(HTTPException) as error:
        api.get_document("DOC-001", include_chunks=True)
    assert error.value.status_code == 503
