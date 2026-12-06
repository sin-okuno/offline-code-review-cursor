"""Local Ollama client. It talks only to http://127.0.0.1:11434."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from offline_review.evaluation.review_runner import BackendResult
from offline_review.evaluation.review_schema import MAX_RESPONSE_BYTES
from offline_review.models import UsageError

OLLAMA_ORIGIN = "http://127.0.0.1:11434"
_PATHS = frozenset({"/api/generate", "/api/show", "/api/version"})
_Opener = Callable[..., Any]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse every redirect. A redirect could leave the loopback host."""

    def redirect_request(self, req: urllib.request.Request, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        del req, fp, code, msg, headers, newurl
        raise UsageError("ollama redirect was refused")


class OllamaBackend:
    """One non-streaming review call. ``live`` is false when a test supplies the opener."""

    name = "ollama"

    def __init__(
        self,
        model: str | None,
        timeout: float | None,
        *,
        seed: int | None = None,
        context_length: int | None = None,
        max_output_tokens: int | None = None,
        opener: _Opener | None = None,
    ) -> None:
        self.model = _model_name(model)
        self.timeout = _timeout(timeout)
        self.seed = _optional_non_negative(seed, "seed")
        self.context_length = _optional_positive(context_length, "context length")
        self.max_output_tokens = _optional_positive(max_output_tokens, "max output tokens")
        self.live = opener is None
        self._open = opener if opener is not None else build_loopback_opener().open

    def generate(self, prompt: str) -> BackendResult:
        """Return model text, or a terminal status. The status is not an empty review."""

        common = self._result()
        try:
            version = self._call("GET", "/api/version", None)
            runtime = version.get("version")
            if not isinstance(runtime, str):
                return BackendResult(status="bad_response", text="", **common)
            shown = self._call("POST", "/api/show", {"model": self.model})
            generated = self._call("POST", "/api/generate", self._generate_body(prompt))
        except UsageError as exc:
            if str(exc) == "ollama redirect was refused":
                return BackendResult(status="redirect_refused", text="", **common)
            return BackendResult(status="connection_error", text="", **common)
        except TimeoutError:
            return BackendResult(status="timeout", text="", **common)
        except _OllamaStatus as exc:
            return BackendResult(status=exc.status, text="", **common)
        digest = shown.get("digest")
        text = generated.get("response")
        if not isinstance(text, str):
            return BackendResult(status="bad_response", text="", **common)
        return BackendResult(
            status="completed",
            text=text,
            model_name=self.model,
            model_digest=digest if isinstance(digest, str) else "",
            runtime_version=runtime,
            temperature=0.0,
            seed=self.seed,
            seed_supported=self.seed is not None,
            context_length=self.context_length,
            max_output_tokens=self.max_output_tokens,
        )

    def _generate_body(self, prompt: str) -> dict[str, object]:
        options: dict[str, object] = {"temperature": 0}
        if self.seed is not None:
            options["seed"] = self.seed
        if self.context_length is not None:
            options["num_ctx"] = self.context_length
        if self.max_output_tokens is not None:
            options["num_predict"] = self.max_output_tokens
        return {"format": "json", "model": self.model, "options": options, "prompt": prompt, "stream": False}

    def _result(self) -> dict[str, object]:
        return {
            "context_length": self.context_length,
            "max_output_tokens": self.max_output_tokens,
            "model_name": self.model,
            "temperature": 0.0,
        }

    def _call(self, method: str, path: str, payload: dict[str, object] | None) -> dict[str, object]:
        url = endpoint(path)
        data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=data,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            method=method,
        )
        validate_request_url(request.full_url)
        try:
            with self._open(request, timeout=self.timeout) as response:
                status = int(getattr(response, "status", 200))
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except TimeoutError:
            raise
        except UsageError:
            raise
        except urllib.error.HTTPError as exc:
            if exc.code == 404 and path in {"/api/show", "/api/generate"}:
                raise _OllamaStatus("model_not_installed") from None
            raise _OllamaStatus("http_error") from None
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise TimeoutError("timed out") from None
            raise _OllamaStatus("connection_error") from None
        except OSError:
            raise _OllamaStatus("connection_error") from None
        if status != 200:
            raise _OllamaStatus("http_error")
        if len(raw) > MAX_RESPONSE_BYTES:
            raise _OllamaStatus("bad_response")
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError):
            raise _OllamaStatus("bad_response") from None
        if not isinstance(parsed, dict):
            raise _OllamaStatus("bad_response")
        return parsed


class _OllamaStatus(Exception):
    def __init__(self, status: str) -> None:
        super().__init__(status)
        self.status = status


def probe_loopback(opener: _Opener | None = None, timeout: float = 3.0) -> dict[str, object]:
    """Ask the loopback server for its version. A reply is not proof that no other socket exists."""

    url = endpoint("/api/version")
    validate_request_url(url)
    open_fn = opener if opener is not None else build_loopback_opener().open
    request = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    try:
        with open_fn(request, timeout=timeout) as response:
            status = int(getattr(response, "status", 200))
            raw = response.read(4096)
    except (TimeoutError, urllib.error.URLError, OSError, UsageError):
        return {"listening": False, "origin": OLLAMA_ORIGIN, "proof_of_isolation": False, "version": ""}
    version = ""
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        parsed = None
    if isinstance(parsed, dict) and isinstance(parsed.get("version"), str):
        version = parsed["version"]
    return {
        "listening": status == 200 and bool(version),
        "origin": OLLAMA_ORIGIN,
        "proof_of_isolation": False,
        "version": version,
    }


def build_loopback_opener() -> urllib.request.OpenerDirector:
    """Open loopback requests without environment proxies or redirects."""

    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


def endpoint(path: str) -> str:
    if path not in _PATHS:
        raise UsageError("ollama path is not allowed")
    return OLLAMA_ORIGIN + path


def validate_request_url(url: str) -> str:
    """Accept only the fixed loopback origin and a known API path."""

    parsed = urlsplit(url)
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or parsed.port != 11434
        or parsed.path not in _PATHS
        or parsed.query
        or parsed.fragment
        or parsed.username
        or parsed.password
    ):
        raise UsageError("ollama endpoint must be 127.0.0.1 port 11434")
    return url


def _model_name(model: str | None) -> str:
    if not isinstance(model, str) or model == "" or model != model.strip():
        raise UsageError("ollama backend requires --model")
    if any(character in model for character in "\r\n\t /\\"):
        raise UsageError("model name is not a local model id")
    return model


def _timeout(timeout: float | None) -> float:
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise UsageError("ollama backend requires --timeout")
    number = float(timeout)
    if number != number or number in {float("inf"), float("-inf")} or number <= 0:
        raise UsageError("timeout must be a positive number of seconds")
    return number


def _optional_non_negative(value: int | None, label: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise UsageError(f"{label} must be a non-negative integer")
    return value


def _optional_positive(value: int | None, label: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise UsageError(f"{label} must be a positive integer")
    return value
