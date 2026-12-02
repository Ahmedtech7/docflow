"""DocFlow's HTTP API for health checks and document chunking.

The API does not use PostgreSQL yet, so it can be healthy even while the
database is not connected.

Run locally:  uv run uvicorn api:app --reload
Then open:    http://127.0.0.1:8000/health  or  http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI
from pydantic import BaseModel, Field, model_validator

from loader import chunk_document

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
