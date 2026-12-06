# Phase 19 Step 6I 改訂見出しの再測定

2026-12-06。WSL `Ubuntu-26.04`、`/usr/local/bin/python3.13`、Ollama 0.40.17、`gemma3:4b`。採点器と推論設定は Step 6H と同じである。

## 変えた一点

プロンプト ID は `phase19-review-4`。SHA-256 は `21ac6b7f05997de49d7eab102bba466d5ba47566a2ec2955efd88bfaf3e1dfd3`。22件の実行記録がこの値と一致した。

Step 6H の文に、抜粋の見出しが Base revision または Head revision だと伝える一文を足し、各抜粋のラベルをその語にした。報告行を変更行にする文と、空リストの前に変更行を確認する文は残している。

## 実行

入力は Step 6F の `review-context.json`。各ケースの前にサーバーを起動し、終了後に止めて 20 秒待った。終了 20 秒後のホスト空きメモリは 1911 MB 以上だった。モデル時間の合計は 948.514 秒、最大は ANG-003 の 93.143 秒。WSL の `MemAvailable` 最小は 3414928 kB。`SwapFree` 最小は 2092148 kB。

`ss -tpn` の記録に、`127.0.0.1` 以外の `ollama` または `11434` の行は無かった。これはパケット全体の採取ではない。

## 結果

21件は `completed`、ANG-002 は `not_evaluated` である。応答の `line` は文字列 `"43"` で、`parsed` は false、理由は `parse_error` である。false negative には数えない。

`summarize-reviews` は Precision、Recall、F1 を `未測定` として返した。出力 JSON の reason はライブ実行が無いという文面だが、実行記録は 21 件の完了と 1 件の parse_error である。指標は確定値にしない。Step 6G の確定値 0.5556 / 0.5 / 0.5263 との数値比較も確定値としては置かない。

| case | run_id | 実行 | 自動 | 判定後 | 秒 |
|---|---|---|---|---|---:|
| ANG-001 | `run-7e6b0198a345eee8` | completed | false_negative | false_negative | 38.667 |
| ANG-002 | `run-8dc62bf775393025` | not_evaluated | not_evaluated | not_evaluated | 57.071 |
| ANG-003 | `run-11826bb3b2583401` | completed | needs_manual_review | true_positive | 93.143 |
| ANG-004 | `run-47c7219dba7e9d9f` | completed | needs_manual_review | false_negative | 58.853 |
| ANG-005 | `run-59be69872fbf7f44` | completed | needs_manual_review | true_positive | 63.333 |
| ANG-006 | `run-5ac55124a850b65d` | completed | false_negative | false_negative | 43.748 |
| ANG-007 | `run-9955e339aaa53239` | completed | needs_manual_review | true_positive | 67.773 |
| ANG-008 | `run-edd907207079711e` | completed | false_negative | false_negative | 32.261 |
| ANG-009 | `run-6c803ad0a2803200` | completed | false_negative | false_negative | 32.946 |
| ANG-010 | `run-a7d7a779ec493cb8` | completed | false_negative | false_negative | 42.075 |
| CLEAN-001 | `run-231778fbe0bc829a` | completed | true_negative | true_negative | 18.913 |
| CLEAN-002 | `run-f94ddad7d98cb13c` | completed | true_negative | true_negative | 32.195 |
| CLEAN-003 | `run-bced9aa9a40d1457` | completed | true_negative | true_negative | 28.282 |
| CLEAN-004 | `run-4f5b63dd4fc8a320` | completed | true_negative | true_negative | 28.598 |
| CLEAN-005 | `run-db33fac1c3edccde` | completed | true_negative | true_negative | 34.931 |
| CLEAN-006 | `run-e9aa3d55cf36446f` | completed | needs_manual_review | false_positive | 51.507 |
| CLEAN-007 | `run-b53ac68f88d8b643` | completed | true_negative | true_negative | 31.535 |
| CLEAN-008 | `run-a3754ff204b1d532` | completed | true_negative | true_negative | 43.832 |
| CLEAN-009 | `run-5567a1a6353c9ea1` | completed | true_negative | true_negative | 43.768 |
| CLEAN-010 | `run-27a81b66d23e850a` | completed | true_negative | true_negative | 30.347 |
| CLEAN-011 | `run-dbf630c63a96f782` | completed | true_negative | true_negative | 33.156 |
| CLEAN-012 | `run-6b2e11dfe6bdbb81` | completed | true_negative | true_negative | 41.578 |

判定はこれまでの証拠基準で、ANG-003 F-001、ANG-005 F-001、ANG-007 F-001 を true positive とした。ANG-003 F-002 と ANG-004 F-001 と CLEAN-006 F-001 は false positive である。再採点の JSON は一致した。履歴は `reports/phase19/step6i-adjudication.json`。

空の findings は ANG-001、ANG-006、ANG-008、ANG-009、ANG-010 である。

Windows の Python 3.13.12 で `python -m unittest discover -s tests` を実行し、199 件が OK だった。所要 362.979 秒。
