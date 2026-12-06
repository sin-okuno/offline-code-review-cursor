"""Detection requires location and cause. Mock totals are not quality."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from offline_review.cli import main
from offline_review.evaluation.finding_matcher import match_findings
from offline_review.evaluation.review_schema import parse_model_output
from offline_review.evaluation.review_scorer import (
    adjudicate,
    append_adjudication,
    apply_history,
    live_quality_report,
    score_case,
    summarize_detection,
    unmeasured_quality_report,
)
from offline_review.models import UsageError
from tests.evaluation.test_schemas import truth

ROOT = Path(__file__).resolve().parents[2]
EFFECTS = "src/app/beacon/beacon.effects.ts"
CAUSE = "API failure path does not emit a failure action"


def model_finding(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "category": "logic_error",
        "description": CAUSE,
        "evidence": "The failure action is absent.",
        "impact": "Callers keep waiting.",
        "line": 3,
        "path": EFFECTS,
        "recommendation": "Emit the failure action.",
        "symbol": "loadBeaconsEffect",
    }
    value.update(overrides)
    return value


def model_document(*rows: dict[str, object]) -> dict[str, object]:
    return parse_model_output(json.dumps({"findings": list(rows)}))


def legacy_finding() -> dict[str, object]:
    return {
        "case_id": "ANG-001",
        "findings": [
            {
                "description": "api failure",
                "evidence": "failure action",
                "finding_id": "F-001",
                "line": 3,
                "path": EFFECTS,
                "severity": "high",
                "suggestion": "emit it",
                "title": "failure action",
            }
        ],
        "review_unit_id": "unit-1",
        "schema_version": "1.0",
    }


class ReviewScorerTests(unittest.TestCase):
    def test_keyword_match_is_not_a_true_positive(self) -> None:
        self.assertEqual(match_findings(legacy_finding(), truth())["status"], "true_positive")
        keywords = score_case(
            truth(),
            model_document(
                model_finding(description="failure action api failure", evidence="noted", recommendation="none here")
            ),
        )
        self.assertEqual(keywords["status"], "needs_manual_review")
        self.assertEqual(keywords["true_positive_finding_ids"], [])
        self.assertEqual(keywords["false_negative"], 0)
        self.assertEqual(keywords["matches"][0]["ground_truth_id"], "ANG-001")

    def test_location_and_cause_are_one_true_positive(self) -> None:
        score = score_case(truth(), model_document(model_finding(), model_finding()))
        self.assertEqual(score["status"], "true_positive")
        self.assertEqual(score["true_positive_finding_ids"], ["F-001"])
        self.assertEqual(score["duplicate_finding_ids"], ["F-002"])
        self.assertEqual(score["false_positive_finding_ids"], [])
        self.assertEqual(score["false_negative"], 0)
        self.assertEqual(score["matches"][0]["reason"], "path, symbol, line, and cause agree")
        self.assertEqual(score["aspects"]["location"], "confirmed")
        self.assertEqual(score["aspects"]["cause"], "confirmed")
        self.assertEqual(score["aspects"]["impact"], "present")
        self.assertEqual(score["quality_claim"], "not_measured")

    def test_wrong_location_and_wrong_explanation_are_not_automatic_hits(self) -> None:
        wrong_place = score_case(
            truth(),
            model_document(model_finding(path="src/app/beacon/beacon.service.ts", symbol="loadBeacons", line=4)),
        )
        self.assertEqual(wrong_place["status"], "needs_manual_review")
        self.assertEqual(wrong_place["matches"][0]["reason"], "the cause text matches at a different location")
        wrong_cause = score_case(
            truth(),
            model_document(
                model_finding(
                    description="Renamed the heading.",
                    evidence="The title text changed.",
                    recommendation=CAUSE,
                )
            ),
        )
        self.assertEqual(wrong_cause["status"], "needs_manual_review")
        self.assertEqual(wrong_cause["aspects"]["cause"], "miss")
        self.assertEqual(wrong_cause["aspects"]["recommendation"], "present")
        self.assertNotEqual(wrong_cause["status"], "true_positive")

    def test_unrelated_finding_is_a_false_positive_and_a_miss(self) -> None:
        score = score_case(
            truth(),
            model_document(
                model_finding(
                    path="src/app/beacon/beacon.models.ts",
                    symbol="READY_LABEL",
                    line=1,
                    description="Renamed the heading.",
                    evidence="The title text changed.",
                    recommendation="Keep the name.",
                    impact="None.",
                )
            ),
        )
        self.assertEqual(score["status"], "false_negative")
        self.assertEqual(score["false_negative"], 1)
        self.assertEqual(score["false_positive_finding_ids"], ["F-001"])
        self.assertEqual(score["matches"][0]["ground_truth_id"], "")

    def test_empty_answer_is_a_miss_and_an_unevaluated_run_is_not(self) -> None:
        empty = score_case(truth(), model_document())
        self.assertEqual(empty["status"], "false_negative")
        withheld = score_case(truth(), model_document(model_finding()), run_status="not_evaluated", run_reason="timeout")
        self.assertEqual(withheld["status"], "not_evaluated")
        self.assertEqual(withheld["false_negative"], 0)
        self.assertEqual(withheld["reason"], "timeout")
        self.assertEqual(withheld["true_positive_finding_ids"], [])

    def test_clean_cases_count_false_warnings_and_the_case_rate(self) -> None:
        noisy = score_case(
            truth(case_id="CLEAN-001", case_kind="clean", match_terms=[], primary_locations=[], required_context=[]),
            model_document(model_finding(), model_finding(line=4)),
        )
        quiet = score_case(
            truth(case_id="CLEAN-002", case_kind="clean", match_terms=[], primary_locations=[], required_context=[]),
            model_document(),
        )
        self.assertEqual(noisy["status"], "false_positive")
        self.assertEqual(noisy["false_positive_finding_ids"], ["F-001", "F-002"])
        self.assertEqual(quiet["status"], "true_negative")
        summary = summarize_detection([noisy, quiet])
        self.assertEqual(summary["false_positives"], 2)
        self.assertEqual(summary["false_positives_per_clean_case"], 1.0)
        self.assertEqual(summary["clean_cases_with_false_positive"], 1)
        self.assertEqual(summary["clean_case_false_positive_rate"], 0.5)
        self.assertEqual(summary["quality_measurement"], "not_measured")

    def test_held_cases_stay_out_of_precision_and_recall(self) -> None:
        decided = score_case(truth(), model_document(model_finding()))
        held = {
            "case_id": "ANG-002",
            "case_kind": "defect",
            "false_negative": 1,
            "false_positive_finding_ids": ["F-009"],
            "status": "needs_manual_review",
        }
        unevaluated = {
            "case_id": "ANG-003",
            "case_kind": "defect",
            "false_negative": 1,
            "false_positive_finding_ids": ["F-010"],
            "status": "not_evaluated",
        }
        summary = summarize_detection([decided, held, unevaluated])
        self.assertEqual(summary["precision"], 1.0)
        self.assertEqual(summary["recall"], 1.0)
        self.assertEqual(summary["f1"], 1.0)
        self.assertEqual(summary["held_cases"], 1)
        self.assertEqual(summary["not_evaluated_cases"], 1)
        self.assertEqual(summary["decided_cases"], 1)
        self.assertFalse(summary["operational_proof"])

    def test_zero_precision_and_recall_leave_f1_undefined(self) -> None:
        missed = score_case(
            truth(),
            model_document(
                model_finding(
                    path="src/app/beacon/beacon.models.ts",
                    symbol="READY_LABEL",
                    line=1,
                    description="Renamed the heading.",
                    evidence="The title text changed.",
                )
            ),
        )
        summary = summarize_detection([missed])
        self.assertEqual(summary["precision"], 0.0)
        self.assertEqual(summary["recall"], 0.0)
        self.assertEqual(summary["f1"], "N/A")
        self.assertEqual(summarize_detection([])["precision"], "N/A")
        self.assertEqual(summarize_detection([])["clean_case_false_positive_rate"], "N/A")

    def test_adjudication_appends_history_and_can_change_the_decision(self) -> None:
        original = score_case(
            truth(),
            model_document(model_finding(description="Renamed the heading.", evidence="The title text changed.")),
        )
        self.assertEqual(original["status"], "needs_manual_review")
        entry = {
            "actor": "reviewer",
            "case_id": "ANG-001",
            "decision": "false_positive",
            "finding_id": "F-001",
            "previous_decision": "needs_manual_review",
            "reason": "The note is a rename, not the missing failure action.",
            "recorded_at": "2026-11-23T00:00:00Z",
        }
        updated = adjudicate(original, entry)
        self.assertEqual(original["status"], "needs_manual_review")
        self.assertEqual(updated["status"], "false_negative")
        self.assertEqual(updated["false_positive_finding_ids"], ["F-001"])
        self.assertEqual(len(updated["adjudication_history"]), 1)
        promoted = adjudicate(
            original,
            {**entry, "decision": "true_positive", "reason": "The location is the defect and the prose is close enough."},
        )
        self.assertEqual(promoted["status"], "true_positive")
        self.assertEqual(promoted["false_negative"], 0)
        with self.assertRaises(UsageError):
            adjudicate(original, {**entry, "previous_decision": "false_positive"})
        self.assertEqual(original["adjudication_history"], [])
        with tempfile.TemporaryDirectory() as temp:
            history = Path(temp) / "history.json"
            append_adjudication(history, entry)
            second = {
                **entry,
                "previous_decision": "false_positive",
                "decision": "needs_manual_review",
                "recorded_at": "2026-11-23T00:01:00+00:00",
                "reason": "Look at the effect again.",
            }
            stored = append_adjudication(history, second)
            self.assertEqual([item["recorded_at"] for item in stored], ["2026-11-23T00:00:00Z", "2026-11-23T00:01:00+00:00"])
            folded = apply_history(original, stored)
            self.assertEqual(len(folded["adjudication_history"]), 2)
            self.assertEqual(folded["status"], "needs_manual_review")

    def test_mock_scores_are_published_as_unmeasured(self) -> None:
        score = score_case(truth(), model_document(model_finding()))
        mock_record = {"live_model": False, "mock": True, "quality_measurement": "not_measured"}
        published = live_quality_report([mock_record], [score])
        self.assertEqual(published, unmeasured_quality_report())
        self.assertEqual(published["precision"], "未測定")
        self.assertEqual(published["repaired_cases_available"], 0)
        self.assertTrue(all(not isinstance(value, float) for value in published.values()))
        live_record = {"live_model": True, "mock": False, "quality_measurement": "measured"}
        measured = live_quality_report([live_record], [score])
        self.assertEqual(measured["quality_measurement"], "measured")
        self.assertEqual(measured["precision"], 1.0)
        mixed = live_quality_report([live_record, mock_record], [score, score])
        self.assertEqual(mixed["precision"], "未測定")

    def test_real_case_file_can_score_a_saved_finding_without_claiming_quality(self) -> None:
        case = json.loads((ROOT / "fixtures" / "phase16" / "cases" / "ANG-001.json").read_text(encoding="utf-8"))
        finding = model_finding(
            line=case["primary_locations"][0]["start_line"],
            symbol=case["primary_locations"][0]["symbol"],
            path=case["primary_locations"][0]["path"],
            description=case["expected_finding"],
        )
        score = score_case(case, model_document(finding))
        self.assertEqual(score["status"], "true_positive")
        self.assertEqual(score["quality_claim"], "not_measured")
        keywords = model_finding(
            line=case["primary_locations"][0]["start_line"],
            description="api failure and failure action",
            evidence="match phrases only",
        )
        self.assertNotEqual(score_case(case, model_document(keywords))["status"], "true_positive")

    def test_cli_summary_of_a_mock_score_stays_unmeasured(self) -> None:
        score = score_case(truth(), model_document(model_finding()))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            score_path = root / "score.json"
            record_path = root / "run-record.json"
            output = root / "summary.json"
            score_path.write_text(json.dumps(score), encoding="utf-8")
            record_path.write_text(
                json.dumps({"live_model": False, "mock": True, "quality_measurement": "not_measured", "status": "completed"}),
                encoding="utf-8",
            )
            code = main(
                [
                    "summarize-reviews",
                    "--score",
                    str(score_path),
                    "--run-record",
                    str(record_path),
                    "--output",
                    str(output),
                ]
            )
            self.assertEqual(code, 0)
            published = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(published["precision"], "未測定")
            self.assertEqual(published["recall"], "未測定")
            self.assertEqual(published["f1"], "未測定")

    def test_repair_explanation_is_not_a_false_positive(self) -> None:
        score = score_case(clean_truth(), model_document(model_finding(line=26, evidence=REMOVED, description="The removed failure path is restored.")), revision=revision())
        self.assertEqual(score["finding_decisions"][0]["automatic_class"], "fixed_issue_explanation")
        self.assertEqual(score["status"], "true_negative")
        self.assertEqual(score["false_positive_finding_ids"], [])
        self.assertEqual(score["explanation_finding_ids"], ["F-001"])
        self.assertEqual(score["true_positive_finding_ids"], [])

    def test_current_line_quoting_removed_code_is_not_a_true_negative(self) -> None:
        score = score_case(
            clean_truth(),
            model_document(model_finding(line=40, evidence=REMOVED, description="The current line still drops the failure action.")),
            revision=revision(),
        )
        self.assertEqual(score["finding_decisions"][0]["automatic_class"], "incorrect_current_defect")
        self.assertEqual(score["status"], "false_positive")
        self.assertEqual(score["false_positive_finding_ids"], ["F-001"])

    def test_added_code_is_held_instead_of_becoming_a_true_positive(self) -> None:
        score = score_case(
            clean_truth(),
            model_document(model_finding(line=40, evidence=ADDED, description="The new success mapping drops the saved beacon.")),
            revision=revision(),
        )
        self.assertEqual(score["finding_decisions"][0]["automatic_class"], "introduced_defect")
        self.assertEqual(score["status"], "needs_manual_review")
        self.assertEqual(score["true_positive_finding_ids"], [])
        self.assertEqual(score["false_positive_finding_ids"], [])

    def test_paraphrase_without_a_changed_line_stays_undecided(self) -> None:
        score = score_case(
            clean_truth(),
            model_document(model_finding(line=26, evidence="The failure action is missing.", description="API failure path does not emit a failure action.")),
            revision=revision(),
        )
        self.assertEqual(score["finding_decisions"][0]["automatic_class"], "pending_manual_review")
        self.assertEqual(score["status"], "needs_manual_review")
        self.assertNotIn("F-001", score["false_positive_finding_ids"])

    def test_manual_judgment_replays_only_for_the_same_run_and_commits(self) -> None:
        original = score_case(
            clean_truth(),
            model_document(model_finding(line=26, evidence=REMOVED, description="The removed failure path is restored.")),
            revision=revision(),
            run_id="run-0123456789abcdef",
        )
        entry = {
            "actor": "reviewer",
            "automatic_class": "fixed_issue_explanation",
            "base_commit": "a" * 40,
            "case_id": "CLEAN-003",
            "decision": "unrelated_finding",
            "finding_id": "F-001",
            "head_commit": "b" * 40,
            "previous_decision": "fixed_issue_explanation",
            "reason": "The quote is about a different change.",
            "recorded_at": "2026-11-23T00:00:00Z",
            "run_id": "run-0123456789abcdef",
        }
        updated = adjudicate(original, entry)
        self.assertEqual(updated["status"], "false_positive")
        self.assertEqual(updated["finding_decisions"][0]["manual_class"], "unrelated_finding")
        self.assertEqual(updated["finding_decisions"][0]["automatic_class"], "fixed_issue_explanation")
        with tempfile.TemporaryDirectory() as temp:
            history = Path(temp) / "history.json"
            append_adjudication(history, entry)
            replayed = apply_history(original, load_history(history))
        self.assertEqual(replayed["status"], updated["status"])
        self.assertEqual(replayed["false_positive_finding_ids"], updated["false_positive_finding_ids"])
        self.assertEqual(replayed["adjudication_history"], updated["adjudication_history"])
        with self.assertRaises(UsageError):
            adjudicate(original, {**entry, "run_id": "run-fedcba9876543210"})
        with self.assertRaises(UsageError):
            adjudicate(original, {**entry, "head_commit": "c" * 40})
        with self.assertRaises(UsageError):
            adjudicate(original, {**entry, "automatic_class": "introduced_defect"})

    def test_partial_review_and_pending_findings_are_not_final_quality(self) -> None:
        held = score_case(
            clean_truth(),
            model_document(model_finding(line=40, evidence=ADDED, description="The new success mapping drops the saved beacon.")),
            revision=revision(),
        )
        partial = score_case(truth(), model_document(model_finding()), review_coverage="partial")
        self.assertEqual(partial["status"], "not_evaluated")
        self.assertEqual(partial["reason"], "unreviewed_units")
        self.assertEqual(partial["false_negative"], 0)
        live = {"live_model": True, "mock": False, "quality_measurement": "measured", "review_coverage": "complete"}
        unfinished = live_quality_report([live], [held])
        self.assertEqual(unfinished["precision"], "not_final")
        self.assertEqual(unfinished["recall"], "not_final")
        self.assertEqual(unfinished["f1"], "not_final")
        self.assertEqual(unfinished["quality_measurement"], "not_measured")
        incomplete = live_quality_report([{**live, "review_coverage": "partial"}], [score_case(truth(), model_document(model_finding()))])
        self.assertEqual(incomplete["precision"], "未測定")
        mock = live_quality_report([{"live_model": False, "mock": True, "quality_measurement": "not_measured"}], [held])
        self.assertEqual(mock["precision"], "未測定")


def clean_truth() -> dict[str, object]:
    return truth(
        case_id="CLEAN-003",
        case_kind="clean",
        expected_finding="No defect is expected",
        match_terms=[],
        primary_locations=[],
        required_context=[],
    )


def revision() -> dict[str, object]:
    return {
        "files": [
            {
                "path": EFFECTS,
                "base_lines": {"26": REMOVED},
                "head_lines": {"40": ADDED},
            }
        ]
    }


REMOVED = "catchError((error) => of(loadBeaconsFailure({ message: error.message })))"
ADDED = "map((items) => loadBeaconsSuccess({ beacons: items }))"


def load_history(path: Path) -> list[dict[str, object]]:
    from offline_review.evaluation.review_scorer import load_adjudication

    return load_adjudication(path)


if __name__ == "__main__":
    unittest.main()
