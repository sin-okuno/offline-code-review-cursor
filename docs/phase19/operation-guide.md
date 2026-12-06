# Phase 19 の操作

コマンドはリポジトリ直下で実行し、`PYTHONPATH` を `src` にします。モデルのインストールは行いません。既定のバックエンドはネットワーク接続を開きません。WSL では `/usr/local/bin/python` または `python3.13` を使います。Ubuntu 26.04 の `/usr/bin/python3` は 3.14 なので、このプロジェクトでは使いません。

```text
python -m offline_review field-preflight --output output/field-preflight.json --require-listener
python -m offline_review prepare-review --context review-context.json --output DIR
python -m offline_review prepare-review --context review-context.json --output DIR --max-paths 3
python -m offline_review run-review --context review-context.json --output DIR --case-id ANG-001
python -m offline_review run-review --context review-context.json --output DIR --case-id ANG-001 --max-paths 3
python -m offline_review score-review --ground-truth fixtures/phase16/cases/ANG-001.json --findings DIR/findings.json --run-record DIR/run-record.json --output DIR/evaluation.json
python -m offline_review summarize-reviews --score DIR/evaluation.json --run-record DIR/run-record.json --output reports/phase19/summary.json
python -m offline_review record-adjudication --history DIR/adjudication.json --case-id ANG-001 --finding-id F-001 --previous-decision needs_manual_review --decision false_positive --reason "TEXT" --actor NAME
```

`run-review` に `--ground-truth` はありません。既定の `--backend` は `unavailable` で、プロセスを起動しません。`--backend mock` はテスト用で、`--mock-response` が必要です。mock の完了は `quality_measurement` が `not_measured` として記録されます。

接続を開くのは `--backend ollama` だけで、宛先は `http://127.0.0.1:11434` です。`--model` と `--timeout` が必要です。`--seed`、`--context-length`、`--max-output-tokens` は任意で、指定が無いときは要求に入れません。温度は 0 に固定です。クライアントは環境変数のプロキシを無効にし、リダイレクトを拒否します。

現在の製品プロンプトは `phase19-review-2`、SHA-256 は `1ddbce01d4eaa6c0f87e1ee4004e16fca3012cf5c7127a415b2545583fdb06b6` です。これは Step 6G で測定したプロンプトです。Step 6H の `phase19-review-3` と Step 6I の `phase19-review-4` は、1件が `not_evaluated` のまま終わったため、Precision と Recall は未測定です。`run-review` は path selection が作った単位をすべてレビューします。各単位は 3 パス、2000 行までです。出力ディレクトリの `field-notice.md` に、残っている限界が書かれます。現場のレビューの前に `field-preflight` を実行します。操作の要約は `field-use.md`、初めての人の手順は `introduction.md` です。

ローカルサーバーは WSL `Ubuntu-26.04` の `/home/review/.local` にある Ollama 0.40.17 です。`/home/review/start-ollama.sh` は `OLLAMA_HOST=127.0.0.1:11434`、`OLLAMA_MODELS=/home/review/.ollama/models`、`OLLAMA_NO_CLOUD=true` を設定して `ollama serve` を実行します。登録タグは `gemma3:4b` です。停止は、その `ollama` プロセスを終了します。`0.0.0.0` で待受せず、ポートを転送せず、Windows 側の Ollama を宛先にしません。レビューのクライアントは同じディストリビューションの `/usr/local/bin/python3.13` で動かします。Windows の `127.0.0.1` は別のホストです。`OLLAMA_NO_CLOUD=true` は設定されています。この設定は、プロセスが外部接続を開かないことの証明にはなりません。詳細は `step6e-installation.md` です。

`analyze` には 40 文字の commit id を渡します。`case-ang001` のようなブランチ名は、要求した ref として context にコピーされることがあり、プロンプト作成はオブジェクト id 以外の ref をコピーしません。1つのプロンプトは 1 単位です。ソースが 4 ファイル以上、2000 行を超える、または 20 MB を超える単位は `not_evaluated` になります。プロンプト作成はその単位を追加のモデル呼び出しへ分割しません。残りのパスを次の単位へ置くのは、`run-review` の前に行う `--max-paths` です。

`--max-paths 3` は `prepare-review` と `run-review` の任意引数です。省略すると unit-1 はそのまま送られ、深さ 2 の context が 3 ファイルを超えるときはブロックされたままです。指定すると、Git の変更ファイルを先に残し、その次に確認済みの Angular と NgRx の関係を残して、`path-selection.json` を書きます。各レビュー単位は 3 パス、2000 行までです。変更ファイルが 4 つ以上のときは続きが `unit-2` になります。`run-review` は単位ごとに 1 回ずつモデルを呼びます。`analyze` の出力は変わりません。

`score-review` は別の操作です。タイムアウト、解析失敗、入力のブロック、モデル不在は `not_evaluated` のままで、false negative にはなりません。空の `findings` 配列は、欠陥なしと答えて完了した記録であり、採点の対象です。`summarize-reviews` は、すべての実行記録がライブのモデル実行で、すべてのレビュー単位が完了しているとき以外は `未測定` と書きます。ANG-001 のスモーク 1 件では、その要約は 22 件の測定になりません。公開用の要約は、含めた実行がすべてライブで、完了し、確定するまで未測定のままです。接続エラー、HTTP エラー、モデル不在、タイムアウト、リダイレクトの拒否、Ollama の JSON 形でない応答は `not_evaluated` です。空の findings にはなりません。

`run-review` はすべての単位を記録し、単位ごとにレビューします。全部が完了したときだけ `complete`、1つ以上が完了し残りが未完了のときは `partial`、1つも完了していないときは `not_evaluated` です。partial の実行は測定済みのケースではありません。出力直下の `findings.json` は unit-1 です。後続の単位は `units/<unit-id>/` に書かれます。

clean ケースでは、`analyze` の context を `--context` で渡し、採点器が引用文を base と head の変更行と比べられるようにします。削除された行の引用は修正の説明であり、false positive にはなりません。追加されたコードの引用は `needs_manual_review` のままです。head にしか無い行へ、削除されたコードの引用が付いている場合は `incorrect_current_defect` です。変更行を含まない言い換えは未判定のままです。ANG の欠陥採点には、この context を使いません。

人手の判定は `record-adjudication` で記録します。`--actor` は任意です。`--run-id`、`--base-commit`、`--head-commit`、`--automatic-class` がその判定を 1 回の実行へ結びます。`score-review --adjudication history.json` は履歴を再適用します。別の run id や commit の項目は拒否されます。未判定の指摘が残っているあいだ、`summarize-reviews` は Precision、Recall、F1 を `not_final` と報告します。

`evaluate-findings` は従来どおりです。2つの一致句、主パス、主範囲内の行を自動の的中として扱います。`score-review` はそうしません。Phase 19 の true positive には、主パス、主シンボル、主範囲内の行、そして `expected_finding` の原因語が `description` と `evidence` にあることが必要です。その判定に recommendation の文は使いません。同じ欠陥について、それより弱いものは `needs_manual_review` のまま、Precision と Recall から外れます。

公開用の要約は `reports/phase19/summary.json` です。測定済みの品質結果ではありません。
