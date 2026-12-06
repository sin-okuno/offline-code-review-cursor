# Cursor実装プロンプト：Phase 19 Step 6D

## 目的

`offline_review` のAIレビュー評価基盤を改善し、実モデルによる品質測定を開始できる状態にする。

今回の対象は次の4項目とする。

1. CLEANケースの採点精度改善
2. 手動判定の保存と再現
3. 複数レビューunitの未レビュー検出
4. 評価条件の固定と回帰テスト

## 前提

- Angular 22 / NgRx、Python 3.13を対象とする。
- ANG-001〜010の不具合ケースが存在する。
- CLEAN-001〜012の正常ケースが存在する。
- CLEAN-003〜012は不具合修正コミットである。
- `run-review`、`score-review`、Ollamaバックエンドは実装済み。
- OllamaとGemma 3 4Bは未導入。
- `--max-paths 3` により全22ケースが入力制限内に収まる。
- 既存192件のテストは成功している。

## Step 1：既存実装の調査

以下を確認する。

- `review_scorer.py`
- `review_runner.py`
- `review_schema.py`
- `review_input.py`
- `review_paths.py`
- `commands.py`

採点処理、実行状態、レビューunit、JSONレポートのデータ構造を整理する。

既存のANGケース採点仕様やCLI互換性を維持する。

## Step 2：CLEANケースの採点改善

CLEAN-003〜012は不具合修正コミットであるため、AIの指摘を次のように分類する。

| 分類 | 意味 |
|---|---|
| `fixed_issue_explanation` | 削除された不具合の修正内容を説明 |
| `introduced_defect` | 修正後に新たな不具合が存在すると指摘 |
| `incorrect_current_defect` | 修正済みの問題が現在も存在すると誤認 |
| `unrelated_finding` | 変更内容と無関係な指摘 |
| `pending_manual_review` | 自動判定できない指摘 |

要件：

- base/headを区別する。
- キーワード一致だけで正誤を確定しない。
- 修正内容の説明をFalse Positiveとして数えない。
- `introduced_defect` は自動的にTrue Positiveにしない。正解データにない実際の不具合の可能性があるため、手動確認を要求する。
- `incorrect_current_defect` と `unrelated_finding` も根拠を確認できない場合は保留する。
- 未判定の指摘が残る場合、最終Precision・Recall・F1を確定値として表示しない。
- ANGケースの既存採点ロジックを維持する。

## Step 3：手動判定機能

自動判定が難しい指摘を人間が確認できる仕組みを追加する。

判定データに以下を保存する。

- ケースID
- 実行ID
- 指摘ID
- 自動分類
- 手動分類
- 判定理由
- 判定日時
- 判定者（任意）
- base/headコミットID

要件：

- JSON形式で保存できる。
- 再読み込み時に同じ採点結果を再現できる。
- 異なる実行ID・コミットの指摘へ判定を誤適用しない。
- 不正なデータを拒否する。
- 判定履歴を追跡できる。

既存CLIに自然に統合できる最小構成を優先する。

## Step 4：複数unitの管理

変更ファイルが4つ以上の場合、`unit-2`以降が生成される可能性がある。

現在の`run-review`は`unit-1`のみをレビューする。

次の全体状態を扱えるようにする。

- `complete`：全unitが正常にレビューされた
- `partial`：一部のunitだけレビュー済み
- `not_evaluated`：レビュー成功unitがない

要件：

- unit総数と各unitの状態を記録する。
- 未実行・失敗・成功を区別する。
- 未レビューunitがある場合、全体を`complete`にしない。
- 既存の単一unit処理を維持する。
- 全unitの自動実行は今回の必須対象外とする。
- 全体状態と品質指標の集計対象が矛盾しないようにする。

## Step 5：評価条件の固定

対象ケース：

- ANG-001〜010
- CLEAN-001〜012

評価設定：

```text
comparison=direct
max-depth=2
max-paths=3
max-files=3
max-lines=2000
```

記録項目：

- ケースID
- base/headコミットID
- モデル名
- バックエンド
- プロンプトSHA-256
- 実行設定
- 実行時間
- レビューunit総数・成功数
- 採点状態

モックと実モデルを区別し、実モデル未実行時はPrecision・Recall・F1を`not_measured`とする。

## Step 6：テスト

次のテストを追加する。

- CLEAN修正説明をFalse Positiveにしない
- 修正済み不具合の誤認
- 新規不具合の判定保留
- base/head取り違え
- 手動判定の保存と再適用
- 異なる実行IDへの誤適用防止
- 1unit成功
- 2unitのうち1unit未実行
- 2unitのうち1unit失敗
- 2unitすべて成功
- 不正なunit状態
- モックと実モデルの指標分離

全テストを実行する。

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests
```

既存192件を含め、全件PASSを必須とする。

## Step 7：ドキュメント

以下を作成または更新する。

- `docs/phase19/step6d-scoring-policy.md`
- `docs/phase19/step6d-implementation-report.md`
- `docs/phase19/operation-guide.md`

採点分類、手動判定の操作方法、unit管理、制約事項を記載する。

## 禁止事項

- Ollama・Gemmaのインストール
- 外部ネットワーク接続
- Git commit・push
- 既存の未コミット変更の破棄
- AIプロンプトへの正解データ混入
- 評価器の合格条件の緩和
- 実測していない指標の生成

## 完了報告

以下を報告する。

1. 変更ファイル一覧
2. CLEANケースの採点方式
3. 手動判定のJSON形式と再現方法
4. 複数unitの状態管理方式
5. 22ケースの入力検証結果
6. 全テスト結果
7. 残課題
8. Step 6Eへ進めるかどうか

実装は既存構造を再利用し、必要最小限の変更とする。
