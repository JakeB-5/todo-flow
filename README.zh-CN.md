# TODO Flow

**选好工作，让智能体接力推进。**

把选中的 TODO 转化为并行 worktree 执行、独立 exact-HEAD 审查和经过验证的交付——持久化文件跨越任何对话会话保留，本地仪表盘清晰呈现谁正在做什么。

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md)

[安装](AGENT_INSTALL.zh-CN.md) · [运维](OPERATIONS.zh-CN.md) · [更新](UPDATES.zh-CN.md) · [演示](DEMO.zh-CN.md)

[2.0 变更亮点](#whats-new-in-20) · [快速开始](#quick-start) · [技能用法](#use-skills) · [查看实际操作](#see-it-in-action) · [智能体指南](#for-agents)

[![许可证：MIT](https://img.shields.io/badge/license-MIT-257854)](LICENSE) [![发行版：v2.0.1](https://img.shields.io/badge/release-v2.0.1-257854)](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) [![Python: 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab)](pyproject.toml)

<!-- translation-source: README.md; source-sha256: c2773bfebd444f3c07a2b6501f0f377ebd2b1f17d99ffd2b50b6075797bab444; status: translated -->

## 15 秒了解 TODO Flow

<!-- gitreels:start -->
<p align="center">
  <a href="https://gitreels.com/JakeB-5/todo-flow"><img src="https://gitreels.com/JakeB-5/todo-flow.webp" alt="15 秒了解 TODO Flow" width="100%"></a>
  <br>
  <a href="https://gitreels.com"><img src="https://gitreels.com/badge.svg" alt="由 GitReels 制作" height="24"></a>
  <a href="https://gitreels.com/JakeB-5/todo-flow"><img src="https://gitreels.com/api/badges/rotw/JakeB-5/todo-flow.svg" alt="Reel of the Week #1 on GitReels" height="24"></a>
</p>
<!-- gitreels:end -->

*GitReels 根据 README 生成的 15 秒简介。*

<a id="whats-new-in-20"></a>

## 2.0 发生了哪些变化（v2 vs. v1）

**TODO Flow 2.0.0** 是一次围绕现代编码智能体实际工作方式进行的架构重构。

在 v1（`0.0.1`–`0.1.2`）中，编码智能体运行在只读沙箱内，通过返回 JSON 文件内容提案，依赖约 18,000 行代码（约 80 个模块）的宿主引擎去应用补丁、运行验证、抓取会话记录并编排多步修复任务。这种间接层导致多文件重构、本地测试迭代、删除文件以及接入新智能体 CLI 既缓慢又脆弱。

在 **v2（`2.0.0`）**中，编码智能体**直接在每条轨道独立的 worktree 中工作**——自由编辑、删除或重命名文件、就地运行定向测试并在轨道分支上提交；同时由约 5,000 行代码（19 个模块）的精简确定性 CLI 主干统一守住工作流、验证证据、独立审查、合入、分诊、本地同步与清理边界。

| 维度 | v1 (`0.0.1`–`0.1.2`) | v2 (`2.0.0`) |
|---|---|---|
| **工作器执行模式** | 只读智能体返回 JSON 文件内容提案并由宿主代为打补丁；不支持文件删除和二进制编辑；每次小修改都需要经宿主往返。 | **直接执行工作器**在各自独立的轨道 worktree 中直接编辑、删除、运行定向测试并在轨道分支上提交。 |
| **编排引擎** | 约 80 个模块（约 18k LOC），包含分离的认领、提案、任务队列、修复引擎以及 SQLite 缓存。 | 约 19 个模块（约 5k LOC）中的**单一共享确定性状态机**（`todo-flow next --track ID`），同时驱动单轨道技能会话与并行 `trackrun`。纯 JSON / HTML / Markdown 文件，不再依赖 SQLite 或 `ripgrep`。 |
| **支持的编码智能体** | 通过定制 App Server / 会话记录封装支持 Claude Code (`claude`) 与 Codex (`codex`)。 | 一等支持 **Claude Code (`claude`)**、**Codex (`codex`)** 与 **Gemini Antigravity CLI (`agy`)**，并支持自定义 `--provider command`。可按角色混用（例如 `agy` 实现、`claude` 独立审查）。 |
| **Worktree 与终端** | 紧耦合 Codex App Server 与 Claude 会话记录采集，终端封装复杂。 | **Orca 优先、标准 `git worktree` 兜底。** Orca 运行时自动在托管 Orca worktree 中打开可见交互会话；无 Orca 环境下平滑回退至标准 `git worktree`（按需支持显式 headless 模式）。 |
| **审查循环与合入** | 除非预先配置 `allow_land`，否则默认在审查后停止；本地检出同步需手动处理；合并冲突需多步集成修复任务。 | 显式 `--endpoint review\|land\|done`（默认 `done`），受限的 `max_review_rounds`（默认 `3`）超限后升级为 `awaiting-decision`，合入冲突自动 `git merge --abort` 保护，强制原子分诊，并在 `done` 前执行安全的 `git pull --ff-only` 本地同步。 |
| **状态与 CLI 兼容性** | `state_format: 1`（`.catalog.json` + SQLite 索引 + `--verify-preflight`、`--verify-related`、`--verify-concurrency`、`--worker-attempt-limit` 等旧参数）。 | **破坏性变更 `state_format: 2`**（`config_format: 2`、`worker_protocol: 3`、`skill_protocol: 2`）。v2 会检测旧 v1 目录并拒绝静默覆盖。 |

### 保持不变的核心不变量

v2 大幅简化了引擎，**但没有削弱任何交付质量或安全边界**：

- **文件始终是权威来源：** 保留图表、图片、脚本和模拟的 HTML/Markdown 轨道计划及 JSON 回执跨越所有会话持续留存。
- **清晰的人工控制边界：** 登记（`todo`）、只读选择（`picks` / 仪表盘）与显式执行（`trackrun IDs`）依然严格分离。
- **exact-HEAD 验证：** `todo-flow verify` 将命令结果和日志绑定到精确的 Git HEAD 与 tree 摘要；候选树未变时自动复用通过回执；无需可执行检查的变更可用 `--skip-reason` 诚实记录省略原因。
- **独立 exact-HEAD 审查：** 在全新的严格只读会话中针对精确候选 HEAD 进行审查，并带有矛盾校验（`verdict: met` 不能与 P0/P1 问题或未满足条件共存）。
- **原子化合入后分诊与经验证的清理：** 已确认的合入必须先对所有发现与重叠 Watch 完成原子分诊（范围内缺陷无法逃逸到后续 TODO 或 Watch），完成本地 `base` 安全快进同步，并在 Git 与 Orca 中双重确认自有 worktree 已移除后，才能标记为 `done`。
- **四语言仪表盘与受保护升级：** 保留支持实时决策回复、明暗主题与已完成归档的四语言（`en`、`ko`、`ja`、`zh-CN`）本地仪表盘，以及支持回滚的 `uv tool` 升级。

<a id="migrating-from-01x-to-200"></a>

### 从 `0.1.x` 迁移到 `2.0.0`

v2 使用 `state_format: 2`，不会就地改写 `0.1.x`（`state_format: 1`）状态目录：

1. **安装 `v2.0.1`：** 从 [v2.0.1 GitHub Release](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) 的 wheel 或源码（`uv tool install --reinstall .`）安装。
2. **保留原有 v1 状态：** 备份或归档旧 `todo/` 目录，然后使用 `todo-flow init` 初始化全新的 v2 状态目录（或传入 `--state todo-v2`）。
3. **安装 v2 技能：** 运行 `todo-flow install-skills --agent all`（为 Claude Code 安装至 `.claude/skills`，为 Codex 与 Gemini `agy` 安装至 `.agents/skills`）。

<a id="quick-start"></a>

## 快速开始

在项目设置时选择 **英语（`en`）、韩语（`ko`）、日语（`ja`）或简体中文（`zh-CN`）**。这会设置项目的默认仪表盘语言，以及请求智能体用于报告和新轨道文档的语言。技能指令仍使用英语。仪表盘还提供 English / 한국어 / 日本語 / 简体中文切换，用于个人显示偏好。

### 让智能体完成设置

替换项目路径后，将以下内容粘贴到编程智能体的聊天输入框。

```text
请按照 https://github.com/JakeB-5/todo-flow/blob/main/AGENT_INSTALL.zh-CN.md，
在 /absolute/my-project 安装 TODO Flow。
如果我尚未指定语言，请让我从 en、ko、ja、zh-CN 中选择。
为我正在使用的智能体安装技能，并检查 CLI、仪表盘和技能识别。
请报告结果，之后我会登记第一个 TODO。
```

[智能体指南](#for-agents)说明了安装约定。

<details>
<summary>手动安装</summary>

### 手动安装

前提条件：**Python 3.11+、uv、Git，以及已认证的 Claude Code (`claude`)、Codex (`codex`) 或 Gemini Antigravity (`agy`) CLI**。GitHub PR 集成还需要已认证的 `gh`。Orca CLI 为可选组件（运行时自动优先使用，未安装时使用标准 `git worktree` 在任何环境均可运行）。从 [v2.0.1 发行版](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) wheel 或本地源码安装：

```sh
uv tool install .
todo-flow --version
```

在**目标项目**中初始化 V2 状态目录，为编码智能体安装技能，检查环境并启动本地仪表盘：

```sh
cd /absolute/my-project
todo-flow init --repo . --base main --provider auto \
  --language zh-CN \
  --verify '["python3","-m","unittest","discover","-v"]'

# 安装到 .claude/skills (Claude Code) 与 .agents/skills (Codex 及 Gemini agy)
todo-flow install-skills --agent all
todo-flow doctor
todo-flow serve --port 8765
```

其他语言使用 `--language en`、`--language ko` 或 `--language ja`，默认智能体使用 `--provider auto|claude|codex|agy`，默认完成边界使用 `--endpoint review|land|done`（默认 `done`）。如需 GitHub PR 集成，在 `init` 中添加 `--github OWNER/REPOSITORY`。

保持仪表盘服务运行，打开 **http://127.0.0.1:8765**，然后按下方的技能示例继续操作。参见[详细设置与恢复指南](AGENT_INSTALL.zh-CN.md)。

</details>

<a id="use-skills"></a>

### 从首个 TODO 到结果

安装后，在智能体中打开**目标项目**，将以下示例输入**智能体的聊天输入框**。[Codex](https://developers.openai.com/plugins/build/skills) 使用 `$技能名`，[Claude Code](https://code.claude.com/docs/en/skills) 使用 `/技能名`，**Gemini Antigravity (`agy`)** 会自动发现 `.agents/skills/` 下的技能。

| 目的 | Codex | Claude Code | Gemini (`agy`) |
|---|---|---|---|
| 调查需求并登记计划，不执行 | `$todo 需求` | `/todo 需求` | `使用 todo 登记需求` |
| 推荐候选轨道与并行波次，只读 | `$track-picks` | `/track-picks` | `运行 track-picks` |
| 执行你选定的轨道 ID | `$trackrun TRACK_ID` | `/trackrun TRACK_ID` | `运行 trackrun TRACK_ID` |
| 重新评估条件性观察项 | `$watchlist` | `/watchlist` | `运行 watchlist` |

1. **登记：** 使用 `todo` 技能调查需求并登记轨道 ID 与可审查的 HTML 计划（[计划示例](examples/retry-backoff.html)）。
2. **审查与选择：** 打开 **http://127.0.0.1:8765** 仪表盘或运行 `todo-flow picks` / `track-picks`，查看可立即启动的轨道、待决策项、阻塞轨道和无冲突并行波次。
3. **执行：** 在智能体会话或**目标项目终端**中执行选定的轨道 ID：

```sh
trackrun TRACK_ID_1 TRACK_ID_2 --provider auto
```

单轨道技能会话与非 LLM 并行驱动共享同一个确定性评估器（`todo-flow next --track ID`）：

```text
prepare-worktree → implement → verify → [open-pr] → review ↔ fix-loop → land → triage → sync-local → cleanup → complete → done
```

如果找不到技能，请检查 `.agents/skills`（Codex 与 Gemini `agy`）或 `.claude/skills`（Claude Code），然后重新打开会话。如果使用了 `--alias` 别名，请调用对应别名（例如 `$flow-todo` / `/flow-todo`）。

使用 `--endpoint review` 在独立 exact-HEAD 审查后停止，使用 `--endpoint land` 在合入并分诊后停止，默认 `--endpoint done` 会继续完成本地 `base` 快进同步（`git pull --ff-only`）以及经 Git + Orca 双重确认的 worktree 清理。

## 开发活动，最高增长至 33 倍

![从 TODO 到交付，每日提交活动达到 33 倍。](assets/metrics/workflow-impact.png)

**登记、选择、运行。** 你决定方向；可替换的智能体负责调查、实现、验证和独立审查，并在获得授权后完成合入、分诊、本地同步与清理。

<sub>匿名的前身工作流记录：每日提交数从 2026 年 1 月的 9.3 次增加到 9 月的 316.3 次（9 月数据为 1–23 日）。这衡量的是提交活动，不是劳动生产率的实测倍数，也不是本软件包的基准测试。</sub>

<details>
<summary>1–9 月增长情况与测量说明</summary>

![1 月至 9 月的每日开发活动](assets/metrics/workflow-growth.png)

调整后的每日源代码变更量从 **6 月到 9 月增长至 4.52 倍**；记录的每日完成状态转换次数从 **7 月到 9 月增长至 2.30 倍**。不同指标反映不同结果：1–9 月的源代码变更量增长至 1.09 倍，而 9 月的完成状态转换次数低于 8 月。

![每月源代码新增、删除和排除量](assets/metrics/source-changes.png)

[方法与月度数据](assets/metrics/README.md) · [汇总 JSON](assets/metrics/measurements.json) · [CSV](assets/metrics/monthly.csv)。这些是前身工作流的运行观察，不是受控因果实验。可识别身份的原始资料不公开。

</details>

## 工作流循环

![TODO Flow 循环：todo 登记计划，trackpicks 推荐轨道供你选择，trackrun 执行选中的 ID，watchlist 重新评估条件性观察。可执行的后续工作返回 todo。](assets/workflow/cycle-en.svg)

**`todo` → `track-picks` → `trackrun` → `watchlist` → `todo`。** 登记可供审查的计划，选择要执行的轨道，在并行 worktree 中运行所选轨道 ID，并随着代码库演进重新评估条件性观察。

- **只读选择：** `todo-flow picks` / `track-picks` 和仪表盘绝不会自行启动工作器。通过仪表盘可以审阅计划、筛选波次、复制选中 ID 的精确 `trackrun` 命令并回复待决人工决策。
- **可配置的完成边界：** `trackrun` 默认目标是 `--endpoint done`（或你在 `init` 中设置的 `endpoint`）。需要停在独立审查后时传入 `--endpoint review`，需要停在合入与原子分诊后时传入 `--endpoint land`。
- **显式人工控制：** 随时使用 `todo-flow pause|resume|cancel TRACK_ID` 暂停、恢复或取消轨道。当工作器或审查轮次上限升级出问题时，通过 `todo-flow answer DECISION_ID --text '...'` 或直接在仪表盘的 Activity 标签页回复。
- **条件性观察：** 合入后会针对审查发现与重叠 Watch 触发合入后分诊。需要单独重评时使用 `watchlist`（`todo-flow watches` / `watch-add` / `watch-dispose`）；可执行的发现会提升为现有或新建的 TODO，等待你选择。

<a id="see-it-in-action"></a>

## 查看实际操作

**我们同样在本仓库中使用 TODO Flow。** 请查看[实际配置、仪表盘截图和可复现的设置](examples/self-hosting/README.md)。

![运行中的仪表盘：TODO 选择、活动、文档审查和归档](assets/demo/dashboard-tour.gif)

*使用明确标注的合成数据，在真实仪表盘中录制。此界面导览不代表真实模型运行。*

[仪表盘截图](assets/demo/dashboard-en.png) · [韩语仪表盘](assets/demo/dashboard-ko.png) · [复现演示](DEMO.zh-CN.md) · [计划预览](assets/demo/track-example.png) · [HTML 示例](examples/retry-backoff.html) · [真实 Issue → 已合并 PR](DEMO.zh-CN.md#查看此前的公开验收运行)

导览展示了连续 TODO 列表、`trackrun` 的波次选择、当前工作器与决策等待、丰富的 HTML 轨道计划、验证/审查证据以及独立的已完成归档。了解完整执行路径，请参见[运行完整工作流](DEMO.zh-CN.md#运行完整工作流)。

## 为跨越会话的工作而设计

| 你的需要 | TODO Flow 2.0 提供的能力 |
|---|---|
| 并行推进多项任务 | 选中的轨道在独立的 Orca 或 Git worktree 中运行；编码智能体直接在各轨道分支编辑、测试并提交。 |
| 按角色混用编码智能体 | 并行使用 Claude Code (`claude`)、Codex (`codex`) 与 Gemini Antigravity (`agy`)——例如一个模型实现、另一个模型独立审查。 |
| 任意中断后干净恢复 | 计划、回执、审查裁定、分诊记录和待决问题均保存在原子化 JSON / HTML / Markdown 文件中；`todo-flow next --track ID` 根据当前可观测状态精确续接。 |
| 执行前审查计划 | HTML 轨道文档保留图表、图片、脚本和交互式模拟；Markdown 自动渲染为 HTML。 |
| 凭可验证证据交付 | exact-HEAD 验证回执、全新只读会话的独立审查、带冲突保护的单写入者合入、原子分诊、本地基线同步与经验证的 worktree 清理。 |

## 配置与工作流

### 与其他工作流共存

没有名称冲突时，全部 9 个内置 V2 技能（`todo`、`track-picks`、`trackrun`、`track-run`、`track-work`、`track-review`、`track-land`、`track-triage`、`watchlist`）保持规范名称。`install-skills --agent all` 会安装至 `.claude/skills`（Claude Code）和 `.agents/skills`（Codex 与 Gemini `agy`）。

仅为已被其他工作流占用的入口使用 `--alias ROLE=NAME`：

```sh
FLOW_STATE=/absolute/my-project/todo-flow-state
FLOW_SKILLS=/absolute/my-project/.claude/skills
todo-flow --state "$FLOW_STATE" install-skills --target "$FLOW_SKILLS" \
  --alias todo=flow-todo --alias track-picks=flow-track-picks \
  --alias track-run=flow-track-run --alias watchlist=flow-watchlist
```

如果其他工具已占用 `todo/`，请在 `init` 之前选择独立的 `--state` 路径。若别名已被占用，整个安装会中止且不覆盖原有文件或链接。后续技能更新会自动复用已保存的映射：

```sh
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS" --dry-run
# 审查更新计划并解决冲突后再应用：
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS"
```

上游文件未变更时会保留本地编辑；三方冲突会在修改任何文件前安全停止，可用 `--rollback BACKUP_ID` 恢复先前快照。参见[共存、恢复与回滚](AGENT_INSTALL.zh-CN.md#coexist-with-occupied-skill-names)。

### 混用编码智能体与按角色路由

通过 `--provider auto|claude|codex|agy|command` 以及可选的 `--model`、`--effort`、`--mode`（如 `agy --mode accept-edits`）或 `--command-template`（含 `"{prompt}"` 的 JSON argv 数组）在每次运行时指定提供商。

轨道文档也可以记录可选的 `workerPlan`，分别为 `work` 与 `review` 推荐不同的提供商、模型或推理强度——例如由 `agy` 实现并由 `claude` 独立审查（或反之）。`trackrun` 上的显式 CLI 参数始终优先。参见 [V2 工作器路由指南](skills/todo/worker-routing.md)，并可随时运行 `todo-flow doctor` 检查本机已就绪的智能体 CLI。

### Worktree 后端与启动器模式

通过 `--launcher auto|orca|git|headless` 控制轨道 worktree 和智能体会话的启动方式：

- **`auto`（默认）：** Orca 运行时优先使用托管 Orca worktree 与可见交互会话（`claude`、`codex`、`agy -i`）；Orca 不可用时记录具体回退原因并使用标准 `git worktree`。
- **`orca`：** 显式要求托管 Orca worktree 和可见 Orca 终端。
- **`git`：** 不使用 Orca，直接使用标准 `git worktree`。
- **`headless`：** 在轨道 worktree 内以非交互方式调用提供商 CLI（`claude -p`、`codex exec`、`agy -p --mode auto --add-dir <state>`）。在独立 worktree 中运行无人值守的 headless 实现工作器时，传入 `--auto-approve` 显式开启工具自动批准；独立审查会话始终保持严格只读（Claude 使用 `--disallowedTools Edit Write`，通过 `todo-flow record-review --stdin` 提交 JSON 裁定）。

启动回执与清理保证参见[工作器上下文与终端启动器](OPERATIONS.zh-CN.md#worker-context-and-terminal-launchers)。

### exact-HEAD 验证

在 `init --verify '[...]'`（可重复）中配置默认验证命令，或在每次运行时传入 `todo-flow verify TRACK_ID --cmd '[...]'`：

- 验证要求干净的 worktree 检出目录，并将退出状态、命令列表、日志以及精确的 Git `HEAD` 与 tree 摘要写入持久化回执。
- 候选未变时自动复用匹配的通过回执，除非显式指定 `--force`。
- 当直接人工审查已足够（例如仅修改文档）时，使用 `todo-flow verify TRACK_ID --skip-reason "Docs-only change reviewed directly"` 诚实记录省略原因，而非运行不必要测试或伪造通过。

<a id="necessity-based-verification-for-this-repository"></a>

#### 本仓库基于必要性判断的验证

在本仓库自身的本地工作流中，`scripts/verify_selected.py --plans /absolute/path/plans.json` 仅执行事先判定为必要的检查。协调者根据变更与现有证据作出判断，脚本绝不按文件名自动推断。计划文件使用 `version: 1` 及以 `git rev-parse HEAD^{tree}` 为键的 `plans` 对象，包含说明范围与证据的 `reason` 以及非空的 `checks` 数组：

```json
{
  "name": "focused behavior check",
  "decision": "necessary",
  "reason": "The changed selector must not launch omitted commands",
  "evidence_gap": "Source inspection alone does not demonstrate the launch boundary",
  "argv": ["uv", "run", "--frozen", "python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_verify_selected.py"]
}
```

省略的检查记录 `decision: "unnecessary"` 或 `"undetermined"` 以及 `name` 与 `reason`，不会执行。计划缺失、过时或格式无效时不执行任何检查；无法判断必要性时报告 `inconclusive`，不会回退为运行全量测试。独立审查会随变更一并审查这些取舍。

<a id="for-agents"></a>

## 智能体指南

阅读 **[AGENT_INSTALL.zh-CN.md](AGENT_INSTALL.zh-CN.md)**，执行请求范围内的安装和首次运行。复用现有配置与授权。**若未指定主要语言，请询问，并通过 `init --language en|ko|ja|zh-CN` 持久保存，用于新文档和报告。** 不要仅凭英文 README 推断语言。

验收条件应能追溯到选定结果，或此变更影响的现有不变量。将可选功能和无关缺陷单独处理，并在工作与审查中遵守已记录的用户取舍。发现改进机会不代表获准将其加入当前轨道。

[智能体设置指南](AGENT_INSTALL.zh-CN.md)涵盖项目调查、认证、语言选择、技能安装、文档审查、执行和基于证据的交接。[技能目录](skills/)包含各任务的专用指令。

## 各部分如何协作

```text
你的选择 (picks / 仪表盘)
        │
        ▼
   trackrun  ── 共享确定性评估器 (todo-flow next --track ID)
        │
        ├── 直接执行编码智能体 (claude / codex / agy)
        │     在独立 Orca 或 Git worktree 中工作
        │
        ├── 持久化项目文件 (todo/: 计划、回执、审查、分诊)
        │
        └── verify → [open-pr] → 独立审查 ↔ fix-loop
                → land → 原子分诊 → sync-local → cleanup → done

本地仪表盘全程读取同一份文件。
```

一份已安装的 CLI 可服务多个项目。每个项目拥有各自的 `todo/`（或 `--state`）目录、worktree、已安装技能和本地仪表盘。无需共享服务器、数据库守护进程或常驻监督 LLM。

| 组件 | 支持情况 |
|---|---|
| 编码智能体 | Claude Code (`claude`)、Codex (`codex`)、Gemini Antigravity (`agy`) 及自定义 `--provider command` |
| Worktree 与会话 | Orca 托管 worktree 与可见交互终端（优先）；任意环境均支持标准 `git worktree` 与 headless 回退 |
| 交付 | 本地 Git 分支与合并；可选通过 `gh` 创建/合并 GitHub PR |
| 项目状态 | 纯 HTML / Markdown / JSON 文件（`state_format: 2`），原子写入与 POSIX 文件锁；无需 SQLite 或 `ripgrep` |
| 语言 | 英语、韩语、日语、简体中文的项目设置、仪表盘界面及全部五份核心指南 |
| 环境 | 已在 macOS 与 Linux CI 验证；当前 POSIX 文件锁实现暂不支持 Windows |

## 更新

```sh
todo-flow --version
todo-flow --state /absolute/project/todo compatibility --target /absolute/project/.agents/skills
todo-flow diagnose-versions --wheel /absolute/todo_flow-X.Y.Z-py3-none-any.whl
```

对于通过 `uv` tool 安装的环境，`todo-flow upgrade --wheel /absolute/new-release.whl --dry-run` 用于规划引擎升级；停止仪表盘与驱动后省略 `--dry-run` 应用更新。更新器会校验兼容性、备份工具环境，并在安装或验证失败时自动回滚。

随后对每个项目运行 `todo-flow --state STATE update-skills --target PATH --dry-run` 检查技能变更，确认后省略 `--dry-run` 应用。本地编辑及别名/状态绑定均会被保留；冲突会在修改任何文件前停止。

发行版来源验证（`gh attestation verify`）、中断更新恢复和回滚命令见[更新、回滚与恢复指南](UPDATES.zh-CN.md)。（从 `0.1.x` 升级至 `2.0.0` 需要初始化新的 `state_format: 2` 目录，参见[从 `0.1.x` 迁移到 `2.0.0`](#migrating-from-01x-to-200)。）

## 常见问题

**它会替代我的编程智能体吗？** 不会。它使用你已认证的 `claude`、`codex` 或 `agy` CLI（或自定义命令）协调选定轨道。你继续使用自己的模型、订阅和项目配置。

**数据在哪里？有共享数据库吗？** 每个项目拥有各自的 `todo/`（或 `--state`）目录，内含纯 HTML、Markdown 和 JSON 文件。无需共享服务器、SQLite 数据库或外部搜索守护进程。

**会话或驱动进程停止后会怎样？** 重新运行 `trackrun TRACK_ID` 或检查 `todo-flow next --track TRACK_ID`。由于 `next` 纯粹基于持久化文件和 Git 状态推导下一步，中断任务会干净续接，既不重复工作也不会误报完成。

**会自动合并吗？** v2 默认目标是 `--endpoint done`，会在 exact-HEAD 验证与独立审查通过后执行合入、原子分诊、本地 `git pull --ff-only` 同步以及经验证的 worktree 清理。如需停在独立审查后，请传入 `--endpoint review`（或在 `init --endpoint review` 中设为默认）。已有 GitHub 分支保护规则仍然有效。

**可以同时并行运行多少条轨道？** 可按需向 `trackrun` 传入任意数量的轨道 ID。默认不设固定并发上限，直接并行执行所有选中的轨道；仅在需要限流时传入可选的 `--jobs N`，并在运行前通过 `todo-flow picks` 查看无冲突并行波次。

**费用如何？** TODO Flow 采用 MIT 许可证。模型用量和 GitHub 操作按你现有账号与计费方式计算。并行运行多条轨道可能增加模型消耗。

**可以只切换仪表盘语言而不改动项目设置吗？** 可以。仪表盘语言切换仅在当前浏览器中按项目记住显示偏好，不会翻译已有轨道文档，也不会改变项目配置的智能体主语言。

**必须安装 Orca 或 Jev 吗？** 都不必须。Orca 运行时会自动优先提供可见托管 worktree 终端，没有它也能通过标准 `git worktree` 随处运行。Jev 仅是 `todo` 和 `watchlist` 技能中的可选推荐工具，并非依赖项。

<a id="current-scope"></a>

## 当前范围

最新发行版：**[v2.0.1](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1)**（完整 `2.0.x` 说明及历史 `0.0.1`–`0.1.2` 记录见 [CHANGELOG.md](CHANGELOG.md)）。

- **已完成端到端实测：** 使用真实的 Gemini `agy` + Claude Code 混合并行轨道完成全链路实测（包括真实合并冲突恢复、跨提供商独立审查、原子分诊、经验证清理与真实 Chromium 仪表盘 QA），并通过单元测试、本地 Git 集成、仪表盘 i18n、翻译校验及隔离 `uv tool` 升级/回滚冒烟测试。
- **每份状态对应单个仓库：** 一个状态目录管理一个 Git 仓库。尚未实现 Forgejo、子模块或跨多仓库协调合入。
- **直接 worktree 执行与只读审查：** 实现工作器直接在独立轨道 worktree 中执行完整 Git 与文件操作；独立审查会话始终保持严格只读。
- **受限审查循环：** 连续审查未通过会在 `max_review_rounds`（默认 `3`）处停止并升级为显式人工决策等待（`awaiting-decision`），避免无限循环。
- **经验证的自动清理：** 已完成轨道在保留文档、回执、日志和 Git 历史的同时自动移除自有 worktree，并在 Git 与 Orca 清单中双重验证已清除。存在未合入用户改动的资源会记录原因并予以保留。参见[清理与恢复](OPERATIONS.zh-CN.md#cleanup-migration-and-hooks)。
- **平台与状态格式：** 已在 macOS 与 Linux（POSIX 锁）验证；分布式文件系统与 Windows 尚未验证。旧 `0.1.x`（`state_format: 1`）目录会受显式保护以防静默覆盖，而非就地升级。

## 文档与贡献

[更新与回滚](UPDATES.zh-CN.md) · [运维与恢复](OPERATIONS.zh-CN.md) · [演示与验收测试](DEMO.zh-CN.md) · [贡献指南](CONTRIBUTING.md) · [变更记录](CHANGELOG.md) · [智能体仓库规则](AGENTS.md) · [CI 配置](.github/workflows/ci.yml)

请通过仓库 Issues 报告缺陷或提出改进，并附上可安全公开的最小复现。贡献流程和本地验证命令见 [CONTRIBUTING.md](CONTRIBUTING.md)。`docs/` 中的本地设计笔记被 Git 忽略，使用或构建项目不依赖它们。

如需复用已确认的反馈，请参阅[已确认反馈的复用指南](AGENTS.md#reusing-confirmed-feedback)：在现有规则旁保留来源、适用范围、可公开的反例和检查方法。实施者的提议不等于用户批准，记录规则也不能替代未满足的条件或发现项的处置。

**[MIT 许可证](LICENSE)** · Copyright © 2026 TODO Flow contributors.
