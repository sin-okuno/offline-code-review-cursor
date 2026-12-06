# オフラインのコードレビュー CLI

`src/offline_review` は、指定した commit を解決し、`review-context.json` と `review-context.md` を書きます。古い行範囲と新しい行範囲、影響を受ける Python の定義、ファイル単位の import 候補が入ります。import の起点ごとに `--python-root` を渡します。`--cache` は任意です。コマンドの詳細は `docs/usage.md` です。受け入れ確認と、合成の10万行での測定は `docs/validation.md` にあります。

初めて現場で下書きを作る人は、`docs/phase19/introduction.md` の順に進めてください。

## 使い方

1. このフォルダを Cursor のワークスペースとして開きます。
2. `.cursor/rules/` と `docs/` を読みます。
3. プロンプト 01 から 04 は実装済みです。スキャフォールド、Python 解析、堅牢化、キャッシュの各段階の記録です。
4. テストは次のコマンドです。PowerShell では `$env:PYTHONPATH='src'; python -m unittest discover -s tests -v` を実行します。Ubuntu 26.04 では `wsl -d Ubuntu-26.04` のあと、`PYTHONPATH=src python -m unittest discover -s tests -v` を実行します。そちらで使う `python` は CPython 3.13.12 です。
5. Cursor AI に渡すのは、合成データか公開されているソースだけにします。会社のコードと mTLS の秘密情報はアップロードしません。

## 境界

Git の mTLS クライアント認証は、レビューの前に、承認済みの既存 Git クライアントが行います。この CLI が読むのはローカルの Git オブジェクトだけです。設計上オフラインであることと、OS がネットワークを遮断していることは別です。
