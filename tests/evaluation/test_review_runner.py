"""Mock and unavailable review runs never become a quality measurement."""

from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from offline_review.cli import build_parser, main
from offline_review.evaluation import review_input, review_runner, review_schema, review_scorer
from offline_review.evaluation.review_coverage import coverage
from offline_review.evaluation.review_runner import MockBackend, UnavailableBackend, execute_run
from offline_review.evaluation.review_schema import parse_model_output
from offline_review.models import UsageError
from tests.evaluation.test_review_input import EFFECTS, context

VALID = """\
{"findings":[{"path":"src/app/beacon/beacon.effects.ts","symbol":"loadBeaconsEffect","line":3,"category":"logic_error","description":"API failure path does not emit a failure action.","evidence":"The failure action is absent.","impact":"Callers keep waiting.","recommendation":"Emit the failure action."}]}
"""


class ReviewRunnerTests(unittest.TestCase):
    def test_modules_do_not_reference_network_clients(self) -> None:
        for module in (review_input, review_runner, review_schema, review_scorer):
            source = Path(module.__file__).read_text(encoding="utf-8")
            for banned in ("urllib", "socket", "requests", "subprocess", "http.client"):
                self.assertNotIn(banned, source, module.__name__)
        ollama = Path(review_runner.__file__).with_name("ollama_backend.py").read_text(encoding="utf-8")
        self.assertIn("127.0.0.1", ollama)
        for banned in ("import requests", "import httpx", "subprocess"):
            self.assertNotIn(banned, ollama)

    def test_mock_completion_is_not_a_live_measurement(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "ANG-001"
            backend = MockBackend(VALID)
            record = execute_run(context(), output, backend, case_id="ANG-001", now="2026-11-23T00:00:00+00:00")
            prompt = (output / "review-input.md").read_text(encoding="utf-8")
            self.assertNotIn("ANG-001", prompt)
            self.assertIn("ANG-001", (output / "run-record.json").read_text(encoding="utf-8"))
            self.assertEqual(backend.calls, 1)
            self.assertEqual(record["status"], "completed")
            self.assertTrue(record["mock"])
            self.assertFalse(record["live_model"])
            self.assertEqual(record["quality_measurement"], "not_measured")
            self.assertEqual(record["review_coverage"], "complete")
            self.assertEqual(record["review_unit_count"], 1)
            self.assertEqual(record["reviewed_unit_count"], 1)
            self.assertEqual(record["temperature"], 0.0)
            self.assertFalse(record["seed_supported"])
            self.assertEqual(record["determinism"], "not_established")
            self.assertEqual(record["finding_count"], 1)
            findings = json.loads((output / "findings.json").read_text(encoding="utf-8"))
            self.assertNotIn("case_id", findings)
            self.assertEqual(findings["findings"][0]["finding_id"], "F-001")
            self.assertTrue((output / "raw-response.txt").is_file())

    def test_parse_failure_timeout_and_unavailable_are_not_empty_successes(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            invalid = execute_run(context(), root / "bad", MockBackend("this is not json"))
            self.assertEqual(invalid["status"], "not_evaluated")
            self.assertEqual(invalid["reason"], "parse_error")
            self.assertFalse((root / "bad" / "findings.json").exists())
            timed_out = MockBackend("{}", fail="timeout")
            timeout = execute_run(context(), root / "timeout", timed_out)
            self.assertEqual(timeout["reason"], "timeout")
            self.assertEqual(timed_out.calls, 1)
            self.assertFalse((root / "timeout" / "findings.json").exists())
            unavailable = execute_run(context(), root / "none", UnavailableBackend())
            self.assertEqual(unavailable["reason"], "model_unavailable")
            self.assertFalse(unavailable["mock"])
            self.assertEqual(unavailable["quality_measurement"], "not_measured")
            self.assertFalse((root / "none" / "findings.json").exists())

    def test_empty_findings_are_a_completed_answer(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            record = execute_run(context(), Path(temp) / "empty", MockBackend('{"findings":[]}'))
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["finding_count"], 0)
        self.assertEqual(record["reason"], "")
        self.assertTrue(record["parsed"])

    def test_over_limit_input_does_not_call_the_backend(self) -> None:
        excerpts = [
            {
                "content": "export const marker = 1;\n",
                "line_end": 1,
                "line_start": 1,
                "path": f"src/app/file{index}.ts",
                "revision": "head",
            }
            for index in range(4)
        ]
        backend = MockBackend(VALID)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "blocked"
            record = execute_run(context(excerpts), output, backend)
            self.assertEqual(backend.calls, 0)
            self.assertEqual(record["reason"], "too_many_files")
            self.assertFalse((output / "review-input.md").exists())
            self.assertTrue((output / "input-block.json").is_file())

    def test_backend_error_is_unevaluated(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            record = execute_run(context(), Path(temp) / "err", MockBackend("", fail="error"))
        self.assertEqual(record["status"], "not_evaluated")
        self.assertEqual(record["reason"], "backend_error")

    def test_model_json_rejects_labels_and_accepts_an_empty_list(self) -> None:
        parsed = parse_model_output("```json\n" + VALID + "\n```")
        self.assertEqual(parsed["findings"][0]["symbol"], "loadBeaconsEffect")
        empty = parse_model_output('{"findings":[]}')
        self.assertEqual(empty["findings"], [])
        with self.assertRaises(UsageError):
            parse_model_output('{"findings":[],"case_id":"ANG-001"}')
        with self.assertRaises(UsageError):
            parse_model_output("The findings are below\n" + VALID)
        with self.assertRaises(UsageError):
            parse_model_output(
                VALID.replace('"line":3', '"line":0')
            )

    def test_unreviewed_and_failed_units_are_not_a_complete_review(self) -> None:
        first = {"reason": "", "status": "completed", "unit_id": "unit-1"}
        second = {"reason": "", "status": "completed", "unit_id": "unit-2"}
        self.assertEqual(coverage([first])["review_coverage"], "complete")
        self.assertEqual(coverage([first, {**second, "status": "not_run", "reason": "not_run"}])["review_coverage"], "partial")
        self.assertEqual(coverage([first, {**second, "status": "not_evaluated", "reason": "timeout"}])["review_coverage"], "partial")
        self.assertEqual(coverage([{**first, "status": "not_evaluated", "reason": "timeout"}, {**second, "status": "not_run", "reason": "not_run"}])["review_coverage"], "not_evaluated")
        self.assertEqual(coverage([first, second])["review_coverage"], "complete")
        with self.assertRaises(UsageError):
            coverage([{"reason": "", "status": "running", "unit_id": "unit-1"}])
        with tempfile.TemporaryDirectory() as temp:
            units = [
                {"excerpts": [{"content": "export const loadBeaconsEffect = createEffect(() => of());\n", "line_end": 1, "line_start": 1, "path": EFFECTS, "revision": "head"}], "line_count": 1, "unit_id": "unit-1"},
                {"excerpts": [{"content": "export const other = 1;\n", "line_end": 1, "line_start": 1, "path": "src/app/beacon/beacon.reducer.ts", "revision": "head"}], "line_count": 1, "unit_id": "unit-2"},
            ]
            backend = MockBackend('{"findings":[]}')
            output = Path(temp) / "two"
            record = execute_run(context(units=units), output, backend, now="2026-11-23T00:00:00+00:00")
            self.assertEqual(backend.calls, 2)
            self.assertEqual(record["review_coverage"], "complete")
            self.assertEqual(record["reviewed_unit_count"], 2)
            self.assertEqual(record["review_unit_count"], 2)
            self.assertEqual(record["review_units"][1]["status"], "completed")
            self.assertEqual(record["quality_measurement"], "not_measured")
            self.assertTrue((output / "units" / "unit-2" / "findings.json").is_file())
            root_prompt = (output / "review-input.md").read_text(encoding="utf-8")
            self.assertNotIn("export const other", root_prompt)
            notice = (output / "field-notice.md").read_text(encoding="utf-8")
            self.assertIn("指摘が空でも", notice)
            self.assertIn("fetch", notice)
            self.assertIn("127.0.0.1", notice)

    def test_a_later_over_limit_unit_leaves_the_run_partial(self) -> None:
        first = {
            "excerpts": [
                {
                    "content": "export const loadBeaconsEffect = createEffect(() => of());\n",
                    "line_end": 1,
                    "line_start": 1,
                    "path": EFFECTS,
                    "revision": "head",
                }
            ],
            "line_count": 1,
            "unit_id": "unit-1",
        }
        overflow = [
            {
                "content": f"export const item{index} = {index};\n",
                "line_end": 1,
                "line_start": 1,
                "path": f"src/app/file{index}.ts",
                "revision": "head",
            }
            for index in range(4)
        ]
        units = [first, {"excerpts": overflow, "line_count": 4, "unit_id": "unit-2"}]
        with tempfile.TemporaryDirectory() as temp:
            backend = MockBackend('{"findings":[]}')
            output = Path(temp) / "partial"
            record = execute_run(context(units=units), output, backend)
            self.assertEqual(backend.calls, 1)
            self.assertEqual(record["status"], "not_evaluated")
            self.assertEqual(record["review_coverage"], "partial")
            self.assertEqual(record["reason"], "unreviewed_units")
            self.assertTrue((output / "units" / "unit-2" / "input-block.json").is_file())

    def test_cli_mock_run_has_no_ground_truth_argument(self) -> None:
        parser = build_parser()
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            parser.parse_args(["run-review", "--context", "context.json", "--output", "out", "--ground-truth", "truth.json"])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            context_path = root / "review-context.json"
            response_path = root / "response.txt"
            output = root / "run"
            context_path.write_text(json.dumps(context()), encoding="utf-8")
            response_path.write_text('{"findings":[]}', encoding="utf-8")
            code = main(
                [
                    "run-review",
                    "--context",
                    str(context_path),
                    "--output",
                    str(output),
                    "--backend",
                    "mock",
                    "--mock-response",
                    str(response_path),
                    "--case-id",
                    "ANG-001",
                ]
            )
            self.assertEqual(code, 0)
            self.assertNotIn("ANG-001", (output / "review-input.md").read_text(encoding="utf-8"))
            self.assertIn(EFFECTS, (output / "review-input.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
