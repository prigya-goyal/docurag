import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
from google.genai import errors
from tenacity import wait_none

from app.core import gemini
from app.services.llm.gemini_provider import GeminiProvider

REPLY = b'{"candidates": [{"content": {"parts": [{"text": "hello"}], "role": "model"}}]}'


@pytest.fixture
def gemini_server(monkeypatch):
    """A local stand-in for Gemini. `plan` says what each request gets: a status code, or "hang"."""
    plan, seen, release = [], [], threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            action = plan[min(len(seen), len(plan) - 1)]
            seen.append(action)
            if action == "hang":
                release.wait(10)
                return
            body = REPLY if action == 200 else b'{"error": {"message": "no", "status": "ERROR"}}'
            self.send_response(action)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(gemini, "TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(GeminiProvider.generate.retry, "wait", wait_none())
    provider = GeminiProvider(api_key="test", model="test")
    provider.client._api_client._http_options.base_url = f"http://127.0.0.1:{server.server_port}"
    yield provider, plan, seen
    release.set()
    server.shutdown()


@pytest.mark.parametrize("problem", ["hang", 429, 503])
def test_tries_again_after_a_temporary_problem(gemini_server, problem):
    provider, plan, seen = gemini_server
    plan += [problem, 200]
    assert provider.generate("s", "u") == "hello"
    assert seen == [problem, 200]


def test_a_request_without_reply_does_not_wait_forever(gemini_server):
    provider, plan, seen = gemini_server
    plan.append("hang")
    with pytest.raises(httpx.TimeoutException):
        provider.generate("s", "u")
    assert len(seen) == 5


def test_a_wrong_key_fails_at_once(gemini_server):
    provider, plan, seen = gemini_server
    plan.append(400)
    with pytest.raises(errors.ClientError):
        provider.generate("s", "u")
    assert len(seen) == 1


def test_real_client_has_a_time_limit():
    assert gemini.create_client("test")._api_client._http_options.timeout == gemini.TIMEOUT_SECONDS * 1000
