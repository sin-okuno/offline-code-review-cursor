# Phase 19 Step 6B environment

Observed on 2026-11-23. This step only detects the machine and records the existing CLI. It does not install Ollama, download a model, open an external connection, change the runner, or create a Git commit.

## Git

Tool repository `HEAD` is `0c2445ed83beef5af26960170e2aeaa18a4855d3`. No commit or push was made.

Uncommitted work already present, and left in place:

- Modified: `fixtures/phase16/cases/manifest.json`, `src/offline_review/cli.py`, `evaluation/commands.py`, `evaluation/fixture_builder.py`, `evaluation/harbor_fixture.py`, `evaluation/report.py`, `evaluation/schemas.py`
- Untracked: `docs/phase19/`, `prompts/19-*.md`, `reports/`, the Phase 19 review modules, their tests, and `fixtures/phase16/cases/CLEAN-003.json` through `CLEAN-012.json`

The fixture repository `fixtures/phase16/angular-ngrx` is gitignored. Its `HEAD` is the baseline `1da882dfca3c24824625282bfead94b4dbdb8c1e`. `case-ang001` through `case-ang010` and `case-clean001` through `case-clean012` still point at the heads recorded in `normal-cases.md`. Those commits were not changed.

## Existing review commands

`run-review` and `score-review` exist. `run-review` has no `--ground-truth` argument. Its `--backend` choices are `unavailable` and `mock`, and the default is `unavailable`. `UnavailableBackend.generate` returns `model_unavailable` and does not spawn a process. `MockBackend` returns a scripted file and is stored with `quality_measurement` `not_measured`. `backend_for` rejects every other name.

`execute_run` writes `review-input.md` only when `build_review_input` accepts unit `unit-1`. A blocked input, a timeout, a backend exception, a non-completed backend status, or a JSON parse failure becomes `status` `not_evaluated`. An empty `findings` list is a completed answer and is scored. `score-review` does not call a model. `evaluate-findings` is a separate command and still uses match phrases. `summarize-reviews` publishes numbers only when every run record has `live_model` true, `mock` false, and a completed parse. Otherwise it writes `未測定`.

The current prompt is `REVIEW_INSTRUCTIONS` in `review_input.py`. It asks for a file, a symbol, a line, a cause, evidence, impact, and a recommendation, and it allows an empty findings list. It does not name ANG or CLEAN cases. The prompt builder drops any requested ref that is not a 40-character object id, and it blocks the strings `ANG-###`, `CLEAN-###`, `expected_finding`, `match_terms`, `ground_truth`, `case-ang`, and `case-clean`. There is no separate prompt version field yet. A later change can hash this text without rewriting it.

The model document schema is `1.0`: one object with `findings` only. The harness adds `finding_id` values such as `F-001` after parsing. A parse failure stays `not_evaluated` with reason `parse_error`.

`score-review` marks a defect finding as a true positive only when the path, the symbol, and a line inside the primary span match and the content words of `expected_finding` appear in `description` and `evidence`. Weaker matches stay `needs_manual_review`. Held and unevaluated rows stay out of precision and recall. A zero denominator is `N/A`. Every finding on a clean case is currently a false positive. The repair-explanation rule in `normal-cases.md` is not implemented. `record-adjudication` appends a history entry and does not edit the model output or the ground-truth file.

## Local runtime detection

No external host was contacted. Detection looked for a command, the usual install paths, a process, and a listener on TCP port 11434.

| Check | Windows | WSL `Ubuntu-26.04` |
|---|---|---|
| `ollama` on `PATH` | absent | absent |
| Install path | absent under `%LOCALAPPDATA%\Programs\Ollama`, `%LOCALAPPDATA%\Ollama`, and both `Program Files` trees | absent at `/usr/local/bin/ollama`, `/usr/bin/ollama`, and `~/.local/bin/ollama` |
| Model directory | not present at the Windows install paths above | `~/.ollama` and `/usr/share/ollama` absent |
| Process | no `ollama` process | no Ollama service. The only matching process line was this detection command |
| TCP 11434 | no listener | no listener |
| Python | 3.13.12 | `/usr/local/bin/python3.13` is 3.13.12. `/usr/bin/python3` is 3.14.4 and is outside this project |

Ollama is not installed. Gemma is not installed. No local server can be health-checked. Step 3, Step 4, and Step 5 are not run. Live precision, recall, and F1 stay `not_measured`.

`docker-desktop` is also registered with WSL. It was not used.

## What an approved install would involve

Nothing here was installed or downloaded.

An approved install would be a separate change, done before a review run, with the network available only for that install:

1. Company approval for the Ollama program and for the Gemma 3 4B weights. Ollama is a third-party program. Gemma weights are under the Gemma Terms of Use, not a blanket permission to download them onto this machine.
2. Install the Ollama program on one side only. The review process must then run with external network disabled.
3. Obtain the model through the approved channel and record the model name and digest. `ollama pull` reaches the public model host, so it is not part of a review run and is not authorized by this document.
4. Confirm the server listens on a loopback address. From Windows that is `127.0.0.1` port `11434`. From WSL, `127.0.0.1` is the Linux virtual machine, not the Windows host. Reaching a Windows Ollama from WSL crosses that boundary. That path needs its own approval and is not enabled by the planned backend.

This machine has 32 GB of RAM and no GPU in the project notes. A 4B model on CPU may be slow. The timeout used for one smoke case must be the timeout used for every later case. That number is unknown until a model exists, so it is not guessed here.

## Loopback constraint for the later backend

The planned client uses the Python standard library. The default endpoint is the literal address `127.0.0.1` and port `11434`. A hostname, including `localhost`, is rejected so name resolution cannot select a non-loopback address. An address is accepted only when `ipaddress` classifies it as loopback. The client disables environment proxies and refuses redirects. A remote host, a LAN address, and a WSL-to-Windows hop stay disabled.

Failure reasons stay distinct and all map to `not_evaluated`: connection refused, HTTP error, model not installed, timeout, a response that is not the Ollama JSON shape, and a findings document that fails schema validation. None of those become an empty findings list.

## Review input limit

`prepare-review` sends unit `unit-1` only, and only when that unit has at most 3 source paths, 2000 lines, and 20 MB. The default `analyze` budget follows confirmed dependencies to depth 2 and up to 40 files. On this fixture that puts 10 source files into unit `unit-1`, so `run-review` blocks with `too_many_files` before any backend is called. That block is `not_evaluated`. It is not a clean review and not a measured quality result. The measured context for CLEAN-003 through CLEAN-012 is in `normal-case-evaluation.md`.

`analyze` already has `--max-depth`. Depth `0` keeps changed files and does not follow dependencies. A later live run, if a model is approved and installed, must use one depth, one file budget, one prompt, and one inference setting for all 22 cases. Whether depth `0` satisfies the 3-file gate has to be checked on the generated context before any case is scored. This survey did not generate those contexts.

## Later implementation, not started

When implementation is approved, the code change stays inside the existing runner:

- Add an explicit `ollama` backend. Leave the default at `unavailable`.
- Keep `REVIEW_INSTRUCTIONS` and record its SHA-256 as the prompt version.
- Call the local non-streaming generate API. Record the runtime version and the model digest when the local server returns them. Leave missing metrics null.
- Store elapsed time from `time.perf_counter`. Temperature `0` is the setting when a real runtime exists. A seed is recorded only when the user sets one and the runtime accepts it. An unsupported parameter fails the run. It is not silently dropped and retried.
- Tests use a loopback HTTP stub. They check that `unavailable` makes no connection, that non-loopback addresses, proxies, and redirects are refused, and that connection failure, a missing model, an HTTP error, a timeout, and invalid JSON stay `not_evaluated`.
- Do not change ANG or CLEAN ground truth, fixture commits, or `evaluate-findings`.
- Do not write live precision, recall, or F1. `reports/phase19/summary.json` stays the unmeasured summary until a real model run is stored.

`unmeasured_quality_report` still says `repaired_cases_available` is `0`. That field means no live repaired case has been scored. The ten repair commits exist. The summary must not be edited to look like a measurement.
