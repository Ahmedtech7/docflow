"""Task 4.2: grounded answers, with fake search and a fake LLM (no network, no database)."""

from answer import NO_RESULTS_MESSAGE, PROMPT_VERSION, answer_question, build_context
from llm import FakeLLMClient

CHUNKS = [
    {"chunk_id": "DOC-001-000", "document_id": "DOC-001", "filename": "leave.txt", "content": "A"},
    {"chunk_id": "DOC-002-000", "document_id": "DOC-002", "filename": "exp.md", "content": "B"},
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
    assert result["answer"] == NO_RESULTS_MESSAGE
    assert result["sources"] == []


def test_answer_has_sources_and_version():
    client = RecordingClient()
    result = answer_question("leave?", lambda q, k: CHUNKS[:k], client, top_k=1)
    assert result["answer"] == "Answer [DOC-001-000]"
    assert result["sources"] == [
        {"chunk_id": "DOC-001-000", "document_id": "DOC-001", "filename": "leave.txt"}
    ]
    assert result["prompt_version"] == PROMPT_VERSION
    assert '<passage chunk_id="DOC-001-000">' in client.prompts[0]


def test_context_keeps_order_and_stops_at_the_limit():
    context, used = build_context(CHUNKS, max_chars=len(build_context(CHUNKS[:1])[0]))
    assert [c["chunk_id"] for c in used] == ["DOC-001-000"]
    assert "DOC-002-000" not in context
