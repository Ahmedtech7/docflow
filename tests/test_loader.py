"""Task 3.1: loading and normalizing document text (loader.py).

الهدف: نتأكد إن البرنامج يقرأ نص الملفات وينظفه، ويكمل لو ملف واحد خربان.
وش نسوي: كل اختبار يكتب ملفاته في مجلد مؤقت (tmp_path)، فما نلمس data/.
"""

from loader import load_documents, normalize_text


def write_file(tmp_path, relative, data):
    path = tmp_path / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_normalize_keeps_headings_and_paragraphs():
    raw = "  # Title  \r\n\r\n\r\n\r\nFirst paragraph.   \r\nSecond line.\r\n\r\n## Next\n\n\n"
    assert normalize_text(raw) == "# Title\n\nFirst paragraph.\nSecond line.\n\n## Next"


def test_loaded_document_has_metadata_and_content(tmp_path, make_doc):
    write_file(tmp_path, "data/documents/policy.txt", b"Leave Policy\r\n\r\n\r\nDetails.\r\n")
    result = load_documents([make_doc()], base_dir=tmp_path)
    assert result["documents"] == [
        {
            "document_id": "DOC-001",
            "filename": "policy.txt",
            "department": "HR",
            "source": "data/documents/policy.txt",
            "content": "Leave Policy\n\nDetails.",
        }
    ]


def test_bad_files_are_reported_and_the_batch_continues(tmp_path, make_doc):
    write_file(tmp_path, "data/documents/empty.txt", b" \n\n ")
    write_file(tmp_path, "data/documents/latin1.txt", b"Caf\xe9")
    write_file(tmp_path, "data/documents/good.txt", b"Good")
    docs = [
        make_doc(id="A", filename="missing.txt", file_path="data/documents/missing.txt"),
        make_doc(id="B", filename="empty.txt", file_path="data/documents/empty.txt"),
        make_doc(id="C", filename="latin1.txt", file_path="data/documents/latin1.txt"),
        make_doc(id="D", filename="good.txt", file_path="data/documents/good.txt"),
    ]
    result = load_documents(docs, base_dir=tmp_path)
    assert [d["document_id"] for d in result["documents"]] == ["D"]
    assert {f["document_id"]: f["reason"] for f in result["failed"]} == {
        "A": "File not found",
        "B": "File is empty",
        "C": "File is not valid UTF-8 text",
    }


def test_invalid_metadata_is_never_opened(tmp_path, make_doc):
    # The file exists, but the record fails validation (pdf), so it must be skipped.
    write_file(tmp_path, "data/documents/x.pdf", b"text")
    bad = make_doc(filename="x.pdf", document_type="pdf", file_path="data/documents/x.pdf")
    result = load_documents([bad], base_dir=tmp_path)
    assert result["summary"] == {
        "total_records": 1,
        "skipped_invalid_metadata": 1,
        "loaded": 0,
        "failed": 0,
    }


def test_source_file_is_not_changed(tmp_path, make_doc):
    path = write_file(tmp_path, "data/documents/policy.txt", b"  Text\r\n\r\n\r\n")
    load_documents([make_doc()], base_dir=tmp_path)
    assert path.read_bytes() == b"  Text\r\n\r\n\r\n"
