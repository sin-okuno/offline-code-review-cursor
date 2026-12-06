"""Repair commits restore one defect file and stay off the model prompt."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from offline_review.context_builder import build_context
from offline_review.evaluation.context_evaluator import evaluate_context
from offline_review.evaluation.fixture_builder import build_fixture
from offline_review.evaluation.harbor_fixture import BASE_FILES, CASES, REPAIRS, source_after_patch
from offline_review.evaluation.review_input import build_review_input, labels_outside_source, structural_leaks
from offline_review.evaluation.schemas import validate_ground_truth
from offline_review.git_adapter import GitAdapter
from offline_review.models import UsageError
from offline_review.reporters import render_json
from tests.evaluation.test_fixture import _evaluation_payload
from tests.evaluation.test_schemas import truth

ROOT = Path(__file__).resolve().parents[2]
COMMITTED_CASES = ROOT / "fixtures" / "phase16" / "cases"
BASELINE = "1da882dfca3c24824625282bfead94b4dbdb8c1e"
HEADS = {
    "ANG-001": "345362e208ffc852e070d5deee361e7523bd3397",
    "ANG-002": "1a98ab8eadb772267e9cb929048d1d2611bf1ba8",
    "ANG-003": "c62df61973335c51d5b0266b5f09aa5f2611a21d",
    "ANG-004": "06e7fedb5a38d770da965a18ce6b54a1cc062a07",
    "ANG-005": "17057b42c2b792c7a0b537245a4fb21c9b849e09",
    "ANG-006": "6ebffb7f5c7d898134819482e2d6acc60e2444ea",
    "ANG-007": "56218f40f5b3f3ce40bb9e2db2c0586ab4f27354",
    "ANG-008": "24426a5095677570a39d8c5a66ca10884d096d07",
    "ANG-009": "edaff7ea867d7c352281e5e558f6fb366d7762ac",
    "ANG-010": "746cf77da2808bc1099248a00ea6068bc8d4eb21",
    "CLEAN-001": "a657a176d6810bc052bcdf6f2b037d2482bfb2a6",
    "CLEAN-002": "5c5a94541db679b2018f171150f9da23c33a7606",
}


class RepairSpecTests(unittest.TestCase):
    def test_repairs_pair_with_the_ten_defects_without_reusing_clean_ids(self) -> None:
        self.assertEqual([item.case_id for item in REPAIRS], [f"CLEAN-{index:03d}" for index in range(3, 13)])
        self.assertEqual([item.repairs for item in REPAIRS], [f"ANG-{index:03d}" for index in range(1, 11)])
        self.assertEqual(len({item.case_id for item in REPAIRS}), 10)
        existing = {item.case_id for item in CASES}
        self.assertTrue(existing.isdisjoint({item.case_id for item in REPAIRS}))
        self.assertEqual([item.case_id for item in CASES if item.case_kind == "clean"], ["CLEAN-001", "CLEAN-002"])
        for repair in REPAIRS:
            self.assertNotIn("ANG-", repair.message)
            self.assertNotIn("CLEAN-", repair.message)
            self.assertNotIn("buggy", repair.message.casefold())

    def test_each_repair_file_is_the_baseline_file(self) -> None:
        defects = {item.case_id: item for item in CASES if item.case_kind == "defect"}
        self.assertEqual(set(defects), {item.repairs for item in REPAIRS})
        for repair in REPAIRS:
            case = defects[repair.repairs]
            patched = source_after_patch(case)
            self.assertNotEqual(patched, BASE_FILES[case.path])
            self.assertIn(case.old, BASE_FILES[case.path])
            self.assertNotIn(case.old, patched)
            for old, _new in case.also:
                self.assertIn(old, BASE_FILES[case.path])
                self.assertNotIn(old, patched)

    def test_schema_rejects_an_id_outside_ang_and_clean(self) -> None:
        with self.assertRaises(UsageError):
            validate_ground_truth(truth(case_id="FIX-ANG-001"))

    def test_committed_case_heads_are_unchanged(self) -> None:
        manifest = json.loads((COMMITTED_CASES / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["base_revision"], BASELINE)
        self.assertEqual(manifest["cases"][: len(HEADS)], list(HEADS))
        self.assertEqual(manifest["cases"][len(HEADS) :], [item.case_id for item in REPAIRS])
        for case_id, head in HEADS.items():
            document = json.loads((COMMITTED_CASES / f"{case_id}.json").read_text(encoding="utf-8"))
            self.assertEqual(document["base_revision"], BASELINE)
            self.assertEqual(document["buggy_revision"], head)
        defects = {item.case_id: item for item in CASES}
        for repair in REPAIRS:
            document = json.loads((COMMITTED_CASES / f"{repair.case_id}.json").read_text(encoding="utf-8"))
            self.assertEqual(document["case_kind"], "clean")
            self.assertEqual(document["base_revision"], HEADS[repair.repairs])
            self.assertEqual(document["primary_locations"], [])
            self.assertEqual(document["required_context"], [])
            self.assertEqual(document["match_terms"], [])
            self.assertEqual(document["expected_finding"], "No defect is expected")
            self.assertEqual(document["title"], repair.message)
            self.assertNotIn("ANG-", json.dumps(document))
            self.assertNotIn(repair.case_id, document["title"])
            self.assertRegex(str(document["buggy_revision"]), r"^[0-9a-f]{40}$")
            self.assertNotEqual(document["buggy_revision"], document["base_revision"])
            self.assertNotIn(repair.case_id, BASE_FILES[defects[repair.repairs].path])

    def test_repair_commits_restore_the_baseline_file_and_hide_labels(self) -> None:
        defects = {item.case_id: item for item in CASES}
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            cases = Path(temp) / "cases"
            build_fixture(repo, cases)
            with GitAdapter(repo) as adapter:
                for repair in REPAIRS:
                    defect = defects[repair.repairs]
                    fresh = json.loads((cases / f"{repair.case_id}.json").read_text(encoding="utf-8"))
                    committed = json.loads(
                        (COMMITTED_CASES / f"{repair.case_id}.json").read_text(encoding="utf-8")
                    )
                    self.assertEqual(fresh, committed)
                    parent = str(fresh["base_revision"])
                    head = str(fresh["buggy_revision"])
                    self.assertEqual(parent, HEADS[repair.repairs])
                    self.assertEqual(_parent(repo, head), parent)
                    self.assertEqual(adapter.resolve_commit(_branch(repair.repairs)), parent)
                    self.assertEqual(adapter.resolve_commit(_branch(repair.case_id)), head)
                    self.assertEqual(_changed_paths(repo, parent, head), [defect.path])
                    parent_blob = adapter.read_bytes(parent, defect.path)
                    head_blob = adapter.read_bytes(head, defect.path)
                    self.assertIsNotNone(parent_blob)
                    self.assertIsNotNone(head_blob)
                    assert parent_blob is not None and head_blob is not None
                    parent_text = parent_blob.decode()
                    head_text = head_blob.decode()
                    self.assertEqual(parent_text, source_after_patch(defect))
                    self.assertEqual(head_text, BASE_FILES[defect.path])
                    self.assertIn(defect.old, head_text)
                    self.assertNotIn(defect.old, parent_text)
                    for old, new in defect.also:
                        self.assertIn(old, head_text)
                        self.assertNotIn(old, parent_text)
                        if new and new not in BASE_FILES[defect.path]:
                            self.assertNotIn(new, head_text)
                            self.assertIn(new, parent_text)
                    if defect.new and defect.new not in BASE_FILES[defect.path]:
                        self.assertNotIn(defect.new, head_text)
                        self.assertIn(defect.new, parent_text)
                    for path, baseline in BASE_FILES.items():
                        blob = adapter.read_bytes(head, path)
                        self.assertIsNotNone(blob)
                        assert blob is not None
                        self.assertEqual(blob.decode(), baseline)
                    context = build_context(
                        adapter,
                        repository="beacon-ledger",
                        base=parent,
                        head=head,
                        comparison="direct",
                    )
                    self.assertEqual(context.comparison.base_commit, parent)
                    self.assertEqual(context.comparison.head_commit, head)
                    self.assertEqual(
                        [item.new_path or item.old_path for item in context.files],
                        [defect.path],
                    )
                    report = evaluate_context(_evaluation_payload(context), fresh)
                    self.assertEqual(report["changed_line_coverage"], 1.0, repair.case_id)
                    self.assertEqual(report["changed_lines_omitted"], 0, repair.case_id)
                    self.assertEqual(report["blocking_warnings"], [], repair.case_id)
                    head_excerpt = "\n".join(
                        excerpt.content
                        for unit in context.angular_context.review_units
                        if unit.unit_id == "unit-1"
                        for excerpt in unit.excerpts
                        if excerpt.path == defect.path and excerpt.revision == "head"
                    )
                    self.assertTrue(_contains(head_excerpt, defect.old), repair.case_id)
                    if defect.new and defect.new not in BASE_FILES[defect.path]:
                        self.assertFalse(_contains(head_excerpt, defect.new), repair.case_id)
                    unit = next(item for item in context.angular_context.review_units if item.unit_id == "unit-1")
                    self.assertLessEqual(unit.line_count, 2000, repair.case_id)
                    payload = json.loads(render_json(context))
                    prepared = build_review_input(payload)
                    self.assertTrue(prepared["blocked"], repair.case_id)
                    self.assertEqual(prepared["reason"], "too_many_files")
                    self.assertEqual(prepared["prompt"], "")
                    self.assertGreater(len(prepared["source_files"]), 3)
                    excerpts = "\n".join(
                        excerpt.content
                        for unit_item in context.angular_context.review_units
                        for excerpt in unit_item.excerpts
                    )
                    self.assertEqual(structural_leaks(excerpts), ())
                    self.assertEqual(labels_outside_source(excerpts, fresh, excerpts), ())
                    for label in (repair.case_id, repair.repairs, "expected_finding", repair.message):
                        self.assertNotIn(label, excerpts)
                    changed = _changed_file_context(payload, defect.path)
                    focused = build_review_input(changed)
                    self.assertFalse(focused["blocked"], focused["reason"])
                    prompt = str(focused["prompt"])
                    self.assertEqual(structural_leaks(prompt), ())
                    self.assertEqual(labels_outside_source(prompt, fresh, head_excerpt), ())
                    self.assertTrue(_contains(prompt, defect.old), repair.case_id)
                    for label in (repair.case_id, repair.repairs, "expected_finding", repair.message):
                        self.assertNotIn(label, prompt)


def _contains(haystack: str, needle: str) -> bool:
    compact = needle.rstrip("\n")
    return needle in haystack or (compact != "" and compact in haystack)


def _changed_file_context(payload: dict[str, object], path: str) -> dict[str, object]:
    """Keep the changed path so the prompt check is about that diff, not the whole graph."""

    narrowed = json.loads(json.dumps(payload))
    angular = narrowed["angular_context"]
    units = []
    for unit in angular["review_units"]:
        if unit["unit_id"] != "unit-1":
            continue
        excerpts = [item for item in unit["excerpts"] if item["path"] == path]
        text = "".join(item["content"] for item in excerpts)
        units.append({**unit, "excerpts": excerpts, "line_count": text.count("\n")})
    angular["review_units"] = units
    return narrowed


def _parent(repo: Path, head: str) -> str:
    return _git(repo, "rev-parse", f"{head}^")


def _changed_paths(repo: Path, parent: str, head: str) -> list[str]:
    text = _git(repo, "diff", "--name-only", "--no-ext-diff", "--no-textconv", parent, head)
    return [line.replace("\\", "/") for line in text.splitlines() if line]


def _branch(case_id: str) -> str:
    return "case-" + case_id.lower().replace("-", "")


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace")[:400]
        raise AssertionError(f"git {' '.join(args)} failed: {detail}")
    return result.stdout.decode().strip()


if __name__ == "__main__":
    unittest.main()
