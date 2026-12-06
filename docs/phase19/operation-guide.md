# Phase 19 operation

Run these commands from the repository root with `PYTHONPATH` set to `src`. They do not install a model. The default backend does not open a network connection. On WSL, use `/usr/local/bin/python` or `python3.13`. `/usr/bin/python3` on Ubuntu 26.04 is 3.14 and is outside this project.

```text
python -m offline_review field-preflight --output output/field-preflight.json --require-listener
python -m offline_review prepare-review --context review-context.json --output DIR
python -m offline_review prepare-review --context review-context.json --output DIR --max-paths 3
python -m offline_review run-review --context review-context.json --output DIR --case-id ANG-001
python -m offline_review run-review --context review-context.json --output DIR --case-id ANG-001 --max-paths 3
python -m offline_review score-review --ground-truth fixtures/phase16/cases/ANG-001.json --findings DIR/findings.json --run-record DIR/run-record.json --output DIR/evaluation.json
python -m offline_review summarize-reviews --score DIR/evaluation.json --run-record DIR/run-record.json --output reports/phase19/summary.json
python -m offline_review record-adjudication --history DIR/adjudication.json --case-id ANG-001 --finding-id F-001 --previous-decision needs_manual_review --decision false_positive --reason "TEXT" --actor NAME
```

`run-review` has no `--ground-truth` argument. The default `--backend` is `unavailable`. That backend does not spawn a process. `--backend mock` exists for tests and requires `--mock-response`. A mock completion is stored with `quality_measurement` `not_measured`.

`--backend ollama` is the only mode that opens a connection, and only to `http://127.0.0.1:11434`. It requires `--model` and `--timeout`. `--seed`, `--context-length`, and `--max-output-tokens` are optional and are omitted from the request when they are not set. Temperature is fixed at 0. The client disables environment proxies and refuses redirects.

The current product prompt is `phase19-review-2`, SHA-256 `1ddbce01d4eaa6c0f87e1ee4004e16fca3012cf5c7127a415b2545583fdb06b6`. That is the prompt measured in Step 6G. Step 6H `phase19-review-3` and Step 6I `phase19-review-4` left one case `not_evaluated`, so their precision and recall stay unmeasured. `run-review` reviews every unit that path selection produced. Each unit stays within three paths and 2000 lines. `field-notice.md` in the output directory states the limits that remain. Run `field-preflight` before a field review. The operator summary is `field-use.md`. A first-time operator follows `introduction.md`.

The local server is Ollama 0.40.17 under `/home/review/.local` in WSL `Ubuntu-26.04`. `/home/review/start-ollama.sh` sets `OLLAMA_HOST=127.0.0.1:11434`, `OLLAMA_MODELS=/home/review/.ollama/models`, and `OLLAMA_NO_CLOUD=true`, then executes `ollama serve`. The registered tag is `gemma3:4b`. Stop the server by ending that `ollama` process. Do not bind `0.0.0.0`, forward the port, or point the client at a Windows Ollama. Run the review client in the same distribution with `/usr/local/bin/python3.13`, because Windows `127.0.0.1` is a different host. `OLLAMA_NO_CLOUD=true` is set. That setting does not prove the process never opens an external connection. Details are in `step6e-installation.md`.

Pass 40-character commit ids to `analyze`. Branch names such as `case-ang001` are copied into the context if they are the requested refs, and the prompt builder refuses to copy a non-object-id ref. Each prompt is one unit. A unit with four or more source files, more than 2000 lines, or more than 20 MB is `not_evaluated`. The prompt builder does not split that unit into extra model calls. `--max-paths` is what places the remaining paths in the next unit before `run-review` starts.

`--max-paths 3` is optional on `prepare-review` and `run-review`. Without it, unit-1 is sent unchanged and a depth-2 context with more than three files stays blocked. With it, the command keeps the Git changed files, then confirmed Angular and NgRx relations, and writes `path-selection.json`. Each review unit stays within three paths and 2000 lines. A change with more than three changed files continues in `unit-2`. `run-review` sends each unit, one model call at a time. `analyze` output is unchanged.

`score-review` is separate. A timeout, a parse failure, a blocked input, or a missing model stays `not_evaluated` and is not a false negative. An empty `findings` array is a completed "no defect" answer and is scored. `summarize-reviews` writes `未測定` unless every run record is a live model run and every review unit completed. One ANG-001 smoke does not make that summary a 22-case measurement. The public summary stays unmeasured until every included run is live, complete, and final. A connection error, HTTP error, missing model, timeout, redirect refusal, or a response that is not the Ollama JSON shape is `not_evaluated`. It is not an empty findings list.

`run-review` records every unit and reviews each unit separately. The run is `complete` only when every unit completed, `partial` when at least one completed and another did not, and `not_evaluated` when none completed. A partial run is not a measured case. `findings.json` at the output root is unit-1. Later units are written under `units/<unit-id>/`.

For a clean case, pass the analyze context with `--context` so the scorer can compare quoted text with the base and head changed lines. A quote of a deleted line is a fix explanation and is not a false positive. A quote of added code stays `needs_manual_review`. A quote of deleted code attached to a line that exists only in the head is `incorrect_current_defect`. A paraphrase without the changed line stays undecided. ANG defect scoring does not use that context.

Record a manual decision with `record-adjudication`. `--actor` is optional. `--run-id`, `--base-commit`, `--head-commit`, and `--automatic-class` bind the entry to one run. `score-review --adjudication history.json` replays the history. An entry for a different run id or commit is rejected. While any finding stays undecided, `summarize-reviews` reports precision, recall, and F1 as `not_final`.

`evaluate-findings` is unchanged. It still treats two match phrases, the primary path, and a line inside the primary range as an automatic hit. `score-review` does not. A Phase 19 true positive needs the primary path, the primary symbol, a line inside the primary span, and the cause words from `expected_finding` in `description` and `evidence`. Recommendation text is ignored for that decision. Anything weaker about the same defect stays `needs_manual_review` and is left out of precision and recall.

The public summary is `reports/phase19/summary.json`. It is not a measured quality result.
