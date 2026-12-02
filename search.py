"""Task 3.3: ranked keyword search over document chunks.

This module only scores and sorts. It does not know about FastAPI or
PostgreSQL, so the same function works on chunks from anywhere.

Matching rule
- Query and chunk text are lowercased, and split into words on anything that
  is not a letter or digit, so "Leave," and "leave" match.
- Repeated words in the query count once ("leave leave" = "leave").

Scoring rule
- score = how many different query words appear in the chunk.
  Example: "annual leave days" in "21 days of annual leave" scores 3.0,
  while "leave, leave, leave" scores only 1.0.
- A chunk with score 0 is not returned, even if top_k is not filled.
- Order: highest score first. Equal scores: more total occurrences of the
  query words first, then chunk_id A-Z, so the same search always gives the
  same order.
"""

import re
from collections import Counter

WORD = re.compile(r"\w+")


def tokenize(text):
    """Lowercase the text and return its words without punctuation."""
    return WORD.findall(text.casefold())


def search(query, chunks, top_k=3):
    """Return at most top_k chunks that match the query, best match first.

    Raises ValueError for an empty query or a top_k below 1.
    Returns [] for an empty collection or when nothing matches.
    """
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
        raise ValueError("top_k must be an integer of at least 1")
    terms = set(tokenize(query))
    if not terms:
        raise ValueError("query must contain at least one word")

    results = []
    for chunk in chunks:
        counts = Counter(tokenize(chunk["content"]))
        matched = [term for term in terms if counts[term]]
        if matched:
            occurrences = sum(counts[term] for term in matched)
            results.append(({**chunk, "score": float(len(matched))}, occurrences))

    results.sort(key=lambda item: (-item[0]["score"], -item[1], item[0]["chunk_id"]))
    return [result for result, _ in results[:top_k]]
