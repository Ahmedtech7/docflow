"""Task 3.4: measure keyword retrieval with Hit Rate@3.

Chunks the same documents with two configurations, runs the same questions
through the existing search() (same scoring rule, same top_k), and prints
every query's result plus Hit Rate@3 for each configuration.

    uv run python evaluate.py        or        make evaluate
"""

import json

from inventory import load_inventory
from loader import chunk_document, load_documents
from search import search

INVENTORY = "data/evaluation_inventory.json"
QUESTIONS = "data/evaluation_questions.json"
TOP_K = 3
# (chunk_size, chunk_overlap): the default and one alternative.
CONFIGURATIONS = [(100, 20), (50, 10)]


def build_chunks(documents, chunk_size, chunk_overlap):
    """Chunk every document and give each chunk an ID like DOC-001-000."""
    chunks = []
    for document in documents:
        for chunk in chunk_document(document, chunk_size, chunk_overlap):
            chunk["chunk_id"] = f"{chunk['document_id']}-{chunk['chunk_index']:03d}"
            chunks.append(chunk)
    return chunks


def evaluate(questions, chunks, top_k=TOP_K):
    """Run every question. A hit = a relevant document appears in the top_k results."""
    if not questions:
        raise ValueError("at least one evaluation question is needed")
    records = []
    for question in questions:
        results = search(question["query"], chunks, top_k)
        relevant = set(question["relevant_document_ids"])
        records.append(
            {
                "query": question["query"],
                "relevant_document_ids": question["relevant_document_ids"],
                "retrieved": [(r["chunk_id"], r["score"]) for r in results],
                "hit": any(r["document_id"] in relevant for r in results),
            }
        )
    hits = sum(record["hit"] for record in records)
    return {
        "records": records,
        "hits": hits,
        "total": len(records),
        "hit_rate": hits / len(records),
    }


def main():
    documents = load_documents(load_inventory(INVENTORY))["documents"]
    with open(QUESTIONS, encoding="utf-8") as file:
        questions = json.load(file)

    summary = []
    for chunk_size, chunk_overlap in CONFIGURATIONS:
        chunks = build_chunks(documents, chunk_size, chunk_overlap)
        result = evaluate(questions, chunks)
        name = f"{chunk_size} words / {chunk_overlap} overlap"
        summary.append((name, len(chunks), result))

        print(f"\n=== {name}: {len(documents)} documents, {len(chunks)} chunks, top_k={TOP_K} ===")
        for number, record in enumerate(result["records"], start=1):
            mark = "HIT " if record["hit"] else "MISS"
            expected = ", ".join(record["relevant_document_ids"])
            print(f"{number:>2}. {mark} {record['query']}  (expected {expected})")
            retrieved = ", ".join(f"{cid} ({score:g})" for cid, score in record["retrieved"])
            print(f"          top {TOP_K}: {retrieved or 'no results'}")
        print(f"Hit Rate@{TOP_K} = {result['hits']}/{result['total']} = {result['hit_rate']:.2f}")

    print("\n=== Comparison ===")
    for name, chunk_count, result in summary:
        misses = [n for n, r in enumerate(result["records"], start=1) if not r["hit"]]
        print(
            f"{name:<24} chunks={chunk_count:<3} Hit Rate@{TOP_K}={result['hit_rate']:.2f}"
            f"  missed: {misses or 'none'}"
        )


if __name__ == "__main__":
    main()
