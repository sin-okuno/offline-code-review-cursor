# Phase 19 Step 6D 実装報告

2026-11-23。Ollama と Gemma は導入していない。実モデルの Precision、Recall、F1 は測定していない。Git commit と push は行っていない。

## 変更

- `src/offline_review/evaluation/review_scorer.py` に、CLEAN 修正差分の引用分類と、実行ID・コミットに結び付く手動判定を追加した。
- `src/offline_review/evaluation/review_coverage.py` を追加し、単位ごとの完了、失敗、未実行から全体状態を決める。
- `src/offline_review/evaluation/review_runner.py` は `unit-1` だけをレビューし、残りの単位を `not_run` として `run-record.json` に残す。
- `src/offline_review/evaluation/commands.py` は `score-review --context` と、手動判定の `--run-id`、`--base-commit`、`--head-commit`、`--automatic-class` を受け取る。
- テストは `tests/evaluation/test_review_scorer.py` と `tests/evaluation/test_review_runner.py` に追加した。
- 方針は `docs/phase19/step6d-scoring-policy.md`、操作は `docs/phase19/operation-guide.md` に書いた。

## 22ケースの入力

評価条件は `comparison=direct`、`max-depth=2`、`max-paths=3`、`max-files=3`、`max-lines=2000` で固定している。プロンプトは `phase19-review-1`、SHA-256 は `a5da8a94cb79a58bfdcf55c3876e31bd84ab9c55f6fc423ec292398437c14815` である。

入力制限の確認は既存の `tests.evaluation.test_review_paths.ReviewPathTests.test_fixture_cases_keep_changed_lines_inside_three_paths` が担う。ANG-001〜010 は変更行収録率 1.0、必須コンテキスト充足率 1.0、3パス以下、2000行以下である。CLEAN-001〜012 は変更行を保持し、同じく3パス以下、2000行以下である。今回この選択規則は変えていない。

## 制約

同じ行番号で base と head の文章が入れ替わる変更は、引用がどちらの版を指すか自動では決めない。その指摘は `pending_manual_review` になる。`unit-2` 以降を自動ではレビューしない。実モデルを実行するまでは品質指標を `not_measured` のままにする。
