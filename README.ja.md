# TODO Flow

**仕事を選ぶ。その先はエージェントが進める。**

選択した TODO を並列ワークツリー実行、独立した exact-HEAD レビュー、検証済みの成果へつなげます。チャットセッションが終わっても残る正本ファイルと、誰が何をしているかが分かるローカルダッシュボードを備えています。

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md)

[インストール](AGENT_INSTALL.ja.md) · [運用](OPERATIONS.ja.md) · [更新](UPDATES.ja.md) · [デモ](DEMO.ja.md)

[2.0 での変更点](#whats-new-in-20) · [クイックスタート](#quick-start) · [スキルの使い方](#use-skills) · [動作を見る](#see-it-in-action) · [エージェント向け](#for-agents)

[![ライセンス: MIT](https://img.shields.io/badge/license-MIT-257854)](LICENSE) [![リリース: v2.0.1](https://img.shields.io/badge/release-v2.0.1-257854)](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) [![Python: 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab)](pyproject.toml)

<!-- translation-source: README.md; source-sha256: c2773bfebd444f3c07a2b6501f0f377ebd2b1f17d99ffd2b50b6075797bab444; status: translated -->

## 15秒で見る TODO Flow

<!-- gitreels:start -->
<p align="center">
  <a href="https://gitreels.com/JakeB-5/todo-flow"><img src="https://gitreels.com/JakeB-5/todo-flow.webp" alt="15秒で見る TODO Flow" width="100%"></a>
  <br>
  <a href="https://gitreels.com"><img src="https://gitreels.com/badge.svg" alt="GitReelsで作成" height="24"></a>
  <a href="https://gitreels.com/JakeB-5/todo-flow"><img src="https://gitreels.com/api/badges/rotw/JakeB-5/todo-flow.svg" alt="Reel of the Week #1 on GitReels" height="24"></a>
</p>
<!-- gitreels:end -->

*GitReelsがREADMEをもとに生成した15秒の紹介です。*

<a id="whats-new-in-20"></a>

## 2.0 での変更点（v2 vs. v1）

**TODO Flow 2.0.0** は、現代のコーディングエージェントの実際の働き方に合わせてアーキテクチャを刷新したメジャーリリースです。

v1（`0.0.1`–`0.1.2`）では、コーディングエージェントが読み取り専用サンドボックス内で JSON のファイル内容提案を返し、約 18,000 行（約 80 モジュール）のホストエンジンがパッチ適用・検証・トランスクリプト収集・多段階の修復タスクを調整していました。この間接構造により、複数ファイルにまたがるリファクタリング、手元でのテスト反復、ファイル削除、新しいエージェント CLI の追加が遅く壊れやすくなっていました。

**v2（`2.0.0`）**では、コーディングエージェントが**各トラック専用の独立ワークツリー内で直接作業**します。ファイルの編集・削除・リネーム、絞ったテストの実行、トラックブランチへのコミットを直接行い、約 5,000 行（19 モジュール）の簡潔な決定論的 CLI コアがワークフロー、検証証拠、独立レビュー、取り込み（landing）、トリアージ、ローカル同期、クリーンアップの境界を一貫して守ります。

| 領域 | v1 (`0.0.1`–`0.1.2`) | v2 (`2.0.0`) |
|---|---|---|
| **ワーカーの実行方式** | 読み取り専用エージェントが JSON ファイル内容提案を返し、ホストがパッチ適用。ファイル削除・バイナリ編集不可、細かな修正ごとにホスト往復が必要。 | **直接実行ワーカー**が各トラックの独立ワークツリー内で直接編集・削除・テスト実行・トラックブランチへのコミットを実施。 |
| **オーケストレーション** | 約 80 モジュール（約 18k LOC）の独立した claim・提案・タスクキュー・修復エンジンと SQLite キャッシュ。 | 約 19 モジュール（約 5k LOC）の**単一共有一貫状態マシン**（`todo-flow next --track ID`）が単一トラックのスキル実行と並列 `trackrun` の両方を駆動。純粋な JSON / HTML / Markdown ファイルのみで SQLite・`ripgrep` 不要。 |
| **対応コーディングエージェント** | 専用 App Server / トランスクリプトラッパー経由の Claude Code (`claude`) と Codex (`codex`)。 | **Claude Code (`claude`)**、**Codex (`codex`)**、**Gemini Antigravity CLI (`agy`)** を第一級サポート＋カスタム `--provider command`。役割ごとに混在可能（例：`agy` で実装、`claude` で独立レビュー）。 |
| **ワークツリーと端末** | Codex App Server と Claude トランスクリプト収集に密結合した複雑な端末ラッパー。 | **Orca 優先、標準 `git worktree` ベースライン。** Orca が起動中なら管理対象 Orca ワークツリーで可視の対話セッションを自動起動し、未導入環境では標準 `git worktree`（必要に応じて明示的なヘッドレスモード）へクリーンにフォールバック。 |
| **レビューループと取り込み** | `allow_land` 事前設定がない限りレビューで停止。ローカルチェックアウト同期は手動、マージ競合には多段階の統合修復タスクが必要。 | 明示的な `--endpoint review\|land\|done`（既定 `done`）、上限付きの `max_review_rounds`（既定 `3`）超過時に `awaiting-decision` へエスカレーション、取り込み競合時の自動 `git merge --abort` 保護、必須の原子的トリアージ、`done` 前の安全な `git pull --ff-only` ローカル同期。 |
| **状態と CLI 互換性** | `state_format: 1`（`.catalog.json` + SQLite インデックス + `--verify-preflight`、`--verify-related`、`--verify-concurrency`、`--worker-attempt-limit` などの旧フラグ）。 | **非互換な `state_format: 2`**（`config_format: 2`、`worker_protocol: 3`、`skill_protocol: 2`）。v2 は旧 v1 状態ディレクトリを検出し、無言の上書きを拒否。 |

### 変わらず維持された品質・安全の不変条件

v2 はエンジンを大幅に簡素化しつつ、**品質と安全の境界を一つも緩めていません**。

- **ファイルが正本（source of truth）：** 図・画像・スクリプト・シミュレーションを保持する HTML/Markdown 計画書と JSON レシートがセッション後も残ります。
- **明確な人間主導の境界：** 登録（`todo`）、読み取り専用の選択（`picks` / ダッシュボード）、明示的な実行（`trackrun IDs`）の分離を維持します。
- **exact-HEAD 検証：** `todo-flow verify` はコマンド結果・ログを正確な Git HEAD とツリーダイジェストに結び付け、ツリー不変時は通過レシートを再利用し、実行チェックが不要な変更では `--skip-reason` で省略理由を正直に記録します。
- **独立した exact-HEAD レビュー：** 正確な候補 HEAD を対象に、新しい読み取り専用セッションで独立レビューを行い、矛盾ガードを適用します（`verdict: met` は P0/P1 指摘や未達成条件と両立できません）。
- **原子的トリアージと検証済みクリーンアップ：** 確認済みの取り込みも、すべての指摘と重複 Watch が原子的にトリアージされ（スコープ内の不具合は後続 TODO や Watch へ逃がせません）、ローカル `base` が安全に fast-forward 同期され、所有ワークツリーの Git・Orca 双方からの削除が確認されるまで `done` にできません。
- **4 言語ダッシュボードと保護付きアップグレード：** リアルタイムの判断回答、明暗テーマ、完了アーカイブを備えた 4 言語（`en`、`ko`、`ja`、`zh-CN`）ローカルダッシュボードと、ロールバック可能な `uv tool` アップグレードを維持します。

<a id="migrating-from-01x-to-200"></a>

### `0.1.x` から `2.0.0` への移行

v2 は `state_format: 2` を採用しており、`0.1.x`（`state_format: 1`）ディレクトリをその場で変換しません。

1. **`v2.0.1` をインストール：** [v2.0.1 GitHub Release](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) の wheel またはソース（`uv tool install --reinstall .`）からインストールします。
2. **既存の v1 状態を保全：** 古い `todo/` ディレクトリを保管・アーカイブし、新しい v2 状態ディレクトリを `todo-flow init` で初期化します（または `--state todo-v2` を指定）。
3. **v2 スキルをインストール：** `todo-flow install-skills --agent all` で Claude Code（`.claude/skills`）と Codex・Gemini `agy`（`.agents/skills`）向けスキルを導入します。

<a id="quick-start"></a>

## クイックスタート

**プロジェクトの設定時に、英語（`en`）、韓国語（`ko`）、日本語（`ja`）、簡体字中国語（`zh-CN`）を選びます。** ダッシュボードの既定言語と、エージェントの報告・新しいトラック文書に要求する言語を設定します。スキルの指示は英語のままです。ダッシュボードには個人の表示設定として English / 한국어 / 日本語 / 简体中文 の切り替えもあります。

### エージェントに設定を任せる

プロジェクトのパスを置き換え、コーディングエージェントのチャットに貼り付けてください。

```text
https://github.com/JakeB-5/todo-flow/blob/main/AGENT_INSTALL.ja.md に従い、
/absolute/my-project に TODO Flow をインストールしてください。
言語を指定していなければ en、ko、ja、zh-CN から選ぶように聞いてください。
使用中のエージェントに合わせてスキルをインストールし、CLI、ダッシュボード、
スキルの認識を確認してください。結果を報告したら、私が最初の TODO を登録します。
```

[エージェント向け](#for-agents)にインストールの契約を説明しています。

<details>
<summary>手動でインストールする</summary>

### 手動でインストールする

前提条件は **Python 3.11+、uv、Git、認証済みの Claude Code (`claude`)、Codex (`codex`)、または Gemini Antigravity (`agy`) CLI** です。GitHub PR 連携には認証済みの `gh` も必要です。Orca CLI は任意です（起動中なら優先使用、なければ標準の `git worktree` でどこでも動作）。[v2.0.1 リリース](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1)の wheel またはローカルソースからインストールします。

```sh
uv tool install .
todo-flow --version
```

**対象プロジェクト**で V2 状態ディレクトリを初期化し、使用するコーディングエージェント向けのスキルをインストールして環境を確認し、ダッシュボードを起動します。

```sh
cd /absolute/my-project
todo-flow init --repo . --base main --provider auto \
  --language ja \
  --verify '["python3","-m","unittest","discover","-v"]'

# Claude Code (.claude/skills) と Codex・Gemini agy (.agents/skills) にインストール
todo-flow install-skills --agent all
todo-flow doctor
todo-flow serve --port 8765
```

ほかの言語には `--language en`、`--language ko`、`--language zh-CN` を、既定プロバイダーには `--provider auto|claude|codex|agy` を、既定の完了境界には `--endpoint review|land|done`（既定：`done`）を指定します。GitHub PR 連携には `--github OWNER/REPOSITORY` を追加します。

ダッシュボードを起動したまま **http://127.0.0.1:8765** を開き、以下のスキル例に進んでください。[詳細な設定と復旧](AGENT_INSTALL.ja.md)も参照できます。

</details>

<a id="use-skills"></a>

### 最初の TODO から結果まで

インストール後、エージェントで**対象プロジェクト**を開き、以下の例を**エージェントのチャット入力欄**に入力します。[Codex](https://developers.openai.com/plugins/build/skills) は `$スキル名`、[Claude Code](https://code.claude.com/docs/en/skills) は `/スキル名`、**Gemini Antigravity (`agy`)** は `.agents/skills/` のスキルを自動検出します。

| 目的 | Codex | Claude Code | Gemini (`agy`) |
|---|---|---|---|
| 要件を調査し計画を登録する。実行はしない | `$todo 要件` | `/todo 要件` | `todo で要件を登録` |
| 選択候補と並列ウェーブを推薦する。読み取り専用 | `$track-picks` | `/track-picks` | `track-picks を実行` |
| 選択したトラック ID を実行する | `$trackrun TRACK_ID` | `/trackrun TRACK_ID` | `trackrun TRACK_ID を実行` |
| 条件付きの観測を再評価する | `$watchlist` | `/watchlist` | `watchlist を再評価` |

1. **登録:** `todo` スキルで要件を調査し、トラック ID とレビュー可能な HTML 計画を登録します（[計画の例](examples/retry-backoff.html)）。
2. **確認・選択:** **http://127.0.0.1:8765** のダッシュボードや `todo-flow picks` / `track-picks` で着手可能トラック、判断待ち、ブロック中トラック、競合のない並列ウェーブを確認します。
3. **実行:** チャットまたは**対象プロジェクトのターミナル**で選択したトラック ID を実行します。

```sh
trackrun TRACK_ID_1 TRACK_ID_2 --provider auto
```

単一トラックのスキル実行と非 LLM 並列ドライバーは、同じ決定論的評価器（`todo-flow next --track ID`）を共有します。

```text
prepare-worktree → implement → verify → [open-pr] → review ↔ fix-loop → land → triage → sync-local → cleanup → complete → done
```

スキルが見えない場合は `.agents/skills`（Codex・Gemini `agy`）または `.claude/skills`（Claude Code）を確認してセッションを開き直してください。`--alias` で別名指定した場合はその名前を使います（例：`$flow-todo` / `/flow-todo`）。

`--endpoint review` は独立 exact-HEAD レビュー後に停止、`--endpoint land` は取り込みとトリアージ後に停止、既定の `--endpoint done` はローカル `base` の fast-forward 同期（`git pull --ff-only`）と所有ワークツリーの削除（Git・Orca 双方での不在確認）まで完了します。

## 開発活動は最大33倍に

![TODO から成果へ。1日当たりのコミット活動は33倍。](assets/metrics/workflow-impact.png)

**登録。選択。実行。** 方向を決めるのはユーザーです。交代可能なエージェントが調査、実装、検証、独立レビューを進め、承認されている場合は取り込み、トリアージ、ローカル同期、クリーンアップまで行います。

<sub>匿名化した前身ワークフローでは、1日当たりのコミット数が2026年1月の9.3件から9月の316.3件（9月1〜23日）に増加しました。これはコミット活動の値であり、労働生産性の実測倍率や、このパッケージのベンチマークではありません。</sub>

<details>
<summary>1〜9月の推移と測定上の注記</summary>

![1月から9月までの1日当たりの開発活動](assets/metrics/workflow-growth.png)

調整後の1日当たりのソース変更量は**6月から9月に4.52倍**、記録された1日当たりの完了への遷移数は**7月から9月に2.30倍**になりました。指標ごとに示す結果は異なります。1月から9月のソース変更量は1.09倍で、9月の完了への遷移数は8月を下回りました。

![月別のソース追加・削除・除外](assets/metrics/source-changes.png)

[測定方法と月別数値](assets/metrics/README.md) · [集計 JSON](assets/metrics/measurements.json) · [CSV](assets/metrics/monthly.csv)。前身の運用で得られた観測値であり、因果関係を調べる対照実験ではありません。個人やプロジェクトを特定できる元資料は公開していません。

</details>

## ワークフローの循環

![TODO Flow の循環: todo が計画を登録し、trackpicks が選択候補を推薦し、trackrun が選択した ID を実行し、watchlist が条件付きの観測を再評価します。実行可能な後続作業は todo に戻ります。](assets/workflow/cycle-en.svg)

**`todo` → `track-picks` → `trackrun` → `watchlist` → `todo`。** レビュー可能な計画を登録し、実行したいトラックを選び、並列ワークツリーで実行して、コードベースの変化に応じて条件付きの観測を再評価します。

- **読み取り専用の選択:** `todo-flow picks` / `track-picks` とダッシュボードは自動でワーカーを起動しません。ダッシュボードでは計画の閲覧、ウェーブの絞り込み、選択 ID の `trackrun` コマンドのコピー、未解決の判断への回答を行えます。
- **柔軟な完了境界:** `trackrun` の既定値は `--endpoint done`（または `init` で指定した `endpoint`）です。独立レビュー後に止めたい場合は `--endpoint review`、取り込みと原子的トリアージ後に止めたい場合は `--endpoint land` を指定します。
- **明示的な人的制御:** いつでも `todo-flow pause|resume|cancel TRACK_ID` で一時停止・再開・キャンセルできます。ワーカーやレビュー上限が質問を上げた場合は、`todo-flow answer DECISION_ID --text '...'` またはダッシュボードの Activity タブから回答します。
- **条件付きの観測:** 取り込み後はレビュー指摘と重複 Watch をまとめてトリアージします。独立した再評価には `watchlist`（`todo-flow watches` / `watch-add` / `watch-dispose`）を使い、対応が必要な発見事項は既存または新規 TODO へ昇格してユーザーの選択を待ちます。

<a id="see-it-in-action"></a>

## 動作を見る

**このリポジトリ自身でも TODO Flow を利用しています。** [設定、ダッシュボード画面、再現可能な構成](examples/self-hosting/README.md)を参照してください。

![稼働中のダッシュボードでの TODO 選択、活動、文書レビュー、アーカイブ](assets/demo/dashboard-tour.gif)

*合成データであることを明示した実際のダッシュボードの画面です。この UI ツアーは実際のモデル実行を示すものではありません。*

[ダッシュボードの画面](assets/demo/dashboard-en.png) · [韓国語のダッシュボード](assets/demo/dashboard-ko.png) · [デモの再現](DEMO.ja.md) · [計画のプレビュー](assets/demo/track-example.png) · [HTML の例](examples/retry-backoff.html) · [実際の Issue → マージ済み PR](DEMO.ja.md#過去の公開受け入れテストを確認する)

ツアーでは、連続した TODO 一覧、`trackrun` 用のウェーブ選択、稼働中ワーカーと判断待ち、リッチな HTML 計画書、検証・レビュー証拠、独立した完了アーカイブを確認できます。全体の実行手順は[ワークフロー全体を実行する](DEMO.ja.md#ワークフロー全体を実行する)を参照してください。

## チャットを超えて続く仕事のために

| 必要なこと | TODO Flow 2.0 が提供するもの |
|---|---|
| 複数のタスクを並列に進める | 選択したトラックを独立した Orca または Git ワークツリーで実行し、コーディングエージェントが各トラックブランチ上で直接編集・テスト・コミット。 |
| 役割ごとにエージェントを使い分ける | Claude Code (`claude`)、Codex (`codex`)、Gemini Antigravity (`agy`) を併用可能（例：一方のプロバイダーで実装し、別のプロバイダーで独立レビュー）。 |
| 中断後もきれいに復旧する | 計画、レシート、レビュー判定、トリアージ、未解決の判断を原子的な JSON / HTML / Markdown ファイルに保存し、`todo-flow next --track ID` が観測状態から正確に再開。 |
| 実行前に計画をレビューする | HTML トラック文書は図、画像、スクリプト、対話的シミュレーションを保持。Markdown も自動で HTML にレンダリング。 |
| 検証可能な証拠とともに届ける | exact-HEAD 検証レシート、新しい読み取り専用セッションによる独立レビュー、競合保護付きの単一ライター取り込み、原子的トリアージ、ローカル同期、検証済みワークツリー削除。 |

## 設定とワークフロー

### 別のワークフローと共存する

名前衝突がなければ、同梱の 9 個の V2 スキル（`todo`、`track-picks`、`trackrun`、`track-run`、`track-work`、`track-review`、`track-land`、`track-triage`、`watchlist`）は正規名のままインストールされます。`install-skills --agent all` は `.claude/skills`（Claude Code）と `.agents/skills`（Codex・Gemini `agy`）に配置します。

別のワークフローがすでに使用している入口だけに `--alias ROLE=NAME` を指定してください。

```sh
FLOW_STATE=/absolute/my-project/todo-flow-state
FLOW_SKILLS=/absolute/my-project/.claude/skills
todo-flow --state "$FLOW_STATE" install-skills --target "$FLOW_SKILLS" \
  --alias todo=flow-todo --alias track-picks=flow-track-picks \
  --alias track-run=flow-track-run --alias watchlist=flow-watchlist
```

別のツールが `todo/` を所有している場合は、`init` の前に別の `--state` を選んでください。指定した別名が使用済みの場合は、既存のファイルやリンクを上書きせずインストール全体を中止します。以降のスキル更新は保存済みの対応関係を自動で再利用します。

```sh
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS" --dry-run
# 計画を確認し、競合を解消してから適用します:
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS"
```

上流ファイルに変化がないローカル編集は保持され、3-way 競合時はファイルを書き換える前に安全に停止します。`--rollback BACKUP_ID` で以前のスナップショットへ戻せます。[共存・復旧・ロールバック](AGENT_INSTALL.ja.md#coexist-with-occupied-skill-names)を参照してください。

### コーディングエージェントの併用と役割別ルーティング

実行時に `--provider auto|claude|codex|agy|command` および任意の `--model`、`--effort`、`--mode`（例：`agy --mode accept-edits`）、`--command-template`（`"{prompt}"` を含む JSON argv 配列）を指定できます。

トラック文書に任意の `workerPlan` を記録し、`work` と `review` で別々のプロバイダー・モデル・推論強度を推奨することも可能です（例：`agy` で実装し `claude` で独立レビュー）。実行時は `trackrun` の明示的な CLI フラグが常に優先されます。詳細は [V2 ワーカー・ルーティングガイド](skills/todo/worker-routing.md) を参照し、利用可能なエージェント CLI はいつでも `todo-flow doctor` で確認してください。

### ワークツリーバックエンドとランチャーモード

`--launcher auto|orca|git|headless` でワークツリーとエージェントセッションの起動方法を制御します。

- **`auto`（既定）：** Orca が稼働中であれば管理対象 Orca ワークツリーと可視の対話セッション（`claude`、`codex`、`agy -i`）を優先し、Orca が使えない場合は具体的なフォールバック理由を記録して標準 `git worktree` に切り替えます。
- **`orca`：** 管理対象 Orca ワークツリーと可視 Orca ターミナルを明示的に要求します。
- **`git`：** Orca を使わず標準の `git worktree` を使用します。
- **`headless`：** トラックワークツリー内で非対話のプロバイダー CLI（`claude -p`、`codex exec`、`agy -p --mode auto --add-dir <state>`）を実行します。独立ワークツリー内で無人のヘッドレス実装ワーカーにツール自動承認を与える場合は `--auto-approve` を明示指定してください。独立レビューセッションは常に厳格な読み取り専用（Claude の `--disallowedTools Edit Write`、`todo-flow record-review --stdin` による JSON 提出）を維持します。

起動レシートとクリーンアップ保証は[ワーカーの文脈とターミナルランチャー](OPERATIONS.ja.md#worker-context-and-terminal-launchers)を参照してください。

### exact-HEAD 検証

`init --verify '[...]'`（複数指定可）で既定の検証コマンドを設定するか、実行ごとに `todo-flow verify TRACK_ID --cmd '[...]'` を指定します。

- 検証はクリーンなワークツリーを要求し、終了コード・コマンド一覧・ログ・正確な Git `HEAD` とツリーダイジェストを永続レシートに記録します。
- 候補ツリーに変更がない場合、`--force` を付けない限り一致する通過レシートを自動再利用します。
- ドキュメントのみの修正など直接確認で十分な変更では、不要なテストを実行したり偽の通過を記録したりせず、`todo-flow verify TRACK_ID --skip-reason "Docs-only change reviewed directly"` で省略理由を正直に記録します。

<a id="necessity-based-verification-for-this-repository"></a>

#### このリポジトリの必要性に基づく検証

このリポジトリ自身のローカルワークフローでは、`scripts/verify_selected.py --plans /absolute/path/plans.json` を使い、実行前に必要と判断したチェックだけを実行します。コーディネーターが変更内容と既存証拠を評価し、ファイル名から自動的に推測しません。計画ファイルには `version: 1` と `git rev-parse HEAD^{tree}` をキーとする `plans` オブジェクト、各計画の `reason` と空でない `checks` 配列を含めます。

```json
{
  "name": "focused behavior check",
  "decision": "necessary",
  "reason": "The changed selector must not launch omitted commands",
  "evidence_gap": "Source inspection alone does not demonstrate the launch boundary",
  "argv": ["uv", "run", "--frozen", "python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_verify_selected.py"]
}
```

省略するチェックは `decision: "unnecessary"` または `"undetermined"` と `name`・`reason` を記録し実行しません。計画が欠落・陳腐化・不正形式の場合は何も実行せず、判断不能時は全体テストへフォールバックせず `inconclusive` を報告します。独立レビューではこれらの選択と省略理由も変更とともに評価します。

<a id="for-agents"></a>

## エージェント向け

**[AGENT_INSTALL.ja.md](AGENT_INSTALL.ja.md)** を読み、依頼されたインストールと初回実行の範囲を実施してください。既存の設定と承認を再利用します。**主言語が指定されていなければ確認し、`init --language en|ko|ja|zh-CN` で保存して新しい文書と報告に使ってください。** 英語 README だけから言語を推測しないでください。

受け入れ条件は、選択した成果または変更の影響を受ける既存の不変条件に対応させます。任意機能や無関係な不具合は分けて扱い、作業とレビューでは記録済みのユーザーのトレードオフを尊重してください。改善点を発見しても、現在のトラックへの追加が許可されたことにはなりません。

[エージェントの設定](AGENT_INSTALL.ja.md)では、プロジェクトの調査、認証、言語選択、スキルのインストール、文書レビュー、実行、証拠に基づく引き継ぎを説明します。[スキル](skills/)にはタスク別の指示があります。

## 全体の仕組み

```text
ユーザーの選択 (picks / ダッシュボード)
        │
        ▼
   trackrun  ── 共有の決定論的評価器 (todo-flow next --track ID)
        │
        ├── 直接実行コーディングエージェント (claude / codex / agy)
        │     独立した Orca または Git ワークツリー内で作業
        │
        ├── 永続プロジェクトファイル (todo/: 計画・レシート・レビュー・トリアージ)
        │
        └── verify → [open-pr] → 独立レビュー ↔ fix-loop
                → land → 原子的トリアージ → sync-local → cleanup → done

ローカルダッシュボードは全段階で同じファイルを参照します。
```

1 つのインストール済み CLI で複数プロジェクトを扱えます。各プロジェクトは独自の `todo/`（または `--state`）ディレクトリ、ワークツリー、インストール済みスキル、ローカルダッシュボードを持ちます。共有サーバー、DB デーモン、常駐の監督 LLM は不要です。

| 構成要素 | 対応範囲 |
|---|---|
| コーディングエージェント | Claude Code (`claude`)、Codex (`codex`)、Gemini Antigravity (`agy`)、カスタム `--provider command` |
| ワークツリー・セッション | Orca 管理ワークツリー＆可視対話ターミナル（最優先）、標準 `git worktree`・ヘッドレスフォールバックを全環境でサポート |
| 成果反映 | ローカル Git ブランチ・マージ、任意で `gh` 経由の GitHub PR |
| プロジェクト状態 | 純粋な HTML / Markdown / JSON ファイル（`state_format: 2`）、原子的書き込み・POSIX ファイルロック。SQLite・`ripgrep` 不要 |
| 言語 | 英語・韓国語・日本語・簡体字中国語のプロジェクト設定、ダッシュボード UI、基本ガイド 5 種 |
| 環境 | macOS・Linux CI で検証済み。現在の POSIX ファイルロック実装では Windows 非対応 |

## 更新

```sh
todo-flow --version
todo-flow --state /absolute/project/todo compatibility --target /absolute/project/.agents/skills
todo-flow diagnose-versions --wheel /absolute/todo_flow-X.Y.Z-py3-none-any.whl
```

`uv` tool としてインストールしている場合、`todo-flow upgrade --wheel /absolute/new-release.whl --dry-run` でエンジン更新を計画し、ダッシュボードとドライバーを停止した状態で `--dry-run` を外して適用します。アップデーターは互換性を確認し、ツール環境をバックアップし、インストールや検証が失敗すれば自動ロールバックします。

続けて各プロジェクトで `todo-flow --state STATE update-skills --target PATH --dry-run` を確認し、`--dry-run` なしで適用します。ローカル編集や別名・状態バインドは保持され、競合があればファイルを変更する前に停止します。

来歴検証（`gh attestation verify`）、中断された更新の復旧、ロールバック手順は[更新・ロールバック・復旧ガイド](UPDATES.ja.md)を参照してください。（`0.1.x` から `2.0.0` への移行には新しい `state_format: 2` ディレクトリの初期化が必要です。[`0.1.x` から `2.0.0` への移行](#migrating-from-01x-to-200)を参照してください。）

## よくある質問

**コーディングエージェントの代わりになりますか？** いいえ。認証済みの `claude`、`codex`、`agy` CLI（またはカスタムコマンド）を使って選択したトラックを調整します。モデル、契約、プロジェクト設定はそのまま使えます。

**データはどこにありますか？共有データベースはありますか？** 各プロジェクトが純粋な HTML・Markdown・JSON ファイルを収めた `todo/`（または `--state`）ディレクトリを所有します。共有サーバー、SQLite DB、外部検索デーモンは不要です。

**セッションやドライバーが停止したらどうなりますか？** `trackrun TRACK_ID` を再実行するか、`todo-flow next --track TRACK_ID` を確認してください。`next` が永続ファイルと Git 状態から次の手順を純粋に算出するため、作業の重複や誤った完了報告なしに再開できます。

**自動でマージしますか？** v2 の既定ターゲットは `--endpoint done` で、exact-HEAD 検証と独立レビュー後に取り込み、原子的トリアージ・ローカル `git pull --ff-only` 同期・検証済みワークツリー削除まで進めます。独立レビューで止めたい場合は `--endpoint review`（または `init --endpoint review`）を指定してください。GitHub のブランチ保護ルールも引き続き適用されます。

**何件のトラックを並列実行できますか？** 同時に進めたいトラック ID を必要なだけ `trackrun` に渡せます。既定では固定の同時実行上限を設けず選択した全トラックを並列実行し、同時実行数を抑えたいときだけ任意の `--jobs N` を指定します。実行前に `todo-flow picks` で競合しない並列ウェーブを確認できます。

**費用はいくらですか？** TODO Flow は MIT ライセンスです。モデル利用料や GitHub の課金は既存のプロバイダー契約に従います。並列実行はモデル使用量を増やす可能性があります。

**プロジェクト設定を変えずにダッシュボードの表示言語だけ変えられますか？** はい。ダッシュボードの言語切り替えは、このブラウザーにおけるプロジェクト別の表示設定のみを保存し、既存の文書翻訳やエージェントの主言語設定は変更しません。

**Orca や Jev は必須ですか？** どちらも不要です。Orca は稼働時に可視ワークツリー端末として自動優先され、なくても標準 `git worktree` で動作します。Jev は `todo` / `watchlist` スキルでの任意の推奨ツールであり依存関係ではありません。

<a id="current-scope"></a>

## 現在の範囲

最新リリース：**[v2.0.1](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1)**（`2.0.x` の詳細および過去の `0.0.1`–`0.1.2` の履歴は [CHANGELOG.md](CHANGELOG.md) を参照）。

- **エンドツーエンド検証済み：** 実環境の Gemini `agy` ＋ Claude Code 混在並列トラック（実マージ競合の復旧、異プロバイダー間独立レビュー、原子的トリアージ、検証済みクリーンアップ、実 Chromium ダッシュボード QA を含む）に加え、単体・ローカル Git 統合・ダッシュボード i18n・翻訳チェック・隔離 `uv tool` 更新/ロールバックのスモークテストを検証済みです。
- **状態ごとに単一リポジトリ：** 1 つの状態ディレクトリにつき 1 つの Git リポジトリに対応します。Forgejo、サブモジュール、複数リポジトリにまたがる同時取り込みは未実装です。
- **直接ワークツリー実行と読み取り専用レビュー：** 実装ワーカーは独立トラックワークツリー内で通常の Git・ファイル操作を直接行い、独立レビューセッションは厳格な読み取り専用を維持します。
- **上限付きレビューループ：** 連続したレビュー失敗は `max_review_rounds`（既定 `3`）で停止し、無限ループではなく明示的な人間の判断待ち（`awaiting-decision`）へ移行します。
- **検証済みの自動クリーンアップ：** 完了したトラックは文書・レシート・ログ・Git 履歴を保持したまま所有ワークツリーを自動削除し、Git・Orca 双方からの不在を確認します。未マージのユーザー変更があるリソースは理由を記録して保持します。[クリーンアップと復旧](OPERATIONS.ja.md#cleanup-migration-and-hooks)を参照してください。
- **プラットフォームと状態形式：** macOS と Linux（POSIX ロック）で検証済みです。分散ファイルシステムおよび Windows は未検証です。旧 `0.1.x`（`state_format: 1`）ディレクトリはその場更新せず、無言の上書きから明示的に保護されます。

## ドキュメントとコントリビュート

[更新とロールバック](UPDATES.ja.md) · [運用と復旧](OPERATIONS.ja.md) · [デモと受け入れテスト](DEMO.ja.md) · [コントリビュート](CONTRIBUTING.md) · [変更履歴](CHANGELOG.md) · [エージェント用リポジトリ規則](AGENTS.md) · [CI 設定](.github/workflows/ci.yml)

不具合報告や改善提案はリポジトリの Issues から、公開可能な最小再現手順を添えてお送りください。コントリビュート手順とローカル検証コマンドは [CONTRIBUTING.md](CONTRIBUTING.md) にあります。`docs/` 内のローカル設計メモは Git 管理外であり、利用やビルドには不要です。

確認済みフィードバックの再利用については[確認済みフィードバックの再利用](AGENTS.md#reusing-confirmed-feedback)を参照してください。出典、適用範囲、公開可能な反例、確認方法を既存ルールの横に記録します。実装者の提案はユーザー承認ではなく、ルールを記録しても未達条件や指摘の処理を代替できません。

**[MIT ライセンス](LICENSE)** · Copyright © 2026 TODO Flow contributors.
