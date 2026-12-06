# Phase 19 Step 6H 報告行の再測定

2026-12-06。WSL `Ubuntu-26.04`、`/usr/local/bin/python3.13`、Ollama 0.40.17、`gemma3:4b`。採点器と推論設定は Step 6G と同じである。

## 変えた一文

プロンプト ID は `phase19-review-3`。SHA-256 は `949b2dade1f2a168810093c6e28752983836981dcfe0fac9ad2eaeaa2adc2921`。22件の実行記録がこの値と一致した。

Step 6G の文に、報告する `line` を抜粋の変更行にし、evidence にはその同じ行を引用する一文を足した。空リストの前に変更行を確認する文は残している。base と head の見出しを変える変更は、この測定には入れていない。

## 実行

入力は Step 6F の `review-context.json`。各ケースの前にサーバーを起動し、終了後に止めて 20 秒待った。開始前のホスト空きメモリは 1871 MB 以上、終了 20 秒後は 1873 MB 以上だった。モデル時間の合計は 960.371 秒、最大は ANG-008 の 74.994 秒。WSL の `MemAvailable` 最小は 3411964 kB。`SwapFree` 最小は 2096976 kB。

`ss -tpn` の 5 秒間隔の記録に、`127.0.0.1` 以外の `ollama` または `11434` の行は無かった。これはパケット全体の採取ではない。`OLLAMA_REMOTES` には `ollama.com` が残る。

## 結果

21件は `completed`、1件は `not_evaluated` である。ANG-002 の応答は JSON の形をしているが、`line` が文字列 `"43"` であり、`parsed` は false、理由は `parse_error` である。evidence は指示例の `Quote the excerpt.` で始まっている。このケースは false negative に数えない。

`summarize-reviews` は、1件の `review_coverage` が `not_evaluated` のため、Precision、Recall、F1 を `未測定` として返した。出力 JSON の reason はライブ実行が無いという文面だが、実行記録は 21 件の完了と 1 件の parse_error である。指標は確定値にしない。

| case | run_id | 実行 | 自動 | 判定後 | 秒 |
|---|---|---|---|---|---:|
| ANG-001 | `run-3a75310aec8f3065` | completed | false_negative | false_negative | 29.305 |
| ANG-002 | `run-1ea42fb912e1da4c` | not_evaluated | not_evaluated | not_evaluated | 52.019 |
| ANG-003 | `run-97858cd454fa6f27` | completed | false_negative | false_negative | 39.726 |
| ANG-004 | `run-3ca66e8c0f8dcc7d` | completed | false_negative | false_negative | 31.701 |
| ANG-005 | `run-5e8f9e2424857839` | completed | needs_manual_review | true_positive | 60.456 |
| ANG-006 | `run-c72da8721cb7c58e` | completed | false_negative | false_negative | 41.599 |
| ANG-007 | `run-99278eb3d44b7392` | completed | false_negative | false_negative | 43.468 |
| ANG-008 | `run-20bff987846036e6` | completed | needs_manual_review | false_negative | 74.994 |
| ANG-009 | `run-41ab495d526d97a8` | completed | false_negative | false_negative | 32.512 |
| ANG-010 | `run-5d9ed596ea59ae64` | completed | false_negative | false_negative | 44.312 |
| CLEAN-001 | `run-fe2a09f434dc55e8` | completed | true_negative | true_negative | 24.369 |
| CLEAN-002 | `run-214ea3948bd0aa2a` | completed | true_negative | true_negative | 54.462 |
| CLEAN-003 | `run-3a0c26910599810c` | completed | true_negative | true_negative | 36.998 |
| CLEAN-004 | `run-dfd3084d9abb2e52` | completed | true_negative | true_negative | 37.175 |
| CLEAN-005 | `run-f370f84fdfb80f17` | completed | true_negative | true_negative | 42.248 |
| CLEAN-006 | `run-638a406da7290b38` | completed | needs_manual_review | false_positive | 54.538 |
| CLEAN-007 | `run-36256b94e6ae12de` | completed | needs_manual_review | false_positive | 54.159 |
| CLEAN-008 | `run-fc112a194619479b` | completed | true_negative | true_negative | 47.436 |
| CLEAN-009 | `run-1ad89226ed1cd19f` | completed | true_negative | true_negative | 43.729 |
| CLEAN-010 | `run-bb199ee3dfc854b1` | completed | true_negative | true_negative | 34.832 |
| CLEAN-011 | `run-c8fb3457ad0c1738` | completed | true_negative | true_negative | 35.080 |
| CLEAN-012 | `run-3b7c26aed15c3e06` | completed | true_negative | true_negative | 45.253 |

判定は Step 6G と同じ証拠基準で、ANG-005 F-001 を true positive、ANG-008 F-001 を false positive、CLEAN-006 F-001 と CLEAN-007 F-001 を false positive とした。再採点の JSON は一致した。ANG-002 は指摘として採点していない。履歴は `reports/phase19/step6h-adjudication.json`。

空の findings は ANG-001、ANG-003、ANG-004、ANG-006、ANG-007、ANG-009、ANG-010 である。Step 6G の確定値 0.5556 / 0.5 / 0.5263 との数値比較は、この回が未測定のため確定値としては置かない。

Windows の Python 3.13.12 で `python -m unittest discover -s tests` を実行し、199 件が OK だった。所要 316.663 秒。
