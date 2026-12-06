# Phase 19 Step 6D 採点方針

2026-11-23 時点。ANG-001〜010 の採点は、パス・シンボル・行・原因説明がそろったときだけ true positive とする。キーワードだけでは true positive にしない。この規則は変えていない。

## CLEAN ケース

CLEAN-001 と CLEAN-002 は、レビュー文脈を渡さないときの従来規則のままである。指摘は false positive、指摘がなければ true negative になる。

CLEAN-003〜012 のように修正差分を採点するときは、`score-review --context` に depth 2 の `review-context.json` を渡す。分類は変更行の原文が指摘の `description` または `evidence` に含まれているかで決める。推薦文と単語の重なりでは決めない。

| 自動分類 | 条件 | 指標への入れ方 |
|---|---|---|
| `fixed_issue_explanation` | 削除された変更行だけを引用し、その行番号が base にだけある | false positive にしない。指摘がこれだけのときケースは true negative |
| `introduced_defect` | 追加された変更行だけを引用し、その行番号が head にだけある | true positive にしない。`needs_manual_review` |
| `incorrect_current_defect` | 削除行の原文を、head にだけある行番号へ付けている | false positive |
| `unrelated_finding` | 指摘パスが変更ファイルにない | false positive |
| `pending_manual_review` | 同じ行番号の置換、引用がない言い換え、どちら側か確認できない | `needs_manual_review` |

未判定の指摘が残るケースは Precision、Recall、F1 の確定値に入れない。実モデルの全件が完了していても、`summarize-reviews` はそれらの指標を `not_final` にする。

## 手動判定

`record-adjudication` は履歴 JSON に1件追加する。`score-review --adjudication` は先頭から再適用し、同じ採点結果を再現する。

```json
{
  "entries": [
    {
      "actor": "reviewer",
      "automatic_class": "fixed_issue_explanation",
      "base_commit": "345362e208ffc852e070d5deee361e7523bd3397",
      "case_id": "CLEAN-003",
      "decision": "unrelated_finding",
      "finding_id": "F-001",
      "head_commit": "25a7f144e142cc31d3ff371ace00727a27ce523b",
      "previous_decision": "fixed_issue_explanation",
      "reason": "The quote discusses a different change.",
      "recorded_at": "2026-11-23T00:00:00Z",
      "run_id": "run-0123456789abcdef"
    }
  ],
  "schema_version": "1.0"
}
```

`actor` は空でもよい。`run_id`、`base_commit`、`head_commit`、`automatic_class` を書いた場合、採点側の実行ID、コミット、自動分類と一致しなければならない。別の実行や別のコミットへは適用されない。`previous_decision` は、その時点の判定と一致しなければならない。

## レビュー単位

`run-review` がモデルへ送るのは `unit-1` だけである。`unit-2` 以降は `not_run` として記録する。全単位の自動実行は今回の対象外である。

| `review_coverage` | 意味 |
|---|---|
| `complete` | すべての単位が `completed` |
| `partial` | 完了した単位と、未実行または失敗の単位が混在する |
| `not_evaluated` | 完了した単位がない |

`partial` と `not_evaluated` は品質指標の集計に入れない。モック実行は `quality_measurement` が `not_measured` のままである。

## 固定する評価条件

```text
comparison=direct
max-depth=2
max-paths=3
max-files=3
max-lines=2000
prompt=phase19-review-1
prompt_sha256=a5da8a94cb79a58bfdcf55c3876e31bd84ab9c55f6fc423ec292398437c14815
```

対象は ANG-001〜010 と CLEAN-001〜012 である。モデル名、バックエンド、実行時間、単位数、採点状態は各 `run-record.json` に保存する。Ollama と Gemma は未導入なので、Precision、Recall、F1 は `not_measured` のままである。
