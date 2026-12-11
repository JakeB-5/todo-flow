---
name: trackrun
description: Execute explicitly selected TODO track IDs with direct-execution coding agents (Claude Code, Codex, or Gemini agy) in isolated worktrees driven by the deterministic next-action state machine.
---

# trackrun — run selected tracks (V2)

Read `project.json` beside this skill and `STATE/config.json` for the state directory and primary language. Report in that language while keeping IDs and commands exact.

## Core V2 model

- **Direct-execution workers**: Coding agents (`claude`, `codex`, `agy`) work directly inside each track's isolated worktree — editing files, running focused checks, iterating locally, and committing cleanly. There are no JSON file-content proposals.
- **Deterministic spine (`todo-flow next`)**: Both single-track skill execution and parallel `trackrun` share one read-only state machine:
  `prepare-worktree → implement → verify → [open-pr] → review ↔ fix-loop → land → triage → sync-local → cleanup → done`.
- **Orca-first, plain `git worktree` everywhere**: When Orca CLI manages the repo, `auto` creates visible Orca worktrees and opens interactive agent sessions there. Outside Orca (or with `--launcher git|headless`), plain `git worktree` works cleanly with an explicit recorded fallback reason.

## Running selected tracks

Parallel driver (no coordinator LLM overhead):

```sh
trackrun ID1 ID2 [--provider auto|claude|codex|agy] [--model M] [--effort E] [--jobs N] [--launcher auto|orca|git|headless] [--endpoint review|land|done]
```

By default, all selected track IDs run in parallel with no fixed concurrency cap; pass `--jobs N` only when you want to cap simultaneous tracks. Use `--dry-run` first to inspect each track's current `next` action without launching workers.

Inspect live progress anytime:

```sh
todo-flow --state STATE status
todo-flow --state STATE next --track ID
```

## Mandatory delivery boundaries

1. **Stay within selected scope**: Deliver the selected track's goal and conditions. Report newly discovered issues separately; do not expand scope silently.
2. **Necessity-assessed verification**: Run only checks justified by the changed behavior. Record exact-HEAD verification with `todo-flow verify ID [--cmd JSON ...]` (or `--skip-reason "..."` for doc/copy-only changes — never claim an omitted check passed).
3. **Independent exact-HEAD review**: Use a fresh reviewer session via [track-review](../track-review/SKILL.md) and `todo-flow record-review ID --file review.json`.
4. **Single-writer landing & atomic triage**: Land via `todo-flow land ID`, then triage findings and overlapping watches via `todo-flow triage ID`. In-scope defects cannot escape to follow-up tracks or watches.
5. **Local synchronization & verified cleanup**: Before reporting a run complete, verify `git pull --ff-only` synced the primary base checkout (`todo-flow sync-local ID`), remove owned worktrees (`todo-flow cleanup ID`, verifying absence in both Git and Orca), and finalize via `todo-flow complete ID`. Never disable cleanup or force-discard uncommitted user work.
