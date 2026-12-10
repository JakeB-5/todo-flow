# TODO Flow — 智能体安装与首次运行

[English](AGENT_INSTALL.md) · [한국어](AGENT_INSTALL.ko.md) · [日本語](AGENT_INSTALL.ja.md) · [简体中文](AGENT_INSTALL.zh-CN.md)

[README](README.zh-CN.md) · [运维](OPERATIONS.zh-CN.md) · [更新](UPDATES.zh-CN.md) · [演示](DEMO.zh-CN.md)

<!-- translation-source: AGENT_INSTALL.md; source-sha256: 258cc8a94ca48c3413ed428f54c8eb04e355a0016b7b51bf501f91fa6525a18c; status: translated -->

遵守用户请求的范围。复用已有的安装、配置和授权。本文档本身不构成执行工作或合入变更的许可。完成已获授权、可撤销的准备工作；只询问缺失的决策，或要求用户完成必须由其本人进行的认证。

## 1. 确认目标与语言

区分 TODO Flow 的检出目录与用户的目标项目。阅读目标项目的 `AGENTS.md`、开发说明、验证命令、Git 远程、基准分支、已有技能和状态配置。

**主要语言由用户选择：英语（`en`）、韩语（`ko`）、日语（`ja`）或简体中文（`zh-CN`）。** 复用已有的项目语言，或本次请求中明确表达的偏好。否则，询问用户要使用哪种语言。等待时可以继续独立的环境调查，但不要根据本 README 的语言擅自决定。技能指令仍使用英语；报告、问题和新编写的文档使用选定语言，除非用户明确另有要求。

```sh
FLOW_SOURCE='/absolute/todo-flow'
FLOW_PROJECT='/absolute/my-project'
FLOW_STATE="$FLOW_PROJECT/todo"
FLOW_SKILLS="$FLOW_PROJECT/.agents/skills"

git -C "$FLOW_PROJECT" rev-parse --show-toplevel
git -C "$FLOW_PROJECT" status --short
git -C "$FLOW_PROJECT" rev-parse --verify HEAD
```

Claude 会话使用 `.claude/skills`。变量可能不会在不同的 shell 调用之间保留；请重新声明或使用绝对路径。如果 `todo/` 属于其他工具，请选择单独的状态目录，不要覆盖它。保留已有变更、Git 历史和技能安装。

## 2. 准备工具与认证

检查 Python 3.11+、uv、Git 以及已认证的编码智能体 CLI：**Claude Code (`claude`)**、**Codex (`codex`)** 或 **Gemini Antigravity (`agy`)**。GitHub PR 集成还需要已认证的 `gh`。Orca CLI 为可选（运行时自动优先使用，否则在任何环境使用标准 `git worktree`）。运行 `todo-flow doctor` 检查环境。切勿将凭据写入文档、配置或输出中。

从源码或发行包 wheel 安装：

```sh
cd "$FLOW_SOURCE"
uv sync --frozen
uv tool install .
export PATH="$(uv tool dir --bin):$PATH"
todo-flow --version
trackrun --version
todo-flow doctor
```

官方仓库位于 [https://github.com/JakeB-5/todo-flow](https://github.com/JakeB-5/todo-flow)，发行文件与校验和见 [GitHub Releases](https://github.com/JakeB-5/todo-flow/releases)。

`2.0.0`（V2）移除了 v1 的只读 JSON 文件提案宿主引擎，改为在独立 worktree 中直接编辑、测试与提交的直接执行工作智能体，并由共享的确定性状态机（`todo-flow next`）驱动，同时新增与 Claude Code、Codex 并列的一等 **Gemini Antigravity (`agy`)** 支持。旧版 `format: 1` 状态目录会被自动检测并保留原样，从 v1 升级时请初始化新的 V2 状态目录。参见 [更新指南](UPDATES.zh-CN.md)、[工作进程执行](OPERATIONS.zh-CN.md#worker-context-and-terminal-launchers) 与 [合入与修复行为](OPERATIONS.zh-CN.md#review-landing-and-completion)。

## 3. 配置项目

若已初始化，请读取并复用 `STATE/config.json`，不要在运行期间重新执行 `init`。

新项目请按目标仓库实际情况初始化：

| 设置 | 来源 |
|---|---|
| `--repo`, `--state` | 目标 Git 根目录与独立的 V2 状态目录 |
| `--language en\|ko\|ja\|zh-CN` | 用户选择的主要语言 |
| `--base`、可选 `--github` | 基准分支与可选 GitHub `OWNER/REPO` |
| `--provider auto\|claude\|codex\|agy\|command` | 默认编码智能体 CLI |
| `--launcher auto\|orca\|git\|headless` | worktree 与会话后端（`auto` 优先 Orca，回退至 `git worktree`） |
| `--verify` | exact-HEAD 验证 JSON argv 数组（可重复指定） |
| `--endpoint review\|land\|done` | 目标交付终点（默认 `done`） |

Python 项目示例：

```sh
todo-flow --state "$FLOW_STATE" init \
  --repo "$FLOW_PROJECT" --base main --provider auto --language zh-CN \
  --verify '["python3","-m","unittest","discover","-v"]'
```

## 4. 安装技能并打开仪表盘

```sh
# 同时为 Claude Code (.claude/skills) 与 Codex / Gemini agy (.agents/skills) 安装
todo-flow --state "$FLOW_STATE" install-skills --agent all
# 或单独指定某一提供商：
todo-flow --state "$FLOW_STATE" install-skills --agent agy
todo-flow --state "$FLOW_STATE" serve --port 8765
```

安装程序保留现有目录，未提供 `--alias ROLE=NAME` 时不会覆盖未托管的同名技能，并在每个技能的 `project.json` 中记录状态路径与语言。更新前先运行 `todo-flow update-skills --target PATH --dry-run` 检查冲突。备份与回滚见 [UPDATES.zh-CN.md](UPDATES.zh-CN.md)。

<a id="coexist-with-occupied-skill-names"></a>

### 与已被占用的技能名称共存

无冲突时保留 V2 内置技能名（`todo`、`track-picks`、`trackrun`、`track-run`、`watchlist`、`track-work`、`track-review`、`track-land`、`track-triage`）；仅对已被占用的名称传入 `--alias ROLE=NAME`：

```sh
FLOW_SKILLS="$FLOW_PROJECT/.agents/skills"
FLOW_STATE="$FLOW_PROJECT/todo-flow-state"
todo-flow --state "$FLOW_STATE" install-skills --target "$FLOW_SKILLS" \
  --alias todo=flow-todo \
  --alias track-picks=flow-track-picks \
  --alias track-run=flow-track-run \
  --alias watchlist=flow-watchlist
```

## 5. 登记第一个实际需求

如果请求仅限于设置，请提供仪表盘 URL 和 `todo [requirement]` 请求示例。不要在实际工作项目中创建任意示例轨道。如果用户要求首次执行却没有提供需求，请询问希望进行的变更。

阅读已安装的 todo 技能。调查实际需求，搜索已有轨道和 Watch，然后使用已安装的模板，在权威状态目录之外编写可评审的 HTML 文档。可见文档与结构化说明使用选定语言；将 `language` 和 HTML `lang` 设为 `en`、`ko`、`ja` 或 `zh-CN`。保持 ID 和模式键不变。

```sh
todo-flow --state "$FLOW_STATE" register /absolute/scratch/first-track.html
```

需要时添加 `--assets`。在 `http://127.0.0.1:PORT/documents/ID/REVISION/index.html` 中使用实际返回的 ID 和修订号。检查已登记文档的浏览器渲染与代表性交互，并提供链接。没有实际执行视觉验证，就不要声称已验证。

todo 和 watchlist 技能推荐可选的 Jev 辅助。使用已有工具开始并完成请求的工作；缺少 Jev 不会阻碍设置。不要将安装 Jev 或索取凭据变成用户未请求的前置要求。

## 6. 选择、运行与交接

使用 track-picks 检查当前状态、依赖和可执行范围。如果用户已经请求选择并执行这个首个需求，请在该范围内继续。仅登记或推荐并不构成执行授权。

阅读 trackrun，并执行实际登记的 ID：

```sh
trackrun --state "$FLOW_STATE" ACTUAL_TRACK_ID
```

`--jobs` 是可选参数。如果使用 `--request-only`，请确认另有驱动进程正在运行；只持久保存请求不等于完成首次运行。

检查 `state.json`、`tasks`、`attempt-records`、`results`、`decisions` 和 `effects`。对于 GitHub，将实际 Issue/PR 状态与回执对照。`review` 终点生成已评审的候选版本。`land` 终点要求已合入的 SHA、当前有效且已清理完待处理项的分诊记录、已完成轨道，以及存在 Issue 时将其关闭。

发生中断时，检查证据并基于同一状态恢复；不要重新初始化。用 `answer` 记录真实用户回答，然后按需运行驱动进程。不要把技术错误编造成用户决策。保留失败记录，并区分经过干预的恢复与顺利完成的运行。新的后续 TODO 等待选择。

使用选定语言交接：**安装与状态路径、语言、仪表盘/文档链接、实际结果和 Issue/PR 链接、剩余决策及下一条命令**。指出仍在运行的终端/进程。

## 更新已有安装

阅读 [UPDATES.zh-CN.md](UPDATES.zh-CN.md)。先检查已安装版本和项目兼容性。保留当前主要语言、状态绑定、用户修改和已有执行授权。单纯更新不授权新轨道或合入。

对于 uv tool 安装，显式选择可信发行版，并使用受保护的 `upgrade --wheel` 路径。替换前，让用户/驱动进程完成或暂停正在执行的工作，并停止仪表盘。不要通过包管理器直接替换来绕过维护冲突。保留打印出的恢复命令和返回的备份 ID。更新已安装项目技能前先执行 dry run；冲突需要协调解决，不能通过删除目录或强制替换处理。验证新引擎、技能和已有文档，然后只重启用户请求涵盖的进程。

当前不提供自动联网发现版本的功能。源码检出目录应在没有运行中任务时使用已有更新/安装流程，然后执行相同的兼容性和技能检查。如果更新中断后 CLI 消失，请使用保存在被替换环境之外、基于原始 Python 的恢复执行器。
