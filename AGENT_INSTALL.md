# TODO Flow — agent installation and first run

[English](AGENT_INSTALL.md) · [한국어](AGENT_INSTALL.ko.md) · [日本語](AGENT_INSTALL.ja.md) · [简体中文](AGENT_INSTALL.zh-CN.md)

[README](README.md) · [Operations](OPERATIONS.md) · [Updates](UPDATES.md) · [Demo](DEMO.md)

Follow the user's requested scope. Reuse existing installation, configuration and authorization. This document is not independent permission to execute work or land changes. Complete authorized reversible preparation; ask only for missing decisions or authentication the user must perform.

## 1. Confirm the target and language

Distinguish the TODO Flow checkout from the user's target project. Read the target's `AGENTS.md`, development instructions, verification commands, Git remote, base branch, existing skills and state configuration.

**Primary language is a user choice: English (`en`), Korean (`ko`), Japanese (`ja`) or Simplified Chinese (`zh-CN`).** Reuse an existing project language or an explicit preference in this request. Otherwise ask the user which language to use. Continue independent environment inspection while waiting, but do not silently decide from the language of this README. Skill instructions remain English; reports, questions and newly written documents use the selected language unless explicitly overridden.

```sh
FLOW_SOURCE='/absolute/todo-flow'
FLOW_PROJECT='/absolute/my-project'
FLOW_STATE="$FLOW_PROJECT/todo"
FLOW_SKILLS="$FLOW_PROJECT/.agents/skills"

git -C "$FLOW_PROJECT" rev-parse --show-toplevel
git -C "$FLOW_PROJECT" status --short
git -C "$FLOW_PROJECT" rev-parse --verify HEAD
```

For Claude Code sessions, use `.claude/skills`. For Codex and Gemini Antigravity (`agy`) sessions, use `.agents/skills`. Variables may not survive separate shell calls: redeclare them or use absolute paths. If `todo/` belongs to a different tool (or a legacy v1 state), select a separate state directory rather than overwriting it. Preserve existing changes, Git history and skill installations.

## 2. Prepare tools and authentication

Check Python 3.11+, uv, Git, and the chosen authenticated coding agent CLI: **Claude Code (`claude`)**, **Codex (`codex`)**, or **Gemini Antigravity (`agy`)**. GitHub PR integration also needs authenticated `gh`. Orca CLI is optional (used automatically when available; plain `git worktree` works everywhere). Verify environment readiness with `todo-flow doctor`. Keep credentials out of documents, configuration and output.

Install from source or a published release wheel:

```sh
cd "$FLOW_SOURCE"
uv sync --frozen
uv tool install .
export PATH="$(uv tool dir --bin):$PATH"
todo-flow --version
trackrun --version
todo-flow doctor
```

The official repository is [https://github.com/JakeB-5/todo-flow](https://github.com/JakeB-5/todo-flow); release artifacts and checksums are on [GitHub Releases](https://github.com/JakeB-5/todo-flow/releases).

Version `2.0.0` (V2) replaces v1's read-only JSON file-proposal host engine with direct-execution coding workers in isolated worktrees driven by the shared deterministic `todo-flow next` state machine, and adds first-class **Gemini Antigravity (`agy`)** support alongside Claude Code and Codex. Existing `format: 1` state directories are detected and preserved untouched; initialize a fresh v2 state directory when upgrading from v1. See [the update guide](UPDATES.md), [worker execution](OPERATIONS.md#worker-context-and-terminal-launchers), and [landing & repair behavior](OPERATIONS.md#review-landing-and-completion).

## 3. Configure the project

If initialized, read `STATE/config.json` and reuse its configuration. Do not re-run `init` during an active run.

For a new project, obtain values from the actual repository:

| Setting | Source |
|---|---|
| `--repo`, `--state` | Target Git root and separate canonical V2 state directory |
| `--language en\|ko\|ja\|zh-CN` | User's selected primary language |
| `--base`, optional `--github` | Target base branch and optional GitHub `OWNER/REPO` |
| `--provider auto\|claude\|codex\|agy\|command` | Default coding agent CLI |
| `--launcher auto\|orca\|git\|headless` | Worktree/session backend (`auto` prefers Orca, falls back to `git worktree`) |
| `--verify` | Repeatable JSON argv array for exact-HEAD verification |
| `--endpoint review\|land\|done` | Target delivery boundary (default `done`) |

Example for a Python project; replace values as needed:

```sh
todo-flow --state "$FLOW_STATE" init \
  --repo "$FLOW_PROJECT" --base main --provider auto --language en \
  --verify '["python3","-m","unittest","discover","-v"]'
```

## 4. Install skills and open the dashboard

```sh
# Install for Claude Code (.claude/skills) and Codex + Gemini agy (.agents/skills)
todo-flow --state "$FLOW_STATE" install-skills --agent all
# Or target one provider explicitly:
todo-flow --state "$FLOW_STATE" install-skills --agent agy
todo-flow --state "$FLOW_STATE" serve --port 8765
```

The installer preserves existing directories, refuses to overwrite unmanaged same-name skills unless `--alias ROLE=NAME` is given, and records state/language in each installed skill's `project.json`. For updates, run `todo-flow update-skills --target PATH --dry-run` before applying. See [UPDATES.md](UPDATES.md) for backup and rollback.

### Coexist with occupied skill names

Without conflicts, keep all bundled V2 skill names (`todo`, `track-picks`, `trackrun`, `track-run`, `watchlist`, `track-work`, `track-review`, `track-land`, `track-triage`). Use `--alias ROLE=NAME` only for occupied names:

```sh
FLOW_SKILLS="$FLOW_PROJECT/.agents/skills"
FLOW_STATE="$FLOW_PROJECT/todo-flow-state"
todo-flow --state "$FLOW_STATE" install-skills --target "$FLOW_SKILLS" \
  --alias todo=flow-todo \
  --alias track-picks=flow-track-picks \
  --alias track-run=flow-track-run \
  --alias watchlist=flow-watchlist
```

For an initialized TODO Flow project, retain its existing STATE instead. For a new project, run step 3 with the chosen separate STATE before installing. Do not initialize over another tool's state. The installer does not import that tool's `project.json` as TODO Flow context.

An occupied alias causes the whole installation to fail before changing skill files. The error identifies the role and entrypoint; choose an unused alias or a separate target supported by the agent. Preserve existing files and symlinks. Do not use `--adopt` to claim another workflow; adoption is only for a matching legacy TODO Flow bundle. Do not rename roles that have no collision.

Check the returned `entrypoints` map (canonical role → installed name), `state` and `language`, then read each installed name's `SKILL.md` and adjacent `project.json`. In the example, ask the agent to use `flow-todo`, `flow-track-picks` or `flow-watchlist`; the original names still belong to the other workflow. `flow-track-run` links to the unchanged `trackrun` skill. The installed role table links all nine TODO Flow roles to their actual entrypoints. For Claude, verify the names in a session opened on the target project; if discovery has not refreshed, open a new session or explicitly read `.claude/skills/flow-todo/SKILL.md`.

Aliases do not change shell commands. Continue to use `todo-flow --state "$FLOW_STATE" ...` and `trackrun --state "$FLOW_STATE" ACTUAL_TRACK_ID`. Keep the installation manifests: updates reuse the saved mapping without repeating `--alias`.

```sh
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS" --dry-run
# After reviewing the plan and resolving any conflicts:
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS"
# Only when an interrupted update is reported:
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS" --recover
# To undo a completed update, use its actual returned backup ID:
todo-flow --state "$FLOW_STATE" update-skills --target "$FLOW_SKILLS" --rollback BACKUP_ID
```

Local edits are preserved when the bundled file has not changed; simultaneous local and bundled changes abort the entire update for reconciliation. Rollback refuses later edits rather than discarding them. Recovery and rollback restore the owned files, mapping and context from the backup; they do not manage the other workflow. Unknown manifest formats are rejected; do not remove manifests to bypass this check.

The seven regression tests in `tests/test_skill_coexistence_bundle.py` use disposable copies of the real nine-skill bundle under both `.agents/skills` and `.claude/skills`. They cover unchanged default names, four simultaneous collisions, occupied-alias rejection, existing files and symlinks, installed frontmatter, role links, template bytes, STATE and preserved CLI examples. Alias update tests cover local edits, baseline and mapping retention, whole-update conflict rejection, interrupted recovery, rollback and unknown manifest formats. Run them with `uv run python -m unittest discover -s tests -p 'test_skill_coexistence_bundle.py' -v`; report the actual result for the candidate being assessed. Passing these tests establishes filesystem layout and metadata evidence. They do not launch Claude, inspect its session discovery or invoke a model. Actual Claude discovery and model invocation must be reported separately; neither is performed or implied by this fixture.

Run the dashboard in a persistent terminal/process. If a port is occupied, use a free one without killing an unrelated server. Verify the real URL, project and default language. The display switch is browser-local and project-specific; it does not change worker language or translate historical documents.

If the current agent session does not discover newly installed skills, read the installed `SKILL.md` directly and explain whether a new session is needed for discovery.

## 5. Register a first real requirement

For setup-only requests, provide the dashboard URL and an example `todo [requirement]` request. Do not create arbitrary sample tracks in a working project. If first-run execution was requested but no requirement was supplied, ask for the desired change.

Read the installed todo skill. Investigate the actual requirement, search existing tracks and watches, and write a reviewable HTML document from the installed template outside canonical state. Use the selected language in the visible document and structured prose; set `language` and HTML `lang` to `en`, `ko`, `ja` or `zh-CN`. Keep IDs and schema keys stable.

```sh
todo-flow --state "$FLOW_STATE" register /absolute/scratch/first-track.html
```

Include `--assets` when needed. Use the actual returned ID and revision for `http://127.0.0.1:PORT/documents/ID/REVISION/index.html`. Inspect the registered document's browser rendering and representative interactions. Provide its link. Do not claim visual verification without performing it.

The todo and watchlist skills recommend optional Jev assistance. Start and finish the requested work with available tools; missing Jev is not a setup blocker. Do not install it or request credentials as an unrequested prerequisite.

## 6. Select, run and hand over

Use track-picks to examine current state, dependencies and available scope. If the user already asked for selection and execution of this first requirement, proceed within that scope. Registration or recommendation alone does not authorize execution.

Read trackrun and execute the actual registered ID:

```sh
trackrun --state "$FLOW_STATE" ACTUAL_TRACK_ID
```

`--jobs` is optional. If using `--request-only`, verify a separate driver is running; request persistence alone is not a completed first run.

Inspect `state.json`, `tasks`, `attempt-records`, `results`, `decisions` and `effects`. For GitHub, compare actual issue/PR state with receipts. A `review` endpoint produces a reviewed candidate. A `land` endpoint requires the landed SHA, current cleared triage, completed track and issue closure when an issue exists.

For interruptions, inspect evidence and resume against the same state; do not reinitialize. Record genuine user answers with `answer`, then run the driver if needed. Technical errors are not invented user decisions. Preserve failures and distinguish recovery with intervention from a clean run. New follow-up TODOs await selection.

Hand over in the selected language: **installation and state paths, language, dashboard/document links, actual outcome and issue/PR links, remaining decisions and next command**. Identify any terminal/process left running.


## Updating an existing installation

Read [UPDATES.md](UPDATES.md). Inspect installed versions and project compatibility first. Preserve the current primary language, state binding, user edits and previous execution authority. Updating alone does not authorize new tracks or landing.

For uv tool installs, use the guarded `upgrade --wheel` path with an explicitly selected trusted release. Let the user/driver finish or pause active work and stop dashboards before replacement. Do not bypass a maintenance conflict with direct package-manager replacement. Keep the printed recovery command and returned backup IDs. Update installed project skills with a dry run first; conflicts require reconciliation, not directory deletion or forced replacement. Validate the new engine, skills and existing documents, then restart only the processes covered by the user's request.

Automatic network version discovery is not currently provided. A source checkout should use its existing update/install workflow while idle, then the same compatibility and skill checks. If the CLI disappears after an interrupted update, use the saved base-Python recovery runner outside the replaced environment.
