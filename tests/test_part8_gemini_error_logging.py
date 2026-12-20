from contextlib import contextmanager
import io
import json
import logging
import urllib.error
from pathlib import Path
from unittest import mock

import pytest
from django.core.cache import cache
from django.test import Client

from articles import ai_engine

BASE_DIR = Path(__file__).resolve().parent.parent


class _ListLogHandler(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


@contextmanager
def _capture_ai_warnings():
    handler = _ListLogHandler()
    target_logger = ai_engine.logger
    prev_level = target_logger.level
    target_logger.addHandler(handler)
    if prev_level == logging.NOTSET or prev_level > logging.WARNING:
        target_logger.setLevel(logging.WARNING)
    try:
        yield handler.messages
    finally:
        target_logger.removeHandler(handler)
        target_logger.setLevel(prev_level)


class _FakeSSEResponse:
    def __init__(self, text):
        payload = json.dumps(
            {"candidates": [{"content": {"parts": [{"text": text}]}}]},
            ensure_ascii=False,
        )
        self._lines = [f"data: {payload}\n".encode("utf-8")]
        self.closed = False

    def __iter__(self):
        return iter(self._lines)

    def close(self):
        self.closed = True


def test_log_gemini_failure_classifies_http_and_redacts_secrets():
    secret = "FAKE_GEMINI_KEY_987654321"
    err_404 = urllib.error.HTTPError(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
        404,
        "Not Found",
        {},
        io.BytesIO(f'{{"error":{{"message":"missing {secret}"}}}}'.encode("utf-8")),
    )
    err_429 = urllib.error.HTTPError(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent",
        429,
        "Too Many Requests",
        {},
        None,
    )
    err_url = urllib.error.URLError(TimeoutError(f"socket timeout {secret}"))
    err_generic = RuntimeError(f"unexpected failure {secret}")

    with _capture_ai_warnings() as logs:
        assert ai_engine._log_gemini_failure("fast", "gemini-3.5-flash-lite", err_404) == "HTTP 404"
        assert ai_engine._log_gemini_failure("stream", "gemini-flash-latest", err_429) == "HTTP 429"
        assert ai_engine._log_gemini_failure("fast", "gemini-flash-lite-latest", err_url) == "URLError:TimeoutError"
        assert ai_engine._log_gemini_failure("stream", "gemini-pro-latest", err_generic) == "RuntimeError"

    joined = "\n".join(logs)
    assert "Gemini fast call failed for model gemini-3.5-flash-lite: HTTP 404 (config)" in joined
    assert "Gemini stream call failed for model gemini-flash-latest: HTTP 429 (transient)" in joined
    assert "Gemini fast call failed for model gemini-flash-lite-latest: URLError (TimeoutError)" in joined
    assert "Gemini stream call failed for model gemini-pro-latest: RuntimeError" in joined
    assert secret not in joined


def test_ai_engine_uses_structured_failure_logger_in_both_paths():
    src = (BASE_DIR / "articles/ai_engine.py").read_text(encoding="utf-8")

    assert "import urllib.error" in src
    assert 'last_error = _log_gemini_failure("stream", model, e)' in src
    assert '_log_gemini_failure("fast", m_name, e)' in src
    assert "e.read()" not in src


@pytest.mark.django_db
def test_ai_chat_stream_logs_404_and_429_and_falls_back_to_next_model(monkeypatch):
    cache.clear()
    secret = "FAKE_STREAM_API_KEY_55555"
    monkeypatch.setenv("GEMINI_API_KEY", secret)

    err_404 = urllib.error.HTTPError(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:streamGenerateContent?alt=sse",
        404,
        "Not Found",
        {},
        io.BytesIO(f"raw error body {secret}".encode("utf-8")),
    )
    err_429 = urllib.error.HTTPError(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:streamGenerateContent?alt=sse",
        429,
        "Too Many Requests",
        {},
        None,
    )
    ok_resp = _FakeSSEResponse("תשובת גיבוי תקינה מהמודל השלישי")

    client = Client(HTTP_HOST="leblibrary.co.il")
    with mock.patch.object(ai_engine._IPV4_OPENER, "open", side_effect=[err_404, err_429, ok_resp]):
        with _capture_ai_warnings() as logs:
            resp = client.post(
                "/api/ai-chat/",
                data=json.dumps({"question": "איפה נמצא המחשבון?", "mode": "nav"}),
                content_type="application/json",
                HTTP_ORIGIN="https://leblibrary.co.il",
                secure=True,
            )
            body = b"".join(resp.streaming_content).decode("utf-8")

    joined = "\n".join(logs)
    assert resp.status_code == 200
    assert "תשובת גיבוי תקינה מהמודל השלישי" in body
    assert ok_resp.closed is True
    assert "Gemini stream call failed for model gemini-flash-latest: HTTP 404 (config)" in joined
    assert "Gemini stream call failed for model gemini-3.5-flash: HTTP 429 (transient)" in joined
    assert secret not in joined
    assert "raw error body" not in joined


@pytest.mark.django_db
def test_ai_chat_stream_logs_all_failures_and_uses_local_fallback_when_all_models_fail(monkeypatch):
    cache.clear()
    secret = "FAKE_ALL_FAIL_KEY_77777"
    monkeypatch.setenv("GEMINI_API_KEY", secret)

    failures = [
        urllib.error.HTTPError("https://example.com", 404, "Not Found", {}, None),
        urllib.error.HTTPError("https://example.com", 503, "Service Unavailable", {}, None),
        urllib.error.URLError(TimeoutError(f"timeout {secret}")),
        RuntimeError(f"boom {secret}"),
    ]

    client = Client(HTTP_HOST="leblibrary.co.il")
    with mock.patch.object(ai_engine._IPV4_OPENER, "open", side_effect=failures):
        with _capture_ai_warnings() as logs:
            resp = client.post(
                "/api/ai-chat/",
                data=json.dumps({"question": "איפה המחשבון?", "mode": "nav"}),
                content_type="application/json",
                HTTP_ORIGIN="https://leblibrary.co.il",
                secure=True,
            )
            body = b"".join(resp.streaming_content).decode("utf-8")

    joined = "\n".join(logs)
    assert resp.status_code == 200
    assert len(body.strip()) > 0
    assert "HTTP 404 (config)" in joined
    assert "HTTP 503 (transient)" in joined
    assert "URLError (TimeoutError)" in joined
    assert "RuntimeError" in joined
    assert secret not in joined