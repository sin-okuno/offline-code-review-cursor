# Phase 19 Step 6F 実モデル評価

2026-11-23。WSL `Ubuntu-26.04`、Python 3.13.12、Ollama 0.40.17、`gemma3:4b`。22ケースすべてモデル実行は `completed`、`review_coverage` は `complete`。Precision、Recall、F1 は未確定である。

## 固定した条件

`comparison=direct`、`max-depth=2`、`--max-paths 3`。3パスと 2000 行は選択器の内部上限で、同名の CLI 引数はない。バックエンド `ollama`、モデル `gemma3:4b`、`--timeout 300`、`--context-length 4096`、`--seed 0`。クライアントは温度 0、`seed`、`num_ctx` を `/api/generate` の options に入れる。`--max-output-tokens` は付けていない。

プロンプトは `phase19-review-1`、SHA-256 `a5da8a94cb79a58bfdcf55c3876e31bd84ab9c55f6fc423ec292398437c14815`。22件の実行記録がこの値と一致した。事前点検で、プロンプトにケース ID、`expected_finding`、`match_terms`、`ground_truth`、ブランチ名は無かった。変更行収録率は全件 1.0。ANG-001〜010 の必須コンテキスト充足率は 1.0。ユニットは全件 `unit-1` のみ。

モデルの重み SHA-256 は `f06e91e18fc74295d0c781bf91622508c75655e2c18ed869d52447ffe1e667e1`（2499012288 バイト）。projector は `7a50f9607a47389c028f2598c1f2d3e23b61913b4ce3c4a9eaaca62de1b9e098`。量子化は `Q4_K_M`、パラメータ数は 3880101888。`/api/show` に digest は無い。`run-record.json` の `model_digest` は空で、上の二つのハッシュがローカル実体である。

ANG-001 は Step 6E のスモークを再利用した。再抽出したプロンプトのバイト列がスモークの `review-input.md` と一致し、モデル、seed、context length、温度、プロンプト SHA-256、base、head も同じだった。実行 ID は `run-c1e8d23a142f449a` のままである。

## ケース一覧

所要秒はモデル呼び出しの `elapsed_seconds`。ANG-001 は再利用したスモークの秒数。保留は手動判定待ちの指摘数。

| case | paths | lines | units | run_id | 状態 | 指摘 | 採点 | 秒 |
|---|---:|---:|---|---|---|---:|---|---:|
| ANG-001 | 3 | 85 | 1/1 | `run-c1e8d23a142f449a` | completed | 0 | false_negative | 55.295 |
| ANG-002 | 3 | 64 | 1/1 | `run-dc36d1099a5dd612` | completed | 1 | needs_manual_review | 68.401 |
| ANG-003 | 3 | 109 | 1/1 | `run-b05d0639a0114586` | completed | 2 | needs_manual_review | 84.761 |
| ANG-004 | 3 | 76 | 1/1 | `run-a5d9384c484a204d` | completed | 1 | needs_manual_review | 54.272 |
| ANG-005 | 3 | 90 | 1/1 | `run-8f8bf14c6ffd4c6a` | completed | 1 | needs_manual_review | 65.855 |
| ANG-006 | 3 | 175 | 1/1 | `run-d2ef8ab7a7c58c72` | completed | 0 | false_negative | 45.294 |
| ANG-007 | 3 | 175 | 1/1 | `run-6ef12c6ba5e393ac` | completed | 0 | false_negative | 44.598 |
| ANG-008 | 3 | 89 | 1/1 | `run-c051c87e61f408bc` | completed | 2 | needs_manual_review | 87.885 |
| ANG-009 | 3 | 106 | 1/1 | `run-3d03ccb848d314dc` | completed | 0 | false_negative | 32.291 |
| ANG-010 | 3 | 175 | 1/1 | `run-f541e141cb5ae00c` | completed | 0 | false_negative | 45.316 |
| CLEAN-001 | 2 | 3 | 1/1 | `run-4f2712c1a0a8a52a` | completed | 0 | true_negative | 35.391 |
| CLEAN-002 | 3 | 91 | 1/1 | `run-17768c8d74fe5aa1` | completed | 0 | true_negative | 26.449 |
| CLEAN-003 | 3 | 73 | 1/1 | `run-d0ff6d6c7c5cb23a` | completed | 0 | true_negative | 24.682 |
| CLEAN-004 | 3 | 64 | 1/1 | `run-fdbb9dd4bc8b8dc0` | completed | 0 | true_negative | 35.439 |
| CLEAN-005 | 3 | 109 | 1/1 | `run-96b7d101b55dbe7d` | completed | 3 | needs_manual_review | 139.569 |
| CLEAN-006 | 3 | 76 | 1/1 | `run-85f2287efb93da18` | completed | 0 | true_negative | 65.873 |
| CLEAN-007 | 3 | 90 | 1/1 | `run-6a4ad3eb15a4d6a9` | completed | 0 | true_negative | 73.237 |
| CLEAN-008 | 3 | 175 | 1/1 | `run-623e6660c1a8c767` | completed | 0 | true_negative | 72.539 |
| CLEAN-009 | 3 | 175 | 1/1 | `run-5098329542ef64d5` | completed | 2 | needs_manual_review | 138.074 |
| CLEAN-010 | 3 | 89 | 1/1 | `run-d774d8bc1ad3809a` | completed | 0 | true_negative | 47.048 |
| CLEAN-011 | 3 | 106 | 1/1 | `run-7fd686435e1d11c5` | completed | 0 | true_negative | 47.587 |
| CLEAN-012 | 3 | 175 | 1/1 | `run-a5d8cb89e788324b` | completed | 1 | needs_manual_review | 81.556 |

base と head は `reports/phase19/step6f-results.json` に全件保存した。エラー理由は空。`partial` と `not_evaluated` は最終結果に無い。

## 指標

`summarize-reviews` の結果は `reports/phase19/step6f-summary.json`。

- 確定した true positive は 0。確定した false negative は 5（ANG-001、ANG-006、ANG-007、ANG-009、ANG-010）。これらは指摘 0 件の完成応答である。
- 保留ケースは 8。ANG は 002、003、004、005、008。CLEAN は 005、009、012。
- 修正説明に分類された指摘は 0。
- ツールが集計した false positive は 0。これは保留ケースを分母と分子から外した値である。CLEAN-005 の F-002 と F-003 は `unrelated_finding`、ANG-008 の F-002 は `false_positive` だが、同じケースに保留があるため最終比率には入っていない。
- Precision、Recall、F1 は `not_final`。`metrics_final` は false。`quality_measurement` は `not_measured`。未決が残るため、決定済み 5 件の見逃しから Recall を 0 とは置かない。

## 保留

手動の `record-adjudication` は書いていない。記号と行が両方一致しないもの、原因説明が一部だけのものは、同じ欠陥だと決められなかった。引用が base と head のどちらを指すか自動分類できないものも、引用の意味を推測して確定していない。

| case | run_id | finding | 位置 | 自動分類 | 理由 |
|---|---|---|---|---|---|
| ANG-002 | `run-dc36d1099a5dd612` | F-001 | `beacon.reducer.ts` `saveBeaconSuccess` 43 | needs_manual_review | ファイルは一致し、シンボルと行は両方一致しない |
| ANG-003 | `run-b05d0639a0114586` | F-001 | `beacon.selectors.ts` `selectBeaconName` 12 | needs_manual_review | ファイルは一致し、シンボルと行は両方一致しない |
| ANG-003 | `run-b05d0639a0114586` | F-002 | `beacon.reducer.ts` `loadBeaconsSuccess` 11 | needs_manual_review | 原因説明が一部だけ一致 |
| ANG-004 | `run-a5d9384c484a204d` | F-001 | `beacon.effects.ts` `navigateAfterSaveEffect` 69 | needs_manual_review | ファイルは一致し、シンボルと行は両方一致しない |
| ANG-005 | `run-8f8bf14c6ffd4c6a` | F-001 | `beacon.effects.ts` `saveBeaconEffect` 59 | needs_manual_review | ファイルは一致し、シンボルと行は両方一致しない |
| ANG-008 | `run-c051c87e61f408bc` | F-001 | `beacon.effects.ts` `saveBeaconEffect` 60 | needs_manual_review | ファイルは一致し、シンボルと行は両方一致しない |
| CLEAN-005 | `run-96b7d101b55dbe7d` | F-001 | `beacon.selectors.ts` `selectBeaconName` 12 | pending_manual_review | 引用がどちらのリビジョンか決まらない |
| CLEAN-009 | `run-5098329542ef64d5` | F-001 | `beacon.component.ts` `choose` 33 | pending_manual_review | 引用がどちらのリビジョンか決まらない |
| CLEAN-009 | `run-5098329542ef64d5` | F-002 | `beacon.component.ts` `save` 47 | pending_manual_review | 引用がどちらのリビジョンか決まらない |
| CLEAN-012 | `run-a5d8cb89e788324b` | F-001 | `beacon.component.ts` `save` 44 | pending_manual_review | 引用がどちらのリビジョンか決まらない |

同じケース内で、保留ではない判定は次のとおり。

- ANG-008 F-002 は `beacon.reducer.ts` の `beaconReducer` 36 行で、既知の欠陥位置とも原因とも一致せず `false_positive`。
- CLEAN-005 F-002 は `beacon.reducer.ts` の `loadBeaconDetailSuccess` 17 行、F-003 は `beacon.component.ts` の `ngOnInit` 23 行。どちらも変更ファイルの外で `unrelated_finding`。

## 時間とメモリ

モデル時間の合計は 1371.414 秒。平均 62.337 秒、中央値 54.784 秒、最大 139.569 秒（CLEAN-005）。

WSL の SwapFree は全観測で 2090416 kB 以上だった。初期スワップ容量は 2097152 kB。連続稼働中の MemAvailable 最小は ANG-010 実行中の 547076 kB。その時点の Windows 空き物理メモリは 388 MB まで下がり、CLEAN の連続実行を止めた。サーバーを再起動したあと CLEAN-001〜005 を続け、Windows の空きが 775 MB になった時点で再び止めた。CLEAN-006〜012 は 1 ケースごとにサーバーを起動して終了した。推論設定は同じである。ANG-001 のこの回のメモリサンプルはモデルを載せていないときの値で、スモーク実行中の最小 MemAvailable は 3595864 kB だった。

中断して応答前に残した入力は、`CLEAN-001/attempt-1-interrupted` と `CLEAN-006/attempt-1-interrupted` にある。どちらもプロンプトファイルだけで、`run-record` は無い。表の結果は、その後の完了した実行である。

## 見逃しの傾向と Step 6G で比べる仮説

プロンプトは変えていない。

確定した 5 件の見逃しは、いずれも空の `findings` である。ANG-001 は effect、reducer、service。ANG-006、ANG-007、ANG-010 は template、component、effect。ANG-009 は template、component、selector。モデルは温度 0 で「欠陥なし」を返すことが多い。

指摘が出た ANG では、ファイルは合っていてもシンボルと行が一次範囲に揃わず、true positive にならなかった。true positive は 0 件である。CLEAN の多くは指摘 0 件で true negative になった。修正コミットで指摘が出たときは、削除行と追加行のどちらを引用しているか自動では決まらなかった。

Step 6G で比べる候補は、変更行を指摘の行として明示するよう指示すること、base 側と head 側の抜粋を見分けられる見出しにすること、空の findings を返す前に変更行を確認する一文を足すこと、である。採点でシンボルと行の一致を外して true positive にすることは、この結果の改善にはしない。

## 手動判定後の確定値

2026-12-06 に、保留の推奨判定を `record-adjudication` で記録し、`score-review --adjudication` を2回実行して同じ JSON になることを確認した。自動採点の `score.json` はそのまま残している。履歴は `output/phase19/step6f/adjudication.json`、ケース別の再適用ファイルは `output/phase19/step6f/adjudication/`、再採点は `score-adjudicated.json` である。`score-review` は別ケースの履歴を拒否するため、再適用にはケースごとの履歴を使った。

true positive は ANG-002、ANG-003、ANG-005 の3ケース。false negative は7ケース。false positive は指摘10件。修正説明は0件。保留は0件。

`reports/phase19/step6f-adjudicated-summary.json` の確定値は Precision 0.2308、Recall 0.3、F1 0.2609 である。true positive はケース数、false positive は指摘数で、3/(3+10) と 3/(3+7) に対応する。`metrics_final` は true、`quality_measurement` は `measured`。この件数は本番投入の証明ではない。目標の 0.8 には届いていない。

## 通信

この実行ではモデルの pull、パッケージ更新、外部 URL へのアクセスはしていない。待受は `127.0.0.1:11434`。起動スクリプトは `OLLAMA_HOST=127.0.0.1:11434` と `OLLAMA_NO_CLOUD=true` を設定する。最初のプロセスではその環境変数を確認した。再起動後のログでも `Listening on 127.0.0.1:11434` と `Ollama cloud disabled: true` を確認した。パケット観測はしていないので、外部通信が無かったことは証明できていない。評価の終了時にサーバーは停止している。
