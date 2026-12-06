# Phase 19 Step 6E preflight

Observed on 2026-11-23 before installation. This file is the Step 0 survey. At that time Ollama was not installed, Gemma was not downloaded, and no external host was contacted. After this survey, the three requested permissions were granted: install into Ubuntu-26.04, listen on `127.0.0.1:11434` inside that distribution, and fetch the missing installer and Gemma 3 4B weights. The install and the ANG-001 smoke are recorded in `step6e-installation.md` and `step6e-smoke-test.md`. Precision, recall, and F1 for the 22-case set stay `not_measured`.

## Placement

The review client and the model server should run in the same WSL distribution, `Ubuntu-26.04`. `127.0.0.1` inside that distribution is the Linux VM, not Windows. A Windows Ollama process is not installed, and this survey does not open a path from WSL to one. `docker-desktop` is registered with WSL and is stopped. It was not used.

`/usr/local/bin/python3.13` is Python 3.13.12. `/usr/bin/python3` is Python 3.14.4 and is outside this project. Later commands in WSL use `/usr/local/bin/python3.13` with `PYTHONPATH=src`.

## Commands that exist

`python -m offline_review --help` lists `analyze`, `validate-context`, `evaluate-context`, `evaluate-findings`, `prepare-review`, `run-review`, `score-review`, `summarize-reviews`, and `record-adjudication`.

```text
python -m offline_review analyze --repo REPO --base BASE --head HEAD --output OUTPUT --comparison direct --max-depth 2
python -m offline_review prepare-review --context review-context.json --output DIR --max-paths 3
python -m offline_review run-review --context review-context.json --output DIR --backend ollama --model MODEL --timeout SECONDS --max-paths 3 --case-id ANG-001
python -m offline_review score-review --ground-truth fixtures/phase16/cases/ANG-001.json --findings DIR/findings.json --run-record DIR/run-record.json --output DIR/evaluation.json
```

`--comparison direct` is the two-dot comparison. `--max-depth` defaults to 2. `run-review` has no `--ground-truth` argument. The default `--backend` is `unavailable`. `--backend ollama` is the only choice that connects, and the client allows only `http://127.0.0.1:11434` for `/api/version`, `/api/show`, and non-streaming `/api/generate`. `--model` and `--timeout` are required. Temperature is fixed at 0. `--max-paths` remains optional. Omitting it still sends unit-1 unchanged.

The prompt id is `phase19-review-1`. Its SHA-256 was recomputed from `REVIEW_INSTRUCTIONS` and matches `a5da8a94cb79a58bfdcf55c3876e31bd84ab9c55f6fc423ec292398437c14815`.

ANG-001 in `fixtures/phase16/cases/ANG-001.json` uses base `1da882dfca3c24824625282bfead94b4dbdb8c1e` and head `345362e208ffc852e070d5deee361e7523bd3397`. Those ids were not used to call a model.

## Runtime

No external host was contacted. Detection looked for a command, the usual install paths, a process, and a listener on TCP port 11434.

| Check | Windows | WSL `Ubuntu-26.04` |
|---|---|---|
| `ollama` on `PATH` | absent | absent |
| Install path | absent at `%LOCALAPPDATA%\Programs\Ollama`, `%LOCALAPPDATA%\Ollama`, and both `Program Files` trees | absent at `/usr/local/bin/ollama`, `/usr/bin/ollama`, `/opt/ollama`, `/usr/share/ollama`, and `/home/review/.ollama` |
| Process | no `ollama` process | not installed, so no service |
| TCP 11434 | no listener | no listener. Other listeners are local DNS on port 53 |
| Python | 3.13.12 for this project | `/usr/local/bin/python3.13` is 3.13.12 |

Windows reports 15.72 GB visible memory and 1.32 GB free. The processor exposes 16 logical CPUs. The display adapter is Intel Iris Xe Graphics. No NVIDIA adapter was listed. WSL reports 7.6 GiB total memory, 7.1 GiB available, 2.0 GiB swap with nothing used, and 16 CPUs. `~/.wslconfig` is absent, so this survey did not find a custom WSL memory cap. These counters do not show 32 GB free for a model. Whether a 4B model fits was not tested, because the weights are not here.

Windows `C:` has 84.87 GB free of 461.97 GB. The WSL root filesystem has 954 GB free. Disk space for a model file exists. The file itself does not.

## Local distribution

Searched the usual Ollama directories, `Downloads`, `Documents`, and the top of `C:\work`. No Ollama installer, Linux archive, `.deb`, model blob store, or `.gguf` was found. Files whose names mention Ollama or Gemma in `Downloads` are Markdown notes and are a few tens of kilobytes. The project zips under `Downloads` and `C:\work` are source archives, not model weights. A full walk of `C:\work` was stopped after those small archives; it did not surface a model file.

The Ollama program, the Gemma 3 4B weights, their versions, their SHA-256 values, the supplier, and a license record are **not provided** on this machine. Company approval to use the products is not treated as a copy of the files or as permission to contact a public host.

## Offline install plan at survey time

Nothing in this list was executed during the survey. It assumed the files would arrive on local media. The later approval allowed a fetch, so the actual install is the one in `step6e-installation.md`.

1. Receive the Linux x86_64 Ollama archive or package on local media, with its version and SHA-256. Reject it if the hash or architecture does not match the record supplied with the file.
2. Receive Gemma 3 4B as an Ollama model directory that already contains its manifest and blobs, or as a local GGUF plus a Modelfile whose `FROM` is that local file. The model tag is the tag stored in that manifest. It is not chosen in advance.
3. Install only inside `Ubuntu-26.04`. Set the listen address to `127.0.0.1:11434`. Do not use `0.0.0.0`, a Windows host, port forwarding, or a proxy.
4. Register the model from the local files. Do not run `ollama pull`, `curl | sh`, `wget`, `git clone`, or a package manager against a network mirror.
5. Confirm the listener with a local socket listing, then call `/api/version` and `/api/show` on `127.0.0.1` only.
6. Network isolation cannot be claimed until the installed binary is observed. This document does not claim it.

## Approvals

The survey itself did not install or fetch anything. The three items below were still required when this file was first written. They were granted together after the survey, and the later install used those permissions.

- Local install into `Ubuntu-26.04`.
- A listener on `127.0.0.1:11434` inside that distribution.
- External communication to obtain the Ollama archive and the Gemma 3 4B weights.
