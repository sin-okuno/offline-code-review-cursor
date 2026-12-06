# 新人向け導入手順

この手順は、ローカルの commit からレビュー下書きを1件作るところまでを、初めての人が順に実行するためのものです。できた指摘は手がかりです。レビューの合否、マージの可否、欠陥の有無の証明には使いません。

初日は、内容をすでに知っている小さい変更を1件だけ扱います。4ファイルを超える変更、2000行を超える変更、submodule や LFS を含む変更は、担当者に確認してからにしてください。

作業はすべて、Ollama が動いているのと同じ WSL `Ubuntu-26.04` の中で行います。Windows の PowerShell や Windows の Python から `127.0.0.1` へ接続しても、WSL の Ollama には届きません。

## この手順で使う値

| 項目 | 値 |
|---|---|
| Python | `/usr/local/bin/python3.13`（3.13 であること） |
| モデル | `gemma3:4b` |
| 待受 | `http://127.0.0.1:11434` |
| 比較 | 担当者が指定した `direct` または `merge-base` |
| 依存の深さ | `--max-depth 2` |
| 1回のモデル入力 | `--max-paths 3`（3パス、2000行まで） |
| 待ち時間 | `--timeout 300`（単位ごとに最大300秒） |
| コンテキスト長 | `--context-length 4096` |
| seed | `--seed 0` |
| プロンプト | `phase19-review-2` |

`direct` は、指定した base の commit から head の commit までをそのまま比べます（two-dot）。`merge-base` は、2つの commit の分岐点から head までを比べます（three-dot）。どちらを使うかは担当者が指定します。指定が無いときは、この手順を始めません。

測定済みの品質は、合成の Angular / NgRx 22件に対する Precision 0.5556、Recall 0.5、F1 0.5263 です。目標の 0.8 には届いていません。この数値は、今日レビューするリポジトリの結果ではありません。

## 始める前に担当者へ確認すること

次が揃ってからコマンドを実行します。

1. レビューしてよいリポジトリである。
2. 比べる2つの commit が、すでにローカルにある。このツールは fetch、clone、pull、push をしない。
3. 比較方法が `direct` か `merge-base` か、担当者が指定している。
4. 出力を置く場所が、レビュー対象リポジトリの外である。
5. モデル `gemma3:4b` は、この WSL に登録済みである。この手順ではモデルをダウンロードしない。
6. 同じマシンで、他の人が Ollama を使っていない。

出力には差分が入ります。チャット、メール、Cursor、共有フォルダへは送りません。`output/` は Git の管理対象外です。ここにできたファイルを commit しません。

## 1. 作業場所を決める

WSL のターミナルを開きます。ツールのリポジトリを `TOOL_REPO`、レビュー対象を `TARGET_REPO` とします。対象がこのツール自身のときは、出力先をそのリポジトリの外に変えてください。別のリポジトリを見るときは、このツールの `output/` を使えます。

```bash
cd "$TOOL_REPO"
export PYTHONPATH=src
PY=/usr/local/bin/python3.13
OUT="$TOOL_REPO/output/introduction"
```

Python を確認します。

```bash
"$PY" --version
```

表示が `Python 3.13` で始まれば次へ進みます。`/usr/bin/python3` は Ubuntu 26.04 では 3.14 なので使いません。3.13 以外のときは担当者に連絡して、ここで止めます。

## 2. 空きメモリを見てから Ollama を起動する

```bash
free -m
```

`available` が 1000 未満のときは起動しません。他の作業が終わるのを待つか、担当者に連絡します。

このマシンの起動スクリプトは `/home/review/start-ollama.sh` です。次の環境で `ollama serve` を起動します。

- `OLLAMA_HOST=127.0.0.1:11434`
- `OLLAMA_MODELS=/home/review/.ollama/models`
- `OLLAMA_NO_CLOUD=true`

```bash
bash /home/review/start-ollama.sh
```

`0.0.0.0` では待受しません。ポート転送もしません。`OLLAMA_NO_CLOUD=true` を付けても、外部通信が無いことの証明にはなりません。隔離は OS 側の設定です。

起動後、別の端末を開かずに、同じ WSL で事前確認を実行します。

```bash
mkdir -p "$OUT"
"$PY" -m offline_review field-preflight \
  --output "$OUT/field-preflight.json" \
  --require-listener
echo "exit=$?"
"$PY" -c "import json; p=json.load(open('$OUT/field-preflight.json')); print(p['python_supported'], p['ready_for_model'], p['listener']['proof_of_isolation'])"
```

進めてよい状態は、終了コード `0`、表示が `True True False` のときです。最後の `False` は正常です。待受に応答したことと、通信が隔離されていることは別です。

終了コードが `2` のときはレビューへ進みません。Python が 3.13 でないか、この WSL の `127.0.0.1:11434` が応答していません。Windows 側で起動した Ollama は、ここからは使えません。

## 3. 比べる commit を40文字で控える

対象リポジトリの中では、ローカルの commit を読むコマンドだけを実行します。`fetch`、`pull`、`clone`、`push` は入れません。commit がローカルに無いときは、承認済みの Git クライアントを使う人に取得を依頼し、この手順を止めます。

担当者から渡された base と head を、40文字の commit id にします。

```bash
BASE_SHA=$(git -C "$TARGET_REPO" rev-parse --verify "${BASE}^{commit}")
HEAD_SHA=$(git -C "$TARGET_REPO" rev-parse --verify "${HEAD}^{commit}")
printf '%s\n%s\n' "$BASE_SHA" "$HEAD_SHA"
```

どちらも40文字の十六進数であることを確認します。ブランチ名のまま `analyze` へ渡すと、後のプロンプト作成が拒否されることがあります。

変更の大きさを見ます。

```bash
git -C "$TARGET_REPO" diff --stat "$BASE_SHA" "$HEAD_SHA"
```

ファイル数が多い、または差分の意味が自分で説明できないときは、担当者に見せてから続けます。このコマンドはローカルのオブジェクトを読むだけで、リモートへは接続しません。

## 4. コンテキストを作る

`analyze` は対象リポジトリを変更しません。Git オブジェクトを読み、出力先へ `review-context.json` と `review-context.md` を書きます。対象リポジトリのテスト、ビルド、hook、LFS の smudge、submodule の取得、外部 diff は実行しません。

初日の上限は、測定時と同じ値を明示します。

```bash
"$PY" -m offline_review analyze \
  --repo "$TARGET_REPO" \
  --base "$BASE_SHA" \
  --head "$HEAD_SHA" \
  --output "$OUT/analyze" \
  --comparison direct \
  --max-depth 2 \
  --max-files 40 \
  --max-bytes 1048576 \
  --max-lines-per-excerpt 200 \
  --max-total-lines 2000
```

担当者が `merge-base` と指定したときだけ、`--comparison direct` を `--comparison merge-base` に変えます。

終了コードが `0` であることを確認し、`"$OUT/analyze/review-context.md"` を開きます。次をメモします。

- `analysis_complete`
- `partial_reasons`
- submodule と LFS pointer の件数
- Angular の解析が `partial` または `out_of_scope` であること

`partial_reasons` がある実行は、見えていない変更が残っています。その旨をあとで報告に書きます。TypeScript と Angular の解析は字句抽出です。`candidate` の依存は、確認済みの欠陥ではありません。

## 5. 下書きを1件作る

モデルへの送信は、このコマンドだけが行います。接続先は `http://127.0.0.1:11434` です。正解データ、ケース ID、期待する指摘文は渡しません。`--case-id` も付けません。

```bash
"$PY" -m offline_review run-review \
  --context "$OUT/analyze/review-context.json" \
  --output "$OUT/review" \
  --backend ollama \
  --model gemma3:4b \
  --timeout 300 \
  --context-length 4096 \
  --seed 0 \
  --max-paths 3
echo "exit=$?"
```

1単位が数分かかることがあります。300秒を超えた単位は失敗です。失敗を、指摘ゼロとして扱ってはいけません。単位が複数あるときは、1つ終わってから次の単位が始まります。

結果の状態を表示します。

```bash
"$PY" -c "import json; r=json.load(open('$OUT/review/run-record.json')); print(r['status'], r['review_coverage'], r.get('reason',''))"
```

| 表示 | 意味 |
|---|---|
| `completed complete` | 作られた単位はすべて最後まで返った |
| `not_evaluated partial` | 一部の単位だけ終わった。残りは未レビュー |
| `not_evaluated not_evaluated` | モデルの下書きは完成していない |

`complete` 以外のときは、変更の一部がモデルに渡っていません。`reason` が `timeout`、`backend_error`、`parse_error`、`too_many_files`、`unreviewed_units` のいずれでも、指摘が空だったことにはなりません。

ファイルの位置は次のとおりです。

- `$OUT/review/field-notice.md`
- `$OUT/review/findings.json`（`unit-1`）
- `$OUT/review/units/unit-2/findings.json` 以降（単位があるとき）
- `$OUT/review/run-record.json`

## 6. サーバーを止めてメモリを確認する

読み始める前に、起動した `ollama` プロセスを止めます。連続稼働はホストの空きメモリを不足させます。

```bash
pkill -x ollama
sleep 30
free -m
```

`available` が 1000 未満のままなら、次のレビューは始めません。同じマシンの他の Ollama を止めてよいか不明なときは、`pkill` の前に担当者へ確認します。

停止の確認:

```bash
"$PY" -m offline_review field-preflight \
  --output "$OUT/field-preflight-after.json" \
  --require-listener
echo "exit=$?"
```

サーバーが止まっていれば終了コードは `2` です。`0` のままなら、まだ `127.0.0.1:11434` が応答しています。

## 7. 自分で差分と突き合わせる

読む順番を固定します。

1. 手順3の `git diff --stat` と、必要なら `git diff "$BASE_SHA" "$HEAD_SHA"` で、変更された行を自分で見る。
2. `$OUT/review/field-notice.md` を最後まで読む。
3. `run-record.json` の `status` と `review_coverage` を見る。
4. `findings.json` と、`units/` 以下の各 `findings.json` を開く。
5. 指摘ごとに、書かれたファイルの行を差分で確認する。引用と説明が逆になっていることがある。
6. 指摘が空でも、変更行をもう一度見る。空の findings は、モデルが欠陥なしと答えて完了した記録であり、欠陥が無いことにはならない。
7. 正常な修正や、いったん壊して戻したコードが、欠陥として書かれることがある。

指摘を採用するときは、自分の言葉で「どの行が、なぜ問題か」を説明できる状態にします。説明できない指摘は、未確認として担当者へ渡します。

`score-review` は、正解データがある評価専用です。現場の結果には実行しません。

## 8. 担当者への報告に書くこと

次の7項目を、出力ファイルを添付せずに文章で残します。差分、`findings.json`、`review-input.md` は貼りません。

1. 対象リポジトリの識別名と、base / head の40文字の commit id。
2. `--comparison` に使った `direct` または `merge-base`。
3. `status` と `review_coverage` と `reason`。
4. `field-notice.md` に出ていた `partial_reasons`、submodule 件数、LFS pointer 件数。
5. 単位の数と、未完了の単位があればその id。
6. 自分で差分と一致すると確認した指摘の件数と、保留にした件数。
7. 空の指摘だった場合でも、変更行を自分で読んだこと。

「指摘がゼロ件なので問題なし」とは書きません。`complete` 以外の実行を「レビュー完了」とも書きません。

## 止める条件

次のどれかに当たったら、コマンドを重ねず、担当者に状態を伝えます。

- `field-preflight` が終了コード `2` になった。
- `available` メモリが 1000 MB 未満である。
- `analyze` または `run-review` が 0 以外で終わった。
- `review_coverage` が `complete` 以外である。
- `reason` が `timeout`、`parse_error`、`backend_error`、`too_many_files`、`unreviewed_units` である。
- 出力先を、レビュー対象リポジトリの中に作りそうになった。
- 差分や指摘を、チャットや共有場所へ貼りそうになった。

## 初日の完了チェック

- [ ] WSL `Ubuntu-26.04` の `/usr/local/bin/python3.13` で実行した
- [ ] 起動前の `available` が 1000 MB 以上だった
- [ ] `field-preflight --require-listener` が終了コード 0 で、`proof_of_isolation` は `false` だった
- [ ] base と head は40文字の commit id で、比較方法は担当者の指定どおりだった
- [ ] 出力先は対象リポジトリの外だった
- [ ] `run-review` のあとで `ollama` を止め、30秒後に空きメモリを確認した
- [ ] 差分を自分で読み、そのあと `field-notice.md` と各単位の `findings.json` を読んだ
- [ ] 空の指摘を、欠陥なしとして報告していない
- [ ] 出力をリポジトリへ commit せず、外部へ送っていない
