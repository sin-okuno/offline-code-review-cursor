# オフラインレビュー CLI の使い方

このツールは、ローカルで読み取り専用のコンテキスト抽出です。要求されたリビジョンを commit のオブジェクト id に解決し、その commit 間の差分を取り、変更パス、古い行範囲と新しい行範囲、影響を受ける Python の定義、ファイル単位の import 候補を書きます。Angular のテンプレートとコンポーネントの解析は対象外で、レポートにもその旨が書かれます。

## コマンド

```text
python -m offline_review analyze --repo PATH --base REF --head REF --output DIR --comparison merge-base|direct [--python-root REL ...] [--cache DIR]
```

PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m offline_review analyze --repo PATH --base REF --head REF --output DIR --comparison merge-base --python-root src --cache DIR
```

`--repo`、`--base`、`--head`、`--output`、`--comparison` は必須です。`--python-root` と `--cache` は任意です。`--python-root` は繰り返せます。比較方法、出力先、import の起点、キャッシュディレクトリに、隠れた既定値はありません。

終了コードは次のとおりです。

| 終了コード | 意味 |
| --- | --- |
| 0 | 2つのレポートを書いた。警告で、カバレッジが部分的だと示されることがある |
| 1 | リビジョンの解決、Git の読み取り、または差分の解析に失敗した。レポートは書かない |
| 2 | 呼び出しが不正である。出力ディレクトリがリポジトリの中にある場合を含む |

`--output` は作業ツリーの外、かつ `.git` の外にします。このリポジトリは `output/` を Git の対象外にしています。

レポートは `review-context.json` と `review-context.md` です。JSON スキーマの版は `1.1.0` です。オブジェクトのキーはソートされるので、同じ commit なら同じバイト列になります。phase フィールドは `2-python` です。スキーマ 1.1.0 は、1.0.0 の差分レポートに、影響を受ける Python のシンボルとファイル単位の import 関係を加えています。

## 比較の方式

どちらの方式も、最初に `--base` と `--head` を `git rev-parse --verify <rev>^{commit}` で解決します。その後の diff には、元の ref の文字列ではなく、解決したオブジェクト id を渡します。

`merge-base` は three-dot の比較です。差分の起点は `git merge-base <base> <head>` が返す commit で、差分はその commit から head までです。これは `git diff <base>...<head>` と同じで、履歴が分岐したあと head から到達できる変更です。Git が複数の merge base を見つけたときは、レポートにそれらを列挙し、`git merge-base` が選んだ 1 つの commit で差分を取ります。共通の歴史が無いときは merge base が無く、この方式はエラーで止まります。

`direct` は two-dot の比較です。差分は、解決した base の commit から解決した head の commit までで、`git diff <base> <head>` と同じです。merge base が存在するときは記録しますが、差分の起点にはしません。共通の歴史が無い場合もレポートを作り、`NO_MERGE_BASE` の警告を付けます。

履歴が一直線のときは、base の commit が merge base になるので、2つの方式は同じ差分の起点を選びます。

## レポートに入るもの

変更されたファイルごとに、状態、リネームとコピーの類似度、古いパスと新しいパス、モード、blob id、差分の起点 commit、head の commit、hunk を記録します。hunk は、ヘッダを証拠として、変更された古い行番号と新しい行番号を記録します。削除だけの hunk は、新しい側の行数が 0 で、新しい行番号はありません。追加だけの hunk は、古い側の行数が 0 です。

Git のリネームとコピーの検出は `git diff -M -C` と同じで、`diff.renameLimit=10000` です。`-C` は、同じ差分の中で元ファイルも変更されているコピーを見つけます。`--find-copies-harder` は有効にしません。

次の場合は、通常のソース本文としては扱わず、明示して報告します。

- バイナリファイルには行範囲がありません（`BINARY_FILE`）。
- モード `160000` は submodule の gitlink です。リンク先リポジトリの取得や走査はしません（`SUBMODULE`）。
- モード `120000` はシンボリックリンクです。リンク先はたどりません（`SYMLINK`）。
- Git LFS のポインタヘッダを持つ小さな blob は、ポインタとして報告します。smudge とダウンロードは実行しません（`LFS_POINTER`）。
- 型の変更は状態 `T` です（`TYPE_CHANGED`）。
- `.ts`、`.tsx`、`.html`、`.scss`、`.less`、`.css` は差分だけを残します（`ANGULAR_SEMANTIC_OUT_OF_SCOPE`）。

## Python のシンボルと import

`--python-root` は繰り返せる任意引数です。各値は、リポジトリからの相対ディレクトリで、import の起点になります。`.` はリポジトリのルートです。隠れた起点はありません。この引数を省略しても Python ファイルは解析しますが、モジュール名は付けず、import の宛先も対応付けません（`PYTHON_ROOTS_NOT_CONFIGURED`）。

変更された `.py` ごとに、差分の起点 commit と head の commit から blob を読みます。各側の変更行は、最も狭いクラス、関数、async 関数、またはトップレベルの文へ対応付け、囲んでいるクラスと関数の連鎖も付けます。削除だけの hunk には古い行があり新しい行が無いので、古い側の定義だけが影響ありになります。ネストした関数の qualname は `Outer.method.inner` のようにドットでつなぎます。同じ qualname が重複するときは `@line` を付けます。

構文エラー、デコードできないバイト、NUL バイト、1 MiB を超えるファイルは警告になり、その blob のシンボルは作りません。差分の行範囲は残ります。

import の索引は、差分の起点と head にある、追跡されている通常の `.py` blob をすべて列挙し、各 blob を 1 回解析します。変更ファイルからの外向き import と、そのモジュール名への内向き import を記録します。変更されていないファイルからの import も含みます。確実さは次のとおりです。

| 確実さ | 意味 |
| --- | --- |
| confirmed | 直接の import、または親モジュールの import が、モジュール名が一意なファイルをちょうど 1 つ指している |
| uncertain | パスが複数の起点に一致する、モジュール名を複数のファイルが持つ、名前がサブモジュールか属性かもしれない（`from module import name`）、または呼び出しがリテラルの `import_module` / `__import__` である |
| unresolved | そのモジュール名のファイルが索引に無い、または相対 import がパッケージの外へ出ている。標準ライブラリと第三者パッケージの import は、そのファイルが設定した起点の中に無い限り unresolved |

リテラルでない動的 import には宛先を付けません（`PYTHON_DYNAMIC_IMPORT`）。属性参照、Django のリレーション、関数内の名前束縛は解決しません。重なる起点は、長い方を黙って選ぶのではなく、別々の候補モジュール名として残します。

`--cache` は、リポジトリの外に置く任意のディレクトリです。commit ごとの解析済みシンボルと import 文を、commit id、パーサの版、`--python-root` の並びそのものをキーにして保存します。同じキーの 2 回目は、その commit の列挙と解析を繰り返しません。commit、パーサの版、起点のいずれかが変わると不一致になります。ディレクトリは 64 MiB を上限にし、古い記録から削除します。上限を超える 1 件の記録はそのまま残します。キャッシュには構文の抜粋と import のテキストが入るので、機密として扱います。毎回解析するときは `--cache` を省略します。レポートのバイト列は、キャッシュを使ったかどうかには依存しません。

import の索引は、commit ごとに 1 回の走査です。変更ファイルは、前向きと逆向きの対応表を読みます。変更ファイルの数だけツリーを走査することはありません。ソースのバイトは 32 blob ずつ読み、解析後に捨てます。

`analysis_complete` が true になるのは、レポートに部分カバレッジの理由が無いときだけです。Angular のファイル、バイナリ、submodule、シンボリックリンク、LFS ポインタ、起点の不足、未解決の import、解析の失敗があると false のままです。

インデックスが汚れている、作業ツリーが HEAD と違う、未追跡ファイルがある、のいずれかでは `WORKTREE_DIRTY` が付きます。差分が使うのは解決した commit です。未コミットのファイル内容は読まず、レポートにもコピーしません。

## Git の安全性と残るリスク

CLI が許可する Git の操作は `rev-parse`、`merge-base`、`diff`、`cat-file`、`ls-files`、`ls-tree` です。`clone`、`fetch`、`pull`、`push`、`remote`、`ls-remote`、`submodule`、`upload-pack` は拒否します。diff には `--no-ext-diff` と `--no-textconv` を付けます。Git プロセスは `shell=False` で起動し、`GIT_ASKPASS` などの認証情報の変数を落とした環境を渡します。各コマンドは `protocol.allow=never`、空の `credential.helper`、許可したサブコマンドごとの空の alias、`core.fsmonitor` の解除、`GIT_NO_LAZY_FETCH=1`、`GIT_LFS_SKIP_SMUDGE=1`、空の global と system の config、空の一時ディレクトリを指す `core.hooksPath` も設定します。`-` で始まるリビジョン、制御文字を含むもの、`://` を含むもの、`ext::` を含むものは、Git に渡す前に拒否し、拒否した文字列はエラーへコピーしません。blob の読み取りは `git cat-file` で行い、smudge フィルタは適用しません。Git の標準エラー、構文エラーの抜粋、import の証拠は、URL のユーザー情報、bearer トークン、秘密鍵、`password=` / `secret=` / token の代入を除く処理を通します。

出力ディレクトリは、書く前に解決します。実体が作業ツリーまたは git ディレクトリの中にあるパスは拒否します。すでにシンボリックリンクやジャンクションになっているレポートファイルも拒否します。各レポートは、そのディレクトリの新しい一時ファイルへ書いてから、宛先へリネームします。レポートが保存するのは、パス、blob id、hunk ヘッダ、変更行番号、構文の抜粋、解決したリポジトリのパスです。ファイル本文の全体は保存しません。それでもディレクトリは機密として扱います。不要になったレポートは削除します。このツールはアップロードせず、保存期間も適用しません。

残るリスクは次のとおりです。

- `PATH` 上の `git` 実行ファイルは信頼します。置き換えられた Git のバイナリは、これらのフラグを無視できます。
- リポジトリローカルの設定は、このツールが実行するコマンドについて、hook、外部 diff、textconv、fsmonitor、credential helper、許可した alias、protocol、リネーム上限を上書きします。この CLI の外で使う他の Git ツールは変わりません。組み込みの Git コマンドを alias で置き換えることはありません。空の alias 設定は、重ねた防御です。
- `protocol.allow=never` は、これらのコマンドについて Git の通信を止めます。OS のファイアウォールではありません。Windows や WSL でのネットワーク制御は別の手段です。Git を起動できるよう `HOME` は渡したままです。信頼した Git が、コマンドが要求した場合に認証情報ストアを読むことはあり得ます。これらのコマンドはそれを要求しません。
- 再解析点の確認のあと、リネームの前に出力ディレクトリへ作られたシンボリックリンクが、その隙間で勝つことがあります。このツールはその間のロックを持ちません。
- 会社のリモート認証は、HTTPS のクライアント証明書を含め、レビュー前にリポジトリを取得した承認済み Git クライアントに残します。このツールは証明書も鍵も設定しません。
- `--cache` が無いとき、索引は選択した両方の commit にある通常の `.py` blob をそれぞれ 1 回読みます。そのコストは Python ツリーの大きさに従い、変更ファイル数とツリーの大きさの積にはなりません。`--cache` はその解析を残し、同じ commit、パーサの版、import の起点で当たれば、ツリーの列挙と解析を飛ばします。ファイルごとの解析上限は 1 MiB です。100005 行の合成実行は `docs/validation.md` に記録しています。その実行のキャッシュヒットは速く、ピークメモリは増えました。両方の commit の記録を同時にデコードするためです。

レビュー対象のプロジェクトのスクリプト、hook、テスト、パッケージマネージャは実行しません。ファイル内容は、選択した commit の Git オブジェクトから取ります。

## テスト

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

テストは一時的な Git リポジトリを作ります。会社のリポジトリは読みません。

## トラブルシューティング

`git executable was not found` は、`git` が `PATH` に無いことを意味します。

`cannot resolve revision to a commit` は、ref が無い、または commit までたどれないことを意味します。元の文字列は `git diff` へ渡しません。

`revision must be a local Git revision, not a URL or remote helper` は、引数に `://` または `ext::` が含まれていたことを意味します。このツールはその引数を表示しません。

`refusing to write through a symlink` は、出力ディレクトリ内のレポートパスが再解析点であることを意味します。それを除き、リポジトリの外の通常のディレクトリを選んでください。

`no merge base exists` は、`--comparison merge-base` が three-dot の起点を選べないことを意味します。`--comparison direct` なら、2つの commit の差分は取れます。

`output directory must be outside the repository` または `parse cache directory must be outside the repository` は、そのパスが作業ツリーの中にファイルを作ることを意味します。リポジトリの隣のディレクトリを選んでください。

`The work tree or index differs from HEAD` は警告であり、失敗ではありません。見たい内容が commit 済みの範囲でないときは、レビューの前にローカルの編集を commit するか捨ててください。このツールはその編集を代わりに調べません。
