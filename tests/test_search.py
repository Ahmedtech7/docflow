"""Task 3.3: keyword search (search.py) and the /search route wiring.

الهدف: نتأكد إن البحث يرتب الأجزاء صح، ويرفض المدخلات الغلط، وما يرجع نتائج ما لها علاقة.
وش نسوي: بيانات وهمية بدون قاعدة بيانات. اختبار الـ route يبدّل db.fetch_chunks بقائمة ثابتة.
"""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

import api
from api import SearchRequest, search_chunks
from search import search

CHUNKS = [
    {"chunk_id": "B-000", "document_id": "B", "content": "Leave, leave and more leave."},
    {"chunk_id": "A-000", "document_id": "A", "content": "Staff receive 21 days of annual leave."},
    {"chunk_id": "D-000", "document_id": "D", "content": "annual leave"},
    {"chunk_id": "C-000", "document_id": "C", "content": "annual leave, annual leave"},
    {"chunk_id": "E-000", "document_id": "E", "content": "Submit receipts within 30 days."},
]


def ids(results):
    return [result["chunk_id"] for result in results]


def test_ranks_by_distinct_words_then_occurrences_then_chunk_id():
    results = search("Annual LEAVE days?", CHUNKS, top_k=10)
    assert [(r["chunk_id"], r["score"]) for r in results] == [
        ("A-000", 3.0),  # all three words
        ("C-000", 2.0),  # two words, four occurrences
        ("D-000", 2.0),  # two words, two occurrences
        ("B-000", 1.0),  # "leave" three times still counts as one word
        ("E-000", 1.0),  # "days" once
    ]


def test_top_k_limits_results_and_order_is_repeatable():
    assert ids(search("annual leave days", CHUNKS, top_k=2)) == ["A-000", "C-000"]
    assert search("leave", CHUNKS, top_k=3) == search("leave", CHUNKS, top_k=3)


def test_results_keep_chunk_fields():
    result = search("receipts", CHUNKS, top_k=1)[0]
    assert result == {**CHUNKS[4], "score": 1.0}


@pytest.mark.parametrize("query", ["pizza", "rec"])
def test_no_match_returns_nothing(query):
    # "rec" is only part of "receipts": whole words must match.
    assert search(query, CHUNKS, top_k=3) == []


def test_empty_collection_returns_nothing():
    assert search("leave", [], top_k=3) == []


@pytest.mark.parametrize("query", ["", "   ", "?!..."])
def test_query_without_words_is_rejected(query):
    with pytest.raises(ValueError, match="at least one word"):
        search(query, CHUNKS, top_k=3)


@pytest.mark.parametrize("top_k", [0, -1, 1.5, True])
def test_invalid_top_k_is_rejected(top_k):
    with pytest.raises(ValueError, match="top_k"):
        search("leave", CHUNKS, top_k=top_k)


def test_search_route_scores_chunks_from_the_database(monkeypatch):
    stored = [{**chunk, "filename": "f.txt", "department": "HR"} for chunk in CHUNKS]
    monkeypatch.setattr(api.db, "fetch_chunks", lambda: stored)
    response = search_chunks(SearchRequest(query="annual leave days", top_k=1))
    assert response["query"] == "annual leave days"
    assert ids(response["results"]) == ["A-000"]


@pytest.mark.parametrize("body", [{"query": "  "}, {"query": "leave", "top_k": 0}])
def test_search_request_rejects_bad_input(body):
    with pytest.raises(ValidationError):
        SearchRequest(**body)


def test_punctuation_only_query_gives_422(monkeypatch):
    monkeypatch.setattr(api.db, "fetch_chunks", lambda: CHUNKS)
    with pytest.raises(HTTPException) as error:
        search_chunks(SearchRequest(query="?!"))
    assert error.value.status_code == 422
