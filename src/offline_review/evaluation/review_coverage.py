"""Record which review units were actually reviewed.

``run-review`` still sends unit-1 only. Later units stay ``not_run`` until a
separate run reviews them. A case is ``complete`` only when every unit completed.
"""

from __future__ import annotations

from offline_review.models import UsageError

_STATUSES = {"completed", "not_evaluated", "not_run"}


def unit_ids(context: dict[str, object]) -> list[str]:
    """Return review unit ids in context order. A context without units is unit-1."""

    angular = context.get("angular_context")
    found: list[str] = []
    if isinstance(angular, dict) and isinstance(angular.get("review_units"), list):
        for unit in angular["review_units"]:
            if not isinstance(unit, dict):
                continue
            unit_id = unit.get("unit_id")
            if isinstance(unit_id, str) and unit_id and unit_id not in found:
                found.append(unit_id)
    return found or ["unit-1"]


def unit_states(unit_ids_in_order: list[str], reviewed_id: str, reviewed_status: str, reason: str) -> list[dict[str, str]]:
    """Mark the reviewed unit and leave every other unit unreviewed."""

    if reviewed_status not in {"completed", "not_evaluated"}:
        raise UsageError("a reviewed unit must be completed or not_evaluated")
    rows: list[dict[str, str]] = []
    for unit_id in unit_ids_in_order:
        if unit_id == reviewed_id:
            rows.append({"reason": "" if reviewed_status == "completed" else reason, "status": reviewed_status, "unit_id": unit_id})
        else:
            rows.append({"reason": "not_run", "status": "not_run", "unit_id": unit_id})
    return coverage(rows)["units"]


def coverage(units: object) -> dict[str, object]:
    """Summarize unit states. Unknown or duplicate states are rejected."""

    if not isinstance(units, list) or not units:
        raise UsageError("review units must be a non-empty list")
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in units:
        if not isinstance(item, dict):
            raise UsageError("each review unit must be an object")
        unit_id = item.get("unit_id")
        status = item.get("status")
        reason = item.get("reason", "")
        if not isinstance(unit_id, str) or not unit_id or unit_id in seen:
            raise UsageError("review unit id must be unique")
        if status not in _STATUSES:
            raise UsageError("review unit status must be completed, not_evaluated, or not_run")
        if not isinstance(reason, str):
            raise UsageError("review unit reason must be text")
        seen.add(unit_id)
        rows.append({"reason": reason, "status": str(status), "unit_id": unit_id})
    completed = sum(1 for item in rows if item["status"] == "completed")
    if completed == len(rows):
        state = "complete"
    elif completed == 0:
        state = "not_evaluated"
    else:
        state = "partial"
    return {
        "completed_units": completed,
        "review_coverage": state,
        "unit_count": len(rows),
        "units": rows,
    }
