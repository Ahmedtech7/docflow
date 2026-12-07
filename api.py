"""DocFlow's HTTP API: health check, chunking, keyword search and document inspection.

GET /health does not use PostgreSQL, so it stays healthy even if the
database is down. POST /search reads stored chunks from PostgreSQL (Task 3.3).
GET /llm/status shows the LLM settings without calling the provider (Task 4.1).
GET /documents/{document_id} shows a stored document and its chunk count (Task 3.4).

Run locally:  uv run uvicorn api:app --reload
Then open:    http://127.0.0.1:8000/health  or  http://127.0.0.1:8000/docs
"""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.exc import SQLAlchemyError

import db
from config import get_settings
from llm import LLMClient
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
