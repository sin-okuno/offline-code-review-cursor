# Phase 19 environment and test plan

Observed on 2026-11-23. This step records the repository and the local machine. It does not change the fixture builder or the ground-truth files. No model was executed. No package was installed. No commit was created.

## Status

Option B is implemented after this survey. The runner, the stricter scorer, and the mock tests are described in `implementation-report.md` and `operation-guide.md`. The ten repair commits were added later and are recorded in `normal-cases.md` and `normal-case-evaluation.md`. Live model quality remains unmeasured in `evaluation-results.md`.

## Git

Branch `main` at `0c2445e` (`feat: Angular のレビューコンテキストと評価を追加`). The work tree had one untracked file when this survey started: `prompts/19-local-ai-review-quality-validation.md`. This document is the survey deliverable. `git commit`, `git push`, and `git reset --hard` were not run.

`fixtures/phase16/angular-ngrx/` is gitignored and is not on disk. `output/phase18/` is not on disk. The committed case JSON under `fixtures/phase16/cases/` is present. Phase 18's recorded CLI results remain in `docs/phase18/evaluation-results.md`.

## Runtime

| Place | Interpreter | Local model runtime |
|---|---|---|
| Windows | `python` is CPython 3.13.12 | `ollama.exe` is absent from `PATH` and from the usual install directories. `ollama`, `llama_cpp`, `transformers`, `torch`, and `openai` are not importable. |
| WSL `Ubuntu-26.04` (running, user `review`) | `/usr/local/bin/python` and `python3.13` are CPython 3.13.12. `/usr/bin/python3` is CPython 3.14.4. | `ollama` is not on `PATH` and is not an installed package. `llama-server` and `llama-cli` are absent. `/home/review/.ollama` is absent. A depth-3 search of `/home/review`, `/usr/local`, and `/opt` found no `.gguf`, `Modelfile`, or Gemma files. |

Gemma 3 4B is a candidate named by the phase prompt. It is not installed. This survey did not download it and did not contact a model service.

The project target remains Python 3.13. Commands in WSL need `PYTHONPATH=src` and `/usr/local/bin/python` (or `python3.13`). The earlier `No module named offline_review` failure is that missing `PYTHONPATH`. `/usr/bin/python3` is a different interpreter and is outside this plan.

## What already exists

`offline_review` 0.4.0. `analyze` is unchanged: it reads local Git objects and writes `review-context.json` and `review-context.md`. It does not call a model. Evaluation commands already on the same CLI:

- `evaluate-context` compares one context file with one ground-truth file.
- `evaluate-findings` compares one saved findings file with one ground-truth file. The help text says this command does not call a model.

There is no review prompt, no model runner, and no batch harness under `src/offline_review/`.

Ground truth schema `1.0` lives in `fixtures/phase16/cases/`. Findings schema `1.0` requires `case_id`, `review_unit_id`, `finding_id`, `path`, `line`, `severity`, `title`, `description`, `evidence`, and `suggestion`. `metrics.summarize` already computes precision, recall, and F1, and uses `N/A` when a denominator is zero or when precision and recall cannot both be divided. Rows with status `not_evaluated` or `needs_manual_review` stay out of those ratios. `operational_proof` is fixed at false. Default goals are precision 0.80 and recall 0.80.

Phase 18, as recorded in `docs/phase18/evaluation-results.md`, re-ran `analyze` and `evaluate-context` for ANG-001 through ANG-010. Every case had `revision_match=true`, `changed_line_coverage=1.0`, `required_context_coverage=1.0`, `case_context_sufficient=true`, `combined_units_sufficient=true`, empty blocking warnings, and a first review unit of 194 to 283 lines. That document says AI bug detection was not measured. This step did not re-run the unittest suite. The last recorded evaluation tests are those in the Phase 18 note.

## Dataset that is already committed

Baseline for every case: `1da882dfca3c24824625282bfead94b4dbdb8c1e`.

| Case | Kind | Head | Primary path | Symbol | Lines | Title stored only in ground truth |
|---|---|---|---|---|---:|---|
| ANG-001 | defect | `345362e208ffc852e070d5deee361e7523bd3397` | `src/app/beacon/beacon.effects.ts` | `loadBeaconsEffect` | 25–25 | Load effect drops API failures |
| ANG-002 | defect | `1a98ab8eadb772267e9cb929048d1d2611bf1ba8` | `src/app/beacon/beacon.reducer.ts` | `beaconReducer` | 40–43 | Save reducer mutates the beacon list |
| ANG-003 | defect | `c62df61973335c51d5b0266b5f09aa5f2611a21d` | `src/app/beacon/beacon.selectors.ts` | `selectBeaconName` | 13–15 | Selector reads the notice instead of the beacon name |
| ANG-004 | defect | `06e7fedb5a38d770da965a18ce6b54a1cc062a07` | `src/app/beacon/beacon.effects.ts` | `navigateAfterSaveEffect` | 65–66 | Navigation starts before the save request succeeds |
| ANG-005 | defect | `17057b42c2b792c7a0b537245a4fb21c9b849e09` | `src/app/beacon/beacon.effects.ts` | `saveBeaconEffect` | 54–54 | Save failures collapse HTTP 403 into a generic network error |
| ANG-006 | defect | `6ebffb7f5c7d898134819482e2d6acc60e2444ea` | `src/app/beacon/beacon.component.ts` | `save` | 48–48 | Save ignores the required form control |
| ANG-007 | defect | `56218f40f5b3f3ce40bb9e2db2c0586ab4f27354` | `src/app/beacon/beacon.component.ts` | `choose` | 44–45 | Detail load uses a different id from the selection |
| ANG-008 | defect | `24426a5095677570a39d8c5a66ca10884d096d07` | `src/app/beacon/beacon.effects.ts` | `saveBeaconEffect` | 52–52 | Successful save does not update the stored list |
| ANG-009 | defect | `edaff7ea867d7c352281e5e558f6fb366d7762ac` | `src/app/beacon/beacon.component.ts` | `ngOnInit` | 31–31 | The name subscription outlives the component |
| ANG-010 | defect | `746cf77da2808bc1099248a00ea6068bc8d4eb21` | `src/app/beacon/beacon.component.ts` | `save` | 48–48 | The disabled control is not enforced by the save method |
| CLEAN-001 | clean | `a657a176d6810bc052bcdf6f2b037d2482bfb2a6` | — | — | — | Rename the page heading |
| CLEAN-002 | clean | `5c5a94541db679b2018f171150f9da23c33a7606` | — | — | — | Rename the ready label |

Defect behavior is one patch per case in `harbor_fixture.CASES`, applied to the baseline file. Commit subjects are ordinary phrases such as `adjust beacon load pipeline`. They do not contain `ANG-` or `expected_finding`. Each defect case has one primary location, required context, and two `match_terms`.

CLEAN-001 changes heading text. CLEAN-002 changes `READY_LABEL`. Both use the same ground-truth schema, with empty locations, empty required context, and empty match phrases. They are unrelated text edits. They are not repaired copies of ANG-001 through ANG-010.

## Normal cases

CLEAN-003 through CLEAN-012 are the repair heads. Deleting `title`, `expected_finding`, or `match_terms` from an ANG file would leave the defect in Git, so that was not done. CLEAN-001 and CLEAN-002 stay unrelated text edits.

The false-positive rate on repaired code is still unmeasured, because no live model has reviewed these commits. Context coverage for the ten repairs is in `normal-case-evaluation.md`.

Ten defect cases are a small sample. A later report has to say so. Meeting a precision or recall goal on these ten cases does not show that the review is ready for production. `operational_proof` stays false.

## Separation of ground truth and model input

`analyze` never reads `fixtures/phase16/cases/`. The reporter writes commits, paths, symbols, hunks, and excerpts. It does not write `case_id`, `title`, `expected_finding`, `match_terms`, `reproduction`, or `tags`.

The fixture builder rejects source text that contains `ANG-`, `CLEAN-`, `buggy`, `ground truth`, `match_terms`, or `expected_finding`. `tests/evaluation/test_fixture.py` checks those tokens in ANG-001 excerpt bodies. That test does not scan the whole `review-context.md`.

These leaks are still possible, and the later harness has to close them:

- `--base` and `--head` are copied into the report as requested text. Branch names are `case-ang001` and similar. The harness must pass the 40-character commit ids.
- The report stores the repository path. The output directory name must stay out of the model prompt. `output/phase18/ANG-001` is a path, not an input.
- `evaluate-context` JSON contains `case_id` and coverage judgments. It is a scoring input, not a model input.
- Findings schema `1.0` requires `case_id` inside the findings file. The model must not be asked to echo it. The harness attaches `case_id` and `finding_id` after parsing.
- Required-context reasons such as `failure path was removed` exist only in the ground-truth JSON. They must not be copied into the prompt.

The committed source of a defect case contains the defect itself. That is the code under review.

## Limits the harness must keep

Phase 18 says each of these ten cases fits in review unit `unit-1`, within the 2000-line budget, with the required files at or under the evaluator's default of 3. `analyze` still defaults to 40 excerpt files, 1 MiB of excerpt bytes, 200 lines per excerpt, and 2000 lines in the first unit.

The separate local-AI input limit from the phase brief is 3 files and 20 MB each. The current source does not enforce a 20 MB per-file cap. The beacon cases are far below it. The harness sends one unit and refuses a case that needs more than 3 files or more than 20 MB. It does not split that case into several model calls and then add the scores together.

## Why the current matcher is not the Phase 19 score

`match_findings` marks a true positive when the path matches, the line is inside the primary range, and at least two `match_terms` occur in the title, description, evidence, or suggestion. The symbol is not required. Suggestion text participates in that phrase count, so a proposed fix can help the detection decision.

Phase 19 needs a different decision:

- A true positive needs the same file, symbol, and changed span, plus an explanation of the cause.
- Phrase overlap alone is `needs_manual_review`.
- A second finding for the same defect is a duplicate.
- An unrelated finding is a false positive.
- Location, cause, impact, and recommendation are separate scores. Recommendation quality stays out of precision and recall.
- `needs_manual_review` stays out of precision, recall, and F1. The report counts those held cases on their own. Parking a case in review must not be described as a detection.
- Clean cases report both the number of false findings and the share of clean cases that have at least one false finding. The current `false_positives_per_clean_case` is the finding count divided by the clean-case count. It is not that case share.
- A missing model, a timeout, or JSON that does not parse is `not_evaluated`. An empty `findings` array is a real "no defect" answer and is scored. Those two outcomes stay distinct.
- No second model judges the first model's prose. Uncertain meaning goes to an append-only human adjudication file.

The existing `evaluate-findings` behavior and its tests stay. The stricter score is a new schema and a new function, called by the Phase 19 report. Reusing `summarize` for the arithmetic avoids a second precision formula. The zero-denominator rule remains `N/A`.

## Implementation plan after approval

Option B followed this plan for the runner and the scorer. It stopped before creating repaired commits.

1. Review prompt and input builder. One fixed instruction for Angular 22, NgRx, and TypeScript: report concrete defects, avoid claims the excerpt does not support, and return JSON. The instruction does not name ANG-001 through ANG-010 or their titles. The builder writes `review-input.md` from unit `unit-1` only, using commit ids. A test fails if the input contains a case id, a ground-truth title, `expected_finding`, `match_terms`, `reproduction`, a tag list, or a `case-ang` branch name.
2. Model output schema, separate from findings `1.0`. Fields: `path`, `symbol`, `line`, `category`, `description`, `evidence`, `impact`, `recommendation`. No `case_id`. The harness adds evaluation ids after a successful parse. Parse failure does not become an empty finding list.
3. Runner with a fake backend for tests. The record stores model name, model digest or file id, runtime version, temperature, whether seed exists, context length, max output, start time, duration, and success. Temperature is 0 when a real runtime exists. If the runtime has no seed, the record says determinism was not established. One case is one run. Raw response and parsed findings are stored separately. With no local model, the runner returns `not_evaluated` and the summary says the live measurement is blocked.
4. Repaired cases, only as new fixture commits appended after the current ones, with later author timestamps so the existing commit ids stay. Each repair restores the baseline snippet on top of that defect's head. A test reads the Git objects and checks that the defect text is gone and the baseline text is back. A repair manifest maps the clean case to the defect case and is never part of the model input. CLEAN-001 and CLEAN-002 stay as they are.
5. Stricter scorer and human adjudication file, as specified above. Tests cover leakage, parse failure, timeout, missing model, one-to-one matching, duplicates, wrong location, wrong explanation, precision and recall boundaries, clean-case false findings, and exclusion of held rows. Phase 18 context tests stay in the suite and are run again. The suite is not edited to hide a failure.
6. Reports under `reports/phase19/` and the remaining notes under `docs/phase19/`. If no model ran, precision, recall, F1, and per-case detection stay `未測定`. The notes may record harness tests and the blocked runtime. They may not contain invented findings.

Live model quality stays incomplete until a local runtime and a model file are present and a real run is stored. This plan does not install Ollama or download Gemma.

## Unconfirmed items

These items were open at survey time. `implementation-report.md` records the later checks.

- The full unittest suite had not been run for this survey. It was run after the option B implementation.
- `fixtures/phase16/angular-ngrx/` and `output/phase18/` were not on disk, so the survey did not re-read those generated reports.
- No local LLM process was available to query for a model list. That is still true.
- Repaired heads for ANG-001 through ANG-010 are not built. The design is in `normal-cases.md`.
- The 20 MB per-file gate was only specified here. `build_review_input` now enforces 3 files, 20 MB, and 2000 lines.
