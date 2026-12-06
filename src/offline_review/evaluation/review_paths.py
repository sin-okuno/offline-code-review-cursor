"""Choose at most three review paths from an existing depth-2 context.

The depth-2 context is not rewritten. This selection uses Git changed paths and
confirmed Angular or NgRx edges already present in that context. It does not
read ground truth, case ids, or expected findings.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from offline_review.models import UsageError
from offline_review.typescript_index import is_html_path, is_typescript_path

_IDENT = re.compile(r"(?<![A-Za-z0-9_$])[A-Za-z_$][\w$]*")
_DIRECT = {
    "service_reference": 100,
    "component_template": 96,
    "template_binding": 96,
    "ngrx_selector_reference": 94,
    "ngrx_action_reference": 88,
    "ts_import": 36,
    "component_selector": 30,
    "ngmodule_declaration": 12,
}


def select_review_input(
    context: dict[str, object],
    *,
    max_paths: int = 3,
    max_lines: int = 2000,
) -> dict[str, object]:
    """Return a copy whose review units keep the strongest related paths."""

    if max_paths < 1 or max_lines < 1:
        raise UsageError("review path limits must be positive")
    selected = copy.deepcopy(context)
    angular = selected.get("angular_context")
    if not isinstance(angular, dict):
        raise UsageError("review context has no angular_context")
    excerpts = _unit_excerpts(angular.get("review_units"))
    changed = _changed_paths(selected.get("files"))
    edges = _edges(angular.get("edges"))
    ranked = _rank_paths(changed, edges, excerpts, angular.get("changed_symbols"), selected.get("files"))
    groups = _groups(changed, ranked, max_paths)
    kept = [path for group in groups for path in group]
    placed = set(kept)
    omitted = [
        {"path": path, "reason": "path_budget", "score": score}
        for path, score in ranked
        if path not in placed and (score > 0 or path in changed)
    ]
    listed = placed | {str(item["path"]) for item in omitted}
    for path in sorted({str(item["path"]) for item in excerpts}):
        if path not in listed:
            omitted.append({"path": path, "reason": "no_confirmed_relation", "score": 0})
    units: list[dict[str, object]] = []
    for group in groups:
        packed, line_omissions = _pack(excerpts, group, max_lines)
        omitted.extend(line_omissions)
        units.extend(packed)
    if not units:
        units.append(_unit(1, [], 0))
    for number, unit in enumerate(units, start=1):
        unit["unit_id"] = f"unit-{number}"
    angular["review_units"] = units
    present = {
        str(item["path"])
        for unit in units
        for item in unit["excerpts"]
        if isinstance(item, dict) and isinstance(item.get("path"), str)
    }
    angular["changed_line_files"] = _cover_changed_lines(angular.get("changed_line_files"), present)
    angular["path_selection"] = {
        "max_lines": max_lines,
        "max_paths": max_paths,
        "omitted_paths": omitted,
        "schema_version": "1.0",
        "selected_paths": kept,
        "units": [
            {
                "line_count": unit["line_count"],
                "paths": sorted({str(item["path"]) for item in unit["excerpts"] if isinstance(item, dict)}),
                "unit_id": unit["unit_id"],
            }
            for unit in units
        ],
    }
    return selected


def _groups(changed: list[str], ranked: list[tuple[str, int]], max_paths: int) -> list[list[str]]:
    """Fill each unit with changed files first, then split a change that exceeds the cap."""

    companions = [path for path, score in ranked if path not in changed and score > 0]
    if not changed:
        return [companions[:max_paths]] if companions else [[]]
    groups: list[list[str]] = []
    pending = list(changed)
    first = True
    while pending:
        chunk = pending[:max_paths]
        pending = pending[len(chunk) :]
        if first:
            chunk.extend(companions[: max_paths - len(chunk)])
            first = False
        groups.append(chunk)
    return groups


def _rank_paths(
    changed: list[str],
    edges: list[dict[str, Any]],
    excerpts: list[dict[str, Any]],
    symbols: object,
    files: object,
) -> list[tuple[str, int]]:
    focus = _focus_text(changed, excerpts, symbols)
    names = set(_IDENT.findall(focus))
    changed_names = _changed_identifiers(files, excerpts)
    scores: dict[str, int] = {path: 1000 for path in changed}
    selector_modules = {
        edge["to_path"]
        for edge in edges
        if edge["kind"] == "ngrx_selector_reference" and edge["confidence"] == "confirmed" and edge["to_path"]
    }
    for edge in edges:
        if edge["confidence"] != "confirmed":
            continue
        source = edge["from_path"]
        target = edge["to_path"]
        symbol = edge["to_symbol"]
        kind = edge["kind"]
        if source in changed and target and target not in changed:
            scores[target] = max(scores.get(target, 0), _direct_score(edge, names))
        elif target in changed and source and source not in changed:
            base = _DIRECT.get(kind, 20)
            if kind == "ts_import" and source in selector_modules:
                base = 93
            scores[source] = max(scores.get(source, 0), base)
        elif (
            kind == "ngrx_action_reference"
            and symbol
            and symbol in names
            and source
            and source not in changed
        ):
            scores[source] = max(scores.get(source, 0), _listener_score(edge, focus))
    _prefer_reduced_action(scores, changed, edges, names, changed_names, selector_modules)
    ordered = sorted(scores, key=lambda path: (-scores[path], path not in changed, path))
    return [(path, scores[path]) for path in ordered]


def _prefer_reduced_action(
    scores: dict[str, int],
    changed: list[str],
    edges: list[dict[str, Any]],
    names: set[str],
    changed_names: set[str],
    selector_modules: set[str],
) -> None:
    """When a changed line names an action a reducer handles, keep that reducer and its selector.

    This stays below the changed file. It passes the service only when the changed
    span itself uses that service, so a different effect in the same file can still
    keep the service it calls.
    """

    service_symbols = {
        edge["to_symbol"]
        for edge in edges
        if edge["confidence"] == "confirmed"
        and edge["kind"] == "service_reference"
        and edge["from_path"] in changed
        and edge["to_symbol"]
    }
    if not service_symbols & names:
        return
    reducers = {
        edge["from_path"]
        for edge in edges
        if edge["confidence"] == "confirmed"
        and edge["kind"] == "ngrx_action_reference"
        and str(edge["evidence"]).lstrip().startswith("on(")
        and edge["to_symbol"] in changed_names
        and edge["from_path"]
        and edge["from_path"] not in changed
    }
    if not reducers:
        return
    for path in reducers:
        scores[path] = max(scores.get(path, 0), 110)
    for edge in edges:
        if (
            edge["confidence"] == "confirmed"
            and edge["kind"] == "ts_import"
            and edge["to_path"] in reducers
            and edge["from_path"] in selector_modules
        ):
            scores[edge["from_path"]] = max(scores.get(edge["from_path"], 0), 105)


def _changed_identifiers(files: object, excerpts: list[dict[str, Any]]) -> set[str]:
    names: set[str] = set()
    if not isinstance(files, list):
        return names
    for change in files:
        if not isinstance(change, dict):
            continue
        for revision, key, path_key in (
            ("base", "old_changed_lines", "old_path"),
            ("head", "new_changed_lines", "new_path"),
        ):
            path = change.get(path_key)
            numbers = change.get(key)
            if not isinstance(path, str) or not isinstance(numbers, list):
                continue
            for excerpt in excerpts:
                if str(excerpt["path"]) != path or str(excerpt["revision"]) != revision:
                    continue
                start = excerpt.get("line_start")
                if isinstance(start, bool) or not isinstance(start, int) or start <= 0:
                    continue
                lines = str(excerpt["content"]).splitlines()
                for number in numbers:
                    if isinstance(number, bool) or not isinstance(number, int):
                        continue
                    offset = number - start
                    if 0 <= offset < len(lines):
                        names.update(_IDENT.findall(lines[offset]))
    return names


def _listener_score(edge: dict[str, Any], focus: str) -> int:
    """Prefer the effect that listens to an action the changed text dispatches."""

    score = 88 + _role_bonus(str(edge["evidence"]))
    symbol = edge["to_symbol"]
    if (
        str(edge["evidence"]).lstrip().startswith("ofType(")
        and symbol
        and re.search(rf"dispatch\(\s*{re.escape(str(symbol))}(?![A-Za-z0-9_$])", focus)
    ):
        score += 3
    return score


def _direct_score(edge: dict[str, Any], names: set[str]) -> int:
    kind = str(edge["kind"])
    symbol = edge["to_symbol"]
    base = _DIRECT.get(kind, 20)
    if kind == "service_reference":
        return base
    if kind in {"component_template", "template_binding"}:
        return base
    if kind in {"ngrx_action_reference", "ngrx_selector_reference"}:
        return base + _role_bonus(str(edge["evidence"])) if not symbol or symbol in names else 0
    if kind == "ts_import":
        return base
    return base


def _role_bonus(evidence: str) -> int:
    text = evidence.lstrip()
    if text.startswith("on("):
        return 6
    if text.startswith("ofType("):
        return 4
    if text.startswith("select("):
        return 2
    return 0


def _focus_text(changed: list[str], excerpts: list[dict[str, Any]], symbols: object) -> str:
    spans = _spans(symbols)
    parts: list[str] = []
    for excerpt in excerpts:
        path = str(excerpt["path"])
        if path not in changed:
            continue
        revision = str(excerpt["revision"])
        ranges = spans.get((revision, path))
        if not ranges:
            parts.append(str(excerpt["content"]))
            continue
        parts.append(_slice(excerpt, ranges))
    return "\n".join(parts)


def _spans(symbols: object) -> dict[tuple[str, str], list[tuple[int, int]]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    if isinstance(symbols, list):
        for item in symbols:
            if not isinstance(item, dict):
                continue
            path = item.get("path")
            revision = item.get("revision")
            if isinstance(path, str) and isinstance(revision, str):
                grouped.setdefault((revision, path), []).append(item)
    spans: dict[tuple[str, str], list[tuple[int, int]]] = {}
    for key, items in grouped.items():
        narrow = [item for item in items if "." in str(item.get("qualname", ""))]
        chosen = narrow or items
        ranges: list[tuple[int, int]] = []
        for item in chosen:
            start = item.get("line_start")
            end = item.get("line_end")
            if isinstance(start, int) and isinstance(end, int) and not isinstance(start, bool) and start > 0 and end >= start:
                ranges.append((start, end))
        if ranges:
            spans[key] = ranges
    return spans


def _slice(excerpt: dict[str, Any], ranges: list[tuple[int, int]]) -> str:
    content = str(excerpt["content"])
    start = excerpt["line_start"]
    if not isinstance(start, int) or isinstance(start, bool) or start <= 0:
        return content
    lines = content.splitlines()
    kept: list[str] = []
    for span_start, span_end in ranges:
        offset = span_start - start
        end_offset = span_end - start
        if end_offset < 0 or offset >= len(lines):
            continue
        kept.extend(lines[max(0, offset) : min(len(lines), end_offset + 1)])
    return "\n".join(kept)


def _pack(
    excerpts: list[dict[str, Any]], kept: list[str], max_lines: int
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    chosen = [item for item in excerpts if item["path"] in kept]
    units: list[dict[str, object]] = []
    bucket: list[dict[str, Any]] = []
    count = 0
    omitted: list[dict[str, object]] = []
    number = 1
    for excerpt in chosen:
        size = _line_count(str(excerpt["content"]))
        if bucket and count + size > max_lines:
            units.append(_unit(number, bucket, count))
            number += 1
            bucket = []
            count = 0
        if size > max_lines and not bucket:
            omitted.append({"path": excerpt["path"], "reason": "line_budget", "score": 0})
            continue
        bucket.append(excerpt)
        count += size
    if bucket or not units:
        units.append(_unit(number, bucket, count))
    return units, omitted


def _unit(number: int, excerpts: list[dict[str, Any]], count: int) -> dict[str, object]:
    return {"excerpts": excerpts, "line_count": count, "unit_id": f"unit-{number}"}


def _cover_changed_lines(value: object, selected: set[str]) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    rows: list[dict[str, object]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        path = row.get("path")
        if path not in selected:
            total = row.get("changed_lines_total")
            count = total if isinstance(total, int) and not isinstance(total, bool) else 0
            row["changed_lines_included"] = 0
            row["changed_lines_omitted"] = count
        rows.append(row)
    return rows


def _changed_paths(value: object) -> list[str]:
    paths: list[str] = []
    if isinstance(value, list):
        for item in value:
            if not isinstance(item, dict):
                continue
            for key in ("new_path", "old_path"):
                path = item.get(key)
                if isinstance(path, str) and (is_typescript_path(path) or is_html_path(path)) and path not in paths:
                    paths.append(path)
    return sorted(paths)


def _edges(value: object) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if isinstance(value, list):
        for item in value:
            if not isinstance(item, dict):
                continue
            rows.append(
                {
                    "confidence": item.get("confidence") if isinstance(item.get("confidence"), str) else "",
                    "evidence": item.get("evidence") if isinstance(item.get("evidence"), str) else "",
                    "from_path": item.get("from_path") if isinstance(item.get("from_path"), str) else "",
                    "kind": item.get("kind") if isinstance(item.get("kind"), str) else "",
                    "to_path": item.get("to_path") if isinstance(item.get("to_path"), str) else "",
                    "to_symbol": item.get("to_symbol") if isinstance(item.get("to_symbol"), str) else "",
                }
            )
    return rows


def _unit_excerpts(value: object) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not isinstance(value, list):
        return rows
    for unit in value:
        if not isinstance(unit, dict) or not isinstance(unit.get("excerpts"), list):
            continue
        for excerpt in unit["excerpts"]:
            if isinstance(excerpt, dict) and isinstance(excerpt.get("path"), str):
                rows.append(excerpt)
    return rows


def _line_count(content: str) -> int:
    if content == "":
        return 0
    extra = 0 if content.endswith("\n") else 1
    return content.count("\n") + extra
