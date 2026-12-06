"""Build one local-model prompt from review unit ``unit-1``."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from offline_review.evaluation.schemas import require_source_path
from offline_review.models import UsageError

MAX_INPUT_FILES = 3
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_UNIT_LINES = 2000
MAX_CONTEXT_BYTES = MAX_INPUT_FILES * MAX_FILE_BYTES + 1_048_576
REVIEW_UNIT_ID = "unit-1"
_SHA = re.compile(r"^[0-9a-f]{40}$")
_CASE_LABEL = re.compile(r"\b(?:ANG|CLEAN)-\d{3}\b")
_STRUCTURAL = (
    "expected_finding",
    "match_terms",
    "ground_truth",
    "case-ang",
    "case-clean",
)

REVIEW_INSTRUCTIONS = """\
Review the TypeScript and HTML excerpts below. The application uses Angular 22 and NgRx.
Concentrate on defects that the shown code can actually cause.
Do not report a problem you cannot check in these excerpts.
Do not treat a rename or a comment change as a defect by itself.
When you report a finding, name the file, the symbol, and the line.
description and evidence must explain the cause. impact says what can go wrong.
recommendation is a possible change and is not itself evidence.
If you find no defect, check the changed lines in the excerpts again. Return an empty findings list only when those changed lines do not cause a defect.
Return one JSON object and no other text, in this shape:
{"findings":[{"path":"src/app/example.ts","symbol":"exampleFunction","line":12,"category":"logic_error","description":"State what is wrong.","evidence":"Quote the excerpt.","impact":"State the consequence.","recommendation":"State a possible change."}]}
"""

PROMPT_ID = "phase19-review-2"
PROMPT_SHA256 = hashlib.sha256(REVIEW_INSTRUCTIONS.encode("utf-8")).hexdigest()


def load_review_context(path: Path) -> dict[str, object]:
    """Read one review-context JSON file without executing it."""

    try:
        size = path.stat().st_size
    except OSError as exc:
        raise UsageError(f"cannot read review context: {path}") from exc
    if size > MAX_CONTEXT_BYTES:
        raise UsageError("review context exceeds the model input limit")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise UsageError(f"cannot read review context: {path}") from exc
    except UnicodeError as exc:
        raise UsageError(f"review context is not UTF-8: {path}") from exc
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise UsageError(f"review context is not valid JSON: {path}") from exc
    if not isinstance(value, dict):
        raise UsageError("review context must contain an object")
    return value


def build_review_input(
    context: dict[str, object],
    *,
    unit_id: str = REVIEW_UNIT_ID,
    max_files: int = MAX_INPUT_FILES,
    max_file_bytes: int = MAX_FILE_BYTES,
    max_unit_lines: int = MAX_UNIT_LINES,
) -> dict[str, object]:
    """Return one unit prompt, or a block record when that unit cannot be sent."""

    if max_files < 1 or max_file_bytes < 1 or max_unit_lines < 1:
        raise UsageError("review input limits must be positive")
    comparison = context.get("comparison")
    if not isinstance(comparison, dict):
        raise UsageError("review context has no comparison")
    angular = context.get("angular_context")
    if not isinstance(angular, dict):
        raise UsageError("review context has no angular_context")
    if not re.fullmatch(r"unit-[1-9][0-9]*", unit_id):
        raise UsageError("review unit id is not valid")
    raw_units = angular.get("review_units")
    if not isinstance(raw_units, list):
        raise UsageError("review context has no review_units")
    units = [item for item in raw_units if isinstance(item, dict) and item.get("unit_id") == unit_id]
    base = _sha(comparison.get("base_commit"))
    head = _sha(comparison.get("head_commit"))
    if len(units) > 1:
        raise UsageError(f"review context has more than one {unit_id}")
    if not units:
        return _block("missing_review_unit", base, head, 0, (), unit_id)
    unit = units[0]
    declared = unit.get("line_count")
    if isinstance(declared, bool) or not isinstance(declared, int) or declared < 0:
        raise UsageError(f"{unit_id} line_count must be a non-negative integer")
    excerpts = _excerpts(unit.get("excerpts"))
    if not excerpts:
        return _block("empty_review_unit", base, head, declared, (), unit_id)
    paths = tuple(sorted({item["path"] for item in excerpts}))
    counted = sum(_line_count(item["content"]) for item in excerpts)
    if len(paths) > max_files:
        return _block("too_many_files", base, head, max(declared, counted), paths, unit_id)
    if declared > max_unit_lines or counted > max_unit_lines:
        return _block("unit_too_long", base, head, max(declared, counted), paths, unit_id)
    per_path: dict[str, int] = {}
    for item in excerpts:
        encoded = len(item["content"].encode("utf-8"))
        per_path[item["path"]] = per_path.get(item["path"], 0) + encoded
        if encoded > max_file_bytes or per_path[item["path"]] > max_file_bytes:
            return _block("file_too_large", base, head, max(declared, counted), paths, unit_id)
    prompt = _render(base, head, excerpts)
    if len(prompt.encode("utf-8")) > max_file_bytes:
        return _block("prompt_too_large", base, head, max(declared, counted), paths, unit_id)
    leaked = structural_leaks(prompt)
    if leaked:
        return _block("label_leak", base, head, max(declared, counted), paths, unit_id)
    return {
        "base_commit": base,
        "blocked": False,
        "head_commit": head,
        "line_count": max(declared, counted),
        "prompt": prompt,
        "prompt_bytes": len(prompt.encode("utf-8")),
        "reason": "",
        "review_unit_id": unit_id,
        "schema_version": "1.0",
        "source_files": list(paths),
    }


def structural_leaks(prompt: str) -> tuple[str, ...]:
    """Return evaluation labels that must never appear in a model prompt."""

    found = [match.group(0) for match in _CASE_LABEL.finditer(prompt)]
    found.extend(token for token in _STRUCTURAL if token in prompt)
    return tuple(found)


def labels_outside_source(prompt: str, ground_truth: dict[str, object], source_text: str) -> tuple[str, ...]:
    """Return ground-truth strings that the prompt adds beyond the excerpt text."""

    required = ground_truth.get("required_context")
    reasons: list[str] = []
    if isinstance(required, list):
        for item in required:
            if isinstance(item, dict) and isinstance(item.get("reason"), str):
                reasons.append(item["reason"])
    terms = ground_truth.get("match_terms")
    phrases = list(terms) if isinstance(terms, list) else []
    candidates = [
        ground_truth.get("case_id"),
        ground_truth.get("title"),
        ground_truth.get("expected_finding"),
        ground_truth.get("expected_behavior"),
        ground_truth.get("reproduction"),
        *phrases,
        *reasons,
    ]
    leaked: list[str] = []
    for item in candidates:
        if not isinstance(item, str) or not item:
            continue
        if item in prompt and item not in source_text:
            leaked.append(item)
    return tuple(leaked)


def _render(base: str, head: str, excerpts: tuple[dict[str, object], ...]) -> str:
    lines = [REVIEW_INSTRUCTIONS.rstrip(), "", "## Revisions", ""]
    if base:
        lines.append(f"- Base commit: {base}")
    if head:
        lines.append(f"- Head commit: {head}")
    if not base and not head:
        lines.append("- Commit ids were not available as 40-character object ids.")
    lines.extend(["", "## Excerpts", ""])
    for item in excerpts:
        lines.extend(
            [
                f"### {item['path']}",
                "",
                f"- Revision: {item['revision']}",
                f"- Lines: {item['line_start']}-{item['line_end']}",
                "",
                _fence(str(item["content"])),
                "",
            ]
        )
    return "\n".join(lines)


def _fence(content: str) -> str:
    ticks = 3
    while "`" * ticks in content:
        ticks += 1
    marker = "`" * ticks
    return f"{marker}\n{content}\n{marker}"


def _excerpts(value: object) -> tuple[dict[str, object], ...]:
    if not isinstance(value, list):
        raise UsageError("unit-1 excerpts must be a list")
    rows: list[dict[str, object]] = []
    for item in value:
        if not isinstance(item, dict):
            raise UsageError("each excerpt must be an object")
        content = item.get("content")
        if not isinstance(content, str):
            raise UsageError("excerpt content must be text")
        revision = item.get("revision")
        if revision not in {"base", "head"}:
            raise UsageError("excerpt revision must be base or head")
        start = item.get("line_start")
        end = item.get("line_end")
        if isinstance(start, bool) or isinstance(end, bool) or not isinstance(start, int) or not isinstance(end, int):
            raise UsageError("excerpt line numbers must be integers")
        if start < 1 or end < start:
            raise UsageError("excerpt line numbers are out of order")
        rows.append(
            {
                "content": content,
                "line_end": end,
                "line_start": start,
                "path": require_source_path(item.get("path")),
                "revision": revision,
            }
        )
    return tuple(rows)


def _block(
    reason: str,
    base: str,
    head: str,
    line_count: int,
    paths: tuple[str, ...],
    unit_id: str,
) -> dict[str, object]:
    return {
        "base_commit": base,
        "blocked": True,
        "head_commit": head,
        "line_count": line_count,
        "prompt": "",
        "prompt_bytes": 0,
        "reason": reason,
        "review_unit_id": unit_id,
        "schema_version": "1.0",
        "source_files": list(paths),
    }


def _sha(value: object) -> str:
    if isinstance(value, str) and _SHA.fullmatch(value):
        return value
    return ""


def _line_count(content: str) -> int:
    if content == "":
        return 0
    extra = 0 if content.endswith("\n") else 1
    return content.count("\n") + extra
