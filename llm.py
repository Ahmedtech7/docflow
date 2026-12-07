"""Task 4.1: one reusable client for calling a large language model (LLM).

No FastAPI and no database here: only the HTTP call, timeouts, retries and errors.
The provider is Groq, which speaks the OpenAI chat-completions format:

    POST {base_url}/chat/completions   with   Authorization: Bearer <key>

Retry rules: timeouts, network errors, HTTP 429 (rate limit) and HTTP 5xx (server
errors) are retried, at most max_retries extra times, waiting 1s, 2s, 4s, ...
Any other error (401 bad key, 400 bad request, ...) fails at once: trying again
would give the same answer.

Usage from Python:

    from config import get_settings
    from llm import LLMClient

    client = LLMClient.from_settings(get_settings())
    result = client.generate("Say hello in five words.")
    print(result.text, result.model, result.latency_seconds)
"""

import time
from dataclasses import dataclass

import httpx

# Documented defaults. temperature: 0 = focused and repeatable, higher = more varied.
# max_tokens: the longest answer allowed, counted in tokens (pieces of words).
DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_TOKENS = 512

# HTTP status codes that mean "try again later", not "your request is wrong".
RETRY_STATUS_CODES = {429, 500, 502, 503, 504}


# Callers catch LLMError without knowing about httpx or the provider.
class LLMError(Exception):
    """Base class for every error raised by this module."""


class LLMConfigError(LLMError):
    """Missing or invalid configuration, such as no API key."""


class LLMInputError(LLMError):
    """The request itself is invalid, such as an empty prompt."""


class LLMTimeoutError(LLMError):
    """The provider did not answer within the timeout, even after retries."""


class LLMProviderError(LLMError):
    """The provider returned an error or could not be reached."""

    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    latency_seconds: float
    # None when the provider does not report token usage.
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


def check_prompt(prompt):
    """Reject an empty or whitespace-only prompt before any network call."""
    if not prompt or not prompt.strip():
        raise LLMInputError("prompt must not be empty")


def build_messages(prompt, system_prompt=None):
    """The chat format: an optional system message, then the user's prompt."""
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    return messages


class LLMClient:
    """Sends prompts to the LLM provider over plain HTTP."""

    def __init__(
        self,
        api_key,
        model,
        base_url,
        timeout_seconds=30.0,
        max_retries=2,
        backoff_seconds=1.0,
        http_client=None,
    ):
        # A missing key fails in generate(), so /llm/status can still report false.
        self._api_key = api_key or None
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        # http_client can be replaced (for example with httpx.MockTransport) to run without network.
        self._http = http_client or httpx.Client()

    @classmethod
    def from_settings(cls, settings):
        """Build a client from config.Settings (or anything with the same fields)."""
        key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
        return cls(
            api_key=key,
            model=settings.llm_model,
            base_url=settings.llm_base_url,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
        )

    @property
    def api_key_configured(self):
        return self._api_key is not None

    def close(self):
        self._http.close()

    def generate(
        self,
        prompt,
        system_prompt=None,
        temperature=DEFAULT_TEMPERATURE,
        max_tokens=DEFAULT_MAX_TOKENS,
    ):
        """Send one prompt and return an LLMResult. Raises only LLMError subclasses."""
        # Check before the network: no request is spent on an empty prompt or a missing key.
        check_prompt(prompt)
        if not self._api_key:
            raise LLMConfigError("LLM_API_KEY is not set. Add it to .env (see .env.example).")

        payload = {
            "model": self.model,
            "messages": build_messages(prompt, system_prompt),
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        started = time.perf_counter()
        response = self._post_with_retries(payload)
        latency = time.perf_counter() - started
        return self._parse(response, latency)

    def _post_with_retries(self, payload):
        attempts = 1 + self.max_retries
        for attempt in range(attempts):
            try:
                response = self._http.post(
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    timeout=self.timeout_seconds,
                )
            except httpx.TimeoutException:
                error = LLMTimeoutError(
                    f"no answer within {self.timeout_seconds}s (tried {attempt + 1} time(s))"
                )
            except httpx.TransportError as exc:
                # Network trouble (DNS, refused connection): temporary, so retry.
                error = LLMProviderError(f"could not reach the provider: {type(exc).__name__}")
            else:
                if response.is_success:
                    return response
                error = LLMProviderError(
                    f"provider returned HTTP {response.status_code}: {_error_message(response)}",
                    status_code=response.status_code,
                )
                # 401, 400, ...: a retry would give the same answer.
                if response.status_code not in RETRY_STATUS_CODES:
                    raise error
            if attempt < attempts - 1:
                # Exponential backoff: 1s, 2s, 4s, ... gives the provider time to recover.
                time.sleep(self.backoff_seconds * 2**attempt)
        raise error

    def _parse(self, response, latency):
        try:
            data = response.json()
            text = data["choices"][0]["message"]["content"]
        except ValueError, KeyError, IndexError, TypeError:
            raise LLMProviderError("provider returned an unexpected response") from None
        usage = data.get("usage") or {}
        return LLMResult(
            text=text or "",
            model=data.get("model", self.model),
            latency_seconds=round(latency, 3),
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            total_tokens=usage.get("total_tokens"),
        )


def _error_message(response):
    """The provider's own error text (OpenAI format), shortened. It never contains our key."""
    try:
        message = response.json()["error"]["message"]
    except ValueError, KeyError, TypeError:
        message = response.text
    return str(message)[:200]


class FakeLLMClient:
    """Same interface as LLMClient, but no network and no key: returns a fixed answer."""

    model = "fake-model"
    timeout_seconds = 0.0
    api_key_configured = False

    def __init__(self, text="This is a fake answer from FakeLLMClient."):
        self.text = text

    def close(self):
        pass

    def generate(
        self,
        prompt,
        system_prompt=None,
        temperature=DEFAULT_TEMPERATURE,
        max_tokens=DEFAULT_MAX_TOKENS,
    ):
        check_prompt(prompt)
        return LLMResult(text=self.text, model=self.model, latency_seconds=0.0)
