"""Task 4.1: the same DocFlow API, but with FakeLLMClient instead of the real client.

Shows FastAPI's dependency override: no route code changes, no key, no network.

    uv run uvicorn api_fake:app --port 8001     or     make fake-api
    then open http://127.0.0.1:8001/docs and call GET /llm/status
"""

from api import app, get_llm_client
from llm import FakeLLMClient

# The lambda stops FastAPI from reading FakeLLMClient's text argument as a query parameter.
app.dependency_overrides[get_llm_client] = lambda: FakeLLMClient()
