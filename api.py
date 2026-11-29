"""Task 3.1: the first DocFlow HTTP API.

It has one endpoint, GET /health, which says the API process is running.
It does not use document loading or PostgreSQL yet, so it can be healthy
even while the database is not connected.

Run locally:  uv run uvicorn api:app --reload
Then open:    http://127.0.0.1:8000/health  or  http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI

app = FastAPI(title="DocFlow API")


@app.get("/health")
def health():
    # FastAPI turns the dict into JSON and returns HTTP 200 by default.
    return {"status": "ok"}
