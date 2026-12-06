"""Run one local review. The default backends do not open a network connection."""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from offline_review.evaluation.review_coverage import coverage, unit_ids
from offline_review.evaluation.review_input import PROMPT_ID, PROMPT_SHA256, build_review_input, load_review_context
from offline_review.evaluation.field_notice import write_field_notice
from offline_review.evaluation.review_schema import MAX_RESPONSE_BYTES, parse_model_output
from offline_review.models import UsageError
from offline_review.reporters import _write_atomic, is_reparse_point


@dataclass(frozen=True, slots=True)
class BackendResult:
    """One backend reply. ``status`` is ``completed`` only when text was produced."""

    status: str
    text: str
    model_name: str = ""
    model_digest: str = ""
    runtime_version: str = ""
    temperature: float | None = None
    seed: int | None = None
    seed_supported: bool = False
    context_length: int | None = None
    max_output_tokens: int | None = None


class ReviewBackend(Protocol):
    """A local text generator. Implementations in this package do not use the network."""

    live: bool
    name: str

    def generate(self, prompt: str) -> BackendResult:
        """Return model text or a terminal status such as ``model_unavailable``."""


class UnavailableBackend:
    """The local model runtime is not configured. ``generate`` does not spawn a process."""

    live = False
    name = "unavailable"

    def generate(self, prompt: str) -> BackendResult:
        del prompt
        return BackendResult(status="model_unavailable", text="")


class MockBackend:
    """Return scripted text for tests. A mock result is not a live quality measurement."""

    live = False
    name = "mock"

    def __init__(self, response_text: str, *, fail: str | None = None) -> None:
        if fail not in {None, "timeout", "error"}:
            raise UsageError("mock failure must be timeout or error")
        self.response_text = response_text
        self.fail = fail
        self.calls = 0

    def generate(self, prompt: str) -> BackendResult:
        del prompt
        self.calls += 1
        if self.fail == "timeout":
            raise TimeoutError("timed out")
        if self.fail == "error":
            raise RuntimeError("backend failed")
        return BackendResult(
            status="completed",
            text=self.response_text,
            model_name="mock",
            model_digest="",
            runtime_version="test",
            temperature=0.0,
            seed=None,
            seed_supported=False,
        )


def execute_run(
    context: dict[str, object],
    output_dir: Path,
    backend: ReviewBackend,
    *,
    case_id: str = "",
    now: str | None = None,
) -> dict[str, object]:
    """Write one prompt, reply, and run record per review unit. Scoring is a separate step."""

    if case_id and not _case_id_ok(case_id):
        raise UsageError("case_id is not a known evaluation id")
    _prepare_dir(output_dir)
    started = now if now is not None else datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    clock = time.perf_counter()
    states: list[dict[str, str]] = []
    details: list[dict[str, object]] = []
    primary: dict[str, object] | None = None
    primary_result: BackendResult | None = None
    primary_parsed = False
    primary_findings = 0
    for unit_id in unit_ids(context):
        prepared = build_review_input(context, unit_id=unit_id)
        destination = output_dir if unit_id == "unit-1" else output_dir / "units" / unit_id
        state, detail, result, parsed, findings = _review_unit(destination, prepared, backend)
        states.append(state)
        details.append(detail)
        if unit_id == "unit-1":
            primary = prepared
            primary_result = result
            primary_parsed = parsed
            primary_findings = findings
    elapsed = round(time.perf_counter() - clock, 6)
    if primary is None:
        primary = build_review_input(context)
    completed = [item for item in states if item["status"] == "completed"]
    failed = [item for item in states if item["status"] != "completed"]
    if failed and completed:
        reason = "unreviewed_units"
    elif failed:
        reason = failed[0]["reason"]
    else:
        reason = ""
    record = _record(
        primary,
        backend,
        status="completed" if not failed else "not_evaluated",
        reason=reason,
        started=started,
        elapsed=elapsed,
        case_id=case_id,
        parsed=primary_parsed and not failed,
        result=primary_result,
        finding_count=primary_findings,
        context=context,
        states=states,
        unit_results=details,
    )
    _write_json(output_dir / "run-record.json", record)
    write_field_notice(output_dir, record, context)
    return record


def _review_unit(
    destination: Path,
    prepared: dict[str, object],
    backend: ReviewBackend,
) -> tuple[dict[str, str], dict[str, object], BackendResult | None, bool, int]:
    """Review one unit. A blocked or unparsed unit does not become an empty finding list."""

    unit_id = str(prepared["review_unit_id"])
    _prepare_dir(destination)
    if prepared["blocked"]:
        reason = str(prepared["reason"])
        _write_json(destination / "input-block.json", {"reason": reason, "schema_version": "1.0"})
        return (
            {"reason": reason, "status": "not_evaluated", "unit_id": unit_id},
            {"finding_count": 0, "parsed": False, "reason": reason, "status": "not_evaluated", "unit_id": unit_id},
            None,
            False,
            0,
        )
    prompt = str(prepared["prompt"])
    _write_atomic(destination / "review-input.md", prompt)
    try:
        result = backend.generate(prompt)
    except TimeoutError:
        result = BackendResult(status="timeout", text="")
    except Exception:
        result = BackendResult(status="backend_error", text="")
    if result.status != "completed":
        return (
            {"reason": result.status, "status": "not_evaluated", "unit_id": unit_id},
            {"finding_count": 0, "parsed": False, "reason": result.status, "status": "not_evaluated", "unit_id": unit_id},
            result,
            False,
            0,
        )
    if result.text:
        _write_atomic(destination / "raw-response.txt", result.text)
    try:
        parsed = parse_model_output(result.text)
    except UsageError:
        return (
            {"reason": "parse_error", "status": "not_evaluated", "unit_id": unit_id},
            {"finding_count": 0, "parsed": False, "reason": "parse_error", "status": "not_evaluated", "unit_id": unit_id},
            result,
            False,
            0,
        )
    parsed["review_unit_id"] = unit_id
    count = len(parsed["findings"]) if isinstance(parsed["findings"], list) else 0
    _write_json(destination / "findings.json", parsed)
    return (
        {"reason": "", "status": "completed", "unit_id": unit_id},
        {"finding_count": count, "parsed": True, "reason": "", "status": "completed", "unit_id": unit_id},
        result,
        True,
        count,
    )


def _record(
    prepared: dict[str, object],
    backend: ReviewBackend,
    *,
    status: str,
    reason: str,
    started: str,
    elapsed: float,
    case_id: str,
    parsed: bool,
    result: BackendResult | None = None,
    finding_count: int = 0,
    context: dict[str, object] | None = None,
    states: list[dict[str, str]] | None = None,
    unit_results: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    seed_supported = bool(result.seed_supported) if result is not None else False
    live = bool(backend.live)
    if states is None:
        reviewed = "completed" if status == "completed" and parsed else "not_evaluated"
        reviewed_id = str(prepared["review_unit_id"])
        ids = unit_ids(context or {})
        if reviewed_id not in ids:
            ids = [reviewed_id, *ids]
        states = []
        for unit_id in ids:
            if unit_id == reviewed_id:
                states.append(
                    {
                        "reason": "" if reviewed == "completed" else reason or status,
                        "status": reviewed,
                        "unit_id": unit_id,
                    }
                )
            else:
                states.append({"reason": "not_run", "status": "not_run", "unit_id": unit_id})
    summary = coverage(states)
    measured = live and summary["review_coverage"] == "complete" and status == "completed" and parsed
    identity = _run_id(prepared, backend.name, case_id, started)
    source_files = prepared["source_files"] if isinstance(prepared.get("source_files"), list) else []
    return {
        "backend": backend.name,
        "base_commit": prepared["base_commit"],
        "case_id": case_id,
        "context_length": result.context_length if result is not None else None,
        "determinism": "seeded" if seed_supported and result is not None and result.temperature == 0 else "not_established",
        "elapsed_seconds": elapsed,
        "finding_count": finding_count,
        "head_commit": prepared["head_commit"],
        "input_files": 0 if prepared["blocked"] else len(source_files),
        "limit_reason": reason if prepared["blocked"] else "",
        "line_count": prepared["line_count"],
        "live_model": live,
        "max_output_tokens": result.max_output_tokens if result is not None else None,
        "mock": backend.name == "mock",
        "model_digest": result.model_digest if result is not None else "",
        "model_name": result.model_name if result is not None else "",
        "parsed": parsed,
        "prompt_bytes": prepared["prompt_bytes"],
        "prompt_id": PROMPT_ID,
        "prompt_sha256": PROMPT_SHA256,
        "quality_measurement": "measured" if measured else "not_measured",
        "reason": reason,
        "review_coverage": summary["review_coverage"],
        "review_unit_count": summary["unit_count"],
        "review_unit_id": prepared["review_unit_id"],
        "review_units": summary["units"],
        "reviewed_unit_count": summary["completed_units"],
        "run_id": identity,
        "runtime_version": result.runtime_version if result is not None else "",
        "schema_version": "1.0",
        "seed": result.seed if result is not None else None,
        "seed_supported": seed_supported,
        "source_files": source_files,
        "started_at": started,
        "status": status,
        "temperature": result.temperature if result is not None else None,
        "unit_results": unit_results or [],
    }


def _prepare_dir(path: Path) -> None:
    if is_reparse_point(path):
        raise UsageError("output directory must not be a symlink or junction")
    path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir() or is_reparse_point(path):
        raise UsageError("output directory must not be a symlink or junction")


def _write_json(path: Path, payload: dict[str, object]) -> None:
    _write_atomic(path, json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def _run_id(prepared: dict[str, object], backend_name: str, case_id: str, started: str) -> str:
    raw = "\n".join(
        (
            backend_name,
            case_id,
            str(prepared.get("base_commit", "")),
            str(prepared.get("head_commit", "")),
            PROMPT_SHA256,
            started,
        )
    )
    return "run-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _case_id_ok(case_id: str) -> bool:
    return re.fullmatch(r"(?:ANG|CLEAN)-[0-9]{3}", case_id) is not None


def read_text_limited(path: Path, limit: int = MAX_RESPONSE_BYTES) -> str:
    """Read a mock response without following a symlink."""

    if is_reparse_point(path) or not path.is_file():
        raise UsageError("mock response must be a regular file")
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise UsageError("cannot read mock response") from exc
    if size > limit:
        raise UsageError("mock response exceeds the response size limit")
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise UsageError("cannot read mock response") from exc
    except UnicodeError as exc:
        raise UsageError("mock response is not UTF-8") from exc


def backend_for(name: str, mock_text: str | None) -> ReviewBackend:
    """Select the unavailable runtime or an explicit mock. There is no network backend."""

    if name == "unavailable":
        if mock_text is not None:
            raise UsageError("mock response is only valid with the mock backend")
        return UnavailableBackend()
    if name == "mock":
        if mock_text is None:
            raise UsageError("the mock backend requires a response file")
        return MockBackend(mock_text)
    raise UsageError("review backend must be unavailable or mock")


def load_context_for_run(path: Path) -> dict[str, object]:
    return load_review_context(path)

