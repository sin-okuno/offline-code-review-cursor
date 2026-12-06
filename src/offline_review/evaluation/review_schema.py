"""Parse model review JSON. The model document has no case id."""

from __future__ import annotations

import json
import re

from offline_review.evaluation.schemas import require_source_path
from offline_review.models import UsageError

MODEL_FINDINGS_SCHEMA = "1.0"
MAX_RESPONSE_BYTES = 1_000_000
MAX_FINDINGS = 100
_CATEGORY = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_ALLOWED = {
    "category",
    "description",
    "evidence",
    "impact",
    "line",
    "path",
    "recommendation",
    "symbol",
}
_FORBIDDEN = {"case_id", "expected_finding", "ground_truth", "match_terms", "title"}


def parse_model_output(text: str) -> dict[str, object]:
    """Parse one model response into findings. Empty findings are a real answer."""

    if len(text.encode("utf-8")) > MAX_RESPONSE_BYTES:
        raise UsageError("model output exceeds the response size limit")
    try:
        value = json.loads(_json_text(text))
    except json.JSONDecodeError as exc:
        raise UsageError("model output is not a JSON object") from exc
    if not isinstance(value, dict):
        raise UsageError("model output must contain an object")
    extra = set(value) - {"findings"}
    if extra & _FORBIDDEN or extra:
        raise UsageError("model output contains a field that is not part of the findings object")
    raw_findings = value.get("findings")
    if not isinstance(raw_findings, list):
        raise UsageError("findings must be a list")
    if len(raw_findings) > MAX_FINDINGS:
        raise UsageError("model output contains too many findings")
    findings: list[dict[str, object]] = []
    for index, item in enumerate(raw_findings, start=1):
        findings.append(_finding(item, index))
    return {
        "document": "model_findings",
        "findings": findings,
        "review_unit_id": "unit-1",
        "schema_version": MODEL_FINDINGS_SCHEMA,
    }


def validate_model_findings(value: dict[str, object]) -> dict[str, object]:
    """Validate a findings file written by the harness."""

    if value.get("document") != "model_findings" or value.get("schema_version") != MODEL_FINDINGS_SCHEMA:
        raise UsageError("model findings schema is not 1.0")
    if value.get("review_unit_id") != "unit-1":
        raise UsageError("model findings must belong to unit-1")
    if set(value) - {"document", "findings", "review_unit_id", "schema_version"}:
        raise UsageError("model findings contain an unexpected field")
    raw_findings = value.get("findings")
    if not isinstance(raw_findings, list):
        raise UsageError("findings must be a list")
    findings = [_stored_finding(item) for item in raw_findings]
    identities = [str(item["finding_id"]) for item in findings]
    if len(identities) != len(set(identities)):
        raise UsageError("finding_id values must be unique")
    return {
        "document": "model_findings",
        "findings": findings,
        "review_unit_id": "unit-1",
        "schema_version": MODEL_FINDINGS_SCHEMA,
    }


def _json_text(text: str) -> str:
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped
    lines = stripped.splitlines()
    if len(lines) < 3 or not lines[-1].startswith("```"):
        raise UsageError("model output is not a JSON object")
    return "\n".join(lines[1:-1]).strip()


def _finding(item: object, index: int) -> dict[str, object]:
    if not isinstance(item, dict):
        raise UsageError("each finding must be an object")
    unexpected = set(item) - _ALLOWED
    if unexpected & _FORBIDDEN or unexpected:
        raise UsageError("a finding contains a field that is not part of the model schema")
    line = item.get("line")
    if isinstance(line, bool) or not isinstance(line, int) or line < 1:
        raise UsageError("finding line must be a positive integer")
    category = item.get("category")
    if not isinstance(category, str) or _CATEGORY.fullmatch(category) is None:
        raise UsageError("finding category must be a short snake_case label")
    return {
        "category": category,
        "description": _text(item.get("description"), "description"),
        "evidence": _text(item.get("evidence"), "evidence"),
        "finding_id": f"F-{index:03d}",
        "impact": _text(item.get("impact"), "impact"),
        "line": line,
        "path": require_source_path(item.get("path")),
        "recommendation": _text(item.get("recommendation"), "recommendation"),
        "symbol": _text(item.get("symbol"), "symbol"),
    }


def _stored_finding(item: object) -> dict[str, object]:
    if not isinstance(item, dict):
        raise UsageError("each finding must be an object")
    finding_id = item.get("finding_id")
    if not isinstance(finding_id, str) or not re.fullmatch(r"F-[0-9]{3}", finding_id):
        raise UsageError("finding_id must be assigned by the harness")
    parsed = _finding({key: value for key, value in item.items() if key != "finding_id"}, 1)
    parsed["finding_id"] = finding_id
    return parsed


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2000:
        raise UsageError(f"{label} must be a short non-empty string")
    return value.strip()
