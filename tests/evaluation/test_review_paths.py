"""Three-path review selection keeps changed files and records what it drops."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from offline_review.cli import main
from offline_review.context_builder import build_context
from offline_review.evaluation.context_evaluator import evaluate_context
from offline_review.evaluation.review_input import build_review_input
from offline_review.evaluation.review_paths import select_review_input
from offline_review.git_adapter import GitAdapter
from offline_review.reporters import render_json

ROOT = Path(__file__).resolve().parents[2]
REPO = ROOT / "fixtures" / "phase16" / "angular-ngrx"
CASES = ROOT / "fixtures" / "phase16" / "cases"
SELECTOR = ROOT / "src" / "offline_review" / "evaluation" / "review_paths.py"


def _excerpt(path: str, content: str) -> dict[str, object]:
    return {
        "commit": "b" * 40,
        "confidence": "confirmed",
        "content": content,
        "line_end": 1,
        "line_start": 1,
        "path": path,
        "reason": "dependency",
        "revision": "head",
    }


def _context() -> dict[str, object]:
    excerpts = [
        _excerpt("src/changed.ts", "export class Changed { name = selectBeacon; }\n"),
        _excerpt("src/a.ts", "export class A {}\n"),
        _excerpt("src/b.ts", "export class B {}\n"),
        _excerpt("src/c.ts", "export class C {}\n"),
        _excerpt("src/d.ts", "export class D {}\n"),
        _excerpt("src/e.ts", "export class EService {}\n"),
    ]
    return {
        "comparison": {"base_commit": "a" * 40, "head_commit": "b" * 40},
        "files": [{"new_path": "src/changed.ts", "old_path": "src/changed.ts"}],
        "warnings": [],
        "angular_context": {
            "changed_line_files": [
                {
                    "changed_lines_included": 1,
                    "changed_lines_omitted": 0,
                    "changed_lines_total": 1,
                    "path": "src/changed.ts",
                    "revision": "head",
                }
            ],
            "changed_symbols": [
                {
                    "kind": "class",
                    "line_end": 1,
                    "line_start": 1,
                    "path": "src/changed.ts",
                    "qualname": "Changed",
                    "revision": "head",
                }
            ],
            "coverage": {"line_budget": 2000, "lines_omitted": 0, "lines_selected": 5},
            "edges": [
                {
                    "confidence": "confirmed",
                    "evidence": "import { A }",
                    "from_path": "src/changed.ts",
                    "kind": "ts_import",
                    "to_path": "src/a.ts",
                    "to_symbol": "A",
                },
                {
                    "confidence": "confirmed",
                    "evidence": "select(selectBeacon)",
                    "from_path": "src/changed.ts",
                    "kind": "ngrx_selector_reference",
                    "to_path": "src/b.ts",
                    "to_symbol": "selectBeacon",
                },
                {
                    "confidence": "candidate",
                    "evidence": "maybe",
                    "from_path": "src/changed.ts",
                    "kind": "service_reference",
                    "to_path": "src/c.ts",
                    "to_symbol": "CService",
                },
                {
                    "confidence": "confirmed",
                    "evidence": "import { EService }",
                    "from_path": "src/changed.ts",
                    "kind": "service_reference",
                    "to_path": "src/e.ts",
                    "to_symbol": "EService",
                },
            ],
            "review_units": [{"excerpts": excerpts, "line_count": 5, "unit_id": "unit-1"}],
            "warnings": [],
        },
    }


class ReviewPathTests(unittest.TestCase):
    def test_selector_source_does_not_name_cases_or_expected_findings(self) -> None:
        source = SELECTOR.read_text(encoding="utf-8")
        for banned in ("ANG-", "CLEAN-", "expected_finding", "ground_truth", "match_terms"):
            self.assertNotIn(banned, source)

    def test_changed_file_outranks_unrelated_and_candidate_edges(self) -> None:
        original = _context()
        snapshot = json.dumps(original, sort_keys=True)
        selected = select_review_input(original, max_paths=3, max_lines=2000)
        self.assertEqual(json.dumps(original, sort_keys=True), snapshot)
        angular = selected["angular_context"]
        assert isinstance(angular, dict)
        selection = angular["path_selection"]
        assert isinstance(selection, dict)
        self.assertEqual(selection["selected_paths"][0], "src/changed.ts")
        self.assertLessEqual(len(selection["selected_paths"]), 3)
        self.assertNotIn("src/c.ts", selection["selected_paths"])
        reasons = {item["path"]: item["reason"] for item in selection["omitted_paths"]}
        self.assertEqual(reasons["src/d.ts"], "no_confirmed_relation")
        self.assertIn("src/a.ts", reasons)
        self.assertEqual(reasons["src/a.ts"], "path_budget")
        unit = angular["review_units"][0]
        assert isinstance(unit, dict)
        paths = {item["path"] for item in unit["excerpts"]}
        self.assertLessEqual(len(paths), 3)
        self.assertIn("src/changed.ts", paths)

    def test_extra_changed_files_move_to_the_next_unit(self) -> None:
        payload = _context()
        angular = payload["angular_context"]
        assert isinstance(angular, dict)
        files = []
        rows = []
        for name in ("src/one.ts", "src/two.ts", "src/three.ts", "src/four.ts"):
            files.append({"new_path": name, "old_path": name})
            rows.append(
                {
                    "changed_lines_included": 1,
                    "changed_lines_omitted": 0,
                    "changed_lines_total": 1,
                    "path": name,
                    "revision": "head",
                }
            )
        payload["files"] = files
        angular["changed_line_files"] = rows
        angular["edges"] = []
        unit = angular["review_units"][0]
        assert isinstance(unit, dict)
        unit["excerpts"] = [_excerpt(item["new_path"], "export const value = 1;\n") for item in files]
        selected = select_review_input(payload, max_paths=3, max_lines=2000)
        chosen = selected["angular_context"]["path_selection"]
        self.assertEqual(len(chosen["units"]), 2)
        self.assertEqual(len(chosen["units"][0]["paths"]), 3)
        self.assertEqual(chosen["units"][1]["paths"], ["src/two.ts"])
        self.assertTrue(
            all(row["changed_lines_included"] == 1 for row in selected["angular_context"]["changed_line_files"])
        )

    def test_prepare_review_selects_only_when_max_paths_is_set(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            context_path = root / "review-context.json"
            context_path.write_text(json.dumps(_context()), encoding="utf-8")
            blocked = root / "blocked"
            ready = root / "ready"
            self.assertEqual(main(["prepare-review", "--context", str(context_path), "--output", str(blocked)]), 0)
            self.assertEqual(json.loads((blocked / "input-block.json").read_text(encoding="utf-8"))["reason"], "too_many_files")
            self.assertFalse((blocked / "path-selection.json").exists())
            self.assertEqual(
                main(
                    [
                        "prepare-review",
                        "--context",
                        str(context_path),
                        "--output",
                        str(ready),
                        "--max-paths",
                        "3",
                    ]
                ),
                0,
            )
            prompt = (ready / "review-input.md").read_text(encoding="utf-8")
            self.assertIn("src/changed.ts", prompt)
            self.assertNotIn("src/d.ts", prompt)
            record = json.loads((ready / "path-selection.json").read_text(encoding="utf-8"))
            self.assertLessEqual(len(record["units"][0]["paths"]), 3)
            self.assertEqual(record["max_lines"], 2000)

    def test_fixture_cases_keep_changed_lines_inside_three_paths(self) -> None:
        manifest = json.loads((CASES / "manifest.json").read_text(encoding="utf-8"))
        case_ids = manifest["cases"]
        self.assertEqual(len(case_ids), 22)
        gaps: list[str] = []
        with GitAdapter(REPO) as adapter:
            for case_id in case_ids:
                document = json.loads((CASES / f"{case_id}.json").read_text(encoding="utf-8"))
                context = build_context(
                    adapter,
                    repository="beacon-ledger",
                    base=str(document["base_revision"]),
                    head=str(document["buggy_revision"]),
                    comparison="direct",
                )
                payload = json.loads(render_json(context))
                before = json.dumps(payload, sort_keys=True)
                depth_paths = {
                    item["path"]
                    for unit in payload["angular_context"]["review_units"]
                    if unit["unit_id"] == "unit-1"
                    for item in unit["excerpts"]
                }
                self.assertGreater(len(depth_paths), 3, case_id)
                selected = select_review_input(payload, max_paths=3, max_lines=2000)
                self.assertEqual(json.dumps(payload, sort_keys=True), before, case_id)
                angular = selected["angular_context"]
                self.assertNotIn("path_selection", json.loads(before)["angular_context"])
                for unit in angular["review_units"]:
                    paths = {item["path"] for item in unit["excerpts"]}
                    self.assertLessEqual(len(paths), 3, case_id)
                    self.assertLessEqual(unit["line_count"], 2000, case_id)
                report = evaluate_context(selected, document)
                self.assertTrue(report["revision_match"], case_id)
                self.assertEqual(report["blocking_warnings"], [], case_id)
                self.assertEqual(report["changed_line_coverage"], 1.0, case_id)
                self.assertEqual(report["changed_lines_omitted"], 0, case_id)
                prepared = build_review_input(selected)
                self.assertFalse(prepared["blocked"], (case_id, prepared["reason"]))
                self.assertLessEqual(len(prepared["source_files"]), 3, case_id)
                self.assertLessEqual(prepared["line_count"], 2000, case_id)
                self.assertEqual(prepared["base_commit"], document["base_revision"])
                self.assertEqual(prepared["head_commit"], document["buggy_revision"])
                if document["case_kind"] == "defect":
                    coverage = report["required_context_coverage"]
                    if coverage != 1.0 or not report["case_context_sufficient"]:
                        gaps.append(
                            f"{case_id} coverage={coverage} sufficient={report['case_context_sufficient']} "
                            f"missing={report['missing_required']} paths={prepared['source_files']}"
                        )
                else:
                    self.assertEqual(report["required_context_coverage"], "N/A", case_id)
                    self.assertTrue(report["case_context_sufficient"], case_id)
        self.assertEqual(gaps, [], "\n".join(gaps))


if __name__ == "__main__":
    unittest.main()
