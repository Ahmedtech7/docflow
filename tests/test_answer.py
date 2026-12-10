"""Task 4.2: grounded answers, with fake search and a fake LLM (no network, no database)."""

from answer import PROMPT_VERSION, REFUSAL_MESSAGE, answer_question, build_context
from guardrails import LOW_RELEVANCE, NO_RESULTS
from llm import FakeLLMClient

CHUNKS = [
    {
        "chunk_id": "DOC-001-000",
        "document_id": "DOC-001",
        "filename": "leave.txt",
        "content": "A",
        "score": 3.0,
    },
    {
        "chunk_id": "DOC-002-000",
        "document_id": "DOC-002",
        "filename": "exp.md",
        "content": "B",
        "score": 1.0,
    },
]


class RecordingClient(FakeLLMClient):
    def __init__(self):
        super().__init__("Answer [DOC-001-000]")
        self.prompts = []

    def generate(self, prompt, **kwargs):
        self.prompts.append(prompt)
        return super().generate(prompt, **kwargs)


def test_no_chunks_skips_the_llm():
    client = RecordingClient()
    result = answer_question("parking?", lambda q, k: [], client)
    assert client.prompts == []
    assert result["answer"] == REFUSAL_MESSAGE
    assert (result["answered"], result["refusal_reason"]) == (False, NO_RESULTS)
    assert result["sources"] == []


def test_low_score_is_refused_without_calling_the_llm():
    client = RecordingClient()
    result = answer_question("parking?", lambda q, k: CHUNKS[1:], client, min_score=2)
    assert client.prompts == []
    assert (result["answered"], result["refusal_reason"]) == (False, LOW_RELEVANCE)
    assert result["model"] is None and result["top_score"] == 1.0


def test_answer_has_sources_and_version():
    client = RecordingClient()
    result = answer_question("leave?", lambda q, k: CHUNKS[:k], client, top_k=1)
    assert result["answer"] == "Answer [DOC-001-000]"
    assert (result["answered"], result["refusal_reason"]) == (True, None)
    assert result["sources"] == [
        {"chunk_id": "DOC-001-000", "document_id": "DOC-001", "filename": "leave.txt"}
    ]
    assert result["prompt_version"] == PROMPT_VERSION
    assert '<passage chunk_id="DOC-001-000">' in client.prompts[0]


def test_context_keeps_order_and_stops_at_the_limit():
    context, used = build_context(CHUNKS, max_chars=len(build_context(CHUNKS[:1])[0]))
    assert [c["chunk_id"] for c in used] == ["DOC-001-000"]
    assert "DOC-002-000" not in context
