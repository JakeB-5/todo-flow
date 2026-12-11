# TODO Flow

**Pick the work. Let agents carry it forward.**

Turn selected TODOs into parallel worktree execution, independent exact-HEAD reviews, and verified delivery—with durable files that outlive any chat session and a loopback dashboard that shows who is doing what.

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md)

[Installation](AGENT_INSTALL.md) · [Operations](OPERATIONS.md) · [Updates](UPDATES.md) · [Demo](DEMO.md)

[What changed in 2.0](#whats-new-in-20) · [Quick start](#quick-start) · [Use skills](#use-skills) · [See it in action](#see-it-in-action) · [For agents](#for-agents)

[![License: MIT](https://img.shields.io/badge/license-MIT-257854)](LICENSE) [![Release: v2.0.1](https://img.shields.io/badge/release-v2.0.1-257854)](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) [![Python: 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab)](pyproject.toml)

## TODO Flow in 15 seconds

<!-- gitreels:start -->
<p align="center">
  <a href="https://gitreels.com/JakeB-5/todo-flow"><img src="https://gitreels.com/JakeB-5/todo-flow.webp" alt="TODO Flow in 15 seconds" width="100%"></a>
  <br>
  <a href="https://gitreels.com"><img src="https://gitreels.com/badge.svg" alt="Made with GitReels" height="24"></a>
  <a href="https://gitreels.com/JakeB-5/todo-flow"><img src="https://gitreels.com/api/badges/rotw/JakeB-5/todo-flow.svg" alt="Reel of the Week #1 on GitReels" height="24"></a>
</p>
<!-- gitreels:end -->

*A 15-second overview generated from the README by GitReels.*

<a id="whats-new-in-20"></a>

## What changed in 2.0 (v2 vs. v1)

**TODO Flow 2.0.0** is an architectural reset designed around how modern coding agents actually work.

In v1 (`0.0.1`–`0.1.2`), coding agents ran inside a read-only sandbox, returned JSON file-content proposals, and relied on an ~18,000-line host engine (~80 modules) to patch files, run verification, scrape transcripts, and coordinate multi-step repair tasks. That indirection made normal multi-file refactors, local test iteration, file deletion, and adding new agent CLIs slow and brittle.

In **v2 (`2.0.0`)**, coding agents work **directly inside each track's isolated worktree**—editing files, deleting or renaming freely, running focused tests locally, and committing on the track branch—while a lean deterministic CLI spine (~5,000 lines across 19 modules) enforces every workflow, evidence, review, landing, triage, sync, and cleanup boundary.

| Area | v1 (`0.0.1`–`0.1.2`) | v2 (`2.0.0`) |
|---|---|---|
| **Worker execution** | Read-only agents returned JSON file-content proposals applied by the host; no file deletions or binary edits; every fix needed a host round-trip. | **Direct-execution workers** edit, delete, run focused tests, and commit directly inside each track's isolated worktree. |
| **Orchestration engine** | ~80 modules (~18k LOC) with separate claim, proposal, task-queue, and repair engines plus a SQLite cache. | **One shared deterministic state machine** (`todo-flow next --track ID`) across ~19 modules (~5k LOC) powering both single-track skill sessions and parallel `trackrun`. Pure JSON / HTML / Markdown files; no SQLite or `ripgrep` dependency. |
| **Supported coding agents** | Claude Code (`claude`) and Codex (`codex`) through bespoke App Server / transcript wrappers. | First-class **Claude Code (`claude`)**, **Codex (`codex`)**, and **Gemini Antigravity CLI (`agy`)**, plus custom `--provider command`. Mix providers across roles (e.g., implement with `agy`, independently review with `claude`). |
| **Worktrees & terminals** | Tight coupling to Codex App Server and Claude transcript collection with complex terminal wrappers. | **Orca-first, plain `git worktree` baseline.** Automatically launches visible interactive sessions in managed Orca worktrees when Orca is running, and falls back cleanly to plain `git worktree` (and explicit headless mode when needed) everywhere else. |
| **Review loop & landing** | Stopped at review unless `allow_land` was pre-configured; left local checkout sync manual; merge conflicts required multi-step integration repair tasks. | Explicit `--endpoint review\|land\|done` (default `done`), bounded `max_review_rounds` (default `3`) escalating to `awaiting-decision`, automatic `git merge --abort` protection on landing conflicts, mandatory atomic triage, and safe `git pull --ff-only` local sync before `done`. |
| **State & CLI compatibility** | `state_format: 1` (`.catalog.json` + SQLite index + legacy flags such as `--verify-preflight`, `--verify-related`, `--verify-concurrency`, `--worker-attempt-limit`). | **Breaking `state_format: 2`** (`config_format: 2`, `worker_protocol: 3`, `skill_protocol: 2`). V2 detects legacy v1 directories and refuses silent overwrite. |

### What stayed the same

V2 simplified the engine **without weakening a single delivery or safety invariant**:

- **Files remain the source of truth:** HTML/Markdown track plans (preserving diagrams, images, scripts, and simulations) and JSON receipts outlive every agent session.
- **Strict human control boundaries:** Registration (`todo`), read-only selection (`picks` / dashboard), and explicit execution (`trackrun IDs`) remain separate.
- **Exact-HEAD verification:** `todo-flow verify` binds command results to exact Git HEAD and tree digests, reuses matching receipts on unchanged trees, and supports explicit `--skip-reason` omission when no executable check is necessary.
- **Independent exact-HEAD review:** Reviews run in a fresh, strictly read-only session against the exact candidate HEAD with contradiction guards (`verdict: met` cannot coexist with P0/P1 findings or unmet conditions).
- **Atomic post-landing triage & verified cleanup:** Confirmed landings cannot be marked `done` until all findings and overlapping watches are atomically triaged (in-scope defects cannot escape into follow-up TODOs or watches), local `base` is safely fast-forwarded, and owned worktrees are verified absent in both Git and Orca.
- **4-language dashboard & guarded upgrades:** Loopback dashboard (`en`, `ko`, `ja`, `zh-CN`) with live decision answers, dark/light themes, completed archive, and rollback-capable `uv tool` upgrades.

### Migrating from `0.1.x` to `2.0.0`

V2 uses `state_format: 2` and does not migrate `0.1.x` (`state_format: 1`) directories in place:

1. **Install `v2.0.1`** from the [v2.0.1 GitHub Release](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) wheel or from source (`uv tool install --reinstall .`).
2. **Preserve your v1 state** (keep or archive the old `todo/` directory) and initialize a fresh V2 state directory with `todo-flow init` (or pass `--state todo-v2`).
3. **Install V2 skills** with `todo-flow install-skills --agent all` (`.claude/skills` for Claude Code and `.agents/skills` for Codex and Gemini `agy`).

<a id="quick-start"></a>

## Quick start

Choose **English (`en`), Korean (`ko`), Japanese (`ja`) or Simplified Chinese (`zh-CN`) during project setup**. This sets the project's default dashboard language and the language requested from agents for reports and new track documents. Skill instructions remain English. The dashboard also has an English / 한국어 / 日本語 / 简体中文 switch for your personal display preference.

### Let your agent set it up

Paste this into your coding-agent chat, replacing the project path:

```text
Install TODO Flow in /absolute/my-project following
https://github.com/JakeB-5/todo-flow/blob/main/AGENT_INSTALL.md.
Ask me to choose en, ko, ja or zh-CN if I have not specified a language.
Install the skills for the agent I am using and verify the CLI, dashboard
and skill discovery. Report the result; I will register my first TODO next.
```

[For agents](#for-agents) explains the installation contract.

<details>
<summary>Install manually</summary>

### Install manually

Prerequisites: **Python 3.11+, uv, Git, and an authenticated Claude Code (`claude`), Codex (`codex`), or Gemini Antigravity (`agy`) CLI**. GitHub PR integration additionally needs authenticated `gh`. Orca CLI is optional (preferred automatically when running; plain `git worktree` works everywhere). Install from the [v2.0.1 release](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1) wheel or a local checkout:

```sh
uv tool install .
todo-flow --version
```

In the **target project**, initialize a V2 state directory, install skills for your coding agents, verify environment readiness, and start the loopback dashboard:

```sh
cd /absolute/my-project
todo-flow init --repo . --base main --provider auto \
  --language en \
  --verify '["python3","-m","unittest","discover","-v"]'

# Installs to .claude/skills (Claude Code) and .agents/skills (Codex & Gemini agy)
todo-flow install-skills --agent all
todo-flow doctor
todo-flow serve --port 8765
```

Use `--language ko`, `--language ja` or `--language zh-CN` for the other supported languages, `--provider auto|claude|codex|agy` for the default coding agent, and `--endpoint review|land|done` for the default completion boundary (default: `done`). Add `--github OWNER/REPOSITORY` to `init` for GitHub PR integration.

Keep the dashboard server running and open **http://127.0.0.1:8765**. Continue with the skill examples below. [Detailed setup and recovery](AGENT_INSTALL.md).

</details>

<a id="use-skills"></a>

### From the first TODO to a result

Open your **target project** in your coding agent after installation. Enter the examples below in the **agent's chat input**. [Codex](https://developers.openai.com/plugins/build/skills) uses `$skill-name`, [Claude Code](https://code.claude.com/docs/en/skills) uses `/skill-name`, and **Gemini Antigravity (`agy`)** discovers `.agents/skills/` automatically.

| Purpose | Codex | Claude Code | Gemini (`agy`) |
|---|---|---|---|
| Investigate and register a plan; no execution | `$todo REQUIREMENT` | `/todo REQUIREMENT` | `use todo: REQUIREMENT` |
| Recommend tracks and parallel waves; read-only | `$track-picks` | `/track-picks` | `use track-picks` |
| Execute the track IDs you selected | `$trackrun TRACK_ID` | `/trackrun TRACK_ID` | `use trackrun TRACK_ID` |
| Reassess conditional observations | `$watchlist` | `/watchlist` | `use watchlist` |

1. **Register:** Ask your agent to investigate and register a requirement with `todo`. You receive a track ID and a reviewable HTML plan ([example plan](examples/retry-backoff.html)).
2. **Review and select:** Open the returned document link or the dashboard at **http://127.0.0.1:8765**, or run `todo-flow picks` / `track-picks` to inspect ready tracks, open decisions, blocked tracks, and conflict-free parallel waves.
3. **Run:** Execute selected track IDs in your agent session or directly in a **terminal in the target project**:

```sh
trackrun TRACK_ID_1 TRACK_ID_2 --provider auto
```

Both single-track skill sessions and the non-LLM parallel driver share one deterministic evaluator (`todo-flow next --track ID`):

```text
prepare-worktree → implement → verify → [open-pr] → review ↔ fix-loop → land → triage → sync-local → cleanup → complete → done
```

If a skill is missing, verify that it was installed in `.agents/skills` (Codex & Gemini `agy`) or `.claude/skills` (Claude Code), then reopen the agent session in that project. If you installed an alias, invoke that alias (for example, `$flow-todo` / `/flow-todo`).

Use `--endpoint review` to stop after independent exact-HEAD review, `--endpoint land` to stop after landing and triage, or `--endpoint done` (default) to also fast-forward local `base` (`git pull --ff-only`) and remove owned worktrees with verified Git + Orca absence.

## Development activity, up to 33×.

![From TODO to delivered. 33× daily commit activity.](assets/metrics/workflow-impact.png)

**Register. Pick. Run.** You set the direction; replaceable agents carry out investigation, implementation, verification, and independent review, then landing, triage, local sync, and cleanup when authorized.

<sub>Anonymous predecessor workflow: daily commits increased from 9.3 in January to 316.3 in September 2026 (September 1–23). Commit activity, not a measured multiplier of labor productivity or a benchmark of this package.</sub>

<details>
<summary>January–September growth and measurement notes</summary>

![Daily development activity from January to September](assets/metrics/workflow-growth.png)

Adjusted source changes per day increased **4.52× from June to September**; recorded completion transitions per day increased **2.30× from July to September**. Different metrics describe different outcomes: January–September source changes rose 1.09×, and September completion transitions were lower than August.

![Monthly source additions, deletions and exclusions](assets/metrics/source-changes.png)

[Method and monthly figures](assets/metrics/README.md) · [Aggregate JSON](assets/metrics/measurements.json) · [CSV](assets/metrics/monthly.csv). These are observations from predecessor operations, not a controlled causal experiment. Identifying source material is not published.

</details>

## The workflow cycle

![TODO Flow cycle: todo registers plans, trackpicks recommends tracks for your selection, trackrun executes selected IDs, and watchlist reassesses conditional observations. Actionable follow-ups return to todo.](assets/workflow/cycle-en.svg)

**`todo` → `track-picks` → `trackrun` → `watchlist` → `todo`.** Register a reviewable plan, pick the tracks you want to execute, run those track IDs in parallel worktrees, and reassess conditional observations as the codebase evolves.

- **Read-only selection:** `todo-flow picks` / `track-picks` and the dashboard never launch workers on their own. The dashboard lets you inspect plans, filter waves, copy the exact `trackrun` command for selected IDs, and answer open human decisions.
- **Configurable completion boundary:** `trackrun` defaults to `--endpoint done` (or whatever `endpoint` you configured in `init`). Pass `--endpoint review` to stop after independent review, or `--endpoint land` to stop after landing and atomic triage.
- **Explicit human control:** Pause, resume, or cancel tracks anytime with `todo-flow pause|resume|cancel TRACK_ID`. When a worker or review round limit escalates a question, answer it via `todo-flow answer DECISION_ID --text '...'` or directly in the dashboard's Activity tab.
- **Conditional observations:** Landing triggers post-landing triage across review findings and overlapping watches. Use `watchlist` (`todo-flow watches` / `watch-add` / `watch-dispose`) for standalone reassessment; actionable findings promote into an existing or new TODO that awaits your selection.

<a id="see-it-in-action"></a>

## See it in action

**We use TODO Flow on this repository as well.** See the [setup, dashboard capture and reproducible configuration](examples/self-hosting/README.md).

![TODO selection, activity, document review and archive in the running dashboard](assets/demo/dashboard-tour.gif)

*Captured from the real dashboard with explicitly labeled synthetic data. This UI tour does not represent a live model run.*

[Dashboard screenshot](assets/demo/dashboard-en.png) · [한국어 dashboard](assets/demo/dashboard-ko.png) · [Reproduce the demo](DEMO.md) · [Plan preview](assets/demo/track-example.png) · [Example HTML](examples/retry-backoff.html) · [Real issue → merged PR](DEMO.md#inspect-a-previous-public-acceptance-run)

The tour shows the continuous TODO list, wave selection for `trackrun`, active workers and decision waits, rich HTML track plans, verification/review evidence, and the separate completed archive. For the full execution path, follow the [two-track walkthrough](DEMO.md#run-the-full-workflow).

## Built for work that outlives a chat

| What you need | What TODO Flow 2.0 provides |
|---|---|
| Move several tasks forward in parallel | Selected tracks run in isolated Orca or Git worktrees; coding agents edit, test, and commit directly on each track branch. |
| Mix coding agents across roles | Run Claude Code (`claude`), Codex (`codex`), and Gemini Antigravity (`agy`) side by side—for example, implementing with one provider and reviewing with another. |
| Recover cleanly after any interruption | Plans, receipts, review verdicts, triage records, and open decisions live in atomic JSON / HTML / Markdown files; `todo-flow next --track ID` resumes from exact observable state. |
| Review the plan before execution | HTML track documents preserve diagrams, images, scripts, and interactive simulations. Markdown renders to HTML automatically. |
| Deliver with verifiable evidence | Exact-HEAD verification receipts, fresh read-only independent reviews, single-writer landing with conflict protection, atomic triage, local base sync, and verified worktree cleanup. |

## Configuration and workflows

### Coexist with another workflow

Without collisions, all nine bundled V2 skills (`todo`, `track-picks`, `trackrun`, `track-run`, `track-work`, `track-review`, `track-land`, `track-triage`, `watchlist`) keep their canonical names. `install-skills --agent all` installs to `.claude/skills` (Claude Code) and `.agents/skills` (Codex & Gemini `agy`).

Use `--alias ROLE=NAME` only for entrypoints already occupied by another workflow:

```sh
FLOW_STATE=/absolute/my-project/todo-flow-state
FLOW_SKILLS=/absolute/my-project/.claude/skills
todo-flow --state "$FLOW_STATE" install-skills --target "$FLOW_SKILLS" \
  --alias todo=flow-todo --alias track-picks=flow-track-picks \
  --alias track-run=flow-track-run --alias watchlist=flow-watchlist
```

If another tool already owns `todo/`, pick a separate `--state` path before running `init`. An occupied alias aborts the whole installation without overwriting existing files or links. Later skill updates reuse the saved mapping automatically:

```sh
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS" --dry-run
# Review the plan and resolve any conflicts before applying:
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS"
```

Local edits are preserved when upstream files are unchanged; three-way conflicts halt cleanly before mutating any file, and `--rollback BACKUP_ID` restores prior snapshots. See [coexistence, recovery and rollback](AGENT_INSTALL.md#coexist-with-occupied-skill-names).

### Mix coding agents and per-role routing

Choose providers per run with `--provider auto|claude|codex|agy|command`, plus optional `--model`, `--effort`, `--mode` (e.g., `agy --mode accept-edits`), or `--command-template` (JSON argv array containing `"{prompt}"`).

Track documents can also record an optional `workerPlan` recommending separate providers, models, or reasoning effort for `work` vs. `review`—for example, implementing with `agy` and running independent review with `claude` (or vice versa). Explicit CLI flags on `trackrun` always take precedence. See the [V2 worker routing guide](skills/todo/worker-routing.md) and run `todo-flow doctor` anytime to check which agent CLIs are installed and ready.

### Worktree backends and launcher modes

Control how track worktrees and agent sessions launch with `--launcher auto|orca|git|headless`:

- **`auto` (default):** Prefers managed Orca worktrees and visible interactive agent sessions (`claude`, `codex`, `agy -i`) whenever Orca is running, and falls back to plain `git worktree` (recording any concrete fallback reason) when Orca is unavailable.
- **`orca`:** Explicitly requires managed Orca worktrees and visible Orca terminals.
- **`git`:** Uses plain `git worktree` without Orca.
- **`headless`:** Runs non-interactive provider CLI invocations (`claude -p`, `codex exec`, `agy -p --mode auto --add-dir <state>`) inside the track worktree. For unattended headless implementation workers in isolated worktrees, pass `--auto-approve` to opt into provider tool auto-approval; independent review sessions always remain strictly read-only (`--disallowedTools Edit Write` for Claude, JSON verdicts submitted via `todo-flow record-review --stdin`).

See [worker context and terminal launchers](OPERATIONS.md#worker-context-and-terminal-launchers) for launch receipts and cleanup guarantees.

### Exact-HEAD verification

Configure default verification commands in `init --verify '[...]'` (repeatable) or pass `--cmd '[...]'` per run to `todo-flow verify TRACK_ID`:

- Verification requires a clean worktree checkout and binds exit status, command list, logs, and exact Git `HEAD` + tree digests into a durable receipt.
- Unchanged candidates automatically reuse matching passed receipts unless `--force` is specified.
- When direct inspection is sufficient (for example, documentation-only edits), record an honest omission with `todo-flow verify TRACK_ID --skip-reason "Docs-only change reviewed directly"` instead of running unnecessary suites or fabricating a pass.

<a id="necessity-based-verification-for-this-repository"></a>

#### Necessity-based verification for this repository

For this repository's own local workflow, `scripts/verify_selected.py --plans /absolute/path/plans.json` runs only checks judged necessary before execution. The coordinator assesses the change and existing evidence; the script never infers necessity from file names. The plan file uses `version: 1` and a `plans` object keyed by `git rev-parse HEAD^{tree}`, with a `reason` and nonempty `checks` array:

```json
{
  "name": "focused behavior check",
  "decision": "necessary",
  "reason": "The changed selector must not launch omitted commands",
  "evidence_gap": "Source inspection alone does not demonstrate the launch boundary",
  "argv": ["uv", "run", "--frozen", "python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_verify_selected.py"]
}
```

Omitted checks record `decision: "unnecessary"` or `"undetermined"` with `name` and `reason` and never execute. Missing, stale, or malformed plans execute no checks, and undetermined necessity reports `inconclusive` without falling back to the whole suite. Independent review assesses these choices alongside the change.

## For agents

Read **[AGENT_INSTALL.md](AGENT_INSTALL.md)** and perform the requested installation and first-run scope. Reuse existing configuration and authorization. **Ask for the primary language if it was not specified; persist it with `init --language en|ko|ja|zh-CN` and use it for new documents and reports.** Do not infer language solely from the English README.

Acceptance conditions should trace to the selected outcome or an existing invariant affected by the change. Keep optional features and unrelated defects separate, and honor recorded user tradeoffs during work and review. Discovering an improvement does not authorize adding it to the current track.

[Agent setup](AGENT_INSTALL.md) covers project discovery, authentication, language selection, skill installation, document review, execution, and evidence-based handoff. [Skills](skills/) contain the task-specific instructions.

## How it fits together

```text
Your selection (picks / dashboard)
        │
        ▼
   trackrun  ── shared deterministic evaluator (todo-flow next --track ID)
        │
        ├── Direct-execution coding agents (claude / codex / agy)
        │     in isolated Orca or Git worktrees
        │
        ├── Durable project files (todo/: plans, receipts, reviews, triage)
        │
        └── verify → [open-pr] → independent review ↔ fix-loop
                → land → atomic triage → sync-local → cleanup → done

Loopback dashboard reads the same files throughout.
```

One installed CLI serves multiple projects. Each project owns its own `todo/` (or `--state`) directory, worktrees, installed skills, and loopback dashboard. There is no shared server, database daemon, or resident supervisor LLM.

| Component | Support |
|---|---|
| Coding agents | Claude Code (`claude`), Codex (`codex`), Gemini Antigravity (`agy`), and custom `--provider command` |
| Worktrees & sessions | Orca managed worktrees & visible interactive terminals (first choice); plain `git worktree` and headless fallback everywhere |
| Delivery | Local Git branches and merges; optional GitHub PRs via `gh` |
| Project state | Pure HTML / Markdown / JSON files (`state_format: 2`) with atomic writes and POSIX file locking; no SQLite or `ripgrep` needed |
| Language | English, Korean, Japanese, and Simplified Chinese project settings, dashboard UI, and all five core guides |
| Environment | Validated on macOS and Linux CI; Windows is not supported by the current POSIX file-locking implementation |

## Updates

```sh
todo-flow --version
todo-flow --state /absolute/project/todo compatibility --target /absolute/project/.agents/skills
todo-flow diagnose-versions --wheel /absolute/todo_flow-X.Y.Z-py3-none-any.whl
```

For an installed `uv` tool, `todo-flow upgrade --wheel /absolute/new-release.whl --dry-run` plans an engine update; omit `--dry-run` to apply it while dashboards and drivers are stopped. The updater checks project compatibility, backs up the tool environment, and rolls back automatically if installation or verification fails.

Then update each project's installed skills with `todo-flow --state STATE update-skills --target PATH --dry-run`, and apply without `--dry-run`. Local edits and alias/state bindings are preserved; conflicts stop before any file changes.

See [Update, rollback and recovery guide](UPDATES.md) for provenance verification (`gh attestation verify`), interrupted-update recovery, and rollback commands. (Upgrading from `0.1.x` to `2.0.0` requires initializing a fresh `state_format: 2` directory; see [Migrating from 0.1.x to 2.0.0](#migrating-from-01x-to-200).)

## FAQ

**Does this replace my coding agent?** No. It coordinates selected tracks using your authenticated `claude`, `codex`, or `agy` CLI (or a custom command). You keep your own models, subscriptions, and project configuration.

**Where is the data? Is there a shared database?** Each project owns its `todo/` (or `--state`) directory containing plain HTML, Markdown, and JSON files. No shared server, SQLite database, or external search daemon is required.

**What happens when a session or driver stops?** Re-run `trackrun TRACK_ID` or inspect `todo-flow next --track TRACK_ID`. Because `next` derives the exact next step purely from durable files and Git state, interrupted runs resume cleanly without duplicating work or claiming false completion.

**Will it merge automatically?** By default, V2 targets `--endpoint done`, which lands after exact-HEAD verification and independent review, then runs atomic triage, local `git pull --ff-only` sync, and verified worktree cleanup. Pass `--endpoint review` (or configure `init --endpoint review`) whenever you want execution to stop after independent review. Existing GitHub branch protections still apply.

**How many tracks can I run in parallel?** Pass as many track IDs to `trackrun` as you want to execute together. By default, `trackrun` runs all selected tracks concurrently with no fixed count cap; pass optional `--jobs N` only if you want to throttle simultaneous tracks, and use `todo-flow picks` to inspect conflict-free parallel waves beforehand.

**What does it cost?** TODO Flow is MIT licensed. Model usage and GitHub actions follow your existing provider accounts and billing. Running multiple tracks in parallel can increase model usage.

**Can I change dashboard language without changing the project?** Yes. The dashboard language switch stores your browser display preference per project without translating authored track documents or altering the project's configured agent language.

**Do I need Orca or Jev?** Neither is required. Orca is preferred automatically when running for visible managed worktree terminals, and plain `git worktree` works everywhere without it. Jev is an optional recommendation in `todo` and `watchlist` skills, never a dependency.

<a id="current-scope"></a>

## Current scope

Latest release: **[v2.0.1](https://github.com/JakeB-5/todo-flow/releases/tag/v2.0.1)** (see [CHANGELOG.md](CHANGELOG.md) for the full `2.0.x` release notes and historical `0.0.1`–`0.1.2` records).

- **Verified end-to-end:** Exercised with real mixed Gemini `agy` + Claude Code parallel tracks (including real merge-conflict recovery, cross-provider independent review, atomic triage, verified cleanup, and live Chromium dashboard QA), alongside unit, local Git integration, dashboard i18n, translation, and isolated `uv tool` upgrade/rollback smoke tests.
- **Single repository per state:** One Git repository per state directory. Forgejo, submodules, and coordinated multi-repository landing are not implemented.
- **Direct worktree execution & read-only review:** Implementation workers operate directly inside isolated track worktrees with full Git/file capabilities; independent review sessions remain strictly read-only.
- **Bounded review loops:** Repeated review failures stop at `max_review_rounds` (default `3`) and escalate to an explicit human `awaiting-decision` wait rather than looping indefinitely.
- **Verified automatic cleanup:** Completed tracks automatically remove owned worktrees and verify absence in both Git and Orca inventories while retaining documents, receipts, logs, and Git history. Resources with unmerged user changes are preserved with an explicit reason. See [cleanup and recovery](OPERATIONS.md#cleanup-migration-and-hooks).
- **Platform and state format:** Validated on macOS and Linux (POSIX locking); distributed filesystems and Windows are not validated. Legacy `0.1.x` (`state_format: 1`) directories are explicitly protected against silent overwrite rather than upgraded in place.

## Documentation and contributing

[Updates and rollback](UPDATES.md) · [Operations and recovery](OPERATIONS.md) · [Demo and acceptance test](DEMO.md) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Agent repository rules](AGENTS.md) · [CI configuration](.github/workflows/ci.yml)

Report bugs or propose improvements through repository Issues; include a minimal public-safe reproduction. Contribution and local validation commands are in [CONTRIBUTING.md](CONTRIBUTING.md). Local design notes in `docs/` are ignored and are not required to use or build the project.

For reusable confirmed feedback, see [Reusing confirmed feedback](AGENTS.md#reusing-confirmed-feedback): keep the source, scope, public counterexample and check beside the existing rule. An implementer proposal is not user approval, and recording a rule does not replace unmet conditions or finding dispositions.

**[MIT License](LICENSE)** · Copyright © 2026 TODO Flow contributors.
