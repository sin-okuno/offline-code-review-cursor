# Phase 19 Step 6E 導入記録

2026-11-23 に、調査後の3件の許可に基づいて WSL `Ubuntu-26.04` へ Ollama を導入し、公開タグ `gemma3:4b` を登録した。導入先はユーザー `review` のホーム配下である。systemd ユニットは作っていない。Windows 側の Ollama は使っていない。`curl | sh` は使っていない。

## Ollama

| 項目 | 実測 |
|---|---|
| 配布物 | `ollama-linux-amd64.tar.zst` |
| 入手元 | `https://github.com/ollama/ollama/releases/download/v0.40.17/ollama-linux-amd64.tar.zst` |
| サイズ | 1545470208 バイト |
| SHA-256 | `1df9d6228bac5a22e420b242708c0d10e5b886db97bab99d446a41760f4e79af` |
| 照合 | 公開 `sha256sum.txt` と `sha256sum -c` が `OK` |
| アーキテクチャ | Linux x86_64 |
| バージョン | 0.40.17。クライアント表示、サーバーログ、`/api/version` が一致 |
| ライセンス | タグ `v0.40.17` の `LICENSE` は 1058 バイトで、先頭行は `MIT License` |
| 展開先 | `/home/review/.local`。実行ファイルは `/home/review/.local/bin/ollama` |
| 保管 | 検証済みアーカイブは `/home/review/ollama-linux-amd64.tar.zst` に残している |

展開には Ubuntu の `zstd` `1.5.7+dfsg-3` を使った。このパッケージ導入以外の一括更新はしていない。アーカイブ内の `lib/ollama` には同梱ライブラリのライセンスファイルがある。

## 待受

起動スクリプトは `/home/review/start-ollama.sh` である。設定は次のとおり。

- `OLLAMA_HOST=127.0.0.1:11434`
- `OLLAMA_MODELS=/home/review/.ollama/models`
- `OLLAMA_NO_CLOUD=true`

`ss` の待受は `127.0.0.1:11434` のみで、プロセスは `ollama` だった。`0.0.0.0` 待受、LAN 公開、ポートフォワード、プロキシは設定していない。サーバーログは `Listening on 127.0.0.1:11434 (version 0.40.17)` と `Ollama cloud disabled: true` を記録した。同じログの設定一覧には `OLLAMA_REMOTES` として `ollama.com` が残っている。

停止は、このスクリプトから起動した `ollama` プロセスを終了する。WSL の既存サービスや `~/.wslconfig` は変更していない。

`OLLAMA_NO_CLOUD=true` はクラウド機能を無効にした記録である。通信の遮断はパケット観測をしていないため、確認できていない。モデル取得そのものは、許可された外部通信でレジストリへ接続している。

## Gemma 3 4B

登録タグは、公開ライブラリに存在した `gemma3:4b` である。仮のタグは付けていない。`ollama list` は `gemma3:4b`、短い ID `68ceab7e468a`、サイズ 3.4 GB を表示した。

ローカルマニフェスト `/home/review/.ollama/models/manifests/registry.ollama.ai/library/gemma3/4b` の内容は次のとおり。

| 対象 | SHA-256 | サイズ |
|---|---|---|
| ネストしたマニフェスト層 | `68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7` | 1282 |
| config | `4bf7b0a45f1af5d9f6f8b847044d8379eef6b36f3ca8b4dcc63a8dfed7426e53` | 144 |
| 重み | `f06e91e18fc74295d0c781bf91622508c75655e2c18ed869d52447ffe1e667e1` | 2499012288 |
| projector | `7a50f9607a47389c028f2598c1f2d3e23b61913b4ce3c4a9eaaca62de1b9e098` | 851251104 |
| ライセンス層 | `dd084c7d92a3c1c14cc09ae77153b903fd2024b64a100a0cc8ec9316063d2dbc` | 8432 |

重みと projector のファイルを `sha256sum` で再計算し、マニフェストの値と一致した。`/api/show` の応答に `digest` フィールドは無く、`run-review` の `model_digest` は空になる。上の表がローカル実体のダイジェストである。

`/api/show` とマニフェストが示したモデル属性:

- family `gemma3`、format `gguf`、runner `llamacpp`
- `parameter_size` `3.9B`、`general.parameter_count` `3880101888`
- `quantization_level` `Q4_K_M`
- `general.architecture` `gemma3`、`gemma3.context_length` `131072`
- capabilities `completion` と `vision`
- `parent_model` と各層の `from` は `dhiltgen/gemma3:4b-it-q4_K_M-llamacpp`
- モデル同梱パラメータは `stop <end_of_turn>`、`temperature 1`、`top_k 64`、`top_p 0.95`
- ライセンス本文は 8432 文字で、先頭は `Gemma Terms of Use`、最終更新日は February 21, 2024

レビュークライアントは温度を 0 に固定して送る。モデルカードの temperature 1 は、その要求では使わない。メタデータの context length は 131072 だが、このマシンの WSL メモリは合計 7.6 GiB なので、スモークでは明示した 2048 と 4096 だけを使った。
