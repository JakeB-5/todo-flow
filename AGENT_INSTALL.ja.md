# TODO Flow — エージェントのインストールと初回実行

[English](AGENT_INSTALL.md) · [한국어](AGENT_INSTALL.ko.md) · [日本語](AGENT_INSTALL.ja.md) · [简体中文](AGENT_INSTALL.zh-CN.md)

[README](README.ja.md) · [運用](OPERATIONS.ja.md) · [更新](UPDATES.ja.md) · [デモ](DEMO.ja.md)

<!-- translation-source: AGENT_INSTALL.md; source-sha256: 258cc8a94ca48c3413ed428f54c8eb04e355a0016b7b51bf501f91fa6525a18c; status: translated -->

ユーザーが依頼した範囲に従ってください。既存のインストール、設定、許可を再利用します。この文書自体は、作業の実行や変更のランディングを許可するものではありません。許可済みで元に戻せる準備を完了し、不足している判断やユーザー自身が行う必要のある認証だけを尋ねてください。

## 1. 対象と言語を確認する

TODO Flow のチェックアウトと、ユーザーの対象プロジェクトを区別してください。対象の `AGENTS.md`、開発手順、検証コマンド、Git リモート、ベースブランチ、既存スキル、状態設定を読みます。

**主言語はユーザーが選びます。英語（`en`）、韓国語（`ko`）、日本語（`ja`）、簡体字中国語（`zh-CN`）に対応しています。** 既存のプロジェクト言語、または今回の依頼で明示された希望を再利用してください。どちらもなければ、使用する言語をユーザーに尋ねます。回答を待つ間も独立した環境調査は続けられますが、この README の言語から黙って決めないでください。スキルの指示は英語のままです。報告、質問、新しく書く文書は、明示的な指定がない限り選択した言語を使います。

```sh
FLOW_SOURCE='/absolute/todo-flow'
FLOW_PROJECT='/absolute/my-project'
FLOW_STATE="$FLOW_PROJECT/todo"
FLOW_SKILLS="$FLOW_PROJECT/.agents/skills"

git -C "$FLOW_PROJECT" rev-parse --show-toplevel
git -C "$FLOW_PROJECT" status --short
git -C "$FLOW_PROJECT" rev-parse --verify HEAD
```

Claude セッションでは `.claude/skills` を使ってください。別々のシェル呼び出しの間では変数が保持されないことがあるため、再宣言するか絶対パスを使います。`todo/` が別のツールのものなら、上書きせず別の状態ディレクトリを選んでください。既存の変更、Git 履歴、スキルのインストールを保持します。

## 2. ツールと認証を準備する

Python 3.11+、uv、Git、認証済みのコーディングエージェント CLI（**Claude Code (`claude`)**、**Codex (`codex`)**、または **Gemini Antigravity (`agy`)**）を確認します。GitHub PR 連携には認証済み `gh` も必要です。Orca CLI は任意です（起動中は優先使用、なければ標準 `git worktree` で動作）。`todo-flow doctor` で環境を診断します。認証情報は文書・設定・出力に含めないでください。

ソースまたは公開リリース wheel からインストールします：

```sh
cd "$FLOW_SOURCE"
uv sync --frozen
uv tool install .
export PATH="$(uv tool dir --bin):$PATH"
todo-flow --version
trackrun --version
todo-flow doctor
```

公式リポジトリは [https://github.com/JakeB-5/todo-flow](https://github.com/JakeB-5/todo-flow)、リリース成果物とチェックサムは [GitHub Releases](https://github.com/JakeB-5/todo-flow/releases) にあります。

バージョン `2.0.0`（V2）は v1 の読み取り専用 JSON 提案ホストエンジンを廃止し、独立ワークツリー内で直接編集・検証・コミットする直接実行ワーカーと共有の決定論的状態遷移（`todo-flow next`）へ刷新しました。また Claude Code・Codex に加えて **Gemini Antigravity (`agy`)** を標準サポートします。既存の `format: 1` 状態ディレクトリは保護・検出されるため、v1 から移行する際は新しい V2 状態ディレクトリを初期化してください。[アップデートガイド](UPDATES.ja.md)、[ワーカー実行](OPERATIONS.ja.md#worker-context-and-terminal-launchers)、[統合・修復動作](OPERATIONS.ja.md#review-landing-and-completion)を参照してください。

## 3. プロジェクトを設定する

初期化済みなら `STATE/config.json` を再利用してください。実行中に `init` をやり直さないでください。

新規プロジェクトでは実際の値で初期化します：

| 設定 | 取得元 |
|---|---|
| `--repo`, `--state` | 対象 Git ルートと独立した V2 状態ディレクトリ |
| `--language en\|ko\|ja\|zh-CN` | ユーザーが選んだ主要言語 |
| `--base`, 任意 `--github` | ベースブランチと任意の GitHub `OWNER/REPO` |
| `--provider auto\|claude\|codex\|agy\|command` | 既定のコーディングエージェント CLI |
| `--launcher auto\|orca\|git\|headless` | ワークツリー・セッションバックエンド（`auto` は Orca 優先、未導入時は `git worktree`） |
| `--verify` | exact-HEAD 検証用の JSON argv 配列（複数指定可） |
| `--endpoint review\|land\|done` | 完了目標境界（既定 `done`） |

Python プロジェクトの例：

```sh
todo-flow --state "$FLOW_STATE" init \
  --repo "$FLOW_PROJECT" --base main --provider auto --language ja \
  --verify '["python3","-m","unittest","discover","-v"]'
```

## 4. スキルをインストールしてダッシュボードを開く

```sh
# Claude Code (.claude/skills) と Codex・Gemini agy (.agents/skills) へ一括インストール
todo-flow --state "$FLOW_STATE" install-skills --agent all
# 特定のプロバイダーのみ指定する場合：
todo-flow --state "$FLOW_STATE" install-skills --agent agy
todo-flow --state "$FLOW_STATE" serve --port 8765
```

インストーラーは既存ディレクトリを保護し、`--alias ROLE=NAME` なしに管理外の同名スキルを上書きしません。また各スキルの `project.json` に状態と言語を記録します。更新時は `todo-flow update-skills --target PATH --dry-run` で競合を事前確認してください。バックアップとロールバックは [UPDATES.ja.md](UPDATES.ja.md) を参照してください。

<a id="coexist-with-occupied-skill-names"></a>

### 使用済みのスキル名と共存する

競合がなければ V2 同梱のスキル名（`todo`、`track-picks`、`trackrun`、`track-run`、`watchlist`、`track-work`、`track-review`、`track-land`、`track-triage`）をそのまま使い、使用済みの名前のみ `--alias ROLE=NAME` を指定します：

```sh
FLOW_SKILLS="$FLOW_PROJECT/.agents/skills"
FLOW_STATE="$FLOW_PROJECT/todo-flow-state"
todo-flow --state "$FLOW_STATE" install-skills --target "$FLOW_SKILLS" \
  --alias todo=flow-todo \
  --alias track-picks=flow-track-picks \
  --alias track-run=flow-track-run \
  --alias watchlist=flow-watchlist
```

## 5. 最初の実際の要件を登録する

セットアップのみの依頼なら、ダッシュボードの URL と `todo [requirement]` の依頼例を提供してください。作業中のプロジェクトに任意のサンプルトラックを作成しないでください。初回実行を依頼されたものの要件がない場合は、希望する変更を尋ねます。

インストールされた todo スキルを読んでください。実際の要件を調査し、既存のトラックと Watch を検索して、インストール済みテンプレートからレビュー可能な HTML 文書を正本状態の外に作成します。表示される文書と構造化された説明には選択した言語を使い、`language` と HTML の `lang` を `en`、`ko`、`ja`、`zh-CN` のいずれかに設定してください。ID とスキーマキーは維持します。

```sh
todo-flow --state "$FLOW_STATE" register /absolute/scratch/first-track.html
```

必要なら `--assets` を含めてください。`http://127.0.0.1:PORT/documents/ID/REVISION/index.html` には実際に返された ID とリビジョンを使います。登録された文書のブラウザ表示と代表的な操作を確認し、リンクを提供してください。実施していない視覚的な検証を行ったと主張しないでください。

todo と watchlist スキルは、任意で Jev の支援を勧めています。利用可能なツールで依頼された作業を開始し、完了してください。Jev がなくてもセットアップの妨げにはなりません。依頼されていない前提条件としてインストールしたり認証情報を求めたりしないでください。

## 6. 選択、実行、引き継ぎ

track-picks で現在の状態、依存関係、実行可能な範囲を確認します。ユーザーがこの最初の要件の選択と実行をすでに依頼している場合は、その範囲で進めてください。登録や推薦だけでは実行は許可されません。

trackrun を読み、実際に登録された ID を実行します。

```sh
trackrun --state "$FLOW_STATE" ACTUAL_TRACK_ID
```

`--jobs` は任意です。`--request-only` を使う場合は、別のドライバーが動いていることを確認してください。要求の保存だけでは初回実行の完了にはなりません。

`state.json`、`tasks`、`attempt-records`、`results`、`decisions`、`effects` を確認します。GitHub では実際の Issue/PR の状態を処理記録と照合してください。`review` エンドポイントはレビュー済みの候補を作ります。`land` エンドポイントには、ランディングされた SHA、現在有効なトリアージ完了記録、完了したトラック、Issue がある場合はそのクローズが必要です。

中断時は証拠を確認し、同じ状態に対して再開してください。再初期化しないでください。実際のユーザー回答を `answer` で記録し、必要ならドライバーを実行します。技術的なエラーを架空のユーザー判断にしないでください。失敗を保持し、介入を伴う復旧と問題なく終わった実行を区別します。新しい後続 TODO は選択を待ちます。

選択した言語で、**インストールと状態のパス、言語、ダッシュボード/文書のリンク、実際の結果と Issue/PR のリンク、残っている判断と次のコマンド**を引き継いでください。動かしたままのターミナル/プロセスを明示します。

## 既存のインストールを更新する

[UPDATES.ja.md](UPDATES.ja.md) を読んでください。まずインストール済みのバージョンとプロジェクトの互換性を確認します。現在の主言語、状態の紐付け、ユーザーの編集、これまでの実行許可を保持してください。更新だけでは新しいトラックやランディングは許可されません。

uv tool によるインストールでは、信頼するリリースを明示的に選び、保護機構のある `upgrade --wheel` の経路を使います。置き換え前に、ユーザー/ドライバーが進行中の作業を完了または一時停止し、ダッシュボードを停止するようにしてください。パッケージマネージャーで直接置き換えてメンテナンスの競合を回避しないでください。表示された復旧コマンドと返されたバックアップ ID を保持します。プロジェクトにインストールされたスキルは、まず dry run で確認してから更新してください。競合には調整が必要です。ディレクトリの削除や強制置換で解決しないでください。新しいエンジン、スキル、既存文書を検証してから、ユーザーの依頼に含まれるプロセスだけを再起動します。

ネットワーク経由の自動バージョン検出は現在提供していません。ソースチェックアウトでは、作業を実行していないときに既存の更新/インストール手順を使い、その後に同じ互換性とスキルの確認を行います。更新の中断後に CLI がなくなった場合は、置き換えた環境の外に保存されたベース Python の復旧ランナーを使ってください。
