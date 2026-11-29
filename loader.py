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
