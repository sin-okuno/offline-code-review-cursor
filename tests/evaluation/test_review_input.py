"""Review prompts stay inside unit-1 and exclude ground truth."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from offline_review.evaluation.review_input import (
    MAX_FILE_BYTES,
    MAX_INPUT_FILES,
    MAX_UNIT_LINES,
    PROMPT_ID,
    REVIEW_INSTRUCTIONS,
    build_review_input,
    labels_outside_source,
    structural_leaks,
)
from offline_review.models import UsageError
from tests.evaluation.test_schemas import truth

ROOT = Path(__file__).resolve().parents[2]
EFFECTS = "src/app/beacon/beacon.effects.ts"


def context(
    excerpts: list[dict[str, object]] | None = None,
    *,
    line_count: int = 3,
    units: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    if units is None:
        units = [
            {
                "excerpts": excerpts
                if excerpts is not None
                else [
                    {
                        "content": "export const loadBeaconsEffect = createEffect(() => of());\n",
                        "line_end": 3,
                        "line_start": 1,
                        "path": EFFECTS,
                        "revision": "head",
                    }
                ],
                "line_count": line_count,
                "unit_id": "unit-1",
            }
        ]
    return {
        "angular_context": {"review_units": units},
        "comparison": {
            "base_commit": "a" * 40,
            "head_commit": "b" * 40,
            "requested_base": "case-ang001",
            "requested_head": "case-ang001",
        },
        "repository": "C:/secret/ANG-001",
    }


class ReviewInputTests(unittest.TestCase):
    def test_limits_match_the_local_model_budget(self) -> None:
        self.assertEqual(MAX_INPUT_FILES, 3)
        self.assertEqual(MAX_FILE_BYTES, 20 * 1024 * 1024)
        self.assertEqual(MAX_UNIT_LINES, 2000)

    def test_prompt_uses_commit_ids_and_omits_ground_truth(self) -> None:
        prepared = build_review_input(context())
        self.assertFalse(prepared["blocked"])
        prompt = str(prepared["prompt"])
        self.assertIn("a" * 40, prompt)
        self.assertIn("export const loadBeaconsEffect", prompt)
        self.assertNotIn("case-ang001", prompt)
        self.assertNotIn("ANG-001", prompt)
        self.assertNotIn("secret", prompt)
        self.assertEqual(structural_leaks(prompt), ())
        leaked = labels_outside_source(prompt, truth(), "export const loadBeaconsEffect = createEffect(() => of());\n")
        self.assertEqual(leaked, ())
        for banned in ("ANG-", "CLEAN-", "expected_finding", "match_terms", "ground_truth", "loadBeaconsFailure"):
            self.assertNotIn(banned, REVIEW_INSTRUCTIONS)
        self.assertEqual(PROMPT_ID, "phase19-review-2")
        self.assertIn("check the changed lines in the excerpts again", REVIEW_INSTRUCTIONS)
        self.assertNotIn("Set line to a changed line", REVIEW_INSTRUCTIONS)
        self.assertNotIn("Base revision or Head revision", REVIEW_INSTRUCTIONS)
        self.assertIn("Revision: head", str(prepared["prompt"]))
        self.assertNotIn("If you find no defect, return an empty findings list.", REVIEW_INSTRUCTIONS)

    def test_real_case_labels_are_not_added_to_the_prompt(self) -> None:
        case = json.loads((ROOT / "fixtures" / "phase16" / "cases" / "ANG-001.json").read_text(encoding="utf-8"))
        prepared = build_review_input(context())
        source = "export const loadBeaconsEffect = createEffect(() => of());\n"
        self.assertEqual(labels_outside_source(str(prepared["prompt"]), case, source), ())

    def test_later_units_are_not_included(self) -> None:
        units = context()["angular_context"]["review_units"]
        assert isinstance(units, list)
        units.append(
            {
                "excerpts": [
                    {
                        "content": "UNIQUE_LATER_UNIT\n",
                        "line_end": 1,
                        "line_start": 1,
                        "path": "src/app/beacon/beacon.service.ts",
                        "revision": "head",
                    }
                ],
                "line_count": 1,
                "unit_id": "unit-2",
            }
        )
        prepared = build_review_input(context(units=units))
        self.assertNotIn("UNIQUE_LATER_UNIT", prepared["prompt"])
        self.assertEqual(prepared["source_files"], [EFFECTS])

    def test_too_many_files_blocks_without_a_prompt(self) -> None:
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
        prepared = build_review_input(context(excerpts))
        self.assertTrue(prepared["blocked"])
        self.assertEqual(prepared["reason"], "too_many_files")
        self.assertEqual(prepared["prompt"], "")

    def test_long_unit_and_large_file_are_blocked(self) -> None:
        long_unit = build_review_input(context(line_count=2001))
        self.assertEqual(long_unit["reason"], "unit_too_long")
        large = build_review_input(context(), max_file_bytes=8)
        self.assertEqual(large["reason"], "file_too_large")
        counted = build_review_input(context(), max_unit_lines=2)
        self.assertEqual(counted["reason"], "unit_too_long")

    def test_missing_or_empty_unit_is_blocked(self) -> None:
        missing = build_review_input(context(units=[]))
        self.assertEqual(missing["reason"], "missing_review_unit")
        empty = build_review_input(context(excerpts=[]))
        self.assertEqual(empty["reason"], "empty_review_unit")

    def test_parent_path_is_rejected(self) -> None:
        excerpts = [
            {
                "content": "export const marker = 1;\n",
                "line_end": 1,
                "line_start": 1,
                "path": "../secret.ts",
                "revision": "head",
            }
        ]
        with self.assertRaises(UsageError):
            build_review_input(context(excerpts))

    def test_label_in_an_excerpt_blocks_the_prompt(self) -> None:
        excerpts = [
            {
                "content": "export const marker = 'ANG-001';\n",
                "line_end": 1,
                "line_start": 1,
                "path": EFFECTS,
                "revision": "head",
            }
        ]
        prepared = build_review_input(context(excerpts))
        self.assertEqual(prepared["reason"], "label_leak")
        self.assertEqual(prepared["prompt"], "")


if __name__ == "__main__":
    unittest.main()
