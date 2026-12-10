"""DocFlow's HTTP API: health check, chunking, keyword search and document inspection.

GET /health does not use PostgreSQL, so it stays healthy even if the
database is down. POST /search reads stored chunks from PostgreSQL (Task 3.3).
GET /llm/status shows the LLM settings without calling the provider (Task 4.1).
GET /documents/{document_id} shows a stored document and its chunk count (Task 3.4).
POST /ask answers a question from the stored chunks with the LLM (Task 4.2), or refuses
before the LLM call and logs the question in the background (Task 4.3).

Run locally:  uv run uvicorn api:app --reload
Then open:    http://127.0.0.1:8000/health  or  http://127.0.0.1:8000/docs
"""

from functools import lru_cache
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.exc import SQLAlchemyError

import db
import query_log
from answer import PROMPT_VERSION, answer_question
from config import get_settings
from llm import LLMClient, LLMConfigError, LLMProviderError, LLMTimeoutError
from loader import chunk_document
from search import search

app = FastAPI(title="DocFlow API")


# نموذج الطلب يحدد الحقول المطلوبة والاختيارية وقواعد حجم الجزء والتداخل.
# يرفض Pydantic القيم غير الصالحة تلقائيًا باستجابة HTTP 422.
class ChunkRequest(BaseModel):
    document_id: str
    content: str
    filename: str | None = None
    department: str | None = None
    chunk_size: int = Field(default=100, gt=0)
    chunk_overlap: int = Field(default=20, ge=0)

    @model_validator(mode="after")
    def validate_chunk_overlap(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size")
        return self


# نماذج الاستجابة تصف الأجزاء الناتجة وعددها.
class Chunk(BaseModel):
    document_id: str
    chunk_index: int
    content: str
    filename: str | None = None
    department: str | None = None


class ChunkResponse(BaseModel):
    chunks: list[Chunk]
    total_chunks: int


@app.get("/health")
def health():
    # FastAPI turns the dict into JSON and returns HTTP 200 by default.
    return {"status": "ok"}


@app.post("/documents/chunk", response_model=ChunkResponse, response_model_exclude_none=True)
def chunk_documents(request: ChunkRequest):
    # بعد تحقق الطلب، نستدعي منطق التقسيم ونعيد الأجزاء مع عددها.
    chunks = chunk_document(
        request.model_dump(exclude_none=True),
        chunk_size=request.chunk_size,
        chunk_overlap=request.chunk_overlap,
    )
    return {"chunks": chunks, "total_chunks": len(chunks)}


# Task 3.3: البحث. الطلب فيه السؤال وعدد النتائج المطلوبة.
class SearchRequest(BaseModel):
    query: str = Field(examples=["annual leave days"])
    top_k: int = Field(default=3, ge=1, le=50)

    @field_validator("query")
    @classmethod
    def query_has_words(cls, value):
        # سؤال فاضي أو كله مسافات يُرفض بـ 422 قبل ما نلمس قاعدة البيانات.
        if not value.strip():
            raise ValueError("query must not be empty")
        return value


class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    department: str | None
    score: float
    content: str


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]


@app.post("/search", response_model=SearchResponse)
def search_chunks(request: SearchRequest):
    # الطبقات منفصلة: db يجيب الأجزاء، و search يرتبها، وهنا نربطهم بس.
    try:
        chunks = db.fetch_chunks()
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database is not available") from None
    try:
        results = search(request.query, chunks, request.top_k)
    except ValueError as error:
        # مثل سؤال كله علامات ترقيم بدون كلمات.
        raise HTTPException(status_code=422, detail=str(error)) from None
    return {"query": request.query, "results": results}


# Task 3.4: نعرض مستند مخزّن مع عدد أجزائه، والأجزاء نفسها لو طلبناها.
class StoredChunk(BaseModel):
    id: str
    chunk_index: int


class DocumentResponse(BaseModel):
    id: str
    filename: str
    department: str | None
    chunk_count: int
    # يظهر بس لما include_chunks=true.
    chunks: list[StoredChunk] | None = None


@app.get(
    "/documents/{document_id}",
    response_model=DocumentResponse,
    # chunks ما ترجع إلا إذا انطلبت.
    response_model_exclude_unset=True,
    responses={404: {"description": "Document not found"}},
)
def get_document(document_id: str, include_chunks: bool = False):
    # قراءة فقط: قاعدة البيانات في db.py، وهنا نحوّل النتيجة لرد HTTP.
    try:
        document = db.fetch_document(document_id, include_chunks)
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database is not available") from None
    if document is None:
        raise HTTPException(status_code=404, detail=f"Document {document_id} not found")
    return document


# Built in a dependency so tests can swap it via app.dependency_overrides;
# lru_cache makes the whole app share one client.
@lru_cache
def get_llm_client():
    return LLMClient.from_settings(get_settings())


class LLMStatus(BaseModel):
    model: str = Field(examples=["qwen/qwen3.8-27b"])
    timeout_seconds: float = Field(examples=[30])
    # Only true/false: the key itself is never returned.
    api_key_configured: bool


@app.get("/llm/status", response_model=LLMStatus)
def llm_status(client: Annotated[LLMClient, Depends(get_llm_client)]):
    # Reads the client settings only; no call to the provider.
    return {
        "model": client.model,
        "timeout_seconds": client.timeout_seconds,
        "api_key_configured": client.api_key_configured,
    }


class AskRequest(BaseModel):
    question: str = Field(
        min_length=1, max_length=500, examples=["How many annual leave days do employees get?"]
    )
    top_k: int = Field(default=3, ge=1, le=10)

    @field_validator("question")
    @classmethod
    def question_has_text(cls, value):
        if not value.strip():
            raise ValueError("question must not be empty")
        return value


class Source(BaseModel):
    chunk_id: str
    document_id: str
    filename: str


class AskResponse(BaseModel):
    question: str
    # A refusal is a normal 200 response with answered false, not an error.
    answered: bool
    refusal_reason: str | None = Field(
        examples=[None, "no_results", "low_relevance", "out_of_scope"]
    )
    answer: str = Field(examples=["Employees receive 30 days of paid annual leave. [DOC-001-000]"])
    sources: list[Source]
    model: str | None
    prompt_version: str = Field(examples=[PROMPT_VERSION])


class ErrorResponse(BaseModel):
    detail: str


def search_stored_chunks(question, top_k):
    return search(question, db.fetch_chunks(), top_k)


@app.post(
    "/ask",
    response_model=AskResponse,
    responses={
        502: {"model": ErrorResponse, "description": "The LLM provider returned an error"},
        503: {"model": ErrorResponse, "description": "LLM not configured or database down"},
        504: {"model": ErrorResponse, "description": "The LLM provider did not answer in time"},
    },
)
def ask(
    request: AskRequest,
    background_tasks: BackgroundTasks,
    client: Annotated[LLMClient, Depends(get_llm_client)],
):
    # Generic messages only: no key, no provider text, no stack traces.
    try:
        result = answer_question(
            request.question,
            search_stored_chunks,
            client,
            request.top_k,
            min_score=get_settings().guardrail_min_score,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database is not available") from None
    except LLMConfigError:
        raise HTTPException(status_code=503, detail="The LLM is not configured") from None
    except LLMTimeoutError:
        raise HTTPException(status_code=504, detail="The LLM provider timed out") from None
    except LLMProviderError:
        raise HTTPException(status_code=502, detail="The LLM provider returned an error") from None

    # Runs after the response is sent; a failed write is logged inside log_question.
    background_tasks.add_task(
        query_log.log_question,
        question=result["question"],
        answered=result["answered"],
        refusal_reason=result["refusal_reason"],
        top_score=result["top_score"],
        source_count=len(result["sources"]),
    )
    return result
