"""The Ollama backend stays on loopback and treats transport failures as unevaluated."""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage
from pathlib import Path
from unittest import mock

from offline_review.cli import main
from offline_review.evaluation.ollama_backend import (
    OLLAMA_ORIGIN,
    OllamaBackend,
    _NoRedirect,
    build_loopback_opener,
    validate_request_url,
)
from offline_review.evaluation.review_runner import execute_run
from offline_review.models import UsageError
from tests.evaluation.test_review_input import context

class _Response:
    def __init__(self, payload: bytes, status: int = 200) -> None:
        self.status = status
        self._payload = payload

    def read(self, limit: int = -1) -> bytes:
        if limit < 0:
            return self._payload
        return self._payload[:limit]

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


class _Opener:
    def __init__(self, routes: dict[str, object]) -> None:
        self.routes = routes
        self.urls: list[str] = []
        self.bodies: list[bytes | None] = []

    def open(self, request: urllib.request.Request, data: bytes | None = None, timeout: float | None = None) -> _Response:
        del data, timeout
        self.urls.append(request.full_url)
        self.bodies.append(request.data)
        action = self.routes[urllib.parse.urlsplit(request.full_url).path]
        if isinstance(action, BaseException):
            raise action
        assert isinstance(action, bytes)
        return _Response(action)


def _http_error(url: str, code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, code, "status", EmailMessage(), io.BytesIO(b"{}"))


class OllamaBackendTests(unittest.TestCase):
    def test_only_the_fixed_loopback_origin_is_accepted(self) -> None:
        self.assertEqual(validate_request_url(OLLAMA_ORIGIN + "/api/generate"), OLLAMA_ORIGIN + "/api/generate")
        for url in (
            "http://127.0.0.1:11435/api/generate",
            "http://10.0.0.1:11434/api/generate",
            "http://localhost:11434/api/generate",
            "https://127.0.0.1:11434/api/generate",
            "http://127.0.0.1:11434/api/generate?next=http://example.com",
            "http://example.com/api/generate",
            "http://[::1]:11434/api/generate",
        ):
            with self.assertRaises(UsageError):
                validate_request_url(url)

    def test_opener_ignores_proxies_and_refuses_redirects(self) -> None:
        with mock.patch.dict(os.environ, {"HTTP_PROXY": "http://10.1.1.1:8080", "HTTPS_PROXY": "http://10.1.1.1:8080"}):
            self.assertEqual(urllib.request.ProxyHandler({}).proxies, {})
            opener = build_loopback_opener()
        for handler in opener.handlers:
            proxies = getattr(handler, "proxies", {})
            self.assertNotIn("10.1.1.1", str(proxies))
        handler = next(item for item in opener.handlers if isinstance(item, _NoRedirect))
        with self.assertRaises(UsageError):
            handler.redirect_request(
                urllib.request.Request(OLLAMA_ORIGIN + "/api/version"),
                None,
                302,
                "found",
                EmailMessage(),
                "http://example.com/api/version",
            )

    def test_stub_success_keeps_labels_out_of_the_request_and_is_not_a_measurement(self) -> None:
        opener = _Opener(
            {
                "/api/version": b'{"version":"test"}',
                "/api/show": b'{"digest":"sha256:abc"}',
                "/api/generate": b'{"response":"{\\"findings\\":[]}"}',
            }
        )
        backend = OllamaBackend("gemma3:4b", 5, seed=7, opener=opener.open)
        with tempfile.TemporaryDirectory() as temp:
            record = execute_run(context(), Path(temp) / "run", backend, case_id="ANG-001")
            prompt = (Path(temp) / "run" / "review-input.md").read_text(encoding="utf-8")
        self.assertFalse(backend.live)
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["finding_count"], 0)
        self.assertEqual(record["quality_measurement"], "not_measured")
        self.assertEqual(record["model_digest"], "sha256:abc")
        self.assertEqual(record["runtime_version"], "test")
        self.assertEqual(record["temperature"], 0.0)
        self.assertTrue(record["seed_supported"])
        self.assertEqual(opener.urls, [OLLAMA_ORIGIN + path for path in ("/api/version", "/api/show", "/api/generate")])
        body = json.loads(opener.bodies[-1].decode("utf-8")) if opener.bodies[-1] is not None else {}
        self.assertEqual(body["stream"], False)
        self.assertEqual(body["options"]["temperature"], 0)
        self.assertEqual(body["options"]["seed"], 7)
        self.assertNotIn("expected_finding", prompt)
        self.assertNotIn("ANG-001", prompt)
        self.assertNotIn("expected_finding", opener.bodies[-1].decode("utf-8") if opener.bodies[-1] else "")
        self.assertNotIn("case-ang001", prompt)

    def test_transport_failures_are_not_empty_findings(self) -> None:
        cases = {
            "model_not_installed": {"/api/version": b'{"version":"test"}', "/api/show": _http_error(OLLAMA_ORIGIN + "/api/show", 404)},
            "http_error": {"/api/version": _http_error(OLLAMA_ORIGIN + "/api/version", 500)},
            "connection_error": {"/api/version": urllib.error.URLError(ConnectionRefusedError(111, "refused"))},
            "timeout": {"/api/version": TimeoutError("timed out")},
            "bad_response": {"/api/version": b'{"version":"test"}', "/api/show": b'{"digest":"sha256:abc"}', "/api/generate": b"not-json"},
            "redirect_refused": {"/api/version": UsageError("ollama redirect was refused")},
        }
        for reason, routes in cases.items():
            opener = _Opener(routes)
            backend = OllamaBackend("gemma3:4b", 5, opener=opener.open)
            with tempfile.TemporaryDirectory() as temp:
                output = Path(temp) / "run"
                record = execute_run(context(), output, backend)
            self.assertEqual(record["status"], "not_evaluated", reason)
            self.assertEqual(record["reason"], reason, reason)
            self.assertEqual(record["finding_count"], 0, reason)
            self.assertEqual(record["quality_measurement"], "not_measured", reason)
            self.assertFalse((output / "findings.json").exists(), reason)
            self.assertNotIn("loadBeaconsEffect", record["reason"])
            sent = b"".join(item for item in opener.bodies if item)
            if reason != "bad_response":
                self.assertNotIn(b"loadBeaconsEffect", sent)

    def test_real_constructor_does_not_connect_and_cli_rejects_a_partial_command(self) -> None:
        backend = OllamaBackend("gemma3:4b", 5)
        self.assertTrue(backend.live)
        self.assertEqual(backend.model, "gemma3:4b")
        with tempfile.TemporaryDirectory() as temp:
            code = main(
                [
                    "run-review",
                    "--context",
                    str(Path(temp) / "missing.json"),
                    "--output",
                    str(Path(temp) / "out"),
                    "--backend",
                    "ollama",
                ]
            )
        self.assertEqual(code, 2)
        with tempfile.TemporaryDirectory() as temp:
            code = main(
                [
                    "run-review",
                    "--context",
                    str(Path(temp) / "missing.json"),
                    "--output",
                    str(Path(temp) / "out"),
                    "--backend",
                    "unavailable",
                    "--model",
                    "gemma3:4b",
                ]
            )
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
