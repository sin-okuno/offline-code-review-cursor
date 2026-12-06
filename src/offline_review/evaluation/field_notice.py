"""Operator notice written beside every review run.

The notice does not change scores. It states what this run did and did not establish.
"""

from __future__ import annotations

from offline_review.evaluation.review_input import PROMPT_ID
from offline_review.reporters import _write_atomic

MEASURED_PROMPT_ID = "phase19-review-2"
MEASURED_PRECISION = 0.5556
MEASURED_RECALL = 0.5
MEASURED_F1 = 0.5263


def build_field_notice(record: dict[str, object], context: dict[str, object]) -> dict[str, object]:
    """Collect the limits an operator must read before using the findings."""

    coverage = context.get("coverage") if isinstance(context.get("coverage"), dict) else {}
    angular = context.get("angular_context") if isinstance(context.get("angular_context"), dict) else {}
    angular_coverage = angular.get("coverage") if isinstance(angular.get("coverage"), dict) else {}
    units = record.get("review_units") if isinstance(record.get("review_units"), list) else []
    finding_count = int(record.get("finding_count") or 0)
    unit_results = record.get("unit_results") if isinstance(record.get("unit_results"), list) else []
    total_findings = sum(int(item.get("finding_count") or 0) for item in unit_results if isinstance(item, dict))
    if not unit_results:
        total_findings = finding_count
    reasons = coverage.get("partial_reasons") if isinstance(coverage.get("partial_reasons"), list) else []
    return {
        "analysis_complete": coverage.get("analysis_complete") is True,
        "angular_semantic": coverage.get("angular_semantic", "out_of_scope"),
        "document": "field_notice",
        "empty_findings_are_not_proof": total_findings == 0,
        "files_lfs_pointer": int(coverage.get("files_lfs_pointer") or 0),
        "files_submodule": int(coverage.get("files_submodule") or 0),
        "findings_are_unverified_leads": True,
        "measured_f1": MEASURED_F1,
        "measured_precision": MEASURED_PRECISION,
        "measured_prompt_id": MEASURED_PROMPT_ID,
        "measured_recall": MEASURED_RECALL,
        "measured_sample": "synthetic Angular/NgRx ANG-001-010 and CLEAN-001-012",
        "ngrx": angular_coverage.get("ngrx", "partial"),
        "partial_reasons": [str(item) for item in reasons],
        "prompt_id": record.get("prompt_id"),
        "prompt_is_measured_sample": record.get("prompt_id") == PROMPT_ID == MEASURED_PROMPT_ID,
        "quality_applies_to_this_repository": False,
        "review_coverage": record.get("review_coverage"),
        "schema_version": "1.0",
        "score_review_is_not_a_field_decision": True,
        "typescript_semantic": angular_coverage.get("typescript_semantic", "partial"),
        "unit_results": unit_results,
        "units": units,
    }


def write_field_notice(directory, record: dict[str, object], context: dict[str, object]) -> None:
    """Write field-notice.json and field-notice.md into the review directory."""

    import json

    notice = build_field_notice(record, context)
    _write_atomic(directory / "field-notice.json", json.dumps(notice, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    _write_atomic(directory / "field-notice.md", _markdown(notice))


def _markdown(notice: dict[str, object]) -> str:
    lines = [
        "# 現場レビューの読み方",
        "",
        "このファイルはモデル出力の採点を変えません。レビューを合否として使う前に読んでください。",
        "",
        "## この実行",
        "",
        f"- プロンプト: `{notice.get('prompt_id')}`",
        f"- レビュー範囲: `{notice.get('review_coverage')}`",
        f"- 解析完了: `{notice.get('analysis_complete')}`",
        f"- TypeScript の意味解析: `{notice.get('typescript_semantic')}`",
        f"- Angular の意味解析: `{notice.get('angular_semantic')}`",
        f"- NgRx: `{notice.get('ngrx')}`",
        "",
        "単位の状態:",
        "",
    ]
    units = notice.get("units")
    if isinstance(units, list) and units:
        for item in units:
            if isinstance(item, dict):
                lines.append(f"- `{item.get('unit_id')}`: {item.get('status')} {item.get('reason') or ''}".rstrip())
    else:
        lines.append("- 単位の記録がありません。")
    lines.extend(
        [
            "",
            "## 指摘の扱い",
            "",
            "指摘は未確認の手がかりです。引用した行と説明が逆になることがあります。差分のその行を見てから採用してください。",
            "指摘が空でも、欠陥が無いことにはなりません。空の findings は、モデルが欠陥なしと答えて完了した記録です。",
            "正常な変更を欠陥と書くことがあります。戻した正しいコードもその対象です。",
            "`score-review` は正解データがある評価用です。見るファイルはルートの `findings.json`、つまり `unit-1` だけです。現場の合否には使いません。正解が無い実行の自動採点は、このレビューの判定ではありません。",
            "",
            "## 測定との関係",
            "",
            (
                f"測定済みの品質は、合成の Angular / NgRx 22 件に対する `{notice.get('measured_prompt_id')}` の "
                f"Precision {notice.get('measured_precision')}、Recall {notice.get('measured_recall')}、"
                f"F1 {notice.get('measured_f1')} です。"
            ),
            "この数値は、いまレビューしているリポジトリの結果ではありません。目標の 0.8 には届いておらず、本番投入の証明でもありません。",
            "",
            "## 見えていないもの",
            "",
            "TypeScript と Angular は字句抽出です。完全な AST や実行時の呼び出し関係は見ていません。`candidate` の依存は確認済みの欠陥ではありません。",
            "モデルへ送る各単位は 3 パス、2000 行までです。`complete` 以外の範囲は、未レビューの変更が残っています。",
            "このツールは fetch、clone、pull、push をしません。解析する commit は、承認済みの Git クライアントが既にローカルへ取得している必要があります。",
            "Git hook、LFS の smudge、submodule の取得、外部 diff は実行しません。",
        ]
    )
    reasons = notice.get("partial_reasons")
    if isinstance(reasons, list) and reasons:
        lines.append("この context の partial_reasons: " + ", ".join(f"`{item}`" for item in reasons) + "。")
    lines.append(
        f"submodule ファイル数: {notice.get('files_submodule')}。LFS pointer ファイル数: {notice.get('files_lfs_pointer')}。"
    )
    lines.extend(
        [
            "",
            "## 実行環境",
            "",
            "クライアントは、Ollama が待受しているのと同じマシンの Python 3.13 で動かしてください。Windows の 127.0.0.1 と WSL の 127.0.0.1 は別のホストです。",
            "接続先は `http://127.0.0.1:11434` だけです。`OLLAMA_NO_CLOUD` を付けても、外部通信が無いことの証明にはなりません。隔離は OS 側で別途かけてください。",
            "レビュー出力には差分が入ります。`output` はローカルに置き、外部へ送らないでください。",
            "レビューが終わったら `ollama` プロセスを止めてください。サーバーを連続稼働させると、ホストの空きメモリが不足します。次のレビューの前に空きメモリを確認してください。",
            "",
        ]
    )
    return "\n".join(lines)
