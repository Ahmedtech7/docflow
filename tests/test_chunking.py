import pytest

from api import ChunkRequest
from loader import chunk_document


def make_document(content, **metadata):
    return {"document_id": "DOC-001", "content": content, **metadata}


# يتحقق من التداخل وحفظ بيانات المستند وترقيم الأجزاء.
def test_chunk_document_splits_words_with_overlap_and_metadata():
    document = make_document(
        "one two three four five six seven",
        filename="policy.txt",
        department="HR",
    )

    chunks = chunk_document(document, chunk_size=4, chunk_overlap=1)

    assert chunks == [
        {
            "document_id": "DOC-001",
            "chunk_index": 0,
            "content": "one two three four",
            "filename": "policy.txt",
            "department": "HR",
        },
        {
            "document_id": "DOC-001",
            "chunk_index": 1,
            "content": "four five six seven",
            "filename": "policy.txt",
            "department": "HR",
        },
    ]


# يتحقق من أن النص الفارغ أو المؤلف من مسافات لا ينتج أجزاء.
@pytest.mark.parametrize("content", ["", " \n\t  "])
def test_empty_content_has_no_chunks(content):
    assert chunk_document(make_document(content)) == []


# يتحقق من وضع النص الأقصر من حجم الجزء في جزء واحد.
def test_content_shorter_than_chunk_size_has_one_chunk():
    assert chunk_document(make_document("one two three"), chunk_size=4, chunk_overlap=0) == [
        {
            "document_id": "DOC-001",
            "chunk_index": 0,
            "content": "one two three",
        }
    ]


# يتحقق من عدم تكرار جزء إضافي عند نهاية المحتوى تمامًا.
def test_content_ending_on_chunk_boundary_has_no_duplicate_trailing_chunks():
    words = " ".join(f"word{i}" for i in range(8))

    chunks = chunk_document(make_document(words), chunk_size=4, chunk_overlap=2)

    assert [chunk["content"] for chunk in chunks] == [
        "word0 word1 word2 word3",
        "word2 word3 word4 word5",
        "word4 word5 word6 word7",
    ]
    assert [chunk["chunk_index"] for chunk in chunks] == [0, 1, 2]


# يتحقق من رفض أحجام الأجزاء أو التداخلات غير الصالحة في الدالة.
@pytest.mark.parametrize(
    ("chunk_size", "chunk_overlap", "message"),
    [
        (0, 0, "chunk_size must be greater than 0"),
        (-1, 0, "chunk_size must be greater than 0"),
        (4, -1, "chunk_overlap must be 0 or greater"),
        (4, 4, "chunk_overlap must be less than chunk_size"),
    ],
)
def test_invalid_chunk_parameters_raise_value_error(chunk_size, chunk_overlap, message):
    with pytest.raises(ValueError, match=message):
        chunk_document(
            make_document("one two three"),
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )


# يتحقق من رفض نموذج API لإعدادات التقسيم غير الصالحة.
@pytest.mark.parametrize(
    ("chunk_size", "chunk_overlap"),
    [(0, 0), (4, -1), (4, 4)],
)
def test_api_model_rejects_invalid_chunk_parameters(chunk_size, chunk_overlap):
    with pytest.raises(ValueError):
        ChunkRequest(
            document_id="DOC-001",
            content="some text",
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
