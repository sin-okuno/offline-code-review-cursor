# Phase 19 implementation

Observed on 2026-11-23. Option B: the runner and the scorer were added. Repair commits were added later in the gitignored fixture only. No commit or push of this project was made. The pre-existing untracked prompt `prompts/19-local-ai-review-quality-validation.md` was left in place. The repair heads are listed in `normal-cases.md`.

## What the new commands do

`prepare-review` and `run-review` read `review-context.json` and build a prompt from review unit `unit-1`. The prompt contains the fixed review instruction, 40-character commit ids, and excerpts. It does not receive the ground-truth file. Case ids, titles, expected findings, match phrases, reproduction text, and branch names such as `case-ang001` are not added. A unit with more than 3 files, more than 2000 lines, or more than 20 MB is not sent.

The default backend is `unavailable`. It does not spawn a process and does not open a socket. `mock` returns a scripted file for tests. Parse failure, timeout, backend failure, a missing model, and a blocked input are `not_evaluated`. An empty findings list is a completed answer. The harness assigns `F-001` style ids after parsing. The model document has no `case_id`.

`score-review` compares that document with the existing ground-truth schema. `evaluate-findings` is unchanged and still uses match phrases. The Phase 19 score requires path, symbol, line span, and the content words of `expected_finding` in `description` plus `evidence`. Match phrases alone are `needs_manual_review`. A second full match is a duplicate. An unrelated finding is a false positive, and the defect case is then a false negative. Recommendation text does not create a true positive. Impact and recommendation are reported separately.

Held and unevaluated rows stay out of precision, recall, and F1. A zero denominator is `N/A`. F1 is `N/A` when precision and recall are not both numbers or when their sum is zero. Clean cases report both the finding count and the share of clean cases with at least one false finding. `record-adjudication` appends a history entry and does not delete earlier entries.

`summarize-reviews` writes numbers only when every run record is a live model run. Otherwise the summary fields are `未測定`.

## Files

- `src/offline_review/evaluation/review_input.py`
- `src/offline_review/evaluation/review_schema.py`
- `src/offline_review/evaluation/review_runner.py`
- `src/offline_review/evaluation/review_scorer.py`
- `src/offline_review/evaluation/commands.py`
- `src/offline_review/evaluation/schemas.py`
- `src/offline_review/evaluation/report.py`
- `src/offline_review/cli.py`
- `tests/evaluation/test_review_input.py`
- `tests/evaluation/test_review_runner.py`
- `tests/evaluation/test_review_scorer.py`
- `docs/phase19/normal-cases.md`
- `docs/phase19/operation-guide.md`
- `docs/phase19/evaluation-results.md`
- `reports/phase19/summary.json`
- `reports/phase19/summary.md`

`analyze` arguments and the review-context schema are unchanged. Package version stays `0.4.0`.

## Tests

```text
$env:PYTHONPATH = "src"
python -m unittest discover -s tests
```

Observed: `Ran 177 tests in 185.344s` and `OK`.

The run includes the new Phase 19 tests and the existing evaluation, fixture, and review-quality tests. No test was disabled. The fixture tests build temporary repositories under the system temp directory. They do not add commits to this project.

## Limits

- No live backend is implemented. Real detection quality is unmeasured.
- Cause confirmation is coverage of the content words in `expected_finding`, after short stopwords are removed. A paraphrase that does not use those words is held for a person. It is not marked correct by a second model.
- The primary symbol is the symbol stored on `primary_locations`. For ANG-002 that symbol is `beaconReducer`.
- CLEAN-001 and CLEAN-002 are unrelated edits. The ten repair heads are CLEAN-003 through CLEAN-012. Their context is measured in `normal-case-evaluation.md`. No live model has scored them.
- Ten cases would remain a small sample after a live run.
