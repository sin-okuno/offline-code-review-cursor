# Phase 19 Step 6G プロンプト1点の再測定

2026-12-06。WSL `Ubuntu-26.04`、`/usr/local/bin/python3.13`、Ollama 0.40.17、`gemma3:4b`。22ケースすべて `completed`。採点器、パス選択、温度、seed、context length、timeout、max-paths は Step 6F と同じである。

## 変えた一文

プロンプト ID は `phase19-review-2`。SHA-256 は `1ddbce01d4eaa6c0f87e1ee4004e16fca3012cf5c7127a415b2545583fdb06b6`。22件の実行記録がこの値と一致した。

空の findings を返す前に、抜粋の変更行を再確認する文を加えた。空リストは、その変更行が欠陥の原因にならないときだけ返す。Step 6F の `phase19-review-1`（SHA-256 `a5da8a94cb79a58bfdcf55c3876e31bd84ab9c55f6fc423ec292398437c14815`）はその文を持たない。

抜粋へ base と head の見出しを足す変更と、報告行を変更行に結び付ける変更は、この測定には入れていない。レンダラは従来どおり各抜粋に `Revision` を出す。

## 実行

入力は Step 6F の `review-context.json` を再利用した。ANG-001 のスモークは再利用していない。各ケースの前に `/home/review/start-ollama.sh` でサーバーを起動し、終了後に `ollama` を止めて 20 秒待った。開始前のホスト空きメモリは 2014 MB 以上、終了 20 秒後は 1855 MB 以上で、1000 MB を下回って止めたケースは無い。

モデル経過時間の合計は 939.753 秒、最大は ANG-008 の 96.874 秒。WSL の `MemAvailable` 最小は 3413456 kB。`SwapFree` 最小は 2096984 kB（総量 2097152 kB）。

実行中、5秒ごとに `ss -tpn` で `11434` と `ollama` を含む行を記録した。外部アドレスの行は 0 件で、観測できた接続は `127.0.0.1` だけである。サーバーログは `Listening on 127.0.0.1:11434`、`Ollama cloud disabled: true`、llama-server は `--host 127.0.0.1 --offline`。`OLLAMA_REMOTES` には `ollama.com` が残っている。この観測はパケット全体の採取ではない。

プロンプトにケース ID、`expected_finding`、`match_terms`、`ground_truth` は無かった。温度 0、seed 0、context length 4096。CLEAN-003〜012 の採点には analyze の context を渡した。

## ケース

所要秒は `elapsed_seconds`。最終列は、下の手動判定を反映した状態である。

| case | run_id | 指摘 | 自動 | 最終 | 秒 |
|---|---|---:|---|---|---:|
| ANG-001 | `run-19b47cdf6f2b30b1` | 0 | false_negative | false_negative | 38.342 |
| ANG-002 | `run-2f40b4a035582a44` | 1 | needs_manual_review | true_positive | 56.942 |
| ANG-003 | `run-45237a46c6f510c6` | 1 | needs_manual_review | true_positive | 55.757 |
| ANG-004 | `run-2b2e0c38349dafc5` | 1 | needs_manual_review | true_positive | 49.793 |
| ANG-005 | `run-284fca4297276572` | 1 | needs_manual_review | true_positive | 57.234 |
| ANG-006 | `run-66a55f68f1a90df8` | 0 | false_negative | false_negative | 42.356 |
| ANG-007 | `run-d2a1bffd135a5166` | 1 | needs_manual_review | true_positive | 60.334 |
| ANG-008 | `run-7bb855649217c407` | 3 | needs_manual_review | false_negative | 96.874 |
| ANG-009 | `run-a7b04cfbbf21a12c` | 0 | false_negative | false_negative | 32.806 |
| ANG-010 | `run-a868a43b38696bbf` | 0 | false_negative | false_negative | 40.737 |
| CLEAN-001 | `run-7c325a6afbbbf8fd` | 0 | true_negative | true_negative | 17.125 |
| CLEAN-002 | `run-0980cf1d59be8557` | 0 | true_negative | true_negative | 29.732 |
| CLEAN-003 | `run-1dcc4a33d7c5794d` | 0 | true_negative | true_negative | 29.421 |
| CLEAN-004 | `run-9cae83db4d5e8777` | 0 | true_negative | true_negative | 28.990 |
| CLEAN-005 | `run-1d21e6742cee5e54` | 0 | true_negative | true_negative | 33.879 |
| CLEAN-006 | `run-92465591cb72f20f` | 0 | true_negative | true_negative | 29.471 |
| CLEAN-007 | `run-e21e582359ac23e6` | 1 | needs_manual_review | false_positive | 55.181 |
| CLEAN-008 | `run-cd4a82999ce3ec6f` | 0 | true_negative | true_negative | 42.067 |
| CLEAN-009 | `run-d98acb2aacf1590c` | 0 | true_negative | true_negative | 40.447 |
| CLEAN-010 | `run-b5554b6d8b28a469` | 0 | true_negative | true_negative | 30.813 |
| CLEAN-011 | `run-11866c339806baf1` | 0 | true_negative | true_negative | 30.158 |
| CLEAN-012 | `run-6b42622c22e0cee8` | 0 | true_negative | true_negative | 41.294 |

## 手動判定

自動採点は 15 件が決定、7 件が保留、true positive 0、false negative 4 で、Precision、Recall、F1 は `not_final` である。Step 6F の判定履歴は新しい run id に適用していない。

同じ証拠基準で次を記録し、ケースごとの履歴で再採点した。再実行の JSON は一致した。

| case | finding | 判定 | 理由 |
|---|---|---|---|
| ANG-002 | F-001 | true_positive | 引用は `state.beacons.push` と `return state` で、行43は一次範囲 40-43 に入る |
| ANG-003 | F-001 | true_positive | 引用 `return state.notice` は `selectBeaconName` の欠陥行で、報告行12はその宣言行 |
| ANG-004 | F-001 | true_positive | 引用は `ofType(saveBeacon)` と navigate で、影響は保存未成功でも遷移する |
| ANG-005 | F-001 | true_positive | 引用は status 0 と message `network` の失敗 action |
| ANG-007 | F-001 | true_positive | 引用は `loadBeaconDetail` に `fallbackId` を渡す行。報告行34は別関数の閉じ括弧 |
| ANG-008 | F-001 | false_positive | 失敗時にも遷移するとしており、成功 action が無く一覧が古いままになる欠陥とは別 |
| CLEAN-007 | F-001 | false_positive | 引用の `error.status` は戻した正しい失敗処理で、`of` が observable を返すこと自体は欠陥ではない |

ANG-008 の F-002 と F-003 は自動の false positive のままである。履歴は `reports/phase19/step6g-adjudication.json`。

## 確定値と Step 6F との比較

目標の Precision 0.8 と Recall 0.8 には届いていない。`operational_proof` は false。この件数の標本は本番投入の証明にはならない。`summarize-reviews` に context 行を渡していないため、サマリーの `sample_size` は 0、カバレッジ欄は `N/A` である。

| 指標 | Step 6F 確定値 | Step 6G 確定値 |
|---|---:|---:|
| true positive | 3 | 5 |
| false negative | 7 | 5 |
| false positive 指摘 | 10 | 4 |
| Precision | 0.2308 | 0.5556 |
| Recall | 0.3 | 0.5 |
| F1 | 0.2609 | 0.5263 |
| clean ケースの false positive 率 | 0.25 | 0.0833 |
| clean ケースあたりの false positive 指摘 | 0.5 | 0.0833 |

空の findings が残った欠陥ケースは ANG-001、ANG-006、ANG-009、ANG-010 の4件である。Step 6F で空だった ANG-007 は、今回の引用が欠陥行と一致し true positive になった。

成果物は `reports/phase19/step6g-automatic-summary.json` と `reports/phase19/step6g-adjudicated-summary.json`。

Windows の Python 3.13.12 で `python -m unittest discover -s tests` を実行し、199 件が OK だった。所要 235.493 秒。標準エラーには、モデル未指定、JSON 不正、検証出力が context を置き換える、という既存の失敗メッセージが出る。
