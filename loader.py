"""Task 3.1: load and normalize the text of accepted documents.

This module only processes files and returns data. It never prints;
inventory.py --load does the terminal output.
"""

import re
from pathlib import Path

from inventory import validate_inventory


def normalize_text(text):
    """Clean up text without changing its meaning.

    - Windows (\\r\\n) and old Mac (\\r) line endings become \\n.
    - Spaces at the end of each line are removed.
    - Three or more line breaks become one empty line, so paragraphs
      and Markdown headings stay separated.
    - Empty lines and spaces at the start and end of the text are removed.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_document(document, chunk_size=100, chunk_overlap=20):
    """Split a loaded document into word-based chunks with overlapping context."""
    # حجم الجزء موجب، والتداخل غير سالب وأصغر من حجم الجزء.
    if not isinstance(chunk_size, int) or isinstance(chunk_size, bool):
        raise ValueError("chunk_size must be an integer")
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than 0")
    if not isinstance(chunk_overlap, int) or isinstance(chunk_overlap, bool):
        raise ValueError("chunk_overlap must be an integer")
    if chunk_overlap < 0:
        raise ValueError("chunk_overlap must be 0 or greater")
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be less than chunk_size")

    # تقسيم النص على الكلمات يجعل المحتوى الفارغ أو المكوّن من مسافات بلا أجزاء.
    words = document["content"].split()
    if not words:
        return []

    # يضمن الحجم الأصغر جزءًا واحدًا، والخطوة الموجبة تمنع الدوران بلا نهاية.
    step_size = chunk_size - chunk_overlap
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        # نحفظ معرّف المستند ورقم الجزء، ثم نضيف بيانات الملف الاختيارية.
        chunk = {
            "document_id": document["document_id"],
            "chunk_index": len(chunks),
            "content": " ".join(words[start:end]),
        }
        for field in ("filename", "department"):
            if field in document:
                chunk[field] = document[field]
        chunks.append(chunk)

        # التوقف عند آخر كلمة يمنع إنشاء جزء أخير مكرر أو فارغ.
        if end == len(words):
            break
        start += step_size

    return chunks


def read_document(document, base_dir="."):
    """Read one accepted document. Return its result, or raise ValueError with a clear reason."""
    source = document["file_path"]
    path = Path(base_dir) / source

    try:
        # utf-8-sig also accepts files saved with a UTF-8 byte-order mark.
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise ValueError("File not found") from None
    except UnicodeDecodeError:
        raise ValueError("File is not valid UTF-8 text") from None
    except OSError as error:
        raise ValueError(f"Cannot read file: {error.strerror or error}") from None

    content = normalize_text(raw)
    if not content:
        raise ValueError("File is empty")

    return {
        "document_id": document["id"],
        "filename": document["filename"],
        "department": document["department"],
        "source": source,
        "content": content,
    }


def load_documents(documents, base_dir="."):
    """Load every document that passes metadata validation.

    One bad file never stops the batch: its reason is recorded and the
    loop moves on. Records that fail validation are not opened at all.
    Source files are only read, never changed.
    """
    accepted, rejected = validate_inventory(documents)

    loaded = []
    failed = []
    for document in accepted:
        try:
            loaded.append(read_document(document, base_dir))
        except ValueError as error:
            failed.append(
                {
                    "document_id": document["id"],
                    "source": document["file_path"],
                    "reason": str(error),
                }
            )

    return {
        "summary": {
            "total_records": len(documents),
            "skipped_invalid_metadata": len(rejected),
            "loaded": len(loaded),
            "failed": len(failed),
        },
        "documents": loaded,
        "failed": failed,
    }
