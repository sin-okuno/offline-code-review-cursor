# 現場で使う手順

この手順は、人が読む下書きをローカルに作るためのものです。合否のゲートには使いません。初めて実行する人は `introduction.md` の順に進めてください。

## 事前に人が行うこと

1. 承認済みの Git クライアントで、レビューする commit をローカルに取得する。`offline_review` は fetch、clone、pull、push をしない。
2. Ollama を `127.0.0.1:11434` だけで起動する。`0.0.0.0` では待受しない。Windows から WSL の `127.0.0.1` には届かないので、クライアントは Ollama と同じ環境で動かす。
3. Python は 3.13 を使う。Ubuntu 26.04 の `/usr/bin/python3` は 3.14 なので使わない。
4. レビューが終わったら `ollama` プロセスを止める。連続稼働はホストの空きメモリを不足させる。

`OLLAMA_NO_CLOUD=true` は、外部通信が無いことの証明ではない。隔離は OS でかける。レビュー出力には差分が入るので、出力ディレクトリはローカルに置き、外部へ送らない。

## コマンド

リポジトリ直下で `PYTHONPATH` を `src` にする。

```text
python -m offline_review field-preflight --output output/field-preflight.json --require-listener
python -m offline_review analyze --repo REPO --base BASE_SHA --head HEAD_SHA --output OUT --comparison direct
python -m offline_review run-review --context OUT/review-context.json --output REVIEW --backend ollama --model gemma3:4b --timeout 300 --context-length 4096 --seed 0 --max-paths 3
```

`BASE_SHA` と `HEAD_SHA` は 40 文字の commit id にする。`field-preflight` は Python 3.13 であることと、loopback の `/api/version` が答えることを見る。listener が無いと `--require-listener` は終了コード 2 になる。この確認はパケット採取ではない。

`run-review` は path selection が作った単位を順にレビューする。各単位は 3 パス、2000 行までである。ルートの `findings.json` は `unit-1`、続きは `REVIEW/units/<unit-id>/` にある。`complete` 以外は未レビューの変更が残っている。

読むファイルは `REVIEW/field-notice.md` と、各単位の `findings.json` である。指摘は手がかりであり、空の指摘は欠陥なしの証明ではない。`score-review` は正解データがある評価用で、現場の合否には使わない。

## 測定済みプロンプト

製品プロンプトは `phase19-review-2` である。合成の Angular / NgRx 22 件での確定値は Precision 0.5556、Recall 0.5、F1 0.5263 で、目標の 0.8 には届いていない。この数値は現場のリポジトリには移せない。Step 6H と Step 6I のプロンプトは未測定なので、製品プロンプトには使っていない。

TypeScript と Angular の解析は字句抽出である。`candidate` の依存を確認済みの欠陥として扱わない。submodule、LFS pointer、hook、外部 diff は実行せず、context の `partial_reasons` に残る。
