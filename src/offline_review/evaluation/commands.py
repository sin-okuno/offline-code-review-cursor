"""CLI handlers for context and finding evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from offline_review.evaluation.context_evaluator import evaluate_context
from offline_review.evaluation.finding_matcher import match_findings
from offline_review.evaluation.metrics import summarize
from offline_review.evaluation.report import write_evaluation
from offline_review.evaluation.schemas import load_object
from offline_review.models import UsageError
from offline_review.reporters import _write_atomic, is_reparse_point


def add_evaluation_parsers(subcommands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    context = subcommands.add_parser(
        "evaluate-context",
        help="Measure changed-line and required-context coverage for one ground-truth case",
    )
    context.add_argument("--context", required=True, help="review-context.json produced by analyze")
    context.add_argument("--ground-truth", required=True, help="Phase 16 ground-truth JSON")
    context.add_argument("--output", required=True, help="JSON report path. Markdown is written beside it")
    context.add_argument(
        "--max-input-files",
        type=_positive_int,
        default=3,
        help="Maximum files treated as one local AI input. Default: 3",
    )
    findings = subcommands.add_parser(
        "evaluate-findings",
        help="Compare a saved AI findings file with one ground-truth case",
    )
    findings.add_argument("--findings", required=True, help="Saved findings JSON. This command does not call a model")
    findings.add_argument("--ground-truth", required=True, help="Phase 16 ground-truth JSON")
    findings.add_argument("--output", required=True, help="JSON report path. Markdown is written beside it")
    findings.add_argument(
        "--context-evaluation",
        default=None,
        help="Optional evaluate-context JSON used to separate extractor misses from AI misses",
    )
    prepare = subcommands.add_parser(
        "prepare-review",
        help="Write a unit-1 review prompt. This command does not call a model",
    )
    prepare.add_argument("--context", required=True, help="review-context.json produced by analyze")
    prepare.add_argument("--output", required=True, help="Directory for review-input.md")
    prepare.add_argument(
        "--max-paths",
        type=_positive_int,
        default=None,
        help="Keep the changed files and the strongest confirmed related paths. Default: send unit-1 unchanged",
    )
    run = subcommands.add_parser(
        "run-review",
        help="Run one local review backend. The default backend does not call a model",
    )
    run.add_argument("--context", required=True, help="review-context.json produced by analyze")
    run.add_argument("--output", required=True, help="Directory for the prompt, raw response, and run record")
    run.add_argument("--backend", choices=("unavailable", "mock", "ollama"), default="unavailable")
    run.add_argument("--mock-response", default=None, help="Response file used only when --backend mock")
    run.add_argument("--model", default=None, help="Local model id used only when --backend ollama")
    run.add_argument("--timeout", type=_positive_timeout, default=None, help="Seconds for one Ollama request. Required with --backend ollama")
    run.add_argument("--seed", type=_non_negative_int, default=None, help="Optional Ollama seed. Omit it when the runtime should not receive one")
    run.add_argument("--context-length", type=_positive_int, default=None, help="Optional Ollama num_ctx. Omit it to leave the server default")
    run.add_argument("--max-output-tokens", type=_positive_int, default=None, help="Optional Ollama num_predict. Omit it to leave the server default")
    run.add_argument(
        "--max-paths",
        type=_positive_int,
        default=None,
        help="Keep the changed files and the strongest confirmed related paths before building the prompt",
    )
    run.add_argument("--case-id", default="", help="Evaluation id stored in the run record, not in the prompt")
    score = subcommands.add_parser(
        "score-review",
        help="Score saved model findings. This command does not call a model",
    )
    score.add_argument("--ground-truth", required=True, help="Phase 16 ground-truth JSON")
    score.add_argument("--context", default=None, help="Optional review-context.json used to separate base and head text")
    score.add_argument("--output", required=True, help="JSON report path. Markdown is written beside it")
    score.add_argument("--findings", default=None, help="model findings JSON written by run-review")
    score.add_argument("--run-record", default=None, help="run-record.json. Unevaluated runs are not false negatives")
    score.add_argument("--adjudication", default=None, help="Optional adjudication history JSON")
    summary = subcommands.add_parser(
        "summarize-reviews",
        help="Write the public quality summary. Mock runs stay unmeasured",
    )
    summary.add_argument("--score", action="append", dest="scores", required=True, help="One score-review JSON. Repeat for each case")
    summary.add_argument("--run-record", action="append", dest="run_records", default=None, help="Matching run-record.json. Repeat for each case")
    summary.add_argument("--output", required=True, help="JSON summary path. Markdown is written beside it")
    record = subcommands.add_parser(
        "record-adjudication",
        help="Append one human adjudication entry without dropping earlier entries",
    )
    record.add_argument("--history", required=True, help="Adjudication history JSON")
    record.add_argument("--case-id", required=True)
    record.add_argument("--finding-id", required=True)
    record.add_argument("--decision", required=True, choices=_MANUAL_DECISIONS)
    record.add_argument(
        "--previous-decision",
        required=True,
        choices=(*_MANUAL_DECISIONS, "duplicate"),
    )
    record.add_argument("--reason", required=True)
    record.add_argument("--actor", default="", help="Optional reviewer name")
    record.add_argument("--run-id", default=None, help="Run id that this judgment applies to")
    record.add_argument("--base-commit", default=None, help="40-character base commit for this judgment")
    record.add_argument("--head-commit", default=None, help="40-character head commit for this judgment")
    record.add_argument("--automatic-class", default=None, help="Automatic class recorded before the manual decision")
    preflight = subcommands.add_parser(
        "field-preflight",
        help="Check Python 3.13 and whether the loopback Ollama listener answers",
    )
    preflight.add_argument("--output", required=True, help="JSON report path")
    preflight.add_argument(
        "--require-listener",
        action="store_true",
        help="Exit 2 when http://127.0.0.1:11434/api/version does not answer",
    )


def run_field_preflight(args: argparse.Namespace, *, opener=None, version: str | None = None) -> int:
    from offline_review.evaluation.field_preflight import write_preflight

    report = write_preflight(Path(args.output), opener=opener, version=version)
    if report.get("python_supported") is not True:
        return 2
    if args.require_listener and report.get("ready_for_model") is not True:
        return 2
    return 0


def run_evaluate_context(args: argparse.Namespace) -> int:
    context_path = Path(args.context)
    truth_path = Path(args.ground_truth)
    output = Path(args.output)
    report = evaluate_context(
        load_object(context_path),
        load_object(truth_path),
        max_input_files=args.max_input_files,
    )
    write_evaluation(report, output, inputs=(context_path, truth_path))
    return 0


def run_prepare_review(args: argparse.Namespace) -> int:
    from offline_review.evaluation.review_input import build_review_input
    from offline_review.evaluation.review_runner import load_context_for_run
    from offline_review.reporters import _write_atomic

    output = Path(args.output)
    context = _selected_context(load_context_for_run(Path(args.context)), args.max_paths)
    _write_path_selection(output, context, args.max_paths)
    prepared = build_review_input(context)
    if prepared["blocked"]:
        _prepare_output_dir(output)
        _write_atomic(
            output / "input-block.json",
            json.dumps({"reason": prepared["reason"], "schema_version": "1.0"}, indent=2, sort_keys=True) + "\n",
        )
        return 0
    _prepare_output_dir(output)
    _write_atomic(output / "review-input.md", str(prepared["prompt"]))
    return 0


def run_run_review(args: argparse.Namespace) -> int:
    from offline_review.evaluation.review_runner import backend_for, execute_run, load_context_for_run, read_text_limited

    ollama_settings = (args.model, args.timeout, args.seed, args.context_length, args.max_output_tokens)
    if args.backend == "ollama":
        if args.mock_response is not None:
            raise UsageError("mock response is only valid with the mock backend")
        from offline_review.evaluation.ollama_backend import OllamaBackend

        backend = OllamaBackend(
            args.model,
            args.timeout,
            seed=args.seed,
            context_length=args.context_length,
            max_output_tokens=args.max_output_tokens,
        )
    else:
        if any(item is not None for item in ollama_settings):
            raise UsageError("model settings are only valid with the ollama backend")
        mock_text = None if args.mock_response is None else read_text_limited(Path(args.mock_response))
        backend = backend_for(args.backend, mock_text)
    output = Path(args.output)
    context = _selected_context(load_context_for_run(Path(args.context)), args.max_paths)
    _write_path_selection(output, context, args.max_paths)
    execute_run(
        context,
        output,
        backend,
        case_id=args.case_id,
    )
    return 0


def run_score_review(args: argparse.Namespace) -> int:
    from offline_review.evaluation.review_scorer import apply_history, load_adjudication, score_case

    truth_path = Path(args.ground_truth)
    output = Path(args.output)
    findings_path = Path(args.findings) if args.findings else None
    record_path = Path(args.run_record) if args.run_record else None
    history_path = Path(args.adjudication) if args.adjudication else None
    context_path = Path(args.context) if args.context else None
    run_status = "completed"
    run_reason = ""
    quality_claim = "not_measured"
    record: dict[str, object] | None = None
    if record_path is not None:
        loaded = load_object(record_path)
        if not isinstance(loaded, dict):
            raise UsageError("run record must be an object")
        record = loaded
        status = record.get("status")
        if status not in {"completed", "not_evaluated"}:
            raise UsageError("run record status must be completed or not_evaluated")
        run_status = str(status)
        run_reason = str(record.get("reason", ""))
        if record.get("quality_measurement") == "measured" and record.get("live_model") is True and record.get("mock") is False:
            quality_claim = "measured"
    if run_status == "completed" and findings_path is None:
        raise UsageError("a completed review requires a findings file")
    findings = load_object(findings_path) if findings_path is not None and run_status == "completed" else None
    truth = load_object(truth_path)
    _commits_agree(record if record_path is not None else None, truth)
    revision = load_object(context_path) if context_path is not None else None
    score = score_case(
        truth,
        findings,
        run_status=run_status,
        run_reason=run_reason,
        quality_claim=quality_claim,
        revision=revision,
        run_id=str(record.get("run_id", "")) if isinstance(record, dict) and isinstance(record.get("run_id"), str) else "",
        review_coverage=_coverage(record if record_path is not None else None),
    )
    if history_path is not None:
        score = apply_history(score, load_adjudication(history_path))
    inputs = tuple(path for path in (findings_path, truth_path, record_path, history_path, context_path) if path is not None)
    write_evaluation(score, output, inputs=inputs)
    return 0


def run_summarize_reviews(args: argparse.Namespace) -> int:
    from offline_review.evaluation.review_scorer import live_quality_report

    scores = [load_object(Path(path)) for path in args.scores]
    records = [load_object(Path(path)) for path in args.run_records] if args.run_records else []
    report = live_quality_report(records, scores)
    inputs = tuple(Path(path) for path in (*args.scores, *(args.run_records or [])))
    write_evaluation(report, Path(args.output), inputs=inputs)
    return 0


def run_record_adjudication(args: argparse.Namespace) -> int:
    from datetime import datetime, timezone

    from offline_review.evaluation.review_scorer import append_adjudication

    entry = {
        "actor": args.actor,
        "case_id": args.case_id,
        "decision": args.decision,
        "finding_id": args.finding_id,
        "previous_decision": args.previous_decision,
        "reason": args.reason,
        "recorded_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }
    if args.run_id is not None:
        entry["run_id"] = args.run_id
    if args.base_commit is not None:
        entry["base_commit"] = args.base_commit
    if args.head_commit is not None:
        entry["head_commit"] = args.head_commit
    if args.automatic_class is not None:
        entry["automatic_class"] = args.automatic_class
    append_adjudication(Path(args.history), entry)
    return 0


def run_evaluate_findings(args: argparse.Namespace) -> int:
    findings_path = Path(args.findings)
    truth_path = Path(args.ground_truth)
    output = Path(args.output)
    context_path = Path(args.context_evaluation) if args.context_evaluation else None
    truth = load_object(truth_path)
    context_evaluation = load_object(context_path) if context_path is not None else None
    matched = match_findings(load_object(findings_path), truth, context_evaluation)
    summary = summarize(
        [context_evaluation] if isinstance(context_evaluation, dict) and "changed_lines_total" in context_evaluation else [],
        [matched],
    )
    report = {**matched, "summary": summary}
    inputs = (findings_path, truth_path) if context_path is None else (findings_path, truth_path, context_path)
    write_evaluation(report, output, inputs=inputs)
    return 0


_MANUAL_DECISIONS = (
    "true_positive",
    "false_positive",
    "needs_manual_review",
    "fixed_issue_explanation",
    "introduced_defect",
    "incorrect_current_defect",
    "unrelated_finding",
    "pending_manual_review",
)


def _coverage(record: dict[str, object] | None) -> str:
    if record is None:
        return "complete"
    value = record.get("review_coverage", "complete")
    if value not in {"complete", "partial", "not_evaluated"}:
        raise UsageError("run record review_coverage must be complete, partial, or not_evaluated")
    return str(value)


def _commits_agree(record: dict[str, object] | None, truth: dict[str, object]) -> None:
    if not isinstance(record, dict):
        return
    pairs = (("base_commit", "base_revision"), ("head_commit", "buggy_revision"))
    for record_key, truth_key in pairs:
        recorded = record.get(record_key)
        if isinstance(recorded, str) and recorded and recorded != truth.get(truth_key):
            raise UsageError("run record commit does not match the ground truth")


def _selected_context(context: dict[str, object], max_paths: int | None) -> dict[str, object]:
    if max_paths is None:
        return context
    from offline_review.evaluation.review_input import MAX_UNIT_LINES
    from offline_review.evaluation.review_paths import select_review_input

    return select_review_input(context, max_paths=max_paths, max_lines=MAX_UNIT_LINES)


def _write_path_selection(output: Path, context: dict[str, object], max_paths: int | None) -> None:
    if max_paths is None:
        return
    angular = context.get("angular_context")
    if not isinstance(angular, dict) or "path_selection" not in angular:
        return
    _prepare_output_dir(output)
    _write_atomic(
        output / "path-selection.json",
        json.dumps(angular["path_selection"], ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )


def _prepare_output_dir(path: Path) -> None:
    if is_reparse_point(path):
        raise UsageError("output directory must not be a symlink or junction")
    path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir() or is_reparse_point(path):
        raise UsageError("output directory must not be a symlink or junction")


def _positive_timeout(value: str) -> float:
    try:
        number = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a number of seconds") from exc
    if number != number or number in {float("inf"), float("-inf")} or number <= 0:
        raise argparse.ArgumentTypeError("timeout must be a positive number of seconds")
    return number


def _non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected an integer") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("expected a non-negative integer")
    return number


def _positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected an integer") from exc
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number
