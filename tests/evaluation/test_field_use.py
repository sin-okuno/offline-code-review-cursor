"""Field preflight and the operator notice stay explicit about what was not proven."""

from __future__ import annotations

import argparse
import json
import tempfile
import unittest
from pathlib import Path

from offline_review.evaluation.commands import run_field_preflight
from offline_review.evaluation.field_notice import build_field_notice
from offline_review.evaluation.field_preflight import build_preflight, python_is_supported, write_preflight
from offline_review.evaluation.review_runner import MockBackend, execute_run
from tests.evaluation.test_review_input import context


class _Response:
    def __init__(self, payload: bytes) -> None:
        self.status = 200
        self._payload = payload

    def read(self, _limit: int) -> bytes:
        return self._payload

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *_args: object) -> None:
        return None


class FieldUseTests(unittest.TestCase):
    def test_python_313_is_required(self) -> None:
        self.assertTrue(python_is_supported("3.13.12"))
        self.assertFalse(python_is_supported("3.14.4"))
        report = build_preflight("3.14.4", {"listening": True, "proof_of_isolation": False})
        self.assertFalse(report["python_supported"])
        self.assertFalse(report["ready_for_model"])
        self.assertIn("approved Git client", " ".join(report["duties"]))

    def test_probe_uses_the_supplied_opener_and_does_not_claim_isolation(self) -> None:
        seen: list[str] = []

        def opener(request, timeout):
            del timeout
            seen.append(request.full_url)
            return _Response(b'{"version":"0.40.17"}')

        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "preflight.json"
            report = write_preflight(output, opener=opener, version="3.13.12")
        self.assertEqual(seen, ["http://127.0.0.1:11434/api/version"])
        self.assertTrue(report["ready_for_model"])
        self.assertFalse(report["listener"]["proof_of_isolation"])

    def test_notice_states_the_limits_for_an_empty_completion(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "run"
            record = execute_run(context(), output, MockBackend('{"findings":[]}'))
            notice = build_field_notice(record, context())
            self.assertTrue(notice["empty_findings_are_not_proof"])
            self.assertTrue(notice["findings_are_unverified_leads"])
            self.assertFalse(notice["quality_applies_to_this_repository"])
            text = (output / "field-notice.md").read_text(encoding="utf-8")
            self.assertIn("欠陥が無いことにはなりません", text)
            self.assertIn("submodule", text)
            saved = json.loads((output / "field-notice.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["measured_prompt_id"], "phase19-review-2")

    def test_preflight_exit_codes_do_not_open_a_socket(self) -> None:
        def down(_request, timeout):
            del timeout
            raise TimeoutError("down")

        with tempfile.TemporaryDirectory() as temp:
            output = str(Path(temp) / "preflight.json")
            waiting = argparse.Namespace(output=output, require_listener=True)
            self.assertEqual(run_field_preflight(waiting, opener=down, version="3.13.12"), 2)
            optional = argparse.Namespace(output=output, require_listener=False)
            self.assertEqual(run_field_preflight(optional, opener=down, version="3.13.12"), 0)
            self.assertEqual(run_field_preflight(optional, opener=down, version="3.14.4"), 2)
