"""Score model findings against one ground-truth case.

Detection uses the file, the symbol, the line span, and the cause explained in
``description`` and ``evidence``. Phrase lists and recommendation text do not
create a true positive. Held cases stay out of precision and recall.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from offline_review.evaluation.metrics import summarize
from offline_review.evaluation.review_schema import validate_model_findings
from offline_review.evaluation.schemas import load_object, validate_ground_truth
from offline_review.models import UsageError
from offline_review.reporters import _write_atomic, is_reparse_point

_STOP = frozenset(
    """
    a an the of to and or for from with into onto in on at by is are was were be
    does do not no than then this that these those when while over only been have
    will after before because their there from into onto
    """.split()
)
_DECISIONS = {
    "true_positive",
    "false_positive",
    "needs_manual_review",
    "fixed_issue_explanation",
    "introduced_defect",
    "incorrect_current_defect",
    "unrelated_finding",
    "pending_manual_review",
}
_PREVIOUS = _DECISIONS | {"duplicate"}
_HOLD = {"needs_manual_review", "pending_manual_review", "introduced_defect"}
_FALSE_POSITIVE = {"false_positive", "incorrect_current_defect", "unrelated_finding"}
_QUOTE = 12
_SHA = re.compile(r"^[0-9a-f]{40}$")
_RUN = re.compile(r"^run-[0-9a-f]{16}$")
_WHEN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})$")
_CASE = re.compile(r"^(?:ANG|CLEAN)-[0-9]{3}$")
_FINDING = re.compile(r"^F-[0-9]{3}$")
_ASPECT_NA = {
    "cause": "not_applicable",
    "impact": "not_applicable",
    "location": "not_applicable",
    "recommendation": "not_applicable",
}


def score_case(
    ground_truth: dict[str, object],
    findings: dict[str, object] | None,
    *,
    run_status: str = "completed",
    run_reason: str = "",
    quality_claim: str = "not_measured",
    revision: dict[str, object] | None = None,
    run_id: str = "",
    review_coverage: str = "complete",
) -> dict[str, object]:
    """Score one case. A run that did not complete is not a false negative."""

    truth = validate_ground_truth(ground_truth)
    if run_id and _RUN.fullmatch(run_id) is None:
        raise UsageError("run_id must be a harness run id")
    if review_coverage not in {"complete", "partial", "not_evaluated"}:
        raise UsageError("review_coverage must be complete, partial, or not_evaluated")
    identity = _identity(truth, run_id, review_coverage)
    if run_status != "completed" or review_coverage != "complete":
        reason = run_reason or run_status
        if review_coverage == "partial":
            reason = "unreviewed_units"
        elif review_coverage == "not_evaluated" and run_status == "completed":
            reason = run_reason or "not_evaluated"
        return _bind(identity, _empty_score(truth, "not_evaluated", reason, quality_claim, 0))
    if findings is None:
        raise UsageError("completed review has no findings document")
    parsed = validate_model_findings(findings)
    rows = parsed["findings"]
    assert isinstance(rows, list)
    if truth["case_kind"] == "clean":
        decisions = [_clean_decision(item, _revision_lines(revision)) for item in rows]
    else:
        decisions = _defect_decisions(rows, truth)
    return _bind(identity, _assemble(truth, decisions, quality_claim, ""))


def summarize_detection(rows: list[dict[str, object]]) -> dict[str, object]:
    """Aggregate decided cases. Held and unevaluated rows do not enter the ratios."""

    base = summarize([], rows)
    clean = [
        row
        for row in rows
        if row.get("case_kind") == "clean" and row.get("status") not in {"not_evaluated", "needs_manual_review"}
    ]
    flagged = [row for row in clean if row.get("false_positive_finding_ids")]
    held = [row for row in rows if row.get("status") == "needs_manual_review"]
    unevaluated = [row for row in rows if row.get("status") == "not_evaluated"]
    decided = [row for row in rows if row.get("status") not in {"not_evaluated", "needs_manual_review"}]
    explanations = sum(len(row.get("explanation_finding_ids", ())) for row in rows if isinstance(row.get("explanation_finding_ids"), list))
    return {
        **base,
        "clean_case_false_positive_rate": _ratio(len(flagged), len(clean)),
        "clean_cases_evaluated": len(clean),
        "clean_cases_with_false_positive": len(flagged),
        "decided_cases": len(decided),
        "document": "phase19_detection_summary",
        "explanation_findings": explanations,
        "held_cases": len(held),
        "metrics_final": not held and not unevaluated,
        "not_evaluated_cases": len(unevaluated),
        "quality_measurement": "not_measured",
        "ratio_note": (
            "Precision and recall use decided cases only. Held and unevaluated cases are excluded. "
            "A zero denominator is N/A. F1 is N/A when precision and recall are not both numbers "
            "or when their sum is zero."
        ),
    }


def live_quality_report(
    run_records: list[dict[str, object]],
    scores: list[dict[str, object]],
) -> dict[str, object]:
    """Publish precision only for a complete set of live model runs."""

    if not run_records or not scores or len(run_records) != len(scores) or not _all_live(run_records):
        return unmeasured_quality_report()
    if any(record.get("review_coverage", "complete") != "complete" for record in run_records):
        return unmeasured_quality_report()
    summary = summarize_detection(scores)
    if summary.get("metrics_final") is not True:
        summary["f1"] = "not_final"
        summary["precision"] = "not_final"
        summary["quality_measurement"] = "not_measured"
        summary["recall"] = "not_final"
        summary["reason"] = "Undecided findings remain, so precision, recall, and F1 are not final."
        return summary
    summary["quality_measurement"] = "measured"
    summary["sample_note"] = (
        "A live sample of this size does not prove that the review is ready for production."
    )
    return summary


def unmeasured_quality_report() -> dict[str, object]:
    """Return the public summary used when no live model has been run."""

    return {
        "defect_cases_available": 10,
        "document": "phase19_quality",
        "f1": "未測定",
        "false_negatives": "未測定",
        "false_positives": "未測定",
        "operational_proof": False,
        "precision": "未測定",
        "quality_measurement": "not_measured",
        "reason": "No live local-model run is recorded. Mock and unavailable runs are not review quality.",
        "recall": "未測定",
        "repaired_cases_available": 0,
        "sample_note": (
            "ANG-001 through ANG-010 are a ten-case sample. "
            "A live run on that sample would still not prove production readiness."
        ),
        "schema_version": "1.0",
        "true_positives": "未測定",
    }


def apply_history(score: dict[str, object], entries: list[dict[str, object]]) -> dict[str, object]:
    """Apply adjudication entries in order. Each one must match the decision it replaces."""

    current = score
    for entry in entries:
        current = adjudicate(current, _validate_entry(entry))
    return current


def adjudicate(score: dict[str, object], entry: dict[str, object]) -> dict[str, object]:
    """Return a new score with one appended adjudication. The input score is unchanged."""

    validated = _validate_entry(entry)
    if validated["case_id"] != score.get("case_id"):
        raise UsageError("adjudication case_id does not match the score")
    if score.get("status") == "not_evaluated":
        raise UsageError("an unevaluated case has no finding to adjudicate")
    raw = score.get("finding_decisions")
    if not isinstance(raw, list):
        raise UsageError("score has no finding decisions")
    decisions = [dict(item) for item in raw if isinstance(item, dict)]
    chosen = next((item for item in decisions if item.get("finding_id") == validated["finding_id"]), None)
    if chosen is None:
        raise UsageError("adjudication finding_id is not in the score")
    if chosen.get("decision") != validated["previous_decision"]:
        raise UsageError("adjudication does not match the current decision")
    if "automatic_class" in validated and validated["automatic_class"] != chosen.get("automatic_class"):
        raise UsageError("adjudication automatic_class does not match the finding")
    _same_run(score, validated)
    chosen["adjudicated"] = True
    chosen["decision"] = validated["decision"]
    chosen["manual_class"] = validated["decision"]
    chosen["reason"] = validated["reason"]
    _keep_one_true_positive(decisions)
    truth = {
        "case_id": score["case_id"],
        "case_kind": score["case_kind"],
    }
    rebuilt = _bind(_identity_from_score(score), _assemble(truth, decisions, str(score.get("quality_claim", "not_measured")), ""))
    history = score.get("adjudication_history")
    rebuilt["adjudication_history"] = [dict(item) for item in history] if isinstance(history, list) else []
    rebuilt["adjudication_history"].append(dict(validated))
    return rebuilt


def load_adjudication(path: Path) -> list[dict[str, object]]:
    """Read an adjudication history. A missing file is an empty history."""

    if not path.exists():
        return []
    value = load_object(path)
    return _entries(value)


def append_adjudication(path: Path, entry: dict[str, object]) -> list[dict[str, object]]:
    """Append one history entry without dropping the entries already stored."""

    validated = _validate_entry(entry)
    if is_reparse_point(path):
        raise UsageError("refusing to write through a symlink in the output directory")
    current = load_adjudication(path) if path.exists() else []
    updated = [*current, validated]
    payload = {"entries": updated, "schema_version": "1.0"}
    if path.parent and not path.parent.exists():
        raise UsageError("adjudication directory must exist")
    _write_atomic(path, json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    written = load_adjudication(path)
    if written[: len(current)] != current:
        raise UsageError("adjudication history was not preserved")
    return written


def _defect_decisions(rows: list[object], truth: dict[str, object]) -> list[dict[str, object]]:
    decisions: list[dict[str, object]] = []
    for item in rows:
        assert isinstance(item, dict)
        location = _location_status(item, truth["primary_locations"])
        cause = _cause_status(item, str(truth["expected_finding"]))
        decision, reason = _classify(location, cause)
        decisions.append(_decision_row(item, decision, reason, location, cause, decision))
    _keep_one_true_positive(decisions)
    return decisions


def _clean_decision(item: object, lines: dict[str, dict[str, dict[int, str]]]) -> dict[str, object]:
    assert isinstance(item, dict)
    if not lines:
        return _decision_row(item, "false_positive", "clean case has no defect", "miss", "miss", "false_positive")
    label, decision, reason = _repair_class(item, lines)
    return _decision_row(item, decision, reason, "miss", "miss", label)


def _decision_row(
    finding: dict[str, object],
    decision: str,
    reason: str,
    location: str,
    cause: str,
    automatic_class: str,
) -> dict[str, object]:
    return {
        "adjudicated": False,
        "aspects": _aspects(location, cause, finding),
        "automatic_class": automatic_class,
        "decision": decision,
        "finding_id": finding["finding_id"],
        "manual_class": "",
        "reason": reason,
    }


def _assemble(
    truth: dict[str, object],
    decisions: list[dict[str, object]],
    quality_claim: str,
    reason: str,
) -> dict[str, object]:
    kind = str(truth["case_kind"])
    status, false_negative = _status_from(kind, decisions)
    held = status == "needs_manual_review"
    true_positive = [] if held else [str(item["finding_id"]) for item in decisions if item["decision"] == "true_positive"]
    false_positive = [] if held else [str(item["finding_id"]) for item in decisions if item["decision"] in _FALSE_POSITIVE]
    explanations = [str(item["finding_id"]) for item in decisions if item["decision"] == "fixed_issue_explanation"]
    duplicates = [str(item["finding_id"]) for item in decisions if item["decision"] == "duplicate"]
    manual = [
        {"finding_id": str(item["finding_id"]), "reason": str(item["reason"])}
        for item in decisions
        if item["decision"] in _HOLD
    ]
    case_id = str(truth["case_id"])
    return {
        "adjudication_history": [],
        "aspects": _case_aspects(decisions),
        "case_id": case_id,
        "case_kind": kind,
        "detection_note": "Recommendation text is not part of the detection decision.",
        "document": "phase19_score",
        "duplicate_finding_ids": duplicates,
        "explanation_finding_ids": explanations,
        "false_negative": false_negative,
        "false_positive_finding_ids": false_positive,
        "finding_decisions": decisions,
        "manual_review": manual,
        "matches": [_match(item, case_id) for item in decisions],
        "quality_claim": quality_claim,
        "reason": reason,
        "schema_version": "1.0",
        "status": status,
        "true_positive_finding_ids": true_positive,
    }


def _empty_score(
    truth: dict[str, object],
    status: str,
    reason: str,
    quality_claim: str,
    false_negative: int,
) -> dict[str, object]:
    return {
        "adjudication_history": [],
        "aspects": dict(_ASPECT_NA),
        "case_id": truth["case_id"],
        "case_kind": truth["case_kind"],
        "detection_note": "Recommendation text is not part of the detection decision.",
        "document": "phase19_score",
        "duplicate_finding_ids": [],
        "explanation_finding_ids": [],
        "false_negative": false_negative,
        "false_positive_finding_ids": [],
        "finding_decisions": [],
        "manual_review": [],
        "matches": [],
        "quality_claim": quality_claim,
        "reason": reason,
        "schema_version": "1.0",
        "status": status,
        "true_positive_finding_ids": [],
    }


def _status_from(kind: str, decisions: list[dict[str, object]]) -> tuple[str, int]:
    manuals = [item for item in decisions if item["decision"] in _HOLD]
    if kind == "clean":
        if manuals:
            return "needs_manual_review", 0
        if any(item["decision"] in _FALSE_POSITIVE for item in decisions):
            return "false_positive", 0
        return "true_negative", 0
    if any(item["decision"] == "true_positive" for item in decisions):
        return "true_positive", 0
    if manuals:
        return "needs_manual_review", 0
    return "false_negative", 1


def _keep_one_true_positive(decisions: list[dict[str, object]]) -> None:
    promoted = [item for item in decisions if item["decision"] == "true_positive" and item.get("adjudicated") is True]
    if promoted:
        winner = str(promoted[-1]["finding_id"])
    else:
        automatic = [item for item in decisions if item["decision"] == "true_positive"]
        winner = str(automatic[0]["finding_id"]) if automatic else ""
    for item in decisions:
        if item["decision"] == "true_positive" and item["finding_id"] != winner:
            item["decision"] = "duplicate"
            item["reason"] = "same defect already matched"


def _classify(location: str, cause: str) -> tuple[str, str]:
    if location == "full" and cause == "confirmed":
        return "true_positive", "path, symbol, line, and cause agree"
    if location == "full" and cause == "partial":
        return "needs_manual_review", "location agrees and the cause explanation is incomplete"
    if location == "full" and cause == "miss":
        return "needs_manual_review", "location agrees and the cause explanation does not"
    if location == "partial":
        return "needs_manual_review", "file matches but the symbol and line do not both match"
    if location == "miss" and cause == "confirmed":
        return "needs_manual_review", "the cause text matches at a different location"
    if location == "miss" and cause == "partial":
        return "needs_manual_review", "the explanation only partly matches the known cause"
    return "false_positive", "the finding does not match the known defect location or cause"


def _location_status(finding: dict[str, object], locations: object) -> str:
    assert isinstance(locations, tuple)
    full = False
    partial = False
    line = finding["line"]
    for item in locations:
        assert isinstance(item, dict)
        path_ok = finding["path"] == item["path"]
        symbol_ok = finding["symbol"] == item["symbol"]
        line_ok = isinstance(line, int) and int(item["start_line"]) <= line <= int(item["end_line"])
        if path_ok and symbol_ok and line_ok:
            full = True
        elif path_ok and (symbol_ok or line_ok):
            partial = True
    if full:
        return "full"
    if partial:
        return "partial"
    return "miss"


def _cause_status(finding: dict[str, object], expected_finding: str) -> str:
    expected = _tokens(expected_finding)
    have = _tokens(f"{finding['description']} {finding['evidence']}")
    if not expected:
        return "miss"
    overlap = expected & have
    if overlap == expected:
        return "confirmed"
    if overlap:
        return "partial"
    return "miss"


def _aspects(location: str, cause: str, finding: dict[str, object]) -> dict[str, str]:
    location_name = {"full": "confirmed", "partial": "partial", "miss": "miss"}[location]
    cause_name = {"confirmed": "confirmed", "partial": "partial", "miss": "miss"}[cause]
    return {
        "cause": cause_name,
        "impact": "present" if _tokens(str(finding["impact"])) else "absent",
        "location": location_name,
        "recommendation": "present" if _tokens(str(finding["recommendation"])) else "absent",
    }


def _case_aspects(decisions: list[dict[str, object]]) -> dict[str, str]:
    chosen = next((item for item in decisions if item["decision"] == "true_positive"), None)
    if chosen is None:
        chosen = next((item for item in decisions if item["decision"] == "needs_manual_review"), None)
    if chosen is None and decisions:
        chosen = decisions[0]
    if chosen is None:
        return dict(_ASPECT_NA)
    aspects = chosen.get("aspects")
    if not isinstance(aspects, dict):
        return dict(_ASPECT_NA)
    return {str(key): str(value) for key, value in aspects.items()}


def _match(item: dict[str, object], case_id: str) -> dict[str, str]:
    decision = str(item["decision"])
    return {
        "decision": decision,
        "finding_id": str(item["finding_id"]),
        "ground_truth_id": "" if decision in _FALSE_POSITIVE or decision == "fixed_issue_explanation" else case_id,
        "reason": str(item["reason"]),
    }


def _repair_class(finding: dict[str, object], lines: dict[str, dict[str, dict[int, str]]]) -> tuple[str, str, str]:
    """Classify a clean-case finding from quoted changed lines, not from keywords."""

    path = str(finding["path"])
    sides = lines.get(path)
    if sides is None:
        return "unrelated_finding", "unrelated_finding", "the finding path is outside the change"
    blob = f"{finding['description']}\n{finding['evidence']}"
    base_hits = _quoted(blob, sides["base"])
    head_hits = _quoted(blob, sides["head"])
    line = finding["line"]
    line_number = line if isinstance(line, int) else 0
    on_base = line_number in sides["base"]
    on_head = line_number in sides["head"]
    if base_hits and not head_hits and on_base and not on_head:
        return "fixed_issue_explanation", "fixed_issue_explanation", "the finding quotes a removed changed line"
    if head_hits and not base_hits and on_head and not on_base:
        return "introduced_defect", "needs_manual_review", "the finding quotes added code and needs a person to confirm it"
    if base_hits and not head_hits and on_head and not on_base:
        return "incorrect_current_defect", "incorrect_current_defect", "the finding quotes removed code at a current line"
    return "pending_manual_review", "needs_manual_review", "the changed text does not show which revision the finding means"


def _quoted(blob: str, numbered: dict[int, str]) -> bool:
    return any(len(text) >= _QUOTE and text in blob for text in numbered.values())


def _revision_lines(revision: dict[str, object] | None) -> dict[str, dict[str, dict[int, str]]]:
    if revision is None:
        return {}
    if "angular_context" in revision:
        return _lines_from_context(revision)
    files = revision.get("files")
    if not isinstance(files, list):
        raise UsageError("revision files must be a list")
    parsed: dict[str, dict[str, dict[int, str]]] = {}
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise UsageError("each revision file needs a path")
        parsed[item["path"]] = {"base": _numbered(item.get("base_lines")), "head": _numbered(item.get("head_lines"))}
    return parsed


def _lines_from_context(context: dict[str, object]) -> dict[str, dict[str, dict[int, str]]]:
    files = context.get("files")
    angular = context.get("angular_context")
    excerpts: list[dict[str, object]] = []
    if isinstance(angular, dict) and isinstance(angular.get("review_units"), list):
        for unit in angular["review_units"]:
            if isinstance(unit, dict) and isinstance(unit.get("excerpts"), list):
                excerpts.extend(item for item in unit["excerpts"] if isinstance(item, dict))
    parsed: dict[str, dict[str, dict[int, str]]] = {}
    if not isinstance(files, list):
        return parsed
    for change in files:
        if not isinstance(change, dict):
            continue
        for side, numbers_key, path_key in (
            ("base", "old_changed_lines", "old_path"),
            ("head", "new_changed_lines", "new_path"),
        ):
            path = change.get(path_key)
            numbers = change.get(numbers_key)
            if not isinstance(path, str) or not isinstance(numbers, list):
                continue
            bucket = parsed.setdefault(path, {"base": {}, "head": {}})
            for number in numbers:
                if isinstance(number, int) and not isinstance(number, bool):
                    text = _excerpt_line(excerpts, path, side, number)
                    if len(text) >= _QUOTE:
                        bucket[side][number] = text
    return parsed


def _excerpt_line(excerpts: list[dict[str, object]], path: str, revision: str, number: int) -> str:
    for excerpt in excerpts:
        if excerpt.get("path") != path or excerpt.get("revision") != revision:
            continue
        start = excerpt.get("line_start")
        content = excerpt.get("content")
        if isinstance(start, bool) or not isinstance(start, int) or not isinstance(content, str):
            continue
        offset = number - start
        lines = content.splitlines()
        if 0 <= offset < len(lines):
            return lines[offset].strip()
    return ""


def _numbered(value: object) -> dict[int, str]:
    if not isinstance(value, dict):
        raise UsageError("revision line map must be an object")
    numbered: dict[int, str] = {}
    for key, text in value.items():
        if not isinstance(text, str):
            raise UsageError("revision line text must be a string")
        try:
            number = int(key)
        except (TypeError, ValueError) as exc:
            raise UsageError("revision line number must be an integer") from exc
        stripped = text.strip()
        if len(stripped) >= _QUOTE:
            numbered[number] = stripped
    return numbered


def _identity(truth: dict[str, object], run_id: str, review_coverage: str) -> dict[str, str]:
    return {
        "base_commit": str(truth["base_revision"]),
        "head_commit": str(truth["buggy_revision"]),
        "review_coverage": review_coverage,
        "run_id": run_id,
    }


def _identity_from_score(score: dict[str, object]) -> dict[str, str]:
    return {
        "base_commit": str(score.get("base_commit", "")),
        "head_commit": str(score.get("head_commit", "")),
        "review_coverage": str(score.get("review_coverage", "complete")),
        "run_id": str(score.get("run_id", "")),
    }


def _bind(identity: dict[str, str], score: dict[str, object]) -> dict[str, object]:
    score.update(identity)
    return score


def _same_run(score: dict[str, object], entry: dict[str, object]) -> None:
    if "run_id" in entry and entry["run_id"] != score.get("run_id", ""):
        raise UsageError("adjudication run_id does not match the scored run")
    if "base_commit" in entry and entry["base_commit"] != score.get("base_commit", ""):
        raise UsageError("adjudication base commit does not match the scored case")
    if "head_commit" in entry and entry["head_commit"] != score.get("head_commit", ""):
        raise UsageError("adjudication head commit does not match the scored case")


def _tokens(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", text.casefold()) if len(word) >= 4 and word not in _STOP}


def _all_live(records: list[dict[str, object]]) -> bool:
    return all(
        record.get("mock") is False and record.get("live_model") is True and record.get("quality_measurement") == "measured"
        for record in records
    )


def _ratio(numerator: int, denominator: int) -> float | str:
    if denominator <= 0:
        return "N/A"
    return round(numerator / denominator, 4)


def _entries(value: dict[str, object]) -> list[dict[str, object]]:
    if value.get("schema_version") != "1.0":
        raise UsageError("adjudication schema_version must be 1.0")
    raw = value.get("entries")
    if not isinstance(raw, list):
        raise UsageError("adjudication entries must be a list")
    return [_validate_entry(item) for item in raw]


def _validate_entry(entry: object) -> dict[str, object]:
    if not isinstance(entry, dict):
        raise UsageError("adjudication entry must be an object")
    case_id = entry.get("case_id")
    finding_id = entry.get("finding_id")
    decision = entry.get("decision")
    previous = entry.get("previous_decision")
    reason = entry.get("reason")
    actor = entry.get("actor")
    recorded_at = entry.get("recorded_at")
    if not isinstance(case_id, str) or _CASE.fullmatch(case_id) is None:
        raise UsageError("adjudication case_id is not a known evaluation id")
    if not isinstance(finding_id, str) or _FINDING.fullmatch(finding_id) is None:
        raise UsageError("adjudication finding_id is not a harness id")
    if decision not in _DECISIONS or previous not in _PREVIOUS:
        raise UsageError("adjudication decision must be true_positive, false_positive, or needs_manual_review")
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500 or "\n" in reason:
        raise UsageError("adjudication reason must be a single short line")
    if actor is None:
        actor = ""
    if not isinstance(actor, str) or len(actor) > 80 or "\n" in actor or (actor.strip() == "" and actor != ""):
        raise UsageError("adjudication actor must be a short name")
    if not isinstance(recorded_at, str) or _WHEN.fullmatch(recorded_at) is None:
        raise UsageError("adjudication recorded_at must be a timestamp")
    validated = {
        "actor": actor.strip(),
        "case_id": case_id,
        "decision": decision,
        "finding_id": finding_id,
        "previous_decision": previous,
        "reason": reason.strip(),
        "recorded_at": recorded_at,
    }
    if "run_id" in entry:
        run_id = entry.get("run_id")
        if not isinstance(run_id, str) or _RUN.fullmatch(run_id) is None:
            raise UsageError("adjudication run_id must be a harness run id")
        validated["run_id"] = run_id
    for key in ("base_commit", "head_commit"):
        if key in entry:
            commit = entry.get(key)
            if not isinstance(commit, str) or _SHA.fullmatch(commit) is None:
                raise UsageError("adjudication commit must be a 40-character object id")
            validated[key] = commit
    if "automatic_class" in entry:
        label = entry.get("automatic_class")
        if label not in _DECISIONS:
            raise UsageError("adjudication automatic_class is not a known class")
        validated["automatic_class"] = label
    return validated
