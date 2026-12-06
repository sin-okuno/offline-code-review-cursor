# Phase 19 Step 6E スモークテスト

2026-11-23。対象は ANG-001 の1件だけである。22ケースの Precision、Recall、F1 は測定していない。

## 接続と短い生成

待受は `127.0.0.1:11434` のみ。`/api/version` は `0.40.17` を返した。`/api/show` はタグ `gemma3:4b` を登録済みと返した。

レビュー原文を送る前に、`/api/generate` へ `Reply with the single word pong.` を非ストリーミングで送った。オプションは temperature 0、`num_predict` 16、`num_ctx` 2048。タイムアウトは 180 秒。

| 項目 | 実測 |
|---|---|
| 応答 | `pong` のあと改行。`done` は true、`done_reason` は `stop` |
| 壁時計 | 18.331 秒 |
| `load_duration` | 17.448 秒 |
| `prompt_eval_duration` | 0.579 秒 |
| `eval_count` | 3 |
| `eval_duration` | 0.178 秒 |
| 開始時 MemAvailable | 7390244 kB |
| 観測した最小 MemAvailable | 3760152 kB |
| SwapFree | 2097152 kB のまま |

GPU は使っていない。この短い生成の CPU 使用率は連続採取していない。性能の一般化はしない。

存在しないタグ `gemma3:missing` で同じ ANG-001 入力を `run-review` した。所要 0.099 秒、`status` は `not_evaluated`、`reason` は `model_not_installed`、`parsed` は false、`quality_measurement` は `not_measured`。`findings.json` は作られなかった。未導入を指摘0件の完成レビューとしては記録していない。

## ANG-001 を送る前の入力

`comparison=direct`、`--max-depth 2`、base `1da882dfca3c24824625282bfead94b4dbdb8c1e`、head `345362e208ffc852e070d5deee361e7523bd3397`。選択は `--max-paths 3`。

| 確認 | 結果 |
|---|---|
| 変更行収録率 | 1.0 |
| 必須コンテキスト充足率 | 1.0 |
| `case_context_sufficient` | true |
| リビジョン一致 | true |
| ブロッキング警告 | なし |
| ユニット | `unit-1` のみ、85 行 |
| 選択パス | `beacon.effects.ts`、`beacon.service.ts`、`beacon.reducer.ts` |
| プロンプト | `phase19-review-1`、SHA-256 `a5da8a94cb79a58bfdcf55c3876e31bd84ab9c55f6fc423ec292398437c14815` |
| プロンプト内の禁止語 | `ANG-001`、`expected_finding`、`match_terms`、`ground_truth`、`case-ang`、`case-clean` は無かった |

省略理由は、`beacon.actions.ts` と `beacon.component.ts` が `path_budget`、その他が `no_confirmed_relation`。

## 実モデルの1件

実行は WSL の `/usr/local/bin/python3.13`。コマンドは `run-review --backend ollama --model gemma3:4b --timeout 300 --context-length 4096 --seed 0 --max-paths 3 --case-id ANG-001`。温度はクライアント固定の 0。`--max-output-tokens` は指定していない。タイムアウト 300 秒は、短い生成の 18 秒と、このレビューで観測した 55 秒に対する余裕である。

`ollama ps` はロード後に SIZE 2.9 GB、PROCESSOR `100% CPU`、CONTEXT 4096 を表示した。その時点の MemAvailable は 3595864 kB、SwapFree は 2097152 kB。連続したピークメモリは取っていない。

| 項目 | 実測 |
|---|---|
| `status` | `completed` |
| `parsed` | true |
| `review_coverage` | `complete` |
| `quality_measurement` | `measured` |
| 所要 | 55.295 秒 |
| `run_id` | `run-c1e8d23a142f449a` |
| ランタイム | 0.40.17 |
| モデル | `gemma3:4b`。`model_digest` は空。ダイジェストは導入記録の表 |
| プロンプト SHA-256 | 上記と一致。3671 バイト |
| 生応答 | `{"findings":[]}` |
| findings | schema 1.0 の空配列。指摘は0件 |

`score-review` のこの1件は `status` `false_negative`、`false_negative` 1、手動判定待ち 0、`quality_claim` `measured`。空の findings は完成した「欠陥なし」回答として採点している。未評価にはしていない。この1件の結果を22ケースの Precision、Recall、F1 にはしない。

`run-record.json` の `input_files` は 1 のままである。実際にプロンプトへ入ったパスは `source_files` の3件である。
