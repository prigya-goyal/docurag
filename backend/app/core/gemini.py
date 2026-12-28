"""Shared by the Gemini LLM and embedding providers: one time limit and one retry rule."""
import httpx
from google import genai
from google.genai import errors, types
from tenacity import retry, retry_if_exception, stop_after_attempt, stop_after_delay, wait_exponential

# Calls normally take a few seconds. Without a limit, one that never gets a reply blocks the chat forever.
TIMEOUT_SECONDS = 30


def create_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=TIMEOUT_SECONDS * 1000))


def _is_temporary(exc: BaseException) -> bool:
    """Rate limits, Gemini server errors and lost connections. A wrong key or bad request fails at once."""
    if isinstance(exc, errors.APIError):
        return exc.code == 429 or exc.code >= 500
    return isinstance(exc, httpx.TransportError)  # includes timeouts


def retry_temporary_errors(max_attempts: int, max_wait: int):
    return retry(
        retry=retry_if_exception(_is_temporary),
        wait=wait_exponential(multiplier=1, min=2, max=max_wait),
        stop=stop_after_attempt(max_attempts) | stop_after_delay(90),
        reraise=True,
    )
