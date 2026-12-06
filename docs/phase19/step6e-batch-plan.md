# Phase 19 Step 6E 22ケース実測の計画

この文書は実行計画である。22ケースの一括実行はしていない。ANG-001 のスモークは `step6e-smoke-test.md` に記録済みで、ここでは再実行しない。

## 固定する条件

全ケースで次を変えない。

- 配布: WSL `Ubuntu-26.04` の Ollama 0.40.17、待受 `127.0.0.1:11434`、`OLLAMA_NO_CLOUD=true`
- モデルタグ: `gemma3:4b`
- クライアント: `/usr/local/bin/python3.13`、`PYTHONPATH=src`、`--backend ollama`
- 推論: temperature 0、`--seed 0`、`--context-length 4096`、`--timeout 300`、`--max-output-tokens` は付けない
- プロンプト: `phase19-review-1`、SHA-256 `a5da8a94cb79a58bfdcf55c3876e31bd84ab9c55f6fc423ec292398437c14815`
- 抽出: `--comparison direct`、`--max-depth 2`、`--max-paths 3`。1ユニットの上限は3パス、2000行
- ケース: ANG-001〜010 と CLEAN-001〜012。各ケースの base と head は、そのケース JSON の `base_revision` と `buggy_revision`
- 正解、ケース ID、`expected_finding`、`match_terms` はプロンプトへ入れない。`run-review` に `--ground-truth` は無い

モデルへ送る前に、各ケースで変更行の保持、パス数、行数、リビジョン一致、ブロッキング警告を確認する。欠陥ケースは必須コンテキスト充足率も確認する。条件を外れた入力は送らず、そのケースは未評価にする。

## ケースごとの記録

出力はリポジトリ外の `output/phase19/step6e/batch/<case-id>/` に分ける。各ケースで次を残す。

- `run-record.json` の `status`、`reason`、`parsed`、`elapsed_seconds`、`review_coverage`
- findings の JSON 妥当性。妥当な完成応答だけが `findings.json` を持つ
- 実行中に観測した MemAvailable の最小値と、`ollama ps` の SIZE / PROCESSOR
- 手動判定待ちの件数。`needs_manual_review`、`pending_manual_review`、`introduced_defect` は未決である

タイムアウト、接続失敗、不正 JSON、モデル未導入は `not_evaluated` とする。`findings.json` を空配列で埋めない。未評価のケースが1件でもあれば、成功したケースだけで全体指標を確定しない。

## 採点

`score-review` はモデル呼び出しの後に行う。CLEAN-003〜012 には analyze の context を `--context` で渡し、削除行の引用を修正説明として扱う。修正説明は false positive にしない。追加行の引用は手動判定待ちのままにし、true positive へ自動昇格しない。言い換えは `pending_manual_review` のままにする。

未決の指摘が残る間、全体の Precision、Recall、F1 は `not_final` とする。`unit-2` 以降が `not_run` のケースは `review_coverage` が `partial` であり、レビュー全体を `complete` にしない。品質指標へ入れない。

ANG-001 のスモークは、同じ設定で空の findings を返し、1件の判定は `false_negative` だった。一括実行時に ANG-001 を同じ設定で取り直す場合は、新しい出力ディレクトリを使い、スモークの記録は上書きしない。
