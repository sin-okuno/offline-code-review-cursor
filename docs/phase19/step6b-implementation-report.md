# Phase 19 Step 6B implementation

Observed on 2026-11-23. The Ollama client was added. No model was installed or downloaded. No external host was contacted. No Git commit or push was made. Precision, recall, and F1 stay `not_measured`.

## Backend

The default `--backend` remains `unavailable`. `--backend ollama` builds `OllamaBackend`, which uses `urllib` from the standard library. The only origin is `http://127.0.0.1:11434`, for `/api/version`, `/api/show`, and `/api/generate`. Requests are non-streaming. Environment proxies are not installed. Redirects raise `redirect_refused` and are not followed.

`--model` and `--timeout` are required. Temperature is 0. `--seed`, `--context-length`, and `--max-output-tokens` are sent only when the command includes them. The prompt text is unchanged: `PROMPT_ID` is `phase19-review-1`, and the run record stores its SHA-256. Ground truth is not added to the prompt.

A completed Ollama call with a test-supplied opener is not live, so its run record stays `not_measured`. Connection failure, HTTP failure, a missing model, a timeout, a refused redirect, and a body that is not the expected JSON object are `not_evaluated`. An empty `findings` list is recorded only after the response parses.

## Input limit

The 3-file gate was investigated and left in place. See `step6b-input-limit.md`. Depth 0 makes the prompt fit and drops required ANG context. Depth 2 keeps that context and blocks the prompt because the unit contains 10 paths.

## Tests

```text
$env:PYTHONPATH = "src"
python -m unittest discover -s tests
```

Observed: `Ran 187 tests in 232.624s` and `OK`. The previous suite was 182 tests. The five new Ollama tests are included. Stderr lines about a missing model argument, invalid model settings, a missing JSON file, an invalid JSON file, and validation output are the expected CLI error tests. `reports/phase19/summary.json` was not rewritten.
