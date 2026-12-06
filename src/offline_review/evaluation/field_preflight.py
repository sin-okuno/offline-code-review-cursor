"""Checks that can be made before a field review. They do not prove network isolation."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any
from collections.abc import Callable

from offline_review.evaluation.ollama_backend import probe_loopback
from offline_review.reporters import _write_atomic, is_reparse_point
from offline_review.models import UsageError

_Opener = Callable[..., Any]


def python_is_supported(version: str) -> bool:
    """Accept only Python 3.13. Ubuntu 3.14 is outside this project."""

    parts = version.split(".")
    return len(parts) >= 2 and parts[0] == "3" and parts[1] == "13"


def build_preflight(version: str, probe: dict[str, object]) -> dict[str, object]:
    """Record the runtime checks and the duties this process cannot perform."""

    supported = python_is_supported(version)
    listening = probe.get("listening") is True
    return {
        "document": "field_preflight",
        "duties": [
            "Stop the ollama process after the review.",
            "Enforce network isolation in the OS. OLLAMA_NO_CLOUD is not proof.",
            "Fetch commits with the approved Git client before analyze. This tool does not fetch.",
            "Keep the review output on the local machine.",
            "Read field-notice.md before treating findings as a review decision.",
        ],
        "listener": probe,
        "python_supported": supported,
        "python_version": version,
        "ready_for_model": supported and listening,
        "schema_version": "1.0",
    }


def write_preflight(output: Path, *, opener: _Opener | None = None, version: str | None = None) -> dict[str, object]:
    """Write the preflight JSON. A missing listener is recorded and is not a crash."""

    if is_reparse_point(output.parent):
        raise UsageError("preflight output must not be written through a symlink")
    report = build_preflight(version if version is not None else sys.version.split()[0], probe_loopback(opener))
    output.parent.mkdir(parents=True, exist_ok=True)
    _write_atomic(output, json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report
